"""S1 (per course) and S10 (export size and processing time) for the 34 paper courses.
Sizes: storage listing of each course's export folder (all objects; CSV only in export_csv_gb).
Times: deck/run_list.log, the single batch build (download → statistics → reader → writer → HTML), the last
successful run of each course; courses outside that batch have no logged time."""
import os
import json, re
from pathlib import Path
import pandas as pd
C = pd.read_csv("_internal/course_codes.csv")
size, csvsize, ntab = {}, {}, {}
for l in open("_internal/s3_statistics_listing.txt"):
    p = l.split(None, 3)
    m = re.match(r"Statistics/([^/]+)/(.+)$", p[3].strip()) if len(p) == 4 else None
    if not m or not m[2]: continue
    size[m[1]] = size.get(m[1], 0) + int(p[2])
    if m[2].endswith(".csv"): csvsize[m[1]] = csvsize.get(m[1], 0) + int(p[2]); ntab[m[1]] = ntab.get(m[1], 0) + 1
log = Path(os.environ.get("RUN_LOG", "run_list.log"))   # build log of the pipeline (not public)
T = {}
for line in log.read_text().splitlines():
    m = re.match(r"(\d\d:\d\d:\d\d) ([a-z_]+): +(.*)$", line)
    if not m: continue
    t, s, msg = m.groups(); x = T.setdefault(s, {})
    if (k := re.search(r"statistics: done in (\d+)s", msg)): x["stats"] = int(k[1])
    if (k := re.search(r"✓ [a-z_]+: .* \(\+ _arrows\) in (\d+)s", msg)): x["build"] = int(k[1])
    if (k := re.search(r"✓ done in ([\d.]+) min · raw export deleted \( *([\d.]+)([GM])\)", msg)):
        x["total"] = round(float(k[1]) * 60); x["logged_size_gb"] = round(float(k[2]) / (1 if k[3] == "G" else 1024), 2)
S1, S10 = [], []
for r in C.itertuples():
    w = Path(f"_snapshot/{r.folder}/work")
    M = json.load(open(w / "metrics.json")); I = pd.read_csv(w / "items.csv"); F = json.load(open(w / "findings.json"))
    L = M["learners"]; comp = M["completion"]["live"]; rt = M["rating"]
    t = T.get(r.folder, {})
    S1.append(dict(course_id=r.code, export_date=M["export_date"], live_version_launched=M["live"]["launched"],
                   enrolled_live=L["enrolled_live"], started=L["started"], passed=L["passed"], exits=L["exits"],
                   completion_pct=comp["pct"] if comp else None, completion_base=comp["n"] if comp else None,
                   rating_live=(rt.get("live") or {}).get("avg"), ratings_live=(rt.get("live") or {}).get("n"),
                   rating_all=rt["all"]["avg"], ratings_all=rt["all"]["n"],
                   modules=len(M["modules"]), items=len(I), item_flags=int(I["flags"].sum()),
                   course_reviews=len(pd.read_csv(w / "reviews.csv")), course_reviews_live=M["reviews"]["live_texts"],
                   forum_posts_live_period=M.get("discussions_live_period", 0), reader_findings=len(F),
                   problem_items=int((I.lvl >= 2).sum()), critical_items=int((I.lvl == 3).sum()),
                   export_gb=round(size[r.s3_export] / 1e9, 3), build_seconds=t.get("build")))
    S10.append(dict(course_id=r.code, export_gb=round(size[r.s3_export] / 1e9, 3), export_csv_gb=round(csvsize[r.s3_export] / 1e9, 3),
                    export_tables=ntab[r.s3_export], statistics_seconds=t.get("stats"), report_build_seconds=t.get("build"),
                    total_seconds_incl_download=t.get("total"), size_logged_in_batch_gb=t.get("logged_size_gb"),
                    time_source="run_list.log" if t else "not logged"))
pd.DataFrame(S1).to_csv("S1_courses.csv", index=False); d = pd.DataFrame(S10); d.to_csv("S10_export_size_time.csv", index=False)
print("S1 totals:", pd.DataFrame(S1)[["enrolled_live", "started", "passed", "exits", "modules", "items", "item_flags", "course_reviews", "course_reviews_live", "forum_posts_live_period", "reader_findings"]].sum().to_dict())
print("S10: time logged for", d.report_build_seconds.notna().sum(), "courses; build median", d.report_build_seconds.median(), "range", d.report_build_seconds.min(), d.report_build_seconds.max(), "; size in batch log for", d.size_logged_in_batch_gb.notna().sum())
print(d[d.time_source == "not logged"].course_id.tolist())
