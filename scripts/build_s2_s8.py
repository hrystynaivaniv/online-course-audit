"""S2 (item table) and S8 (baseline methods per item) for the 34 paper courses, from the snapshot of each course's
work folder (items.csv = deterministic analysis, findings.json = reader findings).

    python scripts/build_s2_s8.py            (run from paper_data/)

Methods (article, section 3.6):
  behaviour_only      max(E, D, Q) >= 0.6                       exits, quiz score, dislikes
  flags_only          F >= 0.6                                  flag counts, no reading
  text_only           the item is named by a localised reader finding that names at most 3 items (n_text_findings_le3 > 0)
has_text_finding / n_text_findings: any reader finding that names the item (Fig. 3c)
  score_without_text  S = max(E, F, D, Q) >= 0.6                behaviour + flag counts (= is_problem)
  hybrid              score_without_text OR text_only
"""
import json
import pandas as pd

L = open("_internal/courses34.txt").read().split()
codes = pd.read_csv("_internal/course_codes.csv").set_index("folder").code.to_dict()
def lesson_of(s):
    """Lesson number within its module (1, 2, …) of each item of the live branch, from the export's structure tables."""
    import json as _j
    live = _j.load(open(f"_snapshot/{s}/work/metrics.json"))["live"]["id"]
    rd = lambda t: pd.read_csv(f"_internal/structure/{s}/{t}.csv", dtype=str, escapechar="\\", on_bad_lines="skip")
    it, le = rd("course_branch_items"), rd("course_branch_lessons")
    it, le = it[it.course_branch_id == live], le[le.course_branch_id == live].copy()
    le["o"] = le.course_branch_lesson_order.astype(int)
    le["lesson"] = le.groupby("course_module_id").o.rank(method="dense").astype(int)
    return dict(zip(it.course_item_id, it.course_lesson_id.map(dict(zip(le.course_lesson_id, le.lesson)))))

rows = []
for s in L:
    d = pd.read_csv(f"_snapshot/{s}/work/items.csv")
    F = json.load(open(f"_snapshot/{s}/work/findings.json"))
    valid = set(d.ord)
    lesson = lesson_of(s)
    n_all, n_loc = {}, {}
    for x in F:
        w = list(dict.fromkeys(o for o in (x.get("where") or []) if isinstance(o, int) and o in valid))
        for o in w:
            n_all[o] = n_all.get(o, 0) + 1
        if 1 <= len([o for o in dict.fromkeys(x.get("where") or []) if isinstance(o, int)]) <= 3:
            for o in w:
                n_loc[o] = n_loc.get(o, 0) + 1
    for r in d.itertuples():
        beh = max(r.E, r.D, r.Q)
        rows.append(dict(
            course_id=codes[s], item_id=r.iid, module=int(r.module), lesson=lesson.get(r.iid), position=int(r.ord), item_type=r.kind,
            video_length_min=r.vmin if r.kind == "video" and pd.notna(r.vmin) else None,
            median_quiz_time_min=round(r.med_s / 60, 2) if pd.notna(r.med_s) else None,
            reached=int(r.reached) if pd.notna(r.reached) else 0, exits=int(r.exits), flags=int(r.flags),
            likes=int(r.likes), dislikes=int(r.dislikes),
            first_attempt_mean_score=round(r.first_avg, 2) if pd.notna(r.first_avg) else None,
            E=round(r.E, 4), F=round(r.F, 4), D=round(r.D, 4), Q=round(r.Q, 4), S=round(r.score, 4), driver=r.driver,
            is_problem=int(r.lvl >= 2), is_critical=int(r.lvl == 3),
            has_text_finding=int(n_all.get(r.ord, 0) > 0), n_text_findings=n_all.get(r.ord, 0),
            n_text_findings_le3=n_loc.get(r.ord, 0),
            behaviour_only=int(beh >= .6), flags_only=int(r.F >= .6), text_only=int(n_loc.get(r.ord, 0) > 0),
            score_without_text=int(r.score >= .6),
            behaviour_score=round(beh, 4)))
S2 = pd.DataFrame(rows)
S2["hybrid"] = ((S2.score_without_text == 1) | (S2.text_only == 1)).astype(int)
S2.drop(columns=["behaviour_score", "hybrid"]).to_csv("S2_items.csv", index=False)
S8 = S2[["course_id", "item_id", "position", "item_type", "reached", "exits", "flags", "behaviour_score", "F", "n_text_findings_le3", "S",
         "behaviour_only", "flags_only", "text_only", "score_without_text", "hybrid"]].rename(columns={"F": "flags_score", "S": "hybrid_score"})
S8.to_csv("S8_baselines_items.csv", index=False)
U = S2.hybrid == 1
tot_e, tot_f = S2["exits"].sum(), S2["flags"].sum()
summ = []
for m in ["behaviour_only", "flags_only", "text_only", "score_without_text", "hybrid"]:
    k = S2[m] == 1
    summ.append(dict(method=m, items=int(k.sum()), coverage_of_union_pct=round(100 * k.sum() / U.sum(), 1),
                     exits_share_pct=round(100 * S2["exits"][k].sum() / tot_e, 1), flags_share_pct=round(100 * S2["flags"][k].sum() / tot_f, 1)))
pd.DataFrame(summ).to_csv("S8_baselines_summary.csv", index=False)
print(pd.DataFrame(summ).to_string(index=False))
P = S2[S2.is_problem == 1]
print("text-covered problem items by driver (Fig. 3c):", {k: f"{int(g.has_text_finding.sum())}/{len(g)}" for k, g in P.groupby("driver")})
B = S2[S2.behaviour_only == 1]; nb = B[B.text_only == 0]
print(f"behaviour items without a localised (<=3 items) finding: {len(nb)} of {len(B)}, videos {int((nb.item_type == 'video').sum())}")
print(len(S2), "items")
