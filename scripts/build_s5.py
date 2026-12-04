"""S5: robustness to the exit definition (inactivity window 14 / 30 / 60 / 90 days) for the two raw exports kept
locally (C01, the largest, and C31, one of the smallest), from scripts/run_s5_windows.sh. Compared with the 30-day run: Spearman rho of the
item ranking by exit share, Jaccard of the problem-item set. S5_items.csv: exits and exit share per item and window."""
import json
import pandas as pd
spearman = lambda a, b: a.rank().corr(b.rank())   # Spearman rho = Pearson on ranks (average ranks for ties)
F = json.load(open("_internal/s5_exports.json"))   # {"C01": "<export folder>", "C31": "<export folder>"}; not public
rows, items = [], []
for c, f in F.items():
    base = pd.read_csv(f"_internal/s5/{f}/w30/items.csv")
    P0 = set(base.ord[base.lvl >= 2])
    for w in (14, 30, 60, 90):
        d = pd.read_csv(f"_internal/s5/{f}/w{w}/items.csv"); M = json.load(open(f"_internal/s5/{f}/w{w}/metrics.json"))
        P = set(d.ord[d.lvl >= 2]); m = base[["ord", "exit_pct"]].merge(d[["ord", "exit_pct"]], on="ord")
        rows.append(dict(course_id=c, window_days=w, exits=M["learners"]["exits"], problem_items=len(P),
                         spearman_rho_vs_30=round(spearman(m.exit_pct_x, m.exit_pct_y), 4),
                         jaccard_problems_vs_30=round(len(P & P0) / len(P | P0), 3) if P | P0 else 1.0))
        items += [dict(course_id=c, window_days=w, position=r.ord, exits=r.exits, exit_share_pct=r.exit_pct, is_problem=int(r.lvl >= 2))
                  for r in d.itertuples()]
pd.DataFrame(rows).to_csv("S5_exit_window_sensitivity.csv", index=False); pd.DataFrame(items).to_csv("S5_items.csv", index=False)
print(pd.DataFrame(rows).to_string(index=False))
s2 = pd.read_csv("S2_items.csv")
for c, f in F.items():
    b = pd.read_csv(f"_internal/s5/{f}/w30/items.csv"); a = s2[s2.course_id == c]
    print(c, "30-day rerun vs S2: exits", int(b.exits.sum()), "vs", int(a.exits.sum()), "| problem items", int((b.lvl >= 2).sum()), "vs", int(a.is_problem.sum()))
