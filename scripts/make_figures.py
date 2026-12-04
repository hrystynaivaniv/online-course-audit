"""Figs. 7-10 of the article (Fig. 1 is a diagram, Fig. 2 is made by make_fig2.py, Figs. 3-6 are dashboard screenshots).
  Fig. 7  where courses lose learners (RQ1): exits by position decile; hazard ratios by item type; video length
  Fig. 8  exit and voice point to different items (RQ2)
  Fig. 9  equal-budget comparison of selection methods (RQ2); needs equal_budget.csv from new_analyses.py
  Fig. 10 reliability and robustness (RQ3, RQ4)
Inputs (not public): S2_items.csv, S3_reader_findings.csv, S4_writer_requests.csv, S5_exit_window_sensitivity.csv in
DATA_DIR, and equal_budget.csv in the working folder. Output: fig7..fig10 as PNG and PDF."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
from scipy import stats

DATA = os.environ.get("DATA_DIR", ".")
rd = lambda f: pd.read_csv(os.path.join(DATA, f))
S2, S3, S4, S5 = rd("S2_items.csv"), rd("S3_reader_findings.csv"), rd("S4_writer_requests.csv"), rd("S5_exit_window_sensitivity.csv")
G, GL, OR, RED, GREY = "#2e7d5b", "#9bb8a8", "#e0a458", "#b83a48", "#9aa5b1"
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
NAMES = {"gq": "Graded quiz", "ai": "AI-coach item", "video": "Video", "plugin": "Interactive widget", "lab": "Lab / notebook",
         "disc": "Discussion prompt", "audio": "Audio", "pq": "Practice quiz", "read": "Reading"}
def save(fig, name):
    fig.savefig(name + ".png", dpi=300, bbox_inches="tight"); fig.savefig(name + ".pdf", bbox_inches="tight"); plt.close(fig)

def fit(rhs, data):
    X = patsy.dmatrix(rhs, data, return_type="dataframe")
    y = np.column_stack([data.exits, data.reached - data.exits])
    return sm.GLM(y, X, family=sm.families.Binomial(link=sm.families.links.CLogLog())).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(data.course_id)[0]})

# ---------------------------------------------------------------- Fig. 7
d = S2[S2.reached > 0].copy()
d["logpos"] = np.log(d.position + 1)
d["item_type"] = pd.Categorical(d.item_type, categories=["read"] + sorted(set(d.item_type) - {"read"}))
d["decile"] = d.groupby("course_id").position.transform(lambda x: pd.qcut(x.rank(method="first"), 10, labels=False) + 1)
fig, ax = plt.subplots(1, 3, figsize=(10.5, 3.3), gridspec_kw={"wspace": 0.55})
a = ax[0]
dec = d.groupby(["course_id", "decile"]).exits.sum().unstack(fill_value=0)
for _, r in (100 * dec.div(dec.sum(axis=1), axis=0)).iterrows():
    a.plot(range(1, 11), r.values, color=GREY, lw=0.6)
pooled = 100 * d.groupby("decile").exits.sum() / d.exits.sum()
a.plot(range(1, 11), pooled.values, color=G, lw=2.2, marker="o", ms=4)
a.text(1.6, pooled.iloc[0] + 2, f"{pooled.iloc[0]:.0f}% of exits\nin first tenth", color=G)
a.set_xticks([1, 5, 10]); a.set_xlabel("Position in course (decile)"); a.set_ylabel("Share of course exits (%)")
a.set_title("a  Exits concentrate early", loc="left", fontweight="bold")
b = ax[1]
m = fit("C(item_type) + logpos + C(course_id)", d)
rows = []
for t in [c for c in m.params.index if c.startswith("C(item_type)")]:
    k = t.split("T.")[1].rstrip("]"); bb, se = m.params[t], m.bse[t]
    rows.append((NAMES[k], np.exp(bb), np.exp(bb - 1.96 * se), np.exp(bb + 1.96 * se)))
rows = sorted(rows, key=lambda r: r[1])
for i, (n, h, lo, hi) in enumerate(rows):
    b.plot([lo, hi], [i, i], color="#444", lw=1.5); b.plot(h, i, "o", color=G, ms=6)
b.axvline(1, color="grey", ls="--", lw=0.8); b.set_xscale("log")
b.set_xticks([0.5, 1, 2, 4]); b.set_xticklabels(["0.5", "1", "2", "4"]); b.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
b.set_yticks(range(len(rows))); b.set_yticklabels([r[0] for r in rows])
b.set_xlabel("Exit-hazard ratio vs reading (cloglog)"); b.set_title("b  Graded quizzes lose most", loc="left", fontweight="bold")
c = ax[2]
v = d[(d.item_type == "video") & d.video_length_min.notna()].copy()
mv = fit("video_length_min + logpos + C(course_id)", v)
# adjusted hazard: cloglog of the observed hazard minus the fitted course and position effects
eps = 0.5
v["cll"] = np.log(-np.log(1 - (v.exits + eps) / (v.reached + 1)))
fe = patsy.dmatrix("logpos + C(course_id)", v, return_type="dataframe")
coef = mv.params.drop("video_length_min")
v["adj"] = v.cll - fe[coef.index].to_numpy() @ coef.to_numpy()
v["adj"] -= v.adj.mean()
c.scatter(v.video_length_min, v.adj, s=3, color=GREY)
bins = [0, 2, 4, 5, 6, 7, 9, 30]
v["bin"] = pd.cut(v.video_length_min, bins)
bm = v.groupby("bin", observed=True).agg(x=("video_length_min", "mean"), y=("adj", "mean"), s=("adj", "sem"))
c.errorbar(bm.x, bm.y, yerr=1.96 * bm.s, color=G, marker="o", ms=4, lw=1.5)
c.axvline(7, color="grey", ls="--", lw=0.8); c.text(7.2, 0.85, "7 min", color="grey")
c.set_ylim(-1, 1); c.set_xlim(0, 14)
pct = 100 * (np.exp(mv.params["video_length_min"]) - 1)
c.text(0.5, -0.9, f"+{pct:.1f}% per minute", color=G)
c.set_xlabel("Video length (min)"); c.set_ylabel("Adjusted cloglog exit hazard")
c.set_title("c  Longer videos, more exits", loc="left", fontweight="bold")
save(fig, "fig7_attrition")

# ---------------------------------------------------------------- Fig. 8
fig, ax = plt.subplots(1, 3, figsize=(11.5, 3.3), gridspec_kw={"wspace": 0.7})
a = ax[0]
h = S2[S2.reached > 0].assign(haz=lambda x: 100 * x.exits / x.reached)
g = h.groupby("item_type").agg(flags=("flags", "mean"), haz=("haz", "median"), n=("flags", "size"))
g = g[g.index.isin(["read", "video", "lab", "gq", "pq", "plugin"])]
a.scatter(g["haz"], g["flags"], s=g["n"] / 4, color=G, alpha=0.7)
for k, r in g.iterrows(): a.annotate(NAMES[k], (r["haz"], r["flags"]), xytext=(6, -4), textcoords="offset points")
a.set_xlim(0, 1.7); a.set_ylim(-0.5, 8)
a.set_xlabel("Median exit hazard (%)"); a.set_ylabel("Mean flags per item")
a.set_title("a  Flags and exits sit on different items", loc="left", fontweight="bold")
b = ax[1]
rho = S2.groupby("course_id").apply(lambda x: stats.spearmanr(x["flags"], x["exits"]).statistic, include_groups=False)
b.scatter(np.random.default_rng(0).uniform(-0.2, 0.2, len(rho)), rho, s=10, color=GREY)
b.plot([-0.3, 0.3], [rho.median()] * 2, color=G, lw=2.5); b.text(0.32, rho.median(), f"median\n{rho.median():.2f}", color=G, va="center")
b.axhline(0, color="grey", ls="--", lw=0.8); b.set_xticks([]); b.set_xlabel(f"{len(rho)} courses")
b.set_ylabel("Spearman ρ, flags vs exits"); b.set_title("b  Weak agreement", loc="left", fontweight="bold")
c = ax[2]
pr = S2[S2.is_problem == 1]
order = [("flags", "Flags"), ("quiz score", "Low quiz score"), ("dislikes", "Dislikes"), ("exits", "Exits")]
cov = [(lab, 100 * pr[pr.driver == k].has_text_finding.mean(), (pr.driver == k).sum()) for k, lab in order]
for i, (lab, p, n) in enumerate(cov[::-1]):
    c.barh(i, p, color=RED if lab == "Exits" else G, height=0.6); c.text(p + 1, i, f"{p:.0f}% (n={n})", va="center")
c.set_yticks(range(len(cov))); c.set_yticklabels([x[0] for x in cov[::-1]]); c.set_xlim(0, 135)
c.set_xlabel("Problem items with a text finding (%)"); c.set_title("c  Exit hot-spots are often silent", loc="left", fontweight="bold")
save(fig, "fig8_complementarity")

# ---------------------------------------------------------------- Fig. 9
eb = pd.read_csv("equal_budget.csv"); eb = eb[eb.k == 10].set_index("method")
meth = [("text", "Text reading\nonly"), ("flags", "Flag counts\nonly"), ("behaviour", "Behaviour\nonly"),
        ("behaviour+text", "Behaviour + text\n(interleaved)"), ("score", "Score\n(behaviour + flags)")]
fig, a = plt.subplots(figsize=(7, 3.4))
x = np.arange(len(meth)); w = 0.38
for off, col, lab, clr in [(-w / 2, "exits", "exits located", G), (w / 2, "flags", "flags located", OR)]:
    y = [eb.loc[m, f"{col}_pct"] for m, _ in meth]
    lo = [eb.loc[m, f"{col}_pct"] - eb.loc[m, f"{col}_lo"] for m, _ in meth]
    hi = [eb.loc[m, f"{col}_hi"] - eb.loc[m, f"{col}_pct"] for m, _ in meth]
    a.bar(x + off, y, w, color=clr, label=lab, yerr=[lo, hi], capsize=3)
a.set_xticks(x); a.set_xticklabels([m[1] for m in meth]); a.set_ylabel("Share of course total (%)")
a.legend(frameon=False, loc="upper left"); a.set_title("Ten items per course, equal budget", loc="left", fontweight="bold")
save(fig, "fig9_equal_budget")

# ---------------------------------------------------------------- Fig. 10
fig, ax = plt.subplots(1, 3, figsize=(11, 3.4), gridspec_kw={"wspace": 0.45, "width_ratios": [1.3, 1, 1]})
a = ax[0]
secs = [("map", "Course map"), ("enrol", "Enrolment"), ("flags", "Flags page"), ("summary", "Summary"), ("recs", "Recommendations"), ("home", "Overview")]
outs = [("first_output", "first output", G), ("rule_retry", "rule retry", GL), ("number_repair", "number repair", OR), ("regenerated", "regenerated", RED)]
ct = pd.crosstab(S4.section, S4.outcome)
for i, (s, lab) in enumerate(secs[::-1]):
    left = 0; n = ct.loc[s].sum()
    for o, _, clr in outs:
        val = 100 * ct.loc[s].get(o, 0) / n; a.barh(i, val, left=left, color=clr); left += val
a.set_yticks(range(len(secs))); a.set_yticklabels([f"{lab} (n={ct.loc[s].sum()})" for s, lab in secs[::-1]])
a.set_xlim(0, 100); a.set_xlabel("Section requests (%)")
a.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in outs], labels=[l for _, l, _ in outs], frameon=False,
         ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.2), fontsize=7)
a.set_title(f"a  Verifier loop (n={len(S4)})", loc="left", fontweight="bold")
b = ax[1]
cats = [("verbatim", "Exact", G), ("fragments", "Joined\n1 text", G), ("fragments_multi", "Joined\n>1 text", GL), ("near", "Near", GL), ("altered", "Altered", RED)]
vc = S3.quote_check.value_counts()
for i, (k, lab, clr) in enumerate(cats):
    n = vc.get(k, 0); b.bar(i, 100 * n / len(S3), color=clr); b.text(i, 100 * n / len(S3) + 1, str(n), ha="center")
b.set_xticks(range(len(cats))); b.set_xticklabels([c[1] for c in cats]); b.set_ylabel(f"Findings (%, n={len(S3)})")
b.set_title("b  Quote fidelity", loc="left", fontweight="bold")
c = ax[2]
for cid, mk in zip(S5.course_id.unique(), ["o", "s"]):
    s = S5[S5.course_id == cid].sort_values("window_days")
    base = s.exits[s.window_days == 30].iloc[0]
    c.plot(s.window_days, s.exits / base, color=GREY, marker=mk, label=f"{cid} exits")
    c.plot(s.window_days, s.spearman_rho_vs_30, color=G, marker=mk, lw=2)
c.text(40, 1.03, "item ranking (ρ)", color=G); c.text(45, 0.72, "exit count\n(vs 30 days)", color="#667")
c.set_xticks([14, 30, 60, 90]); c.set_xlabel("Inactivity window for an exit (days)"); c.set_ylabel("Relative to 30-day definition")
c.legend(frameon=False, fontsize=7, loc="lower left"); c.set_title("c  Exit-rule robustness", loc="left", fontweight="bold")
save(fig, "fig10_reliability")
