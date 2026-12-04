"""S4: every deck-writer section request of the 34 paper courses, from work/llm_transcripts (see writer_calls.py),
and S4_writer_calls.csv: one row per model call."""
import csv, datetime as dt, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import writer_calls as W
import pandas as pd
codes = pd.read_csv("_internal/course_codes.csv").set_index("folder").code.to_dict()
req, calls = [], []
for s in open("_internal/courses34.txt").read().split():
    for bi, b in enumerate(W.builds(W.calls(Path(f"_snapshot/{s}/work"))), 1):
        t = dt.datetime.fromtimestamp(b[0]["ms"] / 1000).strftime("%Y-%m-%d %H:%M")
        for c in b:
            calls.append(dict(course_id=codes[s], build=bi, build_started=t, section=c["section"], regenerated=int(c["again"]),
                              number_repair_round=c["fix"], try_no=c["tryno"], seconds=json.load(open(c["path"])).get("seconds")))
        for r in W.requests(b):
            req.append(dict(course_id=codes[s], build=bi, build_started=t, section=r["section"], calls=r["calls"], outcome=r["outcome"],
                            model_seconds=r["seconds"], n_validator_messages=len(r["validator_messages"]),
                            validator_messages=" | ".join(r["validator_messages"])))
pd.DataFrame(req).to_csv("S4_writer_requests.csv", index=False)
pd.DataFrame(calls).to_csv("S4_writer_calls.csv", index=False)
d = pd.DataFrame(req)
print(len(d), "requests,", len(calls), "calls,", d.course_id.nunique(), "courses;", d.outcome.value_counts().to_dict())
print("last build per course:", d[d.build == d.groupby("course_id").build.transform("max")].outcome.value_counts().to_dict())
