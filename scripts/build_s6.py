"""S6: robustness of the problem-item set to the score thresholds, for every paper course (from S2).
variant cutoffs  — the problem (0.6) and critical (0.85) cutoffs of S are multiplied by the factor
variant signals  — every signal threshold is multiplied by the factor (exit share, 0.8 flags per 1,000, 15% dislikes,
                   the 15-point quiz scale below 90), i.e. E, F, D and Q are divided by it; cutoffs unchanged
Jaccard = |A ∩ B| / |A ∪ B| of the item sets at factor 1 and at the factor (1.0 when both are empty)."""
import pandas as pd
d = pd.read_csv("S2_items.csv")
J = lambda a, b: 1.0 if not (a | b) else len(a & b) / len(a | b)
rows = []
for c, g in d.groupby("course_id"):
    key = lambda m: set(g.position[m])
    p0, c0 = key(g.S >= .6), key(g.S >= .85)
    for f in (0.8, 0.9, 1.1, 1.2):
        pc, cc = key(g.S >= .6 * f), key(g.S >= .85 * f)
        S = g[["E", "F", "D", "Q"]].max(axis=1) / f
        ps, cs = key(S >= .6), key(S >= .85)
        rows.append(dict(course_id=c, factor=f, problems_base=len(p0), critical_base=len(c0),
                         problems_cutoffs=len(pc), jaccard_problems_cutoffs=round(J(p0, pc), 3), jaccard_critical_cutoffs=round(J(c0, cc), 3),
                         problems_signals=len(ps), jaccard_problems_signals=round(J(p0, ps), 3), jaccard_critical_signals=round(J(c0, cs), 3)))
s = pd.DataFrame(rows); s.to_csv("S6_threshold_sensitivity.csv", index=False)
print(s.groupby("factor")[["jaccard_problems_cutoffs", "jaccard_critical_cutoffs", "jaccard_problems_signals"]].median())
print(s[s.course_id.isin(["C01", "C33"])][["course_id", "factor", "jaccard_problems_cutoffs", "jaccard_critical_cutoffs"]].to_string(index=False))
