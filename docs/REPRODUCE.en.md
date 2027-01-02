# Reproduction guide and data dictionary

[简体中文](REPRODUCE.md) · **English**

[Project home](../README.en.md) · [Competition retrospective](RETROSPECTIVE.en.md) · [Experiment plan](OPTIMIZATION.en.md)

## Choose a starting point

| What you have | What you can run |
| --- | --- |
| Public source code | [Synthetic demo](../README.en.md#demo), public tests, and code inspection |
| Source code and authorized competition materials | Rendering, localization, question rewriting, and [new inference experiments](#single-question-experiments) |
| Source code and the private replay package | [Historical replay](#full-replay), per-question comparison, export, and audit |
| Complete archive | Open the original workbook and report, or install the bundled dependencies offline |

### Directory layout and installation

```text
mtqa/                         Git root. Run the commands below here.
  tableqa/                    Python package
  tests/                      Unit and integration tests
  docs/                       Methods, reproduction, and experiments
  scripts/check_public.py     Checks the Git index before publication
  runs/                       Generated output, ignored by Git
competition-data/             Private package, alongside the repository
  manifest.json
  raw/
    files/
    tests.xlsx
    submit-template.xlsx
  evidence/
  final/
    receipts.json
    submit-83.5.xlsx
review/                       Prebuilt report and summaries in the private archive
wheels/                       Full archive only, Windows x64 and CPython 3.13
```

Use a virtual environment with Python 3.11, 3.12, or 3.13. Once the dependencies in `requirements.txt` are installed, verification, replay, the demo, and tests all work offline. If pip cannot write to its cache on Windows, add `--no-cache-dir`.

With the full archive, Windows x64, and CPython 3.13, run these commands in PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links ..\wheels -r requirements.txt
.\.venv\Scripts\python.exe -m tableqa verify
.\.venv\Scripts\python.exe -m tableqa replay
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On other platforms, run `python -m pip install -r requirements.txt` with internet access. For offline use, run `python -m pip download --only-binary=:all: -r requirements.txt -d ../local-wheels` on a machine matching the target environment. Transfer the wheels and install with `--no-index --find-links ../local-wheels`. The optional vision dependencies require a separate installation.

### Full replay

```sh
python -m tableqa verify --data ../competition-data
python -m tableqa replay --data ../competition-data --out runs/replay
python -m tableqa replay --data ../competition-data --no-original --out runs/blind
```

Use `--data` to specify another location. The integration tests look for `competition-data/` alongside the repository. The `verify` command requires the original submission and receipts. A replay with `--no-original` needs only the manifest, raw materials, and historical evidence. It still uses archived candidates, scores, and expected hashes, so it cannot measure generalization to new documents.

Choose a separate output directory for each experiment. Reusing a directory overwrites files with matching names.

**Verification order**

1. Check the manifest against its pinned hash. Verify original files, page provenance, question IDs, and alignment between questions and candidate records. Check the image hashes, batches, and coverage of the second reading.
2. Reconstruct 77 historical prompts from the questions and verify the hash of the set. Run coordinate queries on cached text boxes and compare their results with the recorded values as a regression check.
3. Rebuild the first three rounds independently. Add their answers and scores to the 15 earlier observations, then use that history and the supporting evidence to select the R4 edits. Verify the answer hash, table structures, and cross-question relationships in each round.
4. Export using the template and read back every row. In standard mode, check the original submission's SHA-256 against the receipt and compare all answers. Check the process exit status and `summary.json` to confirm success.

### Replay outputs

| File | Contents |
| --- | --- |
| `submit.xlsx` | Rebuilt workbook with 908 answer rows |
| `report.html` | Offline report with links to source files and filters for rounds, reverted edits, and question types |
| `results.json` and `changes.json` | All evidence and the subset of final edits. Each question's `revisions` lists only rounds that differ from the baseline |
| `prompts.json` | Historical prompts for 44 groups of main-table fields and 33 groups of headers |
| `ranking.json` | Candidate comparisons, supporting signals, 12 configurations, and 10 sensitivity checks |
| `study.json` | Edit counts and coordinate matches for 19 submissions. R4 has `prior_score` set to `null` because its score played no role in selecting answers |
| `checks.json` | All 55 final cross-question checks, with both values and the outcome |
| `summary.json` | Counts, original workbook comparison status, and answer digest |

A successful replay reports `changes = [11, 9, 68, 12]`, `coordinates = 302`, `expressions = 367`, `structures = 39`, and `checks = 55`. The `original_match` field is `true` in standard mode and `null` when the reference check is skipped.

Timestamps and compression can change the bytes of a rebuilt XLSX file. Use the first hash below for the original file and the second for the content of the reconstructed answers.

| Object | SHA-256 |
| --- | --- |
| Original Tianchi submission | `f83527fe56a342a4f853ff41e4f8f76a81c77fbe194c163ad031eb45815a28ee` |
| R4 answers, sorted by integer ID and encoded as compact UTF-8 JSON | `f3e740b7ad56d44c37ab49df6ed92079981b7b366e0dd46aa4dc77e6d06e8c23` |

### Private inputs

The raw directory contains 92 documents spanning 107 pages. The questions reference 89 documents and 97 pages. The first cloud run used 93 request batches. When resolving filenames, the reader can restore omitted leading zeros. Question 63 repeats its question text in the type column. The reader treats it as an array extraction task and leaves the source workbook unchanged.

After normalization, the dataset contains 653 extraction questions, 216 reasoning questions, and 39 structure questions. The output formats comprise 396 strings, 365 numbers, 107 arrays, and 40 JSON answers. One of the 40 JSON questions is outside the structure category.

| File under `evidence/` | Source and purpose |
| --- | --- |
| `pages.json.gz` | Source and PNG hashes, PDF text, OCR boxes, and layout information for 107 pages |
| `batches.json` | Question IDs for 93 initial requests covering all 908 questions |
| `history.json.gz` | Workbook hashes, scores, and answer mappings for 15 past submissions |
| `candidates.json.gz` | Candidate answers by question, categories, pages, available model evidence, and calculation summaries |
| `reread.json.gz` | Model, question IDs, page hashes, responses, and usage from 77 Qwen4-Max review requests |
| `queries.txt` | Coordinate programs for 302 questions, tied to historical text boxes and question IDs |

**Reading a coordinate query**

Each line of `queries.txt` contains a question ID, a one-based page number, and one or more expressions. In `r:c`, both the visual row and the index among numbers in that row are zero-based. Negative indices count from the right. For example, `1:1-1:0~2` subtracts the first number in the second row from the second number in that row, then rounds the result to two decimal places. An underscore (`_`) marks a blank array slot. A trailing `%` appends the symbol without rescaling the value.

The engine uses PDF text boxes when available, otherwise OCR boxes. It groups boxes by vertical position and evaluates a restricted set of arithmetic operators plus `min` and `max`. It checks decimal results against rational arithmetic. With a specified precision, it uses half-up rounding. Otherwise the absolute difference must be below 10⁻¹⁷.

Cross-question checks normalize selected units and list representations on a copy. The coordinate programs and relationship rules are specific to this dataset. A new OCR run can change token order and invalidate the indices. The manifest identifies one historical archive. To adapt the pipeline to other data, start with the inference code, adapt the input schema and ID checks, and build a separate evaluation set.

## Single-question experiments

```sh
python -m pip install -e ".[vision]"
python -m tableqa scan --raw ../competition-data/raw --out runs/experiment
python -m tableqa infer --raw ../competition-data/raw --ids 1,63,549 --out runs/experiment
```

`scan` renders PDFs at 2.5× scale, corrects image orientation, and detects table lines. Four landscape PDFs in this collection receive an extra clockwise rotation. For scanned pages, install `python -m pip install -e ".[vision,ocr]"` and run `scan` with `--ocr`. Localization prefers the PDF text layer. When it finds no matching text, it uses overlapping upper and lower crops. The `infer` command prepares full-page images and crops. By default it saves only preview metadata for new requests.

Only proceed with a live request if you have permission to send the images and questions and accept usage-based charges. Provide `DASHSCOPE_API_KEY` through the process environment. Keep the key out of the repository, prompts, and shell history.

```sh
python -m tableqa infer --raw ../competition-data/raw --out runs/experiment --ids 1 --send
```

With `--send`, the client sends a rewritten question, the relevant pages, and crops to `qwen4-max` on Alibaba Cloud Model Studio. It stops if the request fails, the returned model name differs, or the answer fails validation. Repeating the command reuses valid cached answers with matching request digests.

`--ids all` processes every question. Combining it with `--send` can incur substantial charges. The experimental workbook is generated once all questions have valid answers. New experiments leave the historical package untouched and never submit results to the competition automatically.

## Troubleshooting

- **Missing `manifest.json`.** Point `--data` at the directory containing the manifest. With public source only, run `python -m tableqa demo`.
- **Hash mismatch.** Preserve the unexpected file for inspection, check whether Excel saved it automatically, and restore a clean copy from the archive. Keep the expected hashes intact.
- **Broken links to source tables.** Extract the full archive before opening the HTML. Keep `review/` and `competition-data/` in their relative locations or rerun replay.
- **Testing without private data.** Public tests cover synthetic calculations, merged cells, JSON, selection thresholds, request previews without API calls, publication checks, and HTML escaping. GitHub Actions runs them on Linux and Windows. Full archive verification runs locally.
