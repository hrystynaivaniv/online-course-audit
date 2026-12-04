"""S9: ablation — what each component of the pipeline changes, for the 34 paper courses.
Score signals and text reading: from S2. Verifier: from S4 (requests whose first output broke a rule or had unsupported
numbers). Code corrections: report.json text_warnings. Consolidation: the reader's last consolidation call per course
(numbered raw findings in its prompt) against the final findings.json. Masking: e-mail / phone strings
(facts.EMAIL / facts.PHONE) in the learner texts before masking (flags_live.csv, reviews.csv, discussions.csv)."""
import os
import json, re, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, os.environ["PIPELINE_DIR"])   # the production pipeline (not public), see README
from course_reporter import facts as FX
codes = pd.read_csv("_internal/course_codes.csv").set_index("folder").code.to_dict()
d = pd.read_csv("S2_items.csv"); r4 = pd.read_csv("S4_writer_requests.csv")
rows = []
add = lambda comp, metric, value, base=None, note="": rows.append(dict(component=comp, metric=metric, value=value, of=base, note=note))
P = set(zip(d.course_id[d.is_problem == 1], d.position[d.is_problem == 1])); H = d.hybrid if "hybrid" in d else None
hyb = set(zip(d.course_id[(d.is_problem == 1) | (d.text_only == 1)], d.position[(d.is_problem == 1) | (d.text_only == 1)]))
for sig, name in (("E", "exit"), ("F", "flag"), ("D", "dislike"), ("Q", "quiz score")):
    rest = d[[x for x in "EFDQ" if x != sig]].max(axis=1)
    lost = int(((d.S >= .6) & (rest < .6)).sum())
    add(f"score signal: {name}", "problem items lost without it", lost, len(P))
add("text reading", "items of the hybrid set lost without it", len(hyb - P), len(hyb))
add("verifier (writer)", "sections whose first output broke at least one rule or had unsupported numbers",
    int((r4.outcome != "first_output").sum()), len(r4), "S4, all builds")
add("verifier (writer)", "sections with unsupported numbers (number repair or regeneration)",
    int(r4.outcome.isin(["number_repair", "regenerated"]).sum()), len(r4), "S4, all builds")
corr = dur = sums = 0; consol_raw = consol_final = 0; masked = 0
for s, c in codes.items():
    w = Path(f"_snapshot/{s}/work")
    if (w / "report.json").exists():
        tw = json.load(open(w / "report.json")).get("text_warnings") or []
        corr += sum("corrected by code" in x for x in tw); dur += sum("min" in x and "corrected" in x for x in tw)
    cs = sorted((w / "llm_transcripts").glob("*_consolidate_*.json")) if (w / "llm_transcripts").is_dir() else []
    if cs:
        u = json.load(open(cs[-1]))["user"]
        consol_raw += len(re.findall(r"^\d+: \{", u, re.M)); consol_final += len(json.load(open(w / "findings.json")))
    for f, cols in (("flags_live.csv", ["text"]), ("reviews.csv", ["text"]), ("discussions.csv", ["title", "details"])):
        if (w / f).exists():
            t = pd.read_csv(w / f)
            for col in cols:
                for x in t[col].dropna().astype(str):
                    masked += len(FX.EMAIL.findall(x)) + len(FX.PHONE.findall(x))
add("code correction of sums", "report texts corrected by code (text_warnings)", corr, None, "reports in the snapshot")
add("duration check", "corrections of video durations among them", dur, None, "the duration check was added after most reports had been built")
add("consolidation of findings", "raw reader findings before consolidation → final findings", consol_raw, consol_final,
    "courses with a consolidation transcript")
add("contact masking", "e-mail / phone strings in learner texts that would reach the model without masking", masked, None)
pd.DataFrame(rows).to_csv("S9_ablation.csv", index=False)
print(pd.DataFrame(rows).to_string(index=False))
