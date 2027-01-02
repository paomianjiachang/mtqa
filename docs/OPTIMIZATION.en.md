# Experiment plan · Improving accuracy on unseen documents

[简体中文](OPTIMIZATION.md) · **English**

[Project home](../README.en.md) · [Competition retrospective](RETROSPECTIVE.en.md) · [Reproduction guide](REPRODUCE.en.md)

Which changes reliably fix errors on new documents? The experiments below are proposals. The current replay preserves and recomputes historical competition decisions. It provides regression cases for this work.

## Establish a baseline for measuring improvements

1. **Split by document.** Cluster the 89 referenced files by layout. Keep pages from the same source, shared templates, and near-duplicate tables together before assigning groups to training, development, and a sealed test set. Record the split, question hashes, and timestamps. This prevents questions about the same table from leaking across splits.
2. **Collect independent annotations and record ambiguity.** Start with all 39 structure questions and several common field groups. For the rest, sample both agreements and disagreements among candidates, especially questions without coordinate queries. Two annotators independently inspect the original image and question without seeing earlier answers. Each records the page, bounding boxes, source text, calculation conventions, acceptable answers, and uncertainties. A third reviewer resolves conflicts. Weight each sampling stratum by its share of the population.
3. **Score each answer two ways.** Compare the exported string or structure exactly, then compare values using equivalence rules defined in advance. Preserve meaningful distinctions in currency units, percentages versus percentage points, blanks versus zeros, and array order. Report sample sizes and changes by category so that overall gains cannot hide regressions in structure questions.
4. **Define release criteria in advance.** Choose thresholds on the development set, then freeze code and prompts. Reserve the sealed test set for release evaluation. Bootstrap whole documents to estimate an interval for net gains. When the evidence is inconclusive, keep the previous version and list the cases that need review.

## Experiment A. How many questions per request?

Use the same annotated tables in one evaluation window. Hold the model version, sampling settings, page dimensions, per-question output budget, examples, and answer conversion code constant. Compare extraction and calculation questions first. Evaluate structure questions separately because long JSON responses can consume the output budget for an entire batch.

| Group | Input | Question to answer |
| --- | --- | --- |
| A1 | One question and the full page | How well does an independent request perform? |
| A2 | Three questions about the same table and the same full page | Does a small amount of shared context resolve ambiguous fields? |
| A3 | Up to 10 questions about the same table and the same full page | Do position effects, answer misalignment, omissions, or truncation increase? |
| A4 | One question, the full page, and a targeted high-resolution crop | How much does localization help at a fixed question count? |

Randomize question order for A2 and A3, save the seeds, and log repeated requests separately. Compare raw answers first. Then apply the same selection policy to all groups.

For each question, record correctness, missing answers, truncation, and invalid structures. Report the usable response rate, whole-question accuracy, cost per 100 questions, and latency percentiles separately. Compare **A1 with A2 and A3** to study batch size. Compare **A1 with A4** to isolate the effect of the crop.

## Experiment B. Separate recognition, localization, and calculation

- **Text and layout.** Keep the text layer and rendered image for searchable PDFs. For scans, retain OCR alternatives, confidence, original boxes, and rotation transforms. Generate alternative table structures using ruling lines, whitespace, and repeated row alignments. Measure text recognition and target-cell localization separately.
- **Headers, rows, and columns.** Map hierarchical column headers, row labels, and time periods to source cells. Determine the full grid size before extracting the requested region. Record each merged cell's origin and span. Track whole-table exact match, merged-cell recall, out-of-bounds counts, and text error rates.
- **Calculations.** Use the 302 manually bound coordinate programs as regression cases. Have the model propose fields, operators, and units, then let code check whether each field resolves to a unique cell. Measure reference accuracy, expression accuracy, and final numeric accuracy separately. Round only the final result according to the question.
- **Where does a failure start?** Run the same question with the original image, human-verified boxes, and human-transcribed cells in separate trials. If the answer remains wrong with correct cells, investigate operation selection, units, and formatting first.

## Experiment C. Evaluate the replacement decision

A selector cannot recover a correct answer if every candidate is wrong. First measure **candidate coverage**, the fraction of questions with at least one correct candidate. Then measure **selection accuracy** on questions that have a correct candidate. Combine duplicate signals from the same model and crop, and inspect mistakes shared across candidates.

| Previous → proposed answer | Net gain | Review question |
| --- | ---: | --- |
| Wrong → correct | +1 | Which independent evidence justified the edit? |
| Correct → wrong | −1 | Which rule introduced the regression? |
| Wrong → wrong | 0 | Was the correct answer in the candidate set? |
| Correct → correct | 0 | Was it necessary to rewrite an equivalent answer? |

Report net corrections, the number of regressions, the fraction of answers changed, and the cost per net correction. Use independent annotations for evaluation. Keep aggregate competition scores in the retrospective and exclude them from validation labels for new models.

## Recommended order

Start with document grouping and annotation, then run the paired comparisons in A. Use the error breakdown in B to decide whether additional OCR, structure modeling, or inference would be worth the cost. Finally, run C on a frozen candidate set. Save input hashes, model and prompt versions, costs, per-question differences, and failure examples for every round so that reviewers can trace each gain to a specific change.
