"""Analyses reported in Sections 5.1-5.6 of the article that are not produced by the build_s*.py scripts.

Inputs (aggregated tables, not public; see Data availability): S1_courses.csv, S2_items.csv, S3_reader_findings.csv,
S8_baselines_items.csv, S10_export_size_time.csv in the folder DATA_DIR (default: current folder).
Output: new_analyses_results.txt (all numbers below) and equal_budget.csv (used by make_figures.py for Fig. 9).

  A. RQ1  binomial exit-hazard models (complementary log-log; logit and OLS as robustness checks), video length models,
          exit concentration by position
  B. RQ2  score distribution, flag-exit correlation, kappa, top-k overlap, text coverage, flag rates by item type,
          equal-budget comparison of five selection methods (k = 3, 5, 10; 2,000 bootstrap resamples of courses, seed 0)
  C. RQ4  exit signal from the within-course standardised hazard instead of the exit share
  D. 5.1  export size vs enrolments and build time; fix type by defect category
"""
import os
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
import patsy
from scipy import stats

DATA = os.environ.get("DATA_DIR", ".")
rd = lambda f: pd.read_csv(os.path.join(DATA, f))
S1, S2, S3, S8, S10 = rd("S1_courses.csv"), rd("S2_items.csv"), rd("S3_reader_findings.csv"), rd("S8_baselines_items.csv"), rd("S10_export_size_time.csv")
OUT = []
def say(*a):
    s = " ".join(str(x) for x in a); print(s); OUT.append(s)

# ---------------------------------------------------------------- A. RQ1
it = S2.copy()
it["logpos"] = np.log(it.position + 1)
it["stay"] = it.reached - it.exits
it["cm"] = it.course_id + "_" + it.module.astype(str)
it["item_type"] = pd.Categorical(it.item_type, categories=["read"] + sorted(set(it.item_type) - {"read"}))
d = it[it.reached > 0].copy()

def fit(rhs, data, link, groups):
    """Binomial GLM of exits out of learners who reached the item; SEs clustered by course."""
    X = patsy.dmatrix(rhs, data, return_type="dataframe")
    y = data[["exits", "stay"]].to_numpy()
    return sm.GLM(y, X, family=sm.families.Binomial(link=link)).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(groups)[0]})

def hr(m, term):
    b, se = m.params[term], m.bse[term]
    return f"{np.exp(b):.3f} ({np.exp(b - 1.96 * se):.3f}-{np.exp(b + 1.96 * se):.3f}; P = {m.pvalues[term]:.3g})"

cll = sm.families.links.CLogLog()

say("== A. RQ1: binomial exit-hazard models (n items =", len(d), ")")
m = fit("C(item_type) + logpos + C(course_id)", d, cll, d.course_id)
pearson = sm.GLM(d[["exits", "stay"]].to_numpy(), m.model.exog, family=sm.families.Binomial(link=cll)).fit()  # same model, naive SEs
say("Pearson chi2/df =", round(pearson.pearson_chi2 / pearson.df_resid, 1))
for t in [c for c in m.params.index if c.startswith("C(item_type)")] + ["logpos"]:
    say("cloglog HR", t.replace("C(item_type)[T.", "").rstrip("]"), hr(m, t))
ml = fit("C(item_type) + logpos + C(course_id)", d, sm.families.links.Logit(), d.course_id)
say("logit OR  gq", hr(ml, "C(item_type)[T.gq]"), "| video", hr(ml, "C(item_type)[T.video]"))
mcm = fit("C(item_type) + logpos + C(cm)", d, cll, d.course_id)
say("course x module FE: gq", hr(mcm, "C(item_type)[T.gq]"), "| video", hr(mcm, "C(item_type)[T.video]"))

v = d[(d.item_type == "video") & d.video_length_min.notna()].copy()
v["over7"] = (v.video_length_min > 7).astype(int)
say("videos n =", len(v), "| median length", round(v.video_length_min.median(), 1))
say("video length (per min), cloglog:", hr(fit("video_length_min + logpos + C(course_id)", v, cll, v.course_id), "video_length_min"))
say("video > 7 min, cloglog:", hr(fit("over7 + logpos + C(course_id)", v, cll, v.course_id), "over7"))
say("video length, course x module FE:", hr(fit("video_length_min + logpos + C(cm)", v, cll, v.course_id), "video_length_min"))
say("video length, logit:", hr(fit("video_length_min + logpos + C(course_id)", v, sm.families.links.Logit(), v.course_id), "video_length_min"))
v["lh"] = np.log((v.exits + 0.5) / (v.reached + 1))
o = smf.ols("lh ~ video_length_min + logpos + C(course_id)", v).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(v.course_id)[0]})
say("video length, OLS log hazard:", hr(o, "video_length_min"))
o7 = smf.ols("lh ~ over7 + logpos + C(course_id)", v).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(v.course_id)[0]})
say("video > 7 min, OLS log hazard:", hr(o7, "over7"))

# exit concentration by position
it2 = S2.copy()
it2["n"] = it2.groupby("course_id").position.transform("max")
it2["decile"] = it2.groupby("course_id").position.transform(lambda x: pd.qcut(x.rank(method="first"), 10, labels=False) + 1)   # ten equal parts of the items in course order
tot = it2.exits.sum()
say("share of exits in first tenth of items:", round(100 * it2.exits[it2.decile == 1].sum() / tot, 1),
    "| first six items:", round(100 * it2.exits[it2.position <= 6].sum() / tot, 1),
    "| Module 1:", round(100 * it2.exits[it2.module == 1].sum() / tot, 1))
dec = it2.groupby(["course_id", "decile"]).exits.sum().unstack(fill_value=0)
say("first decile largest in", int((dec.idxmax(axis=1) == 1).sum()), "of", len(dec), "courses;",
    "last decile above the ninth in", int((dec[10] > dec[9]).sum()), "courses")

# ---------------------------------------------------------------- B. RQ2
say("\n== B. RQ2")
pr = S2[S2.is_problem == 1]
say("problem items", len(pr), "| critical", int(S2.is_critical.sum()), "| median S of problem items", round(pr.S.median(), 2),
    "| items with S >= 1.5:", int((S2.S >= 1.5).sum()))
say("driver of problem items:", pr.driver.value_counts().to_dict())
rho = S2.groupby("course_id").apply(lambda g: stats.spearmanr(g["flags"], g["exits"]).statistic, include_groups=False)
say("within-course Spearman flags~exits: median", round(rho.median(), 2), "IQR", round(rho.quantile(.25), 2), "-", round(rho.quantile(.75), 2),
    "| range", round(rho.min(), 2), "to", round(rho.max(), 2), "| negative in", int((rho < 0).sum()))
a, b = S2.behaviour_only.astype(bool), S2.text_only.astype(bool)
po = (a == b).mean(); pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
say("Cohen's kappa behaviour-only vs text-only:", round((po - pe) / (1 - pe), 3))
B8 = S8.copy()
def topk(g, col, k):
    return set(g.sort_values([col, "position"], ascending=[False, True]).head(k).item_id) if (g[col] > 0).any() else set()
for k in (3, 5, 10):
    ov = []
    for c, g in B8.groupby("course_id"):
        tb = set(g.sort_values(["behaviour_score", "position"], ascending=[False, True]).head(k).item_id)
        tt = set(g[g.n_text_findings_le3 > 0].sort_values(["n_text_findings_le3", "position"], ascending=[False, True]).head(k).item_id)
        ov.append(len(tb & tt) / k)
    say(f"top-{k} overlap behaviour vs text: {100 * np.mean(ov):.0f}%")
for drv in ["flags", "quiz score", "exits", "dislikes"]:
    sub = pr[pr.driver == drv]
    if len(sub): say(f"text coverage of {drv}-driven problem items: {100 * sub.has_text_finding.mean():.0f}% (n={len(sub)})")
beh = S2[S2.behaviour_only == 1]
say("behaviour-selected items", len(beh), "| not named by any finding", int((beh.n_text_findings == 0).sum()),
    "of which videos", int(((beh.n_text_findings == 0) & (beh.item_type == "video")).sum()),
    "| no finding naming <=3 items", int((beh.n_text_findings_le3 == 0).sum()),
    "of which videos", int(((beh.n_text_findings_le3 == 0) & (beh.item_type == "video")).sum()))
fl = S2.groupby("item_type").agg(items=("flags", "size"), flags=("flags", "sum"), flagged=("flags", lambda x: (x > 0).mean()))
say("flags by item type:\n" + fl.assign(flagged=lambda x: (100 * x.flagged).round(0)).to_string())

# equal budget
methods = {"behaviour": "behaviour_score", "flags": "flags_score", "text": "n_text_findings_le3", "score": "S"}
B8 = B8.merge(S2[["course_id", "item_id", "S"]], on=["course_id", "item_id"])
def select(g, method, k):
    if method == "behaviour+text":
        rb = g.sort_values(["behaviour_score", "position"], ascending=[False, True]).item_id.tolist()
        rt = g[g.n_text_findings_le3 > 0].sort_values(["n_text_findings_le3", "position"], ascending=[False, True]).item_id.tolist()
        sel, i = [], 0
        while len(sel) < k and (rb or rt):
            src = rb if (i % 2 == 0 and rb) or not rt else rt
            x = src.pop(0)
            if x not in sel: sel.append(x)
            i += 1
        return set(sel)
    col = methods[method]
    gg = g[g[col] > 0] if method == "text" else g
    return set(gg.sort_values([col, "position"], ascending=[False, True]).head(k).item_id)
rows = []
courses = sorted(B8.course_id.unique())
per = {}
for k in (3, 5, 10):
    for meth in ["behaviour", "flags", "text", "score", "behaviour+text"]:
        ex, fs = [], []
        for c in courses:
            g = B8[B8.course_id == c]; s = select(g, meth, k)
            ex.append(100 * g["exits"][g.item_id.isin(s)].sum() / g["exits"].sum())
            fs.append(100 * g["flags"][g.item_id.isin(s)].sum() / g["flags"].sum() if g["flags"].sum() > 0 else np.nan)
        per[(k, meth)] = (np.array(ex), np.array(fs))
rng = np.random.default_rng(0)
boot = rng.integers(0, len(courses), size=(2000, len(courses)))
for (k, meth), (ex, fs) in per.items():
    be = np.nanmean(ex[boot], axis=1); bf = np.nanmean(fs[boot], axis=1)
    rows.append(dict(k=k, method=meth, exits_pct=round(np.nanmean(ex), 1), exits_lo=round(np.percentile(be, 2.5), 1), exits_hi=round(np.percentile(be, 97.5), 1),
                     flags_pct=round(np.nanmean(fs), 1), flags_lo=round(np.percentile(bf, 2.5), 1), flags_hi=round(np.percentile(bf, 97.5), 1)))
eb = pd.DataFrame(rows)
eb.to_csv("equal_budget.csv", index=False)
say("equal-budget comparison (mean over courses, 95% bootstrap CI):\n" + eb.to_string(index=False))

# ---------------------------------------------------------------- C. RQ4: standardised hazard in the exit signal
say("\n== C. exit signal from standardised hazard")
h = S2.copy(); h["n"] = h.groupby("course_id").position.transform("max")
h["haz"] = np.where(h.reached > 0, h.exits / h.reached.where(h.reached > 0), np.nan)
h["z"] = h.groupby("course_id").haz.transform(lambda x: (x - x.mean()) / x.std())
E_flag = h.E >= 0.6
k_course = h[E_flag].groupby("course_id").size()
alt = set()
for c, g in h.groupby("course_id"):
    kk = int(k_course.get(c, 0))
    if kk: alt |= set(g.sort_values("z", ascending=False).head(kk).item_id)
base = set(h.item_id[E_flag])
first10 = lambda ids: 100 * h[h.item_id.isin(ids) & (h.position <= np.ceil(h.n / 10))].shape[0] / max(len(ids), 1)
say("exit-flagged items (E >= 0.6):", len(base), "| unchanged with standardised hazard (same number per course):", len(base & alt),
    f"| share in first tenth: {first10(base):.0f}% -> {first10(alt):.0f}%")

# ---------------------------------------------------------------- D. 5.1
say("\n== D. corpus and recommendations")
sz = S1[["course_id", "enrolled_live", "export_gb"]].dropna()
r = stats.spearmanr(sz.export_gb, sz.enrolled_live); say(f"export size vs enrolments: rho = {r.statistic:.2f}, P = {r.pvalue:.3g}, n = {len(sz)}")
bt = S10.dropna(subset=["report_build_seconds"])
r = stats.spearmanr(bt.export_gb, bt.report_build_seconds)
say(f"build time vs size: rho = {r.statistic:.2f}, P = {r.pvalue:.2g}, n = {len(bt)}, median {bt.report_build_seconds.median():.0f} s, range {bt.report_build_seconds.min():.0f}-{bt.report_build_seconds.max():.0f} s")
say("total export size", round(S1.export_gb.sum()), "GB, median", round(S1.export_gb.median(), 1))
say("fix type by category:\n" + pd.crosstab(S3.category, S3.fix_type, margins=True).to_string())
say("median learner reports by fix type:", S3.groupby("fix_type").n_reports.median().to_dict())
say("thin evidence among quick fixes:", int(((S3.fix_type == "quick") & (S3.evidence_strength == "thin")).sum()), "of", int((S3.fix_type == "quick").sum()))

open("new_analyses_results.txt", "w").write("\n".join(OUT) + "\n")
