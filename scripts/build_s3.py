"""S3: the reader's findings for the 34 paper courses (findings.json) and how faithful each quotation is to the
masked learner texts the reader saw (facts.flag_records / review_records / discussion_records = the reader's input).

Normalisation for matching: lower case, curly quotes/apostrophes → straight, whitespace collapsed.
  verbatim    the quotation is a substring of one source text
  fragments        it contains '...' / '…' and every part (≥ 3 characters) is a substring of the same source text
  fragments_multi  every part is a substring of some source text, but not all of the same one (quote stitched from
                   several learner texts)
  near        not the above, fuzzy score ≥ 90 (for a stitched quote: the lowest score of its parts)
  altered     fuzzy score < 90
fuzzy_score: 100 × difflib ratio of the quotation against the best-matching window of equal length in the source texts
(searched in the 40 texts that share the most words with it)."""
import os
import difflib, json, re, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, os.environ["PIPELINE_DIR"])   # the production pipeline (not public), see README
from course_reporter import facts as FX

def norm(t):
    t = (t or "").lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("…", "...")
    return re.sub(r"\s+", " ", t).strip()

def best_window(q, texts):
    qw = set(re.findall(r"\w+", q))
    cand = sorted(texts, key=lambda t: -len(qw & set(re.findall(r"\w+", t))))[:40]
    best = 0.0
    for t in cand:
        if len(t) <= len(q):
            best = max(best, difflib.SequenceMatcher(None, q, t).ratio()); continue
        step = max(1, len(q) // 8)
        for i in range(0, len(t) - len(q) + 1, step):
            best = max(best, difflib.SequenceMatcher(None, q, t[i:i + len(q)]).ratio())
    return round(100 * best, 1)

codes = pd.read_csv("_internal/course_codes.csv").set_index("folder").code.to_dict()
rows = []
for s in open("_internal/courses34.txt").read().split():
    w = Path(f"_snapshot/{s}/work")
    texts = [norm(r["text"]) for r in FX.flag_records(w)] + [norm(r["text"]) for r in FX.review_records(w)]
    texts += [norm(r["title"] + " " + r["text"]) for r in FX.discussion_records(w)] + [norm(r["text"]) for r in FX.discussion_records(w)]
    texts = [t for t in texts if t]
    items = set(pd.read_csv(w / "items.csv").ord)
    for i, f in enumerate(json.load(open(w / "findings.json")), 1):
        q = norm(f.get("quote"))
        ws = [o for o in dict.fromkeys(f.get("where") or []) if isinstance(o, int)]
        if not q:
            v, sc = "no quotation", None
        elif any(q in t for t in texts):
            v, sc = "verbatim", 100.0
        else:
            parts = [p.strip(" .,;:\"'") for p in re.split(r"\.\.\.+", q)]
            parts = [p for p in parts if len(p) >= 3]
            if len(parts) > 1 and any(all(p in t for p in parts) for t in texts):
                v, sc = "fragments", 100.0
            elif len(parts) > 1 and all(any(p in t for t in texts) for p in parts):
                v, sc = "fragments_multi", 100.0
            else:
                sc = min(best_window(p, texts) for p in parts) if len(parts) > 1 else best_window(q, texts)
                v = "near" if sc >= 90 else "altered"
        rows.append(dict(course_id=codes[s], finding_no=i, items=" ".join(map(str, ws)), localised=int(bool(ws)),
                         n_items=len(ws), names_missing_item=int(any(o not in items for o in ws)),
                         category=f.get("category"), fix_type=f.get("fix"), evidence_strength=f.get("strength"),
                         n_reports=f.get("n_reports"), source=f.get("source"), defect=f.get("defect"), quote=f.get("quote"),
                         quote_check=v, fuzzy_score=sc))
d = pd.DataFrame(rows)
d.to_csv("S3_reader_findings.csv", index=False)
print(len(d), "findings;", d.localised.sum(), "localised;", d.names_missing_item.sum(), "name a missing item")
print(d.quote_check.value_counts().to_dict())
print(d.category.value_counts().head(8).to_dict()); print(d.fix_type.value_counts().to_dict()); print(d.evidence_strength.value_counts().to_dict())
