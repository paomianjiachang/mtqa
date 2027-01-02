# Contributing to MTQA

[简体中文](CONTRIBUTING.md) · **English**

[Project home](README.en.md) · [Reproduction guide](docs/REPRODUCE.en.md) · [Experiment plan](docs/OPTIMIZATION.en.md) · [Changelog](CHANGELOG.en.md)

We welcome reproducible bug reports, synthetic tests, algorithm improvements, and documentation fixes. You can contribute using Python and the public source alone. Competition data and paid API access are optional.

## Report an issue

Search [existing issues](https://github.com/paomianjiachang/mtqa/issues) first. For a new report, include your operating system, Python version, commit ID, shortest reproduction command, expected result, and actual result.

Use the smallest synthetic table that shows the problem. For example, sales of 124 and 163 units in consecutive periods should give `163 - 124 = 39`. If you get `-39`, explain whether the cell positions, operand order, or formatting appear to be wrong. For a structure issue, provide invented headers, dimensions, and spans.

Keep real questions, source screenshots, submission answers, private reports, secrets, request headers, and raw logs out of public issues, pull requests, and attachments. If you discover an exposed credential, revoke it first and avoid repeating it publicly.

## Set up a development environment

Fork the repository on GitHub. Replace `YOUR-USERNAME` below with your account name. Use Python 3.11, 3.12, or 3.13.

```sh
git clone https://github.com/YOUR-USERNAME/mtqa.git
cd mtqa
git remote add upstream https://github.com/paomianjiachang/mtqa.git
git switch -c fix/table-header
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Then install the package and check the setup.

```sh
python -m pip install -e .
python -m tableqa demo
python -m unittest discover -s tests -v
```

The demo should return `"answer": "39"` and `"valid": true`. A public checkout skips three private replay tests. For rendering changes, install `python -m pip install -e ".[vision]"`. Use `".[vision,ocr]"` if you need OCR. Public tests should use synthetic inputs and mocked responses to avoid sending requests or incurring charges.

## Develop and test your change

- **Localization and arithmetic.** Preserve source coordinates, original strings, units, and operand order. For rounding changes, add negative values and boundary cases and check the decimal and rational results.
- **Table structure.** Test out-of-bounds cells, overlap, blanks, and spans. Distinguish the full grid dimensions from the region the question asks for.
- **Candidates and decisions.** State what supports or rules out a replacement. Report format validity, agreement with calculations, and accuracy against independent labels separately. Keep historical hashes intact when diagnosing test failures.
- **Bilingual documentation.** Update the matching `.md` and `.en.md` files together. Check language links, relative paths, and heading anchors. For changes visible to users, add an Unreleased entry to both changelogs.

For a bug fix, start with a failing test and confirm that your change makes it pass. Put general tests in [tests/test_core.py](tests/test_core.py). Put archive-dependent tests in [tests/test_replay.py](tests/test_replay.py) and keep the skip behavior for public checkouts.

## Open a pull request

Stage only files relevant to your change. Adjust the paths on the first line of this example.

```sh
git add -- tableqa/schema.py tests/test_core.py
git diff --cached --check
python scripts/check_public.py
git diff --cached
python -m unittest discover -s tests -v
```

The publication check reads the Git index and checks allowed paths, common credential patterns, and local machine paths. For a replacement diagram, review the synthetic or aggregate content for publication before updating its pinned SHA-256. Inspect the complete diff yourself.

Open a [pull request](https://github.com/paomianjiachang/mtqa/pulls) against upstream `main`. Explain the problem, the evidence behind your change, the commands you ran, their results, and any gaps in coverage. For accuracy claims, include the baseline, sample size, and regression count. CI runs on Linux and Windows with Python 3.11 and 3.13.

The project code and accompanying documentation use the [MIT License](LICENSE). Please contribute only material you have the right to share under those terms.
