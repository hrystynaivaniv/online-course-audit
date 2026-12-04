# Verifier rules and model settings

These are the checks code runs on everything the language model writes.

- **Code:** the rules are implemented in the production pipeline, which is proprietary and not part of this repository. Function names in brackets refer to that code.
- **Prompts:** the reader and writer prompts are in `prompts/`.
- **Exact prompts as sent:** every model call was logged with its prompt and answer; these logs contain learner texts and are not shared.

## Model

| | |
|---|---|
| Model | `qwen3.6-35b-a3b` (Qwen3.6-35B-A3B) |
| Serving | OpenAI-compatible endpoint on the operator's servers (`the operator's endpoint`) |
| Settings | temperature 0.2; thinking disabled (`enable_thinking = False`); JSON response mode; context budget 32,000 tokens (reader batches 16,000); at most 3,500 output tokens; at most 2 concurrent calls |
| Source and licence | **to be confirmed by the team that serves the model** (model card / licence of the weights). The pipeline only calls the endpoint. |

## Reader: learner texts → findings (`agents.read_texts`, `agents.consolidate`)

1. **Masking before the model.** E-mail addresses and phone numbers in every learner text are replaced by `[e-mail]` / `[phone]` (`facts.mask`). This is the only masking rule, and it is applied before any text reaches the model.
2. **Output shape.** The answer must be JSON `{"findings": [...]}`. Every finding has the fields where, category, defect, quote, n_reports, dates, strength, fix and fix_hint. A wrong shape is sent back for a retry, up to 3 tries (`llm.chat_json`).
3. **Consolidation.** Findings from separate batches are grouped by the model, and duplicates are merged by code. If consolidation fails, the raw findings are kept.
4. **Items.** `where` may name only items of the course. In the report, an item that does not exist is dropped by code.

## Writer: numbers → dashboard texts (`writer.py`)

The model receives only precomputed numbers (`NUMBERS`) and the reader's findings (`FINDINGS`). It must not compute.

### Number checks (`unsupported`, `facts.allowed_numbers`)

5. **Every number must be in the data.**
   - Every number in the text must appear in NUMBERS or FINDINGS. Rounding to fewer decimals is allowed.
   - Integers below 10 without a unit may be counts ("3 labs", "module 2"). The years 2015–2030 are also free.
   - Decimals and numbers with a unit (%, min, sec, hours) are checked at any size against the strict set, which has no free small integers.
6. **Unsupported numbers go back to the model** with the list of offending numbers.
   - Up to two repair rounds (`_fix1`, `_fix2`).
   - If numbers are still unsupported, the section is asked again from scratch (`_again`).
   - If it fails again, the build stops for that section: no dashboard is published with unsupported numbers.
7. **Code corrections before the number check** (`correct`):
   - flag totals written next to items must equal the items' total flags, or the report count of the finding about those items (`fix_flag_totals`);
   - per-item numbers are corrected from `items.csv`.

   Each correction is logged in `report.json` → `text_warnings` as "corrected by code".
8. **Video durations** (`check_durations`, added after most reports had been built). A video length written next to an item must be that item's length (`items.csv` → `vmin`):
   - one item referenced → a wrong length is replaced;
   - several items → the length must be one of theirs, otherwise it counts as an unsupported number.
9. **Item references** (`_bad_items`). An item number that does not exist in the course is a validation error: "item N does not exist in this course".

### Rules per section (validators in `writer.py`; a violation is sent back for a retry, up to 3 tries)

10. **Home**
    - status is one of NEEDS URGENT ATTENTION / NEEDS ATTENTION / WATCH / ON TRACK;
    - headline ≤ 70 characters; sub ≤ 110 characters;
    - exactly 2 strengths {stat, label, sub};
    - a strength must not repeat a number already on the home cards or pies. Code offers spare strengths (best quizzes, learner groups) when the model keeps repeating.
11. **Course map:** exactly one short name per module.
12. **Learner flags:** exactly 3 repair panels (tones red, amber, blue); the strip is {title, title2, items: 3 × [head, line]}, and its title is the goal sentence, not the eyebrow.
13. **Enrolments:** 3–5 bullets.
14. **Recommendations**
    - every critical problem item needs a recommendation;
    - each type (quick, longer, Coursera) has at least one;
    - every recommendation has a non-empty `where` and `text`;
    - at most 5 items per recommendation, 8 for "report to Coursera" (trimmed by code).
15. **Summary:** 3–8 rows (5–8 in the first reports); type is q, l or c.
16. **JSON:** a reply that is not valid JSON is sent back: "Return ONLY one JSON value, no prose, no code fences".

### Outcomes as recorded in S4

| Outcome | Meaning |
|---|---|
| first_output | accepted at the first call |
| rule_retry | accepted after rules 10–16 sent violations back |
| number_repair | accepted after rule 6 repair |
| regenerated | asked again from scratch |
