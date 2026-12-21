# SpecBridge

**Check a textile quotation against the buyer’s order before production.** A small exporter’s merchandiser can paste two documents, see exactly where terms differ, and record which differences still need a supplier answer. Every comparison runs on the local machine. No account, package install, build step or model is required.

## Run locally

Use Python 3.9+ with SQLite support and a modern browser with native dialog support. Tested with Python 3.9.6 on macOS. From Terminal on this machine run

```sh
cd "$HOME/Documents/Skydive/SpecBridge"
python3 -B app.py
```

Open **http://127.0.0.1:8765/** and leave Terminal running. Use that exact address because the server checks the Host header. Stop with Control-C. If the port is occupied, check whether SpecBridge is already running. For a different checkout, change the first command to its project directory.

Run the tests from the same directory with

```sh
python3 -B -m unittest -v
```

Tests use temporary databases inside the checkout, a temporary loopback port and mocked Ollama responses. They do not change the demo database.

## Two-minute walkthrough

1. On first opening, the browser saves the fictional [Northloom order](samples/order.txt) and [Riverfern quote](samples/quote.txt). Later visits load the newest case. Use **New comparison → Load example → Compare & save** for another copy.
2. Expect 11 fields, seven matches, three discrepancies and one missing term. Open **Quantity** to see why 100 dozen equals 1,200 pieces. Open **GSM** to see both line 7 entries and a shortfall of 20 gsm. Composition and delivery also differ. Shrinkage appears only on buyer line 10.
3. Choose **View sources**. The two highlighted headers were skipped. Check every skipped line and the original documents for terms the parser missed.
4. Open **Shrinkage** and inspect the unverified clarification. Edit or copy it manually. Draft edits are temporary. Save any wording worth retaining in a review note. SpecBridge sends no correspondence.
5. **Open** and **Asked supplier** keep findings in the queue. Use **Accepted** for an authorized exception and **Resolved** for a settled issue. Record the reviewer and evidence reference in the note, required for all decisions except Open. Reopen with Open. Even a match can be queued by saving it as Open. Findings and original counts remain unchanged.
6. Use **History** to revisit a comparison. **Revise inputs** creates a separate snapshot with fresh decisions. **Export JSON** downloads the current snapshot, both documents, evidence, template drafts and review log to the browser’s download destination. Treat that file as sensitive.

## Input contract

Paste one style per pair, up to 40,000 characters per document. Use a separate line per term, for example

```text
Style: CT-204
Qty: 120 doz
GSM: 180 g/m²
Colour: Ink blue
Packing: 12 pcs per carton
```

Use a colon after each label. An equals sign also works on lines without a colon. Numbers use a decimal point and optional comma thousands grouping. Source references count from 1 including blank lines in the pasted text. They do not refer to PDF page positions. A missing line has no invented citation.

| Rule | Behavior |
| --- | --- |
| Quantity | Compares positive counts in pcs or dozens, length in m, cm or yd, and mass in g, kg or lb. A unit means one piece. Fractional dozens must yield whole pieces. |
| GSM | Accepts a positive bare number under a GSM alias or explicit gsm, g/m2 or g/m². |
| Other fields | Product, Style, Composition, Fabric, Color, Size ratio, Shrinkage, Packing, Delivery, Width, Finish, Price, Incoterm, Payment and Label use case-insensitive text with whitespace collapsed. |
| Missing | Flags one-sided fields, empty values and placeholders such as TBD and N/A. Quantity is checked even when absent on both sides. Other fields absent from both are invisible. |
| Check | Repeated labels retain every line. Unsupported amounts, ranges, missing quantity units and different dimensions need manual review. |

See [engine.py](engine.py) for the complete alias and unit tables. Numeric comparisons use exact fractions with zero tolerance. Displayed fractional differences may be rounded. A yard equals 0.9144 m and a pound equals 0.45359237 kg.

## Optional Ollama

Only use this with an already running, trusted offline Ollama instance and a locally available model. In a field review expand **Optional local Ollama**, enter its exact model name and click **Draft with Ollama**. The server posts the selected field’s template with cited lines and rule explanation to http://127.0.0.1:11434/api/generate using a 40-second socket timeout. It never pulls models or follows redirects. The model cannot set findings or save decisions. On failure the existing draft stays available.

The app cannot enforce how a separate Ollama service handles prompts. Avoid cloud models and use the offline template if unsure. Source text can contain misleading instructions. Both draft types are **unverified**. Independently check every number, reference and proposed commitment before use. No foundation model was trained for this MVP.

## Architecture and data boundaries

- [static/](static/) contains the browser UI, CSS, inline logo and vanilla JavaScript. No external fonts, analytics or CDN. The UI renders document values as escaped text.
- [app.py](app.py) serves an allowlist of assets and a JSON API with Python’s threaded HTTP server. GET /sample loads fixtures. GET and POST /cases list and create snapshots. GET /cases/{id} retrieves a case. POST /cases/{id}/review appends a version-checked decision in a transaction. POST /cases/{id}/draft is the only Ollama path.
- [engine.py](engine.py) separates parsing, normalization, deterministic comparison and template generation. Each finding stores both sides’ original lines, values and rationale.
- SQLite persists plaintext documents, frozen findings and review events under `.data/cases.sqlite3`. Times are UTC. Stop the server before backing up the entire .data directory. Keep databases and exports out of source control. There is no automated purge or export import feature.
- [test_specbridge.py](test_specbridge.py) covers evidence, arithmetic, uncertainty, the example, validation, reopening, stale writes, HTTP boundaries and the optional integration.

## Limits and intended use

This is a single-user local prototype. Host and origin checks do not protect against other processes or users on the machine. There is no login, encryption at rest, tamper-proof audit trail or production deployment configuration. Do not expose the server on a network or use confidential records on a shared machine.

No OCR, spreadsheet parsing, free-form extraction, multi-style alignment, currency conversion, tolerance interpretation or delivery-date reasoning. Labels can conceal semantic differences. For example, ship date and delivery date map to Delivery even when the business meanings differ. Case-sensitive style codes may be falsely matched. Identical text can still be wrong. A zero queue never authorizes cutting, purchasing or production. Retain the exporter’s normal sign-off process.

## Pitch and customer validation

**Pitch.** A merchandiser receiving a revised quote needs to know what changed before handing it to production. SpecBridge puts the buyer’s wording, supplier’s wording and open questions together for a line-by-line check. The commercial hypothesis is that faster reconciliation and a traceable handoff justify a per-office subscription. Uniqueness, savings and willingness to pay remain unproven.

| Stage | Proposed experiment | Decision criterion |
| --- | --- | --- |
| Discovery, week 1 | Interview 8 merchandisers and 4 owner-managers at small exporters. Walk through the last discrepancy, who caught it, minutes spent, downstream cost and approval authority. Ask about formats and privacy before showing the demo. | Continue if at least 6 report recurring problems and 3 offices agree to a supervised pilot. |
| Benchmark, week 2 | With permission use 30 de-identified pairs. Have two reviewers independently label critical terms and adjudicate differences. Count missed terms including ignored lines, false alarms and wrong citations. Hold back 10 pairs during rule changes. | Target at least 95% recall of critical differences, 80% precision and accurate evidence for every cited line. Investigate every critical miss before expanding. |
| Shadow pilot, weeks 3–4 | Alternate manual and assisted review on comparable orders across 3 offices. Include transcription time. Keep independent production sign-off. Compare median elapsed time, missed issues, reopened decisions and repeat use. | Seek at least 25% faster review with no increase in missed critical issues. If formatting dominates, prioritize import support. |
| Purchase test | Ask budget owners for a paid follow-on pilot at a proposed US$30 per office per month or local equivalent. Record objections and actual commitments separately from compliments. | Seek two paid commitments before investing in team features. Revisit pricing or the use case if uptake is weak. |

These are proposed targets and experiments. No interviews, outreach or sales have been conducted.
