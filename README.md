# Bulk PDF Form Auto-Filler (CSV/Excel -> fillable PDFs)

Portfolio project. The client, **Saltmarsh Training Co. (fictional)**, is invented for this demo; all
names, addresses and phone numbers in the data are synthetic (seed `20261225`, 555 phone numbers,
`example.org` emails).

## Client problem

The course office keeps its student roster in a spreadsheet. Every intake, staff copy each row by
hand into an enrollment form PDF, then into a completion certificate for those who finish, and
type attendance letters onto an old letterhead PDF that has no form fields at all. Typos, wrong
date formats, missing consent ticks and course names that are not on the dropdown only show up
after the forms have gone out.

## Solution

A small Python package (`pdfautofill`) plus CLI, batch demo and FastAPI endpoint that:

* **Builds its own AcroForm templates** with reportlab: an enrollment form (text, date, multi-line,
  dropdown, radio group, 4 checkboxes) and a landscape certificate (centred name/course fields,
  grade dropdown), plus a non-fillable letter.
* **Discovers form fields** (type, options, radio export states, `MaxLen`, size, font size) and
  estimates how many characters fit visibly in each box.
* **Maps columns to fields with YAML**: direct columns, `{first_name} {last_name|upper}` templates,
  safe expressions (`round(num(fee_usd) * (1 - num(discount) / 100), 2)`,
  `years_between(dob, start) >= 18`) and constants, followed by transforms (date formats, upper/
  lower/title, phone pattern, currency, value maps, truncate, default, number).
* **Validates every row before filling**: required, regex, max length (from the PDF's `MaxLen`),
  visible field width (warning), allowed choices (read from the dropdown / radio states, with a
  case-insensitive fix), yes/no type for checkboxes, missing columns, unparseable dates or phones.
  Rows with errors are not filled; all issues go to `validation_report.csv`.
* **Fills** with PyMuPDF, optionally **flattens** (bakes widgets into the page), names files from a
  template (`enrollment_{student_id}_{last_name|slug}.pdf`, collisions get `_2`), **merges** all
  outputs into one PDF and writes a **manifest CSV** (status, error/warning counts, size, sha256).
* **Row filters** (`where: "status == 'completed'"`) so certificates go only to completers.
* **Fuzzy auto-mapper** that suggests column -> field pairs (name normalisation + synonym list +
  string similarity, one-to-one via the Hungarian algorithm) and writes a draft YAML.
* **Overlay mode** for PDFs without fields: writes text at configured coordinates, shrinking the
  font until it fits a maximum width and reporting text that still does not fit.
* **FastAPI** service: `GET /health`, `GET /fields`, `POST /fill` (one record -> PDF, or 422 with
  the issue list), `POST /automap`.

Every filled PDF in the demo is **read back with pypdf** (a different parser from the one that
wrote it) and compared with the intended values.

## Architecture

```
 students.csv / .xlsx ──► io_utils.load_table (all columns as text, leading zeros kept)
                                   │
 mapping.yaml ──► MappingConfig ───┤          template.pdf ──► fields.discover_fields
                                   ▼                                   │ (types, options,
                        validation.process_row ◄───────────────────────┘  MaxLen, capacity)
              column / template / expr ─► transforms ─► rules (required, regex,
                                   │                    max length, width, choices, type)
                 ┌─────────────────┴──────────────┐
             errors: row rejected            clean row
                 │                                ▼
                 ▼                       filler.fill_pdf (PyMuPDF) [+ flatten]
        validation_report.csv                     │
                                                  ├─► pdfs/<naming template>.pdf
                                                  ├─► <name>_merged.pdf
                                                  ├─► manifest.csv, summary.json
                                                  └─► read back with pypdf (verify)

 automap.suggest_mapping ─► draft YAML        overlay.overlay_text ─► non-fillable PDFs
 api.create_app (FastAPI: /fill, /fields, /automap, /health)      charts ─► PNG summary
```

## How to run

```bash
pip install -r requirements.txt
python demo.py              # regenerates templates + data, runs everything, writes outputs/ (~2 s)
python -m pytest -q         # 276 tests

# CLI (run from the project root with src on the path)
PYTHONPATH=src python -m pdfautofill.cli fields templates/enrollment_form.pdf
PYTHONPATH=src python -m pdfautofill.cli automap templates/enrollment_form.pdf data/students.csv
PYTHONPATH=src python -m pdfautofill.cli validate config/enrollment_mapping.yaml data/students.csv
PYTHONPATH=src python -m pdfautofill.cli fill config/enrollment_mapping.yaml data/students.csv --out out
PYTHONPATH=src python -m pdfautofill.cli overlay config/attendance_overlay.yaml data/students.csv

# API (not started in the tests; the tests use FastAPI's in-process TestClient)
PYTHONPATH=src python -c "import uvicorn; from pdfautofill.api import create_app; \
uvicorn.run(create_app('config/enrollment_mapping.yaml'))"
```

## Measured demo results (output of `python demo.py`)

```
wrote templates/ and data/students.csv (60 rows, seed 20261225)
[fields] enrollment form: 15 fields {'text': 9, 'combo': 1, 'radio': 1, 'checkbox': 4}; certificate: 7 fields
[automap] 14 suggestions; agrees with hand mapping on 11/11 direct fields; wrong=[] missed=[]
[enrollment] filled 48/60, rejected 12, errors 14, warnings 2
[verify] read back 720 field values from 48 PDFs: 0 mismatches
[certificates] filled 39, skipped by filter 21, widgets left after flatten: 0
[overlay] 10 letters written onto a PDF with 0 form fields; fit problems: 0
[api] valid row -> 200 (16643 bytes PDF); invalid row -> 422 ['regex']
[done] merged pages: {'enrollment': 48, 'certificates': 39}; runtime 1.62 s
```

The roster contains 16 deliberately planted problems (see `scripts/generate_data.py`). Of these,
12 rows are correctly rejected (bad/missing email x3, missing name, course not on the dropdown,
invalid delivery mode, 8-digit phone, impossible date `31/02/2001`, unparseable date, terms not
accepted, `maybe` as a consent value, a 57-character name for a 40-character field), 2 long emails
produce non-blocking width warnings, one lower-case course name is fixed automatically and one
under-18 date of birth correctly leaves the "18 or older" box unticked. The two bad dates also
break the computed `is_adult` field, which is why there are 14 errors for 12 rows.

Outputs in `outputs/`:

| File | What it is |
|---|---|
| `filled_enrollment_page.png` | rendered page of a filled enrollment form |
| `filled_certificate_page.png` | rendered page of a flattened certificate |
| `overlay_letter_page.png` | non-fillable letter with overlaid text |
| `validation_summary.png` | filled vs rejected rows and issues by field/rule |
| `enrollment/` | 48 PDFs, merged PDF, `manifest.csv`, `validation_report.csv`, `summary.json` |
| `certificates/` | 39 flattened certificates, merged PDF, manifest |
| `overlay/` | 10 attendance letters |
| `automap_suggestions.csv`, `automap_draft.yaml` | auto-mapper output |
| `enrollment_fields.json`, `api_smoke.json`, `demo_summary.json` | discovery, API check, all numbers |

## What is tested (276 pytest tests, all offline)

* expression evaluator (arithmetic, logic, functions, ages) and that unsafe code is rejected
* every transform, including bad inputs and bad specs
* field discovery: types, dropdown options, merged radio groups, `MaxLen`, capacity estimate
* YAML config parsing and error messages
* validation rules one by one on a real row, warnings vs errors
* filling every widget type, then reading values back with pypdf; flattening; merging; PNG render
* the full batch: exact counts, each planted problem caught, manifest/report/summary files
* auto-mapper on the demo columns and on a set of unseen column names
* overlay text position, fit/shrink logic, problem reporting
* FastAPI endpoints through `TestClient`; CLI sub-commands; chart output; deterministic data

## Not tested / limitations

* Only PDFs made by reportlab in this project were tested. Forms from other tools (Acrobat, Word,
  XFA forms, signed PDFs, encrypted PDFs) were **not** tested; XFA is not supported.
* The visible-width check uses an average Helvetica character width, so it is an estimate, not a
  measurement of the real glyphs.
* `title` casing turns "McDonald" into "Mcdonald"; leave it out of the mapping for such names.
* Fonts: PyMuPDF's built-in Helvetica covers Latin-1 (tested with "Zoë Ångström"); scripts such as
  Arabic or CJK were not tested and would need an embedded font.
* The auto-mapper's synonym list was written while looking at the demo's column names, so the
  11/11 agreement is optimistic. A separate test with unseen names passes, but suggestions should
  always be reviewed.
* Excel input uses pandas + openpyxl; that test is skipped if openpyxl is not installed.
* The API was exercised only in-process (TestClient); it was not load-tested or run behind a
  real server, and it has no authentication.
* No LLM is used anywhere, so there is no LLM adapter.
