# Competition retrospective · What changed in 12 answers?

[简体中文](RETROSPECTIVE.md) · **English**

[Project home](../README.en.md) · [Reproduction guide](REPRODUCE.en.md) · [Experiment plan](OPTIMIZATION.en.md)

**The final submission scored 83.5, up 0.9 points from the 82.6 baseline.** The [Tianchi submission record](https://tianchi.aliyun.com/competition/entrance/532510/score) shows that score at 09:25:50 on December 31, 2026. The retained score page and leaderboard still showed 82.6 when we archived the results. The available records do not establish a final rank.

## 1. What the evidence can tell us

- **Submission records** give one aggregate score per workbook. The private archive contains excerpts from the last four receipts and their workbook hashes in `final/receipts.json`. For earlier runs, we used the file-to-score mapping recorded at the time.
- **Offline replay** reproduced all 908 exported answers exactly. The 82.6 baseline combined earlier candidates with human review. Repeating the Qwen4-Max calls alone cannot reconstruct it. The records are insufficient to establish compliance with the competition's requirement to process everything in the cloud.
- **Cell coordinates, grid lines, and consistency checks** help detect incorrect references, contradictory calculations, and malformed answers. A calculation can still pass every check if it uses the wrong row or interprets a measure incorrectly. We lack official per-question labels.

## 2. From rerunning every question to reviewing individual edits

The earliest archived submission scored 68.1. Repeated extraction, structure corrections, and review brought the baseline to 82.6. The first Qwen run grouped questions by file into 93 batches of up to 11 questions each. We later tried individual prompts, high-resolution crops, prompt variations, and programmatic recalculation.

The comparison below uses **complete exported submissions**. We counted edits by comparing each answer string with the baseline. For the 302 questions with coordinate queries, we compared numbers as decimals and arrays in order. Run `replay` to inspect the counts in `study.json`. The final score comes from the R4 receipt.

| Submission | Edits vs. baseline | Matches / 302 | Score |
| --- | ---: | ---: | ---: |
| Mixed baseline | 0 | 300 | 82.6 |
| Qwen4-Max alone, with structure format fixes | 210 | 291 | 76.4 |
| Full review (v4) | 158 | 296 | 79.7 |
| Sprint submission | 80 | 299 | 79.8 |
| Aggressive edits after individual prompts | 84 | 300 | 80.3 |
| Table geometry review | 2 | 301 | 82.5 |
| Final round (R4) | 12 | 301 | **83.5** |

The geometry review and R4 matched the same number of coordinate queries, yet their overall scores differed by 1.0 point. Coverage helps explain the gap. The 302 queries cover 262 numeric questions, 29 arrays, 8 text answers, and 3 multi-field answers. They miss difficult cases such as titles, primary languages, and whole-table structure. Agreement on this subset tells us little about those cases.

**Did larger batches hurt accuracy?** We changed several variables between the Qwen-only submission and the individual-prompt run, including the candidate sources, prompts, image resolution, and selection rules. Individual prompts may reduce the risk of assigning an answer to the wrong question, but they also remove some context from other questions about the same table. [Experiment A](OPTIMIZATION.en.md#experiment-a-how-many-questions-per-request) proposes a controlled comparison.

## 3. The last four submissions

The final Qwen4-Max review covered 449 questions in 77 successful requests. Of these, 44 focused on fields in the main table and 33 on headers. The responses recorded 224,574 tokens in total. We retained 440 answers that passed format checks and excluded 9 empty values.

Each round started from the same 82.6 workbook. The edits in the table are relative to that common baseline.

![Four rounds against the 82.6 baseline. R1 scored 81.7, R2 scored 82.6, R3 scored 82.3, and R4 scored 83.5.](figures/scores.en.svg)

| Round | Change under review | Edits | Score | Est. correct | Est. net change |
| --- | --- | ---: | ---: | ---: | ---: |
| Baseline | Earlier per-question decisions | 0 | 82.6 | 750 | 0 |
| R1 | Replace a title when the main-region hint and the model's second reading agree | 11 | 81.7 | 742 | −8 |
| R2 | Change a header after checking its coverage and full-table dimensions | 9 | 82.6 | 750 | 0 |
| R3 | Broaden edits to text, arrays, languages, headers, and numbers | 68 | 82.3 | 747 | −3 |
| R4 | Retain edits with supporting evidence and stable results across versions | 12 | **83.5** | **758** | **+8** |

The receipts report scores only. To estimate correct answers we used `round(908 × score / 100)`, assuming equal weights, binary grading per question, and a percentage rounded to one decimal place. Under those assumptions, at least 8 of the 12 edits changed a wrong answer to a correct one, and at most 2 introduced errors. Some edits may have left both alternatives wrong or both acceptable. The totals cannot identify individual corrections.

R4 retained 12 of the 68 answers changed in R3 and reverted the other 56. Those reversions correspond to an estimated net gain of 11 correct answers over R3. R1 illustrates the risk of substituting a region hint for a title. R2 broke even overall, which could conceal both gains and losses.

## 4. How R4 selected edits

1. **Build the candidate set.** Combine 15 historical answer sets and scores with the reconstructed R1–R3 submissions for 18 observations. For each question, collect the answers observed in those versions and allow for the possibility that every candidate is wrong.
2. **Check sensitivity to the assumptions.** Fit a regularized model to aggregate scores. Candidate support, question type, the baseline, and calculation evidence inform the prior. Compare three normalization rules under four parameter settings each. In 10 additional checks, downweight selected groups of historical scores while keeping the candidate set fixed.
3. **Require corroboration.** Each replacement needs at least two supporting signals. The general rule requires an advantage over the baseline greater than 0.01 in all 12 configurations and a positive result in all 10 sensitivity checks. For primary-language questions, a replacement may select one language from an existing multi-language answer. It needs support from the second reading, at least 7 configurations, and at least 9 sensitivity checks.
4. **Apply hard constraints.** Reject edits that contradict coordinate queries. Numeric answers must also match a separate calculation. Arrays must preserve their length, element types, and numeric values. The final statistical selection excludes titles, table structures, and single-value JSON answers.

The final 12 edits covered 5 primary-language questions, 3 leftmost or rightmost headers, 2 text answers, 1 multi-field answer, and 1 number. The language decisions distinguished the main text from occasional foreign terms. The numeric edit followed the subtraction order in the question.

In the full archive, open `review/report.html` to inspect each change and its evidence. Keep the relative paths between the report and the source documents intact when moving the archive.

The procedure used online feedback, and several responses came from the same model and images. Treat the differences in `ranking.json` as ranking signals. Estimating accuracy on unseen documents requires independently labeled examples and a document-level holdout.

## 5. The gap to 90

Under the same scoring assumptions, reaching 90 points would require at least 818 correct answers, 60 more than the final estimate. The numeric subset already had high agreement. The [next experiments](OPTIMIZATION.en.md) focus on gaps in coverage, especially mistakes shared by all candidates, header hierarchies, title scope, and field boundaries in arrays.
