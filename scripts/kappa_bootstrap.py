"""Cohen's kappa between the behaviour-only and text-only item sets (all 2,354 items) and 95% bootstrap CIs of the
coverage in Table 3 (2,000 resamples of courses, percentile method). Input: S2_items.csv. Output: S8_bootstrap.csv."""
import numpy as np, pandas as pd
d = pd.read_csv("S2_items.csv")
def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); po = (a == b).mean(); pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return (po - pe) / (1 - pe)
print("kappa behaviour_only vs text_only:", round(kappa(d.behaviour_only, d.text_only), 3))
d["hybrid"] = ((d.score_without_text == 1) | (d.text_only == 1)).astype(int)
M = ["behaviour_only", "flags_only", "text_only", "score_without_text", "hybrid"]
g = d.groupby("course_id")[M].sum(); cs = g.index.values
rng = np.random.default_rng(2026); B = []
for _ in range(2000):
    s = g.loc[rng.choice(cs, len(cs), replace=True)].sum()
    B.append({m: 100 * s[m] / s["hybrid"] for m in M})
B = pd.DataFrame(B); tot = g.sum()
out = pd.DataFrame([dict(method=m, coverage_pct=round(100 * tot[m] / tot["hybrid"], 1), ci_low=round(B[m].quantile(.025), 1),
                         ci_high=round(B[m].quantile(.975), 1)) for m in M])
out.to_csv("S8_bootstrap.csv", index=False); print(out.to_string(index=False))
