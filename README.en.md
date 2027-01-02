# MTQA · Multimodal Table Question Answering

[简体中文](README.md) · **English** · [Latest release](https://github.com/paomianjiachang/mtqa/releases/latest) · [Changelog](CHANGELOG.en.md) · [Contributing](CONTRIBUTING.en.md) · [MIT](LICENSE)

[![Offline tests](https://github.com/paomianjiachang/mtqa/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/paomianjiachang/mtqa/actions/workflows/tests.yml) · **Python 3.11–3.13** · [Demo](#demo) · [Architecture](#architecture) · [Results](#competition-results) · [Reproduction](#testing-and-reproduction)

[Competition retrospective](docs/RETROSPECTIVE.en.md) · [Reproduction guide](docs/REPRODUCE.en.md) · [Experiment plan](docs/OPTIMIZATION.en.md)

**When two answers disagree, what evidence justifies a change?** MTQA locates cells in PDFs and images, extracts values, checks calculations, and records how it chose each answer. For numerical questions, you can trace a calculation back to the source cells. For disputed answers, you can see which edits survived review.

In the [Tianchi table QA competition](https://tianchi.aliyun.com/competition/entrance/532510/information), the final submission changed just **12 of 908 answers** and scored **83.5**, up from a baseline of 82.6.

![Four submissions against the same 82.6 baseline. Title edits scored 81.7, header edits 82.6, bulk edits 82.3, and the filtered selection 83.5.](docs/figures/scores.en.svg)

> The final submission record showed 83.5. The last archived leaderboard still showed 82.6. We have no confirmed final rank or per-question labels. The public demo and tests run without competition data. Replaying the submissions requires the private archive.

## Demo

How much did unit sales rise from period 1 to period 2? The demo starts with text and bounding boxes from a synthetic two-column table. You can run it offline after installing the dependencies. No model weights or API key are required.

![The two source cells contain 124 and 163. Subtracting the first from the second gives 39. Both the answer and the header pass format checks.](docs/figures/demo.en.svg)

Run these commands in a Python 3.11–3.13 virtual environment.

```sh
git clone https://github.com/paomianjiachang/mtqa.git
cd mtqa
python -m pip install -r requirements.txt
python -m tableqa demo
```

The [demo](tableqa/demo.py) uses zero-based `row:numeric_index` coordinates. For example, `1:1` selects the second number in the second row. The question and headers in the CLI are in Chinese. Here are three fields from the actual output.

```json
{
  "trace": ["1:1-1:0 → (163)-(124) = 39"],
  "answer": "39",
  "valid": true
}
```

`valid` means the number and the two-column header passed format checks. Reverse the operands and both arithmetic checks would still agree on −39. To catch that mistake, a reviewer needs the **source locations, original text, and order of operations**.

## Architecture

`scan` and `infer` generate fresh candidates from documents. `replay` reconstructs past decisions from frozen inputs. Separate output directories let you compare a new experiment with the historical run.

![Visual inference parses pages and builds one request per question. Offline replay combines source boxes, calculations, saved candidates and historical scores. It checks the original workbook after export.](docs/figures/architecture.en.svg)

| Stage | Implementation | What you can inspect |
| --- | --- | --- |
| Parse documents | [Rendering and OCR](tableqa/vision.py) · [Workbook reader](tableqa/workbooks.py) | Page orientation, PDF text, OCR boxes, and table lines |
| Generate candidates | [Question rewriting](tableqa/rewrite.py) · [Qwen4-Max client](tableqa/qwen.py) | Task-specific prompts, page hashes, and crop coordinates |
| Check calculations | [Coordinate queries](tableqa/compute.py) · [Cross-question checks](tableqa/relations.py) | Source cells, expressions, rounding, and related values |
| Select answers | [Four policies](tableqa/policy.py) · [Calibration](tableqa/calibrate.py) | Supporting signals, sensitivity to parameter choices, and edits by round |
| Export and review | [Validation](tableqa/schema.py) · [Replay](tableqa/replay.py) · [Report](tableqa/report.py) | XLSX readback and an HTML report searchable by question, document, or round |

### Three design choices

**1. Trace each calculation to the table.** Handwritten coordinate queries retrieve values from archived PDF or OCR boxes for 302 questions. The engine evaluates 367 expressions with both `Decimal` and `Fraction` and checks the requested precision. Both paths read the same cells, so cross-question checks also look for inconsistent rows, units, or time periods.

**2. Validate the full grid and the requested region separately.** A question may ask for headers alone while still requiring the full table dimensions. The validator expands merged cells into occupied positions, rejects invalid spans, overlaps, and out-of-bounds cells, and checks for gaps when the task requests the whole table. Each round covered 39 structure questions and 55 cross-question checks.

**3. Require evidence before replacing a baseline answer.** The final policy compares 15 earlier submissions and three reconstructed rounds. Most replacements need at least two supporting signals, a consistent advantage across 12 parameter settings, and support across 10 sensitivity checks. Primary-language questions use a separate threshold. Numeric replacements must also agree with calculation evidence. [Selection rules and limitations](docs/RETROSPECTIVE.en.md#4-how-r4-selected-edits)

## Competition results

The earliest archived run scored **68.1**. The table compares selected later submissions against the same 82.6 baseline. An edit is a difference in the exported answer string. The third column counts answers that agree with the same 302 coordinate queries.

| Submission | Edits vs. baseline | Matches / 302 | Score |
| --- | ---: | ---: | ---: |
| Mixed baseline | 0 | 300 | 82.6 |
| Qwen4-Max alone, with format fixes | 210 | 291 | 76.4 |
| Full review | 158 | 296 | 79.7 |
| Individual prompts followed by filtering | 84 | 300 | 80.3 |
| Table geometry review | 2 | 301 | 82.5 |
| Round 3 · Bulk edits | 68 | 299 | 82.3 |
| **Round 4 · Filtered edits** | **12** | **301** | **83.5** |

**Why keep only 12 edits?** Round 3 changed 68 answers and finished 0.3 points below the baseline. Round 4 rolled back 56 of those edits, retaining five primary-language answers, three leftmost or rightmost headers, two text answers, one multi-field answer, and one number. The score rose by 1.2 points over round 3. Aggregate scores cannot identify which individual edits were correct.

**How reliable is agreement with the calculations?** The geometry review and round 4 both matched 301 of 302 coordinate queries, yet their scores differed by a full point. The queries cover only part of the task, and the selection policy used earlier submission scores. To measure generalization, the next experiment would hold out entire documents and compare single-question prompts, same-table batches, and high-resolution crops under controlled conditions. [Batch size experiment](docs/OPTIMIZATION.en.md#experiment-a-how-many-questions-per-request)

## Testing and reproduction

### Public tests

```sh
python -m unittest discover -s tests -v
```

[GitHub Actions](.github/workflows/tests.yml) runs on Linux and Windows with Python 3.11 and 3.13. A public checkout runs 12 tests and skips three integration tests that require the private archive.

<details>
<summary><strong>Generate new candidates from authorized competition files</strong></summary>

Place the original documents under `../competition-data/raw/files/` and the supplied `tests.xlsx` and `submit-template.xlsx` under `../competition-data/raw/`. Run the following commands from the repository root.

```sh
python -m pip install -e ".[vision]"
python -m tableqa scan --raw ../competition-data/raw
python -m tableqa infer --raw ../competition-data/raw --ids 1,63,549,616,908
```

By default, `infer` writes request previews to `runs/experiment/previews/`. For local OCR, install `".[vision,ocr]"` and add `--ocr` to `scan`. Only use `--send` with `DASHSCOPE_API_KEY` set if you have permission to transmit the questions and images to Alibaba Cloud Model Studio. API usage may incur charges. [Inference and caching guide](docs/REPRODUCE.en.md#single-question-experiments)

</details>

<details>
<summary><strong>Replay all 908 answers with the private archive</strong></summary>

Place `competition-data/` alongside the repository directory. The archive contains 92 documents spanning 107 pages. The questions reference 89 of those documents and 97 pages.

```sh
python -m tableqa verify
python -m tableqa replay --no-original --out runs/blind
python -m tableqa replay --out runs/replay
```

`--no-original` skips the reference workbook and submission receipts. It still uses saved candidates, scores, and text boxes to reconstruct all four rounds. Standard replay also compares the exported answers with the reference workbook. **All 908 rows matched** in the archived run. Fresh inference may yield different answers.

| File under `runs/replay/` | Contents |
| --- | --- |
| `report.html` | The 12 retained edits, with filters for all questions, recalculations, and reversions |
| `results.json` · `changes.json` | Candidates, supporting evidence, and the final edits |
| `study.json` · `checks.json` | Comparison of 19 submissions and the final cross-question checks |
| `submit.xlsx` · `summary.json` | Rebuilt workbook and the `original_match` flag |

</details>

## Data and publication

The code and accompanying documentation are available under the [MIT License](LICENSE). You can [open an issue](https://github.com/paomianjiachang/mtqa/issues) with a synthetic example or follow the [contribution guide](CONTRIBUTING.en.md) to submit a pull request.

Competition files, model responses, evidence reports, and submission workbooks stay private. The project license grants no right to redistribute competition data. Third-party dependencies retain their own licenses.

Before publishing changes, stage the intended files, run `python scripts/check_public.py`, and inspect `git diff --cached`. The check allows only the reviewed Chinese and English diagrams. If you replace a diagram, update its SHA-256 digest after reviewing it.
