"""Deterministic comparison of a single style with verbatim source evidence."""
import re
from fractions import Fraction

FIELDS = {
    'Product': 'item|description', 'Style': 'style no|sku|style code',
    'Quantity': 'qty|order quantity|total quantity',
    'Composition': 'material|fiber content|fibre content|fabric composition',
    'Fabric': 'fabric type|construction', 'GSM': 'weight (gsm)|fabric weight',
    'Color': 'colour|shade', 'Size ratio': 'size breakdown|sizes',
    'Shrinkage': 'shrinkage tolerance', 'Packing': 'packaging|pack',
    'Delivery': 'delivery date|ship date', 'Width': 'fabric width',
    'Finish': 'finishing', 'Price': 'unit price', 'Incoterm': 'incoterms',
    'Payment': 'payment terms', 'Label': 'labels'
}


def norm(value):
    return ' '.join(value.casefold().split())


ALIASES = {name: field for field, names in FIELDS.items()
           for name in [norm(field)] + names.split('|')}
UNITS = {}
for base, groups in {
    'pcs': [('piece pieces pc pcs unit units', 1), ('dozen dozens doz dz', 12)],
    'm': [('m meter meters metre metres', 1), ('cm', '.01'), ('yd yds yard yards', '.9144')],
    'kg': [('kg kgs kilogram kilograms', 1), ('g gram grams', '.001'), ('lb lbs', '.45359237')],
    'gsm': [('gsm g/m2 g/m²', 1)]
}.items():
    for names, scale in groups:
        for name in names.split():
            UNITS[name] = base, Fraction(scale)


def measure(value, field):
    match = re.fullmatch(r'([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]+))?\s*([^\s]*)', norm(value))
    if not match or len(value) > 100:
        return
    whole, part, unit = match.groups()
    number = Fraction(whole.replace(',', '') + '.' + (part or '0'))
    base, scale = UNITS.get(unit or ('gsm' if field == 'GSM' else ''), (None, 0))
    if not base or (field == 'GSM') != (base == 'gsm') or number <= 0:
        return
    result = number * scale
    if base == 'pcs' and result.denominator != 1:
        return
    return result, base


def parse(doc):
    found, skipped = {}, []
    for i, line in enumerate(doc.splitlines(), 1):
        if not line.strip():
            continue
        key, sep, val = line.partition(':')
        if not sep:
            key, sep, val = line.partition('=')
        field = ALIASES.get(norm(key))
        evidence = dict(line=i, text=line, value=val.strip())
        if field and sep:
            found.setdefault(field, []).append(evidence)
        else:
            skipped.append(evidence)
    return found, skipped


def classify(field, left, right):
    if len(left) > 1 or len(right) > 1:
        return 'Check', 'Repeated field. Confirm which entry applies.'
    a, b = [side[0]['value'] if side else '' for side in (left, right)]
    missing = [label for value, label in [(a, 'buyer order'), (b, 'supplier quote')] if not value or norm(value) in ('-', '—', 'tbc', 'tbd', 'n/a', 'pending', '?')]
    if missing:
        return 'Missing', 'No confirmed value in ' + ' and '.join(missing) + '.'
    if field in ('Quantity', 'GSM'):
        x, y = measure(a, field), measure(b, field)
        if not x or not y or x[1] != y[1]:
            return 'Check', 'Units or amounts cannot be compared safely.'
        def display(n):
            return str(n.numerator) if n.denominator == 1 else f'{float(n):.10g}'
        delta = y[0] - x[0]
        detail = f'{display(x[0])} {x[1]} = {display(y[0])} {y[1]}'
        if delta:
            return 'Mismatch', f'Quote is {display(abs(delta))} {x[1]} ' + ('above' if delta > 0 else 'below') + ' the order.'
        return 'Match', detail
    if norm(a) == norm(b):
        return 'Match', 'Same wording after case and spacing normalization.'
    return 'Mismatch', 'The wording differs. Check whether the terms are equivalent.'


def compare(order, quote):
    buyer, ignored_a = parse(order)
    supplier, ignored_b = parse(quote)
    rows = []
    for field in FIELDS:
        a, b = buyer.get(field, []), supplier.get(field, [])
        if not (a or b) and field != 'Quantity':
            continue
        status, reason = classify(field, a, b)
        rows.append(dict(field=field, buyer=a, supplier=b, status=status, reason=reason))
    rows.sort(key=lambda row: row['status'] == 'Match')
    return dict(rows=rows, ignored=[ignored_a, ignored_b])


def question(row):
    def cite(side):
        return ' / '.join(f"L{x['line']} “{x['text']}”" for x in row[side]) or 'no recognized line'
    return (f"{row['field']} — Buyer {cite('buyer')}. Supplier {cite('supplier')}. "
            f"Could you confirm the intended {row['field'].lower()} and provide a revised quotation if needed?")
