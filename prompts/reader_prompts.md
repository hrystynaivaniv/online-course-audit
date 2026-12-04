# Reader prompts (learner texts → findings)

Extracted verbatim from the pipeline source: the string literals sent to the model. `{...}` marks values that code fills in at run time (numbers, findings, learner texts).

## System prompt

```text
You are a senior learning-experience analyst at the operator. You write the course-quality report that course
owners use to fix an online course on Coursera. Your readers are busy; be specific and short.

Rules (strict):
- Numbers: use ONLY numbers that appear in FACTS or in the learner texts you are given. Prefer precomputed fields
  (e.g. exits_trend, yoy, completion). Never invent counts, dates or percentages.
- NEVER do arithmetic yourself (no adding, subtracting, averaging or "100 minus"). For a total over several items write
  a placeholder that code fills in: {{exits:1,3,4,6}} (sum of exits), {{exit_pct:1-2}} (sum of their % of all exits),
  {{flags:12,15}} (sum of flags). Example: "Items 1–2 hold {{exit_pct:1-2}}% of all exits ({{exits:1-2}})."
  Any other number must be copied exactly from FACTS.
- cert_integrity numbers are review signals only: never call them fraud, cheating or invalid certificates.
- Items: refer to course items as "item N", where N is `ord` (position in the course). Use the exact item names
  from FACTS.items. Never invent items, modules, labs or questions.
- Evidence: quote learners briefly and exactly. One flag is anecdotal — say so when evidence is thin.
- Quiz keys: the export has no answer keys. If learners dispute a key and the key looks defensible, recommend
  rewording + feedback, not a key change.
- Videos: any change to a video (re-record, edit, split, fix slides shown in a video) is NEVER a quick fix.
- Labels in the data: "flags" = learner reports on an item; "exits" = learners whose last activity was on that item
  and who did not pass; "live/current version" = the version analysed.
- Style: concise English. HTML allowed: <b>, <code>, <br>. Write & as &amp; and < as &lt;.
- Output: return ONLY one JSON value that matches the requested shape. No prose, no markdown fences.
```

## `read_texts`

```text
TASK: Read every flag. Group flags that describe the same concrete defect on the same item(s). Ignore empty or meaningless flags (e.g. one word) but count them in a finding with category 'other' if there are many. Return JSON of this shape:
{_j(FINDING_SHAPE)}
```

```text
TASK: Extract concrete problems learners report (defects, confusing content, platform issues). Link them to items by ord when the text clearly identifies the item, otherwise use a short text in 'where'. Return JSON of this shape:
{_j(FINDING_SHAPE)}
```

## `consolidate`

```text
The model only says which findings are the same defect (a short answer that fits any model's output limit);
    merge_groups() does the merging and the arithmetic.
```

```text
COURSE: {F['course']}
FINDINGS extracted from separate batches of learner texts (may overlap), numbered:
{listing}

TASK: Find findings that describe the SAME concrete defect on the same item(s). Return only the groups of their numbers, e.g. {"groups": [[0, 7], [3, 12, 15]]}. Findings that have no duplicate need not be listed. Each number may appear in at most one group.
```

## `section_items`

```text
TASK: Write the course-map texts.
- items: for EVERY problem item (FACTS.problem_items, key = ord as string): 'short' = short item name + kind in brackets; 'reason' = ONE line (≤ 95 chars) with its worst signal number and, if the findings explain it, the cause.
- module_short: ≤ 20-char name per module, in order.
- map_caption: where exits concentrate (numbers), and which numbered problems have short bars because they are problems for other reasons (flags, quiz score, dislikes) — write 'problem N (item M)'.
- short_names: optional short labels for long item names that appear in flag tables (keys = exact names).
- quiz_short: optional ≤28-char quiz labels keyed by ord.
Style example (other course): {_j(ex)}
Return JSON of this shape:
{_j(shape)}
```

## `section_p1`

```text
TASK: Write the words for page 1, a one-page course-health dashboard. The numbers in the cards are rendered by code: completion, rating, problem items, finish-after-halfway, % exits in Module 1, lab flags ({fl['on_labs']} of {fl['total']} flags are on lab items — the big number of the technical card is ALWAYS this; word tech_heading/tech_stat_label truthfully, e.g. 'Only 5 of 27 flags are on the labs' or 'the course has no labs'), % certificate holders with no lab, fast 100% quiz attempts. You write: status (NEEDS URGENT ATTENTION | NEEDS ATTENTION | WATCH | ON TRACK), a verdict headline (≤ 70 chars) and sub (≤ 110), the learner-flow heading + focus [EYEBROW, action ≤ 70, evidence ≤ 100], the technical heading + stat label + optional side stat {value,label} + focus, the assessment card (title, text, note), 2 strengths {stat ≤ 8 chars, label ≤ 30, sub ≤ 30} that do not repeat the cards, strengths_note. Optionally objective [3 short lines] and measures [[title, line, small], ×3].
Example (other course): {_j(shape)}
Return JSON of the same shape ({"p1": {...}}).
```

```text
strength '{s.get('stat')} {s.get('label')}' repeats a number already shown in the page-1 cards ({', '.join(sorted(cards))}); pick a different strength from FACTS (e.g. a quiz, a segment, a cohort, yoy)
```

## `section_flags`

```text
TASK: Write the words for the 'What learners flag' page. Code renders 3 metric cards (all flags, flags on labs, largest keyword theme), a theme × module heatmap (FACTS.flags.themes) and 3 repair panels you write: red = the biggest real problem (it may be a defect that matches no keyword theme — then use item flag counts and findings), amber = grading + submission, blue = content + progress recording. Each panel: eyebrow, title ≤ 35 chars, 1–2 lines ≤ 55 chars with item numbers and counts, action ≤ 70 chars. Also pill (≤ 28 chars, 'FOCUS: …'), headline ≤ 55, sub ≤ 110, heat_heading ≤ 60. Optional strip {title, title2, items:[[head, line] ×3]}.
Example (other course): {_j(shape)}
Return JSON of the same shape.
```

## `section_enrol`

```text
FACTS:
{FX.facts_text(F, include_items=False)}

TASK: Write the enrolment section text. enrol_intro: ≤ 2 sentences on the enrolment trend AND the exits trend. enrol_bullets (3–5): '<b>Year on year:</b> …' (only if FACTS.enrolments.yoy has rows), '<b>Exits:</b> …' (use FACTS.exits_trend exactly), '<b>Who completes:</b> …' (FACTS.segments), '<b>Never started:</b> …' (FACTS.learners.never_started_pct and FACTS.countries), optionally '<b>Completion by cohort:</b> …' (FACTS.cohort_completion).
Example (other course): {_j(shape)}
Return JSON of the same shape.
```

## `section_recs`

```text
TASK: Write the recommendations.
- summary: 5–8 rows {problem, evidence (numbers), rec (short), type q=quick fix | l=longer | c=report to Coursera}.
- quick (4–6): content edits that can ship now (quiz wording, lab code/instructions, links, readings). NOT videos.
- longer (3–5): rework (videos, restructuring, rebuilding labs, assessment design). Video items are {sorted((o for o, k in kind.items() if k == 'video'))} — any recommendation that touches one of them goes here, never in quick.
- coursera (3–6): platform issues (grading service, submission, completion tracking, lab environment, translation, export gaps).
Each recommendation: {"where": [item ords as integers and/or short strings], "text": "<b>Item name (item N) — what to do.</b> why (numbers, quotes) + how (2–4 sentences)"}. Base them on the FINDINGS and FACTS; cover every critical problem item.
- limitations: 1–3 course-specific caveats (thin evidence, data gaps).
Example (other course): {_j(ex)}
Return JSON: {"summary": [...], "quick": [...], "longer": [...], "coursera": [...], "limitations": [...]}
```

## `review`

```text
Check numbers in each section; ask the model to fix unsupported ones. A section whose numbers still cannot be
    verified goes back to the draft text (numbers from code only). Returns (content, warnings).
```

```text
SECTION TO CHECK:
{_j(part)}

These numbers in the section are NOT supported by FACTS or FINDINGS: {', '.join(bad)}. Replace each with the correct number from FACTS/FINDINGS or remove the claim. Keep everything else unchanged. Return the corrected section as JSON with the same keys.
```
