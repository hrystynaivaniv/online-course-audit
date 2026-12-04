# Writer prompts (numbers and findings → dashboard texts)

Extracted verbatim from the pipeline source: the string literals sent to the model. `{...}` marks values that code fills in at run time (numbers, findings, learner texts).

## System prompt

```text
You are a senior learning-experience analyst at the operator. You write the texts of a course-quality
dashboard that course owners use to fix an online course on Coursera. Readers are busy: be specific and short.

Rules (strict):
- Numbers: use ONLY numbers that appear in NUMBERS or FINDINGS, copied exactly (rounding to fewer decimals is fine).
  No invented targets or thresholds ("under 900", "below 10%") and no amounts from your own knowledge.
  NEVER do arithmetic yourself (no sums, differences, averages, "100 minus"). If a number you want is not given, write
  the sentence without it.
- Items: refer to course items as "item N" where N is `ord`. Use item names from NUMBERS.items. Never invent items,
  modules, labs or questions.
- cert/review signals are signals only: never call them fraud, cheating or invalid certificates.
- Quiz keys: the export has no answer keys; if learners dispute a key, recommend rewording + feedback, not a key change.
- Videos: any change to a video is NEVER a quick fix.
- Words: "flags" = learner reports on an item; "exits" = learners whose last activity was on that item and who did not
  pass; "current version" = the version analysed.
- Style: concise English. HTML allowed: <b>, <br>. Write & as &amp;.
- Output: return ONLY one JSON value of the requested shape. No prose, no code fences.
```

## `unsupported`

```text
Numbers in the text that are not in the data. Integers below 10 without a unit may be counts ("3 labs", "module 2")
    and pass; decimals and numbers with a unit (minutes, seconds, hours, %) are checked at any size, against `strict`
    (the data's numbers without the free small integers).
```

## `check_durations`

```text
A video length written next to an item must be that item's length (items.csv vmin). The items are those named in
    the same object (any text field, "where", "items", or the {"<ord>": {...}} key). One video named → a wrong length is
    replaced by the real one; several → it must be one of their lengths. Returns (obj, corrections, unresolved numbers).
```

## `check_flag_totals`

```text
'N flags on items a, b, c': N must be the items' total flags, or the report count of a finding about those items
    (the reports of one defect). Anything else is replaced by the items' total. Returns (obj, corrections).
```

## `sections`

```text
NUMBERS:
{_j({k: v for k, v in F.items() if k not in ('items', 'quizzes')})}

TASK: Write the enrolment slide text. intro: ≤ 2 sentences on the enrolment trend and on completion / exits of the monthly cohorts. bullets (3–5): '<b>Year on year:</b> …' (only if NUMBERS.enrolments.year_on_year has rows), '<b>Exits:</b> …' (exits_by_month), '<b>Who completes:</b> …' (learner_groups), '<b>Never started:</b> …' (pie never pct), optionally '<b>Completion by cohort:</b> …'.
Example (other course): {_j({'intro': ex['enrol_intro'], 'bullets': ex['enrol_bullets']})}
Return JSON of the same shape.
```

```text
TASK: Write the words of the HOME slide. Code draws the numbers: two pies (all time, current version), cards (rating, problem items, past halfway), the review box numbers (certificate holders who never opened a lab; fast 100% attempts) and the course map. You write:
- status: NEEDS URGENT ATTENTION | NEEDS ATTENTION | WATCH | ON TRACK
- headline: verdict ≤ 70 chars
- sub: ≤ 110 chars, the main reason with one or two numbers (e.g. where exits concentrate, what blocks learners)
- review_box: this box shows two assessment signals drawn by code — {F['home_cards']['certificate_holders_who_never_opened_a_lab_pct']}% of certificate holders never opened a lab, and {F['home_cards']['fast_100pct_attempts_under_2_min']} attempts on {F['home_cards']['fast_attempts_are_on']} scored 100% in under 2 minutes. Its words are about whether completion reflects the intended learning (lab requirements, quiz difficulty, grading, answer keys) — NOT about lab crashes or broken media, which have their own slides. eyebrow (UPPERCASE, e.g. 'REVIEW REQUIRED / HANDS-ON LEARNING &amp; ASSESSMENT'), title ≤ 55 chars (an action), text ≤ 110 chars naming the quizzes / labs to check, note ≤ 70 chars ('Review signals — not proof of cheating or invalid certificates.')
- strengths: exactly 2 {stat ≤ 8 chars, label ≤ 30, sub ≤ 30 saying what it is compared with or the period} that do NOT repeat a number already on the home cards or pies
- strengths_note: one sentence ≤ 90 chars
Example (other course): {_j({k: ex['p1'][k] for k in ('status', 'headline', 'sub', 'strengths', 'strengths_note')} | {'review_box': ex['p1']['assess'] | {'eyebrow': 'REVIEW REQUIRED / HANDS-ON LEARNING &amp; ASSESSMENT'}})}
Return JSON of the same shape.
```

```text
TASK: Write the course-map texts.
- items: for EVERY problem item (ords {[x['ord'] for x in probs]}), key = ord as string: short = short item name + kind in brackets (≤ 40 chars); reason = ONE line ≤ 95 chars with its worst signal number and, if FINDINGS explain it, the cause.
- module_short: ≤ 20-char name per module, in order.
- map_caption: 1–2 sentences: where exits concentrate (numbers), and which problems have short bars because they are problems for other reasons (flags, quiz score) — write 'problem N (item M)'.
- quiz_short: for every quiz in NUMBERS.quizzes, key = ord: ≤ 28-char label starting 'PQ: ' (practice) or 'GQ: ' (graded).
Style example (other course): {_j({'items': dict(list(ex['items'].items())[:2]), 'quiz_short': dict(list(ex['quiz_short'].items())[:2])})}
Return {"items": {...}, "module_short": [...], "map_caption": "...", "quiz_short": {...}}.
```

```text
TASK: Write the words of the 'What learners flag' slides. Code draws 3 cards (all flags, flags on labs, largest theme) and a theme × module heatmap (NUMBERS.flags.themes). You write pill (≤ 28 chars, 'FOCUS: …'), headline ≤ 55, sub ≤ 110, heat_heading ≤ 60, and 3 repair panels: red = the biggest real problem (may be a defect that matches no theme: then use item flag counts and FINDINGS), amber = grading + submission, blue = content + progress recording. Each panel: tone, eyebrow, title ≤ 35 chars, lines (1–2, ≤ 55 chars, with item numbers and counts), action ≤ 70 chars. Also strip — the dark band under the eyebrow 'WHAT HEALTHIER LOOKS LIKE': title + title2 = ONE goal sentence split in two halves (e.g. 'Learners can do the work—' / 'and receive credit for it.'; never repeat the eyebrow), items = [[head ≤ 22, line ≤ 40] ×3] = the 3 observable signs of that goal.
Example (other course): {_j(ex['flags_page'])}
Return JSON of the same shape.
```

```text
TASK: Write the recommendations.
- quick (3–5): content edits that can ship now (quiz wording, lab code/instructions, links, readings). NOT videos.
- longer (2–4): rework (videos, restructuring, rebuilding labs). Video items are {vids}: anything touching them goes here.
- coursera (2–4): platform issues (grading service, submission, completion tracking, lab environment, podcasts/plugins, translation).
Each: {"where": [item ords as integers, or 'platform'], "text": "<b>Item name (item N) — what to do.</b> why (numbers, a short quote) + how"}, the whole text ≤ 350 characters. Several items with the same fix share one recommendation; keep the whole answer short, it must fit in one reply. 'where': 1–5 items the evidence is actually about. Cover every critical problem item ({crit}). Do not build a recommendation on a single review unless it names a concrete defect.
Example (other course): {_j({'quick': ex['quick'][:1], 'longer': ex['longer'][:1], 'coursera': ex['coursera'][:1]})}
Return {"quick": [...], "longer": [...], "coursera": [...]}.
```

```text
RECOMMENDATIONS (already written):
{_j(recs)}

TASK: Write the summary table of the recommendations slide: 3–8 rows (fewer only when the course has fewer real problems) {problem ≤ 45 chars, evidence ≤ 90 chars with numbers, rec ≤ 90 chars, type q = quick fix | l = longer | c = report to Coursera}, most important first, consistent with the RECOMMENDATIONS. Also limitations: 1–3 short course-specific caveats (thin evidence, data gaps).
Example rows (other course): {_j(ex['summary'][:2])}
Return {"summary": [...], "limitations": [...]}.
```

```text
strength '{st[k]['stat']} {st[k]['label']}' repeats a number already on the home cards or pies ({', '.join(sorted(FX.numbers_in(str(st[k]['stat'])) & cards))}); pick another strength (a quiz, a learner group, a cohort, year on year)
```

## `_write`

```text
Ask; code corrects totals; numbers not in the data go back for fixing (twice). If they are still there, the
        section is asked once more from scratch. Only then the section counts as failed.
```

```text
YOUR ANSWER:
{_j(o)}

These numbers in it are NOT in NUMBERS or FINDINGS: {', '.join(bad)}. Replace each with the correct given number, or rewrite that phrase WITHOUT a number (no targets, no amounts from your own knowledge). Keep everything else. Return the full JSON again.
```

## `to_content`

```text
The agent's sections in the content.json shape stats.py reads; a missing section falls back to course_reporter's
    texts when an old run left them, otherwise the build stops (better no dashboard than one with empty or wrong texts).
```
