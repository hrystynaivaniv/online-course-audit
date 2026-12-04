"""Fig. 2 of the article: big data at the input, kilobytes at the model.
(a) raw export size against live-version enrolments (34 courses); (b) full build time against export size (25 courses
built in one batch; dashed line, median); (c) data volume of the largest course before and after SQL aggregation.
Inputs (not public): S1_courses.csv, S10_export_size_time.csv in DATA_DIR. Output: fig2_scale.png / .pdf.
The sizes in panel (c) were measured once on the largest export (Section 5.1) and are given as constants."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA = os.environ.get("DATA_DIR", ".")
S1 = pd.read_csv(os.path.join(DATA, "S1_courses.csv"))
S10 = pd.read_csv(os.path.join(DATA, "S10_export_size_time.csv"))
G, GREY = "#2e7d5b", "#9aa5b1"
RAW_GB, AFTER_SQL_MB, NUMBERS_KB = S1.export_gb.max(), 1.4, 100   # largest export; SQL output (numbers + text); numbers only

plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(1, 3, figsize=(10, 3.2), gridspec_kw={"wspace": 0.35})
a = ax[0]
a.scatter(S1.enrolled_live / 1000, S1.export_gb, s=14, color=G)
a.set_xscale("log"); a.set_yscale("log")
a.set_xlabel("Enrolments, live version (thousands)"); a.set_ylabel("Raw export size (GB)")
a.set_title("a  Size grows with enrolment", loc="left", fontweight="bold")
b = ax[1]
bt = S10.dropna(subset=["report_build_seconds"])
b.scatter(bt.export_gb, bt.report_build_seconds, s=14, color=G)
b.axhline(bt.report_build_seconds.median(), color="grey", ls="--", lw=0.8)
b.set_xscale("log"); b.set_ylim(0, 200)
b.set_xlabel("Raw export size (GB)"); b.set_ylabel("Full build time (s)")
b.set_title("b  Build time barely does", loc="left", fontweight="bold")
c = ax[2]
vals = [RAW_GB * 1e9, AFTER_SQL_MB * 1e6, NUMBERS_KB * 1e3]
labels = ["Raw export", "After SQL\n(numbers + text)", "Numbers\nonly"]
c.bar(labels, vals, color=[GREY, G, G])
c.set_yscale("log"); c.set_ylim(1e4, 1e12); c.set_ylabel("Bytes (log scale)")
for x, v, t in zip(range(3), vals, [f"~{round(RAW_GB, -1):.0f} GB", f"~{AFTER_SQL_MB} MB", f"~{NUMBERS_KB} kB"]):
    c.text(x, v * 1.5, t, ha="center", va="bottom")
c.set_title("c  Largest course", loc="left", fontweight="bold")
fig.savefig("fig2_scale.png", dpi=300, bbox_inches="tight"); fig.savefig("fig2_scale.pdf", bbox_inches="tight")
