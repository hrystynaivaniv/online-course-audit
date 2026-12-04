"""Learner texts for the expert annotation: the full pool of the 34 paper courses after masking (exactly the texts the
reader saw: facts.flag_records / review_records / discussion_records, e-mails and phones masked, cut to the reader's
length) and a stratified sample.

    python scripts/build_text_pool.py [sample size = 400] [seed = 7]

_restricted/text_pool.csv     every text: text_id, course_id, item_id, item_position, text_type, language_guess, date, text,
                              reader_findings_quoting_it (S3 finding numbers whose quotation is a substring of this text)
_restricted/text_sample.csv   stratified sample: equal share per text type (flag / review / forum), within a type
                              proportional to courses, at least one text per course and type where there is one
language_guess is a stop-word heuristic (en / es / pt / fr / de / other), not a language model.
The reader reads texts in batches and returns findings per batch, not per text, so the per-text link is through the
quotations only."""
import os
import json, re, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, os.environ["PIPELINE_DIR"])   # the production pipeline (not public), see README
from course_reporter import facts as FX
N = int(sys.argv[1]) if len(sys.argv) > 1 else 400; SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
SW = {"en": "the and is to of it this not in for you was with",
      "es": "el la de que y en los es no por una para con",
      "pt": "o a de que e do da em não um para com",
      "fr": "le la les de et est pas une pour dans des que",
      "de": "der die und ist nicht das ich zu es ein mit den"}
SW = {k: set(v.split()) for k, v in SW.items()}
def lang(t):
    w = re.findall(r"[a-záéíóúãõçàèêâôüöäß']+", t.lower())
    if not w: return "other"
    sc = {k: sum(x in v for x in w) for k, v in SW.items()}
    k = max(sc, key=sc.get)
    return k if sc[k] >= max(1, len(w) // 20) else "other"
norm = lambda t: re.sub(r"\s+", " ", (t or "").lower()).strip()
codes = pd.read_csv("_internal/course_codes.csv").set_index("folder").code.to_dict()
s3 = pd.read_csv("S3_reader_findings.csv")
rows = []
for s, c in codes.items():
    w = Path(f"_snapshot/{s}/work"); iid = dict(zip(pd.read_csv(w / "items.csv").ord, pd.read_csv(w / "items.csv").iid))
    q = [(r.finding_no, norm(r.quote)) for r in s3[s3.course_id == c].itertuples() if isinstance(r.quote, str) and len(r.quote) > 3]
    recs = [("flag", r["ord"], r["date"], r["text"]) for r in FX.flag_records(w)]
    recs += [("review", None, r["date"], r["text"]) for r in FX.review_records(w)]
    recs += [("forum", r["ord"], r["date"], (r["title"] + " — " + r["text"]).strip(" —")) for r in FX.discussion_records(w)]
    for k, (typ, o, date, text) in enumerate(recs, 1):
        nt = norm(text)
        rows.append(dict(text_id=f"{c}-{typ[0].upper()}{k:05d}", course_id=c, item_id=iid.get(o) if o else None, item_position=o,
                         text_type=typ, language_guess=lang(text), date=date, text=text,
                         reader_findings_quoting_it=" ".join(str(n) for n, qq in q if qq and qq in nt)))
P = pd.DataFrame(rows); P.to_csv("_restricted/text_pool.csv", index=False)
parts = []
for typ, g in P.groupby("text_type"):
    k = N // 3 + (1 if typ == "flag" and N % 3 else 0)
    base = g.groupby("course_id", group_keys=False).apply(lambda x: x.sample(1, random_state=SEED))
    rest = g.drop(base.index)
    extra = rest.sample(max(0, min(len(rest), k - len(base))), random_state=SEED) if k > len(base) else rest.iloc[:0]
    parts.append(pd.concat([base, extra]).head(max(k, len(base))))
S = pd.concat(parts).sort_values("text_id"); S.to_csv("_restricted/text_sample.csv", index=False)
print(len(P), "texts in the pool:", P.text_type.value_counts().to_dict(), "| languages:", P.language_guess.value_counts().to_dict())
print(len(S), "in the sample:", S.text_type.value_counts().to_dict(), "| with a quoted finding:", int((S.reader_findings_quoting_it != "").sum()))
