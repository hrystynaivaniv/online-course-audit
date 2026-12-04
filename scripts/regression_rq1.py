"""RQ1 regressions (article §3.5): OLS of log((exits + 0.5) / (reached + 1)) on item type (reference: reading),
log(position + 1) and course fixed effects; standard errors clustered by course (CR1, as statsmodels' cluster option).
Video-only models: video length in minutes, or an indicator for length > 7 min, instead of item type.
Hazard ratio = exp(coefficient). Input: S2_items.csv. Output: RQ1_regressions.csv."""
import numpy as np, pandas as pd
d = pd.read_csv("S2_items.csv")
d["y"] = np.log((d.exits + 0.5) / (d.reached + 1)); d["logpos"] = np.log(d.position + 1)
def ols_cluster(X, y, g):
    X, y = np.asarray(X, float), np.asarray(y, float); n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X); b = XtX_inv @ X.T @ y; e = y - X @ b
    meat = np.zeros((k, k)); G = pd.unique(g)
    for c in G:
        i = np.asarray(g == c); s = X[i].T @ e[i]; meat += np.outer(s, s)
    c = len(G) / (len(G) - 1) * (n - 1) / (n - k)
    return b, np.sqrt(np.diag(c * XtX_inv @ meat @ XtX_inv))
def fit(df, cols, name):
    X = pd.concat([df[cols].astype(float), pd.get_dummies(df.course_id, drop_first=True, dtype=float)], axis=1)
    X.insert(0, "const", 1.0)
    b, se = ols_cluster(X, df.y, df.course_id.values)
    out = []
    for j, c in enumerate(X.columns[:len(cols) + 1]):
        if c == "const": continue
        out.append(dict(model=name, term=c, coef=round(b[j], 4), se=round(se[j], 4), hazard_ratio=round(np.exp(b[j]), 3),
                        hr_ci_low=round(np.exp(b[j] - 1.96 * se[j]), 3), hr_ci_high=round(np.exp(b[j] + 1.96 * se[j]), 3), n=len(df)))
    return out
T = pd.get_dummies(d.item_type, dtype=float).drop(columns="read"); d = pd.concat([d, T], axis=1)
rows = fit(d, list(T.columns) + ["logpos"], "all items: type + log position + course FE")
v = d[d.item_type == "video"].dropna(subset=["video_length_min"]).copy(); v["over7"] = (v.video_length_min > 7).astype(float)
rows += fit(v, ["video_length_min", "logpos"], "videos: length (min) + log position + course FE")
rows += fit(v, ["over7", "logpos"], "videos: length > 7 min + log position + course FE")
r = pd.DataFrame(rows); r.to_csv("RQ1_regressions.csv", index=False); print(r.to_string(index=False))
