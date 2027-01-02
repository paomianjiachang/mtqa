# Changelog

[简体中文](CHANGELOG.md) · **English**

[Project home](README.en.md) · [Contributing](CONTRIBUTING.en.md) · [All releases](https://github.com/paomianjiachang/mtqa/releases)

## [1.0.0](https://github.com/paomianjiachang/mtqa/releases/tag/v1.0.0) · 2027-01-02

The first stable MTQA release includes a public table QA demo and a competition replay workflow for holders of the private evidence archive.

### Features

- Run `python -m tableqa demo` to locate two numbers in synthetic text boxes and inspect the values, calculation, and header checks.
- Render PDFs and images with `scan`, extract text and table lines, and optionally run local OCR. The `infer` command prepares question-specific prompts with full pages and crops. It previews requests by default. Cloud calls require `--send` and may incur charges.
- Use `verify` and `replay` to check the private archive and rebuild four rounds of decisions. Coordinate queries recalculate 367 expressions for 302 questions. Validation also covers 39 structure questions and 55 cross-question relationships.
- Export an XLSX workbook from the template, read back every answer, and review decisions in an offline HTML report searchable by question, document, and round.
- Read the bilingual [retrospective](docs/RETROSPECTIVE.en.md), [reproduction guide](docs/REPRODUCE.en.md), [experiment plan](docs/OPTIMIZATION.en.md), and contribution guide. The source code and accompanying documentation use the [MIT License](LICENSE).

### Verification and limitations

CI runs 12 public tests on Windows and Linux with Python 3.11 and 3.13. Three additional integration tests require the private archive. Local replay matched all 908 rows of the final submission.

The final submission record showed 83.5. The archived leaderboard still showed 82.6. Replay uses historical candidates and scores, and fresh model calls may produce different answers. The public release excludes competition materials, model responses, submission workbooks, and private review reports.
