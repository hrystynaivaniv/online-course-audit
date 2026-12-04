"""S7: course C01 before / after the Module 1 redesign, from the raw export (DuckDB).

For each version (previous = metrics.json "prev", new = "live"):
  cohort   learners whose first session in that version started within 30 days of the version's launch
  window   120 days from each learner's own first session
  started  at least one progress event on an item of that version within the window
  passed   a passing grade of that version (course_branch_grades, state 1 or 2) dated within the window
  exited   started, not passed, and no progress event in the last 30 days of the window
Per item: reached (any event), completed (state 2), exits (exited learners whose last event was on the item).
Items are matched between the versions by module number and normalised title.

    python scripts/build_s7.py <raw export folder> <work folder of the course>
Writes S7_items.csv, S7_modules.csv, S7_cohorts.csv.
"""
import json
import os
import re
import sys
from pathlib import Path

import duckdb
import pandas as pd
UID = os.environ.get("USER_ID_COL", "partner_user_id")   # learner-id column of the export (partner-specific name)

raw, work = Path(sys.argv[1]), Path(sys.argv[2])
M = json.loads((work / "metrics.json").read_text())
V = {"previous": (M["prev"]["id"], M["prev"]["launched"]), "new": (M["live"]["id"], M["live"]["launched"])}
con = duckdb.connect()
con.sql(f"SET threads={os.environ.get('CR_DUCKDB_THREADS', '6')}; SET memory_limit='{os.environ.get('CR_DUCKDB_MEMORY', '12GB')}'")
T = lambda n: (f"read_csv('{raw / (n + '.csv')}', escape='\\', quote='\"', header=true, delim=',', all_varchar=true, "
               "strict_mode=false, ignore_errors=true)")
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()

items, mods, coh = {}, [], []
for v, (b, launch) in V.items():
    it = con.sql(f"""select cast(m.course_branch_module_order as int) mo, m.course_branch_module_name modname,
          cast(l.course_branch_lesson_order as int) lo, cast(i.course_branch_item_order as int) io, i.course_item_id iid,
          i.course_branch_item_name iname, t.course_item_type_category typ
        from {T('course_branch_items')} i join {T('course_branch_lessons')} l on i.course_branch_id=l.course_branch_id and i.course_lesson_id=l.course_lesson_id
        join {T('course_branch_modules')} m on l.course_branch_id=m.course_branch_id and l.course_module_id=m.course_module_id
        left join {T('course_item_types')} t on t.course_item_type_id=i.course_item_type_id
        where i.course_branch_id='{b}' order by mo, lo, io""").df()
    it["module"] = it.mo.rank(method="dense").astype(int); it["position"] = range(1, len(it) + 1)
    con.register("it", it[["iid", "module", "position"]]); con.sql(f"create or replace table it_{v} as select * from it")
    con.sql(f"""create or replace table c_{v} as select {UID} u, min(cast(on_demand_sessions_membership_start_ts as timestamp)) st
        from {T('on_demand_session_memberships')} where course_branch_id='{b}' and on_demand_sessions_membership_start_ts like '20%'
        group by 1 having min(cast(on_demand_sessions_membership_start_ts as timestamp)) >= timestamp '{launch}'
           and min(cast(on_demand_sessions_membership_start_ts as timestamp)) < timestamp '{launch}' + interval 30 day""")
    con.sql(f"""create or replace table ev_{v} as select p.{UID} u, p.course_item_id iid, p.course_progress_state_type_id s,
          cast(p.course_progress_ts as timestamp) ts
        from {T('course_progress')} p join c_{v} c on c.u=p.{UID}
        where p.course_progress_ts like '20%' and p.course_item_id in (select iid from it_{v})
          and cast(p.course_progress_ts as timestamp) >= c.st and cast(p.course_progress_ts as timestamp) < c.st + interval 120 day""")
    con.sql(f"""create or replace table pass_{v} as select distinct g.{UID} u from {T('course_branch_grades')} g
        join c_{v} c on c.u=g.{UID}
        where g.course_branch_id='{b}' and g.course_passing_state_id in ('1','2') and g.course_branch_grade_ts like '20%'
          and cast(g.course_branch_grade_ts as timestamp) < c.st + interval 120 day""")
    con.sql(f"""create or replace table last_{v} as select e.u, arg_max(e.iid, e.ts) iid, max(e.ts) ts, any_value(c.st) st
        from ev_{v} e join c_{v} c using (u) group by e.u""")
    con.sql(f"""create or replace table exit_{v} as select * from last_{v}
        where u not in (select u from pass_{v}) and ts < st + interval 90 day""")
    n_c, n_s, n_p, n_x = (con.sql(f"select count(*) from {t}").fetchone()[0] for t in (f"c_{v}", f"last_{v}", f"pass_{v}", f"exit_{v}"))
    n_ps = con.sql(f"select count(*) from pass_{v} where u in (select u from last_{v})").fetchone()[0]
    coh.append(dict(version=v, branch_name=(M["prev"] if v == "previous" else M["live"])["name"], launched=launch, cohort=n_c, started=n_s,
                    passed=n_p, passed_among_started=n_ps, pass_rate_among_started_pct=round(100 * n_ps / n_s, 1) if n_s else None,
                    exited=n_x, exit_rate_among_started_pct=round(100 * n_x / n_s, 1) if n_s else None))
    per = con.sql(f"""select i.iid, count(distinct e.u) reached, count(distinct e.u) filter (where e.s='2') completed
        from it_{v} i left join ev_{v} e on e.iid=i.iid group by 1""").df()
    ex = con.sql(f"select iid, count(*) exits from exit_{v} group by 1").df()
    it = it.merge(per, on="iid", how="left").merge(ex, on="iid", how="left")
    it["exits"] = it.exits.fillna(0).astype(int); items[v] = it
    for m in sorted(it.module.unique()):
        ids = ",".join(f"'{x}'" for x in it.iid[it.module == m])
        st = con.sql(f"select count(distinct u) from ev_{v} where iid in ({ids})").fetchone()[0]
        ps = con.sql(f"select count(*) from pass_{v} where u in (select u from ev_{v} where iid in ({ids}))").fetchone()[0]
        xm = int(it.exits[it.module == m].sum())
        mods.append(dict(version=v, module=int(m), module_name=it.modname[it.module == m].iloc[0], items=int((it.module == m).sum()),
                         learners_started_module=st, passed=ps, exits_in_module=xm,
                         exits_share_of_version_exits_pct=round(100 * xm / n_x, 1) if n_x else None))
    print(f"{v}: cohort {n_c}, started {n_s}, passed {n_ps} of started, exited {n_x}", flush=True)

a, b = items["previous"], items["new"]
for d in (a, b):
    d["key"] = d.module.astype(str) + "|" + d.iname.map(norm)
cols = ["module", "position", "iname", "typ", "reached", "completed", "exits"]
m = a[["key"] + cols].merge(b[["key"] + cols], on="key", how="outer", suffixes=("_previous", "_new"))
m["matched"] = (m.position_previous.notna() & m.position_new.notna()).astype(int)
m["module"] = m.module_previous.fillna(m.module_new).astype(int)
m["item_name"] = m.iname_previous.fillna(m.iname_new); m["item_type"] = m.typ_previous.fillna(m.typ_new)
m = m.sort_values(["module", "position_new", "position_previous"])
out = m[["module", "item_name", "item_type", "matched", "position_previous", "reached_previous", "completed_previous", "exits_previous",
         "position_new", "reached_new", "completed_new", "exits_new"]]
out.to_csv("S7_items.csv", index=False); pd.DataFrame(mods).to_csv("S7_modules.csv", index=False); pd.DataFrame(coh).to_csv("S7_cohorts.csv", index=False)
print(pd.DataFrame(coh).to_string(index=False)); print(pd.DataFrame(mods).to_string(index=False))
print(f"items: {int(out.matched.sum())} matched, {int((out.matched == 0).sum())} only in one version")
