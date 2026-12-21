import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import app
from engine import compare, question


def fields(a, b):
    return {row['field']: row for row in compare(a, b)['rows']}


def qty(a, b):
    return fields('Quantity: '+a, 'Qty: '+b)['Quantity']


class ComparisonTests(unittest.TestCase):
    def test_sample(self):
        sample = app.api('/sample')
        rows = fields(sample['buyer'], sample['supplier'])
        self.assertEqual({k: v['status'] for k, v in rows.items() if v['status'] != 'Match'},
                         {'Composition': 'Mismatch', 'GSM': 'Mismatch',
                          'Shrinkage': 'Missing', 'Delivery': 'Mismatch'})
        self.assertEqual(len(rows), 11)
        self.assertEqual(rows['Shrinkage']['supplier'], [])

    def test_line_evidence(self):
        result = compare('Header\r\n\r\n  Colour: INK  blue  ', 'color=ink BLUE')
        self.assertEqual(result['ignored'][0][0]['line'], 1)
        row = next(r for r in result['rows'] if r['field'] == 'Color')
        self.assertEqual(row['status'], 'Match')
        self.assertIn('L3 “  Colour: INK  blue  ”', question(row))

    def test_conversions(self):
        for a, b in [('1,200 pcs', '100 doz'), ('1.5 dozen', '18 pieces'),
                     ('1 yd', '91.44 cm'), ('1 lb', '453.59237 g'), ('2 kg', '2000g')]:
            with self.subTest(a=a):
                self.assertEqual(qty(a, b)['status'], 'Match')

    def test_deltas(self):
        self.assertIn('12 pcs below', qty('120 pcs', '9 dozen')['reason'])
        self.assertIn('0.1 kg above', qty('1 kg', '1100 g')['reason'])

    def test_uncertain(self):
        for value in ['1,20 pcs', '1.2 pcs', '-1 pcs', '12', '12 boxes', '12 m',
                      '0 pcs', '10-12 pcs', '12 pcs +/-5%', '12 gsm']:
            with self.subTest(value=value):
                self.assertEqual(qty('12 pcs', value)['status'], 'Check')

    def test_missing(self):
        self.assertEqual(fields('x', 'y')['Quantity']['status'], 'Missing')
        self.assertEqual(qty('TBC', '12 pcs')['status'], 'Missing')
        self.assertEqual(fields('Label:', 'Labels: main')['Label']['status'], 'Missing')

    def test_duplicate(self):
        row = qty('10 pcs\nQty: 20 pcs', '20 pcs')
        self.assertEqual(row['status'], 'Check')
        self.assertEqual(len(row['buyer']), 2)

    def test_gsm(self):
        self.assertEqual(fields('GSM: 180', 'Fabric weight: 180 g/m²')['GSM']['status'], 'Match')
        self.assertEqual(fields('GSM: 180', 'GSM: 180g')['GSM']['status'], 'Check')


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=str(app.ROOT))
        self.addCleanup(directory.cleanup)
        db = patch.object(app, 'DB', Path(directory.name)/'test.db')
        db.start()
        self.addCleanup(db.stop)
        app.init()
        self.case = app.api('/cases', app.api('/sample'))
        self.event = dict(field='GSM', state='Resolved', note='Test reply 22', version=0)

    def test_history_and_reopen(self):
        app.api('/cases/1/review', self.event)
        app.api('/cases/1/review', dict(self.event, state='Open', version=1))
        row = next(r for r in app.api('/cases/1')['rows'] if r['field'] == 'GSM')
        self.assertEqual(row['status'], 'Mismatch')
        self.assertEqual(row['state'], 'Open')
        self.assertEqual(row['history'][1]['note'], 'Test reply 22')

    def test_stale(self):
        app.api('/cases/1/review', self.event)
        with self.assertRaises(ValueError):
            app.api('/cases/1/review', self.event)

    def test_validation(self):
        for change in [dict(field='Unknown'), dict(state='Done'), dict(note='  ')]:
            with self.assertRaises(ValueError):
                app.api('/cases/1/review', dict(self.event, **change))
        with self.assertRaises(ValueError):
            app.api('/cases', dict(name='a', buyer=' ', supplier='x'))

    @patch('app.http.client.HTTPConnection')
    def test_ollama(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"response":"Confirm GSM?"}'
        result = app.api('/cases/1/draft', dict(field='GSM', model='test:1'))
        self.assertEqual(result['draft'], 'Confirm GSM?')
        connection.assert_called_once_with('127.0.0.1', 11434, timeout=40)
        payload = json.loads(connection.return_value.request.call_args.args[2])
        self.assertIn('L7', payload['prompt'])
        self.assertNotIn('cotton', payload['prompt'])

    @patch('app.http.client.HTTPConnection')
    def test_ollama_down(self, connection):
        connection.return_value.request.side_effect = ConnectionRefusedError()
        with self.assertRaisesRegex(ValueError, 'template'):
            app.api('/cases/1/draft', dict(field='GSM', model='test'))
        self.assertEqual(self.case, app.api('/cases/1'))

    def test_loopback_server(self):
        server = app.ThreadingHTTPServer((app.HOST, 0), app.Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        for path, headers, expected in [('/', {}, 200), ('/cases/1', {}, 200),
                                        ('/.data/cases.sqlite3', {}, 400),
                                        ('/cases', {'Origin': 'null'}, 403),
                                        ('/', {'Host': 'invalid'}, 403)]:
            conn = http.client.HTTPConnection(*server.server_address, timeout=3)
            conn.request('GET', path, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.status, expected)
            response.read()
            conn.close()


if __name__ == '__main__':
    unittest.main()
