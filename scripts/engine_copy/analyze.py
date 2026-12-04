# Copy of the pipeline analysis step for the sensitivity analysis (S5): only the exit window is a parameter.
#!/usr/bin/env python3
import warnings; warnings.filterwarnings("ignore")
"""Deterministic analysis of one Coursera course export (live version focus).
Usage: python3 analyze.py <export_dir> <out_dir>
Writes: metrics.json, items.csv, flags_live.csv, reviews.csv, discussions.csv into out_dir."""
import sys, os, re, json, html, datetime as dt
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import connect, q
UID = os.environ.get("USER_ID_COL", "partner_user_id")   # learner-id column of the export (partner-specific name)

base, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
con, T = connect(base)
M = {}
def sql(s): return con.sql(s).fetchdf()
def scalar(s):
    r = con.sql(s).fetchone(); return r[0] if r else None

# ---------- 1. versions ----------
br = sql(f"""select course_branch_id b, authoring_course_branch_name bname, authoring_course_branch_created_ts c,
  authoring_course_branch_launched_ts l, course_branch_changes_description d from {T('course_branches')}""")
ses = sql(f"""select {UID} u, course_branch_id b, min(on_demand_sessions_membership_start_ts) st
  from {T('on_demand_session_memberships')} group by 1,2""")
con.register('ses_df', ses); con.sql("create table sess as select * from ses_df")
cnt = ses.groupby('b').u.nunique()
br['learners'] = br.b.map(cnt).fillna(0).astype(int)
skip = re.compile(r'private|support staff|\bTA\b|timed quiz', re.I)
cand = br[(br.learners >= 100) & br.l.notna() & (br.l != '') & ~br.bname.fillna('').str.contains(skip)].sort_values('l')
LIVE = cand.iloc[-1]; PREV = cand.iloc[-2] if len(cand) > 1 else None
LB = LIVE.b; PB = PREV.b if PREV is not None else None
course_name = scalar(f"select course_name from {T('staff_graded_assignment_final_grades')} where course_name is not null and course_name<>'' limit 1")
if not course_name:
    course_name = re.sub(r'_\d+$', '', os.path.basename(base.rstrip('/'))).replace('_', ' ').title()
export_ts = scalar(f"select max(course_progress_ts) from {T('course_progress')} where course_progress_ts like '20%'")
export_date = pd.Timestamp(export_ts[:10])
live_launch = pd.Timestamp(LIVE.l[:10])
# learners can join the live branch slightly before the launch timestamp (pre-enrolment); use min session start
# ignore stray early test sessions: the live period starts at the 0.5% quantile of first session starts
_st = ses[ses.b == LB].groupby('u').st.min().sort_values()
first_live = pd.Timestamp(_st.iloc[max(0, int(len(_st) * 0.005) - 1)][:10])
period_start = min(live_launch, first_live)
M['course'] = course_name
_slug = scalar(f"select regexp_extract(assignment_url,'coursera.org/learn/([^/?#]+)',1) s from {T('staff_graded_assignment_final_grades')} where assignment_url like '%coursera.org/learn/%' limit 1")
M['course_url_source'] = 'export (assignment_url)'
if not _slug:   # fall back to the export folder name: capstone_project_x_123 -> capstone-project-x
    _slug = re.sub(r'_\d+$', '', os.path.basename(base.rstrip('/'))).replace('_', '-')
    M['course_url_source'] = 'export folder name'
M['course_url'] = f'https://www.coursera.org/learn/{_slug}'
M['export_date'] = str(export_date.date())
M['live'] = dict(id=LB, name=LIVE.bname, launched=str(live_launch.date()), period_start=str(period_start.date()),
                 learners=int(LIVE.learners), changes=(LIVE.d if isinstance(LIVE.d, str) else ''))
M['prev'] = None if PREV is None else dict(id=PB, name=PREV.bname, launched=str(pd.Timestamp(PREV.l[:10]).date()), learners=int(PREV.learners))
M['branches'] = br.assign(l=br.l.fillna('').str[:10], c=br.c.fillna('').str[:10])[['bname', 'c', 'l', 'learners']].to_dict('records')

# ---------- 2. live item map ----------
for t in ['course_branch_items', 'course_branch_lessons', 'course_branch_modules', 'course_item_types']:
    con.sql(f"create table {t} as select * from {T(t)}")
items = sql(f"""select cast(m.course_branch_module_order as int) mo, m.course_branch_module_name modname, cast(l.course_branch_lesson_order as int) lo,
 cast(i.course_branch_item_order as int) io, i.course_item_id iid, i.course_branch_item_name iname, t.course_item_type_category typ,
 i.is_graded g, i.course_branch_item_optional opt, round(try_cast(i.course_branch_item_lecture_duration_ms as double)/60000,1) vmin
from course_branch_items i join course_branch_lessons l on i.course_branch_id=l.course_branch_id and i.course_lesson_id=l.course_lesson_id
join course_branch_modules m on l.course_branch_id=m.course_branch_id and l.course_module_id=m.course_module_id
left join course_item_types t on t.course_item_type_id=i.course_item_type_id
where i.course_branch_id='{LB}' order by mo, lo, io""")
items['module'] = items.mo.rank(method='dense').astype(int)
items['ord'] = range(1, len(items) + 1)
def kind(r):
    t = str(r.typ or '')
    if t.startswith('coach'): return 'ai'
    if t == 'staffGraded': return 'gq' if str(r.g).lower() == 'true' else 'pq'
    if t == 'lecture': return 'video'
    if 'podcast' in str(r.iname).lower(): return 'audio'
    if t in ('lti', 'ungradedLab', 'gradedLab', 'notebook', 'programming'): return 'lab'
    if t == 'widget': return 'plugin'
    if t.startswith('discussion'): return 'disc'
    if 'peer' in t or 'teammate' in t: return 'gq'
    return 'read'
items['kind'] = items.apply(kind, axis=1)
con.register('items_df', items); con.sql("create table li as select * from items_df")
mods = items.groupby('module').modname.first().to_dict()
M['modules'] = [dict(m=int(k), name=v, n_items=int((items.module == k).sum())) for k, v in mods.items()]
M['n_items'] = len(items)

# ---------- 3. learners, progress, exits ----------
con.sql(f"create table live_users as select u, st from sess where b='{LB}'")
con.sql(f"""create table cp_live as select p.course_item_id iid, p.{UID} u, p.course_progress_state_type_id s, p.course_progress_ts ts
 from {T('course_progress')} p semi join live_users lu on lu.u=p.{UID}
 where p.course_progress_ts >= '{period_start.date()}' and p.course_item_id in (select iid from li)""")
con.sql(f"create table cbg as select * from {T('course_branch_grades')}")
con.sql(f"create table live_pass as select distinct {UID} u from cbg where course_branch_id='{LB}' and course_passing_state_id in ('1','2')")
cut30 = (export_date - pd.Timedelta(days=int(os.environ.get('CR_EXIT_DAYS', '30')))).date()   # paper_data copy: exit window from CR_EXIT_DAYS
cut60 = (export_date - pd.Timedelta(days=60)).date()
con.sql("create table lastev as select u, arg_max(iid, ts) last_iid, max(ts) last_ts, count(distinct iid) n_items from cp_live group by u")
con.sql(f"create table drops as select * from lastev where u not in (select u from live_pass) and last_ts < '{cut30}'")
n_live = scalar("select count(*) from live_users")
n_started = scalar("select count(*) from lastev")
n_drops = scalar("select count(*) from drops")
n_pass = scalar("select count(*) from live_pass")
M['learners'] = dict(enrolled_live=int(n_live), started=int(n_started), never_started_pct=round(100 * (1 - n_started / n_live), 1),
                     passed=int(n_pass), exits=int(n_drops))
# completion: learners who started, joined >= 60 days before export
def completion(b):
    if b is None: return None
    r = con.sql(f"""with s as (select u from sess where b='{b}' and st < '{cut60}'),
      a as (select distinct {UID} u from {T('course_progress')} where {UID} in (select u from s)),
      p as (select distinct {UID} u from cbg where course_branch_id='{b}' and course_passing_state_id in ('1','2'))
      select count(*) n, count(*) filter (where u in (select u from p)) k from a""").fetchone()
    return dict(n=int(r[0]), passed=int(r[1]), pct=round(100 * r[1] / r[0], 1) if r[0] else None)
M['completion'] = dict(live=completion(LB), prev=completion(PB),
                       note='share of learners who opened at least one item and joined the version at least 60 days before the export')

# per-item metrics
it = sql("""select li.ord, li.iid,
  count(distinct c.u) reached, count(distinct c.u) filter (where c.s='2') completed
  from li left join cp_live c on c.iid=li.iid group by 1,2""")
ex = sql("select last_iid iid, count(*) exits from drops group by 1")
items = items.merge(it[['iid', 'reached', 'completed']], on='iid', how='left').merge(ex, on='iid', how='left')
items['exits'] = items.exits.fillna(0).astype(int)
items['exit_pct'] = (100 * items.exits / max(n_drops, 1)).round(2)
items['compl_pct'] = (100 * items.completed / items.reached.replace(0, np.nan)).round(1)
# halfway: resolved learners (passed or dropped) who reached the second half
half = int(np.ceil(len(items) / 2))
r = con.sql(f"""with h as (select distinct c.u from cp_live c join li on li.iid=c.iid where li.ord >= {half}),
  res as (select u from live_pass union select u from drops)
  select count(*) n, count(*) filter (where u in (select u from live_pass)) k from h where u in (select u from res)""").fetchone()
M['halfway'] = dict(item=half, n=int(r[0]), finished=int(r[1]), pct=round(100 * r[1] / r[0], 1) if r[0] else None)
mexit = (items.groupby('module').exits.sum() / max(n_drops, 1) * 100).round(1)
M['exit_by_module'] = {int(k): float(v) for k, v in mexit.items()}
M['exit_first6_pct'] = round(float(items.head(6).exits.sum() / max(n_drops, 1) * 100), 1)

# ---------- 4. flags and likes ----------
# CR_UNRESOLVED_FLAGS=1: only learner flags that are still open (feedback_active = true); resolved ones are left out.
# Off by default, so existing reports keep their meaning.
_unres = " and lower(cast(feedback_active as varchar)) in ('true','t','1')" if os.environ.get("CR_UNRESOLVED_FLAGS") == "1" else ""
con.sql(f"create table fic as select * from {T('feedback_item_comments')} where feedback_ts like '20%'{_unres}")
con.sql(f"create table fir as select * from {T('feedback_item_ratings')} where feedback_ts like '20%'")
fl = sql(f"""select f.course_item_id iid, f.feedback_category cat, f.feedback_ts ts, f.feedback_text txt, f.{UID} u
  from fic f where f.course_branch_id='{LB}' and f.course_item_id in (select iid from li)""")
def strip(t):
    t = html.unescape(re.sub(r'<[^>]+>', ' ', str(t or '')))
    return re.sub(r'\s+', ' ', t).strip()
fl['text'] = fl.txt.map(strip)
fl = fl.merge(items[['iid', 'ord', 'module', 'iname', 'kind']], on='iid')
THEMES = [
 ("“Wrong answer in the key”", r"wrong answer|answer is wrong|incorrect answer|marked (as )?(wrong|incorrect|false)|correct answer|should be correct|no correct|not in the list|is wrong|are wrong|mistake|error in (the )?question|typo|respuesta correcta"),
 ("Grading failures (pending, old attempt, 0%)", r"pending|not grad|taking (too )?long|longer than expected|waiting for grad|still showing|grade not|not updat|old answer|first attempt|previous answer|spinning|stuck|come back later|calificaci|keeps grading|shows? 0|not been graded"),
 ("Lab environment (launch, kernel, [*])", r"kernel|\[\*\]|not run|not execut|launch|not load|can.t access|unable to (open|access)|not opening|jupyter|server|503|404|blank|safari|browser"),
 ("Unclear / not explained", r"not explain|unclear|confus|understand|too fast|no example|not taught|not covered|not discussed|assumes|no entiendo"),
 ("Translation", r"translat|traduc|übersetz|english|ingl[eé]s|spanish|español"),
 ("Cannot submit", r"submit|enviar"),
 ("Completion not recorded", r"not mark|not show(ing)? (as )?complet|completion|not complet|mark(ed)? as (complete|finished)"),
]
for i, (nm, rx) in enumerate(THEMES):
    fl[f't{i}'] = fl.text.str.contains(rx, flags=re.I, regex=True)
fl['any_theme'] = fl[[f't{i}' for i in range(len(THEMES))]].any(axis=1)
nm_mod = sorted(items.module.unique())
mod_flags = fl.groupby('module').size().reindex(nm_mod, fill_value=0)
th = []
for i, (nm, rx) in enumerate(THEMES):
    sub = fl[fl[f't{i}']]
    cnts = sub.groupby('module').size().reindex(nm_mod, fill_value=0).tolist()
    top = sub.groupby('iname').size().sort_values(ascending=False).head(2)
    th.append(dict(theme=nm, by_module=[int(x) for x in cnts], total=int(sum(cnts)),
                   top=[dict(item=k, n=int(v)) for k, v in top.items()]))
M['flags'] = dict(total=int(len(fl)), matched=int(fl.any_theme.sum()), by_module=[int(x) for x in mod_flags.tolist()],
                  grading_category=int((fl.cat == 'grading').sum()), themes=th)
fl['month'] = fl.ts.str[:7]
M['flags']['by_month'] = fl.groupby('month').size().astype(int).to_dict()
M['flags']['grading_theme_by_month'] = fl[fl.t1].groupby('month').size().astype(int).to_dict()
fcount = fl.groupby('iid').size().rename('flags')
items = items.merge(fcount, on='iid', how='left'); items['flags'] = items['flags'].fillna(0).astype(int)
lk = sql(f"""select course_item_id iid, count(*) filter (where feedback_rating='1') likes, count(*) filter (where feedback_rating='0') dislikes
  from fir where course_branch_id='{LB}' and feedback_system='LIKE_OR_DISLIKE' group by 1""")
items = items.merge(lk, on='iid', how='left')
items[['likes', 'dislikes']] = items[['likes', 'dislikes']].fillna(0).astype(int)
items['dislike_pct'] = (100 * items.dislikes / (items.likes + items.dislikes).replace(0, np.nan)).round(1)
items['flags_1k'] = (1000 * items['flags'] / items.reached.replace(0, np.nan)).round(2)
fl.sort_values(['ord', 'ts'])[['ord', 'module', 'iname', 'kind', 'cat', 'ts', 'text']].to_csv(f'{out}/flags_live.csv', index=False)

# ---------- 5. quizzes ----------
con.sql(f"""create table fgu as select course_branch_id b, assessment_title title, try_cast(submission_max_score as double) mx,
 regexp_extract(assignment_url,'/irt/([^/?#]+)',1) iid, try_cast(grade as double) grade, assignment_submitted_ts ts,
 split_part(versioned_learner_item_evaluation_id,'~',1) uid from {T('staff_graded_assignment_final_grades')} where assignment_submitted_ts like '20%'""")
def qa(b):
    if b is None: return pd.DataFrame(columns=['iid'])
    return sql(f"""with x as (select iid, uid, grade, row_number() over (partition by iid, uid order by ts) rn,
     count(*) over (partition by iid,uid) na, max(grade) over (partition by iid,uid) best from fgu where b='{b}')
     select iid, count(*) learners, avg(na) avg_att, avg(grade) first_avg, avg((grade>=99.9)::int) first_perfect, avg(best) best_avg,
     avg((na>=3)::int) att3plus from x where rn=1 group by iid""")
qa_live = qa(LB); qa_prev = qa(PB)
con.sql(f"""create table sgs as select replace(submitter_id,'user~','') uid, submitted_at, started_at
 from {T('staff_graded_assignment_submissions')} where submitted_at like '20%' and started_at like '20%'""")
dur = sql(f"""with j as (select f.iid, f.grade, epoch(cast(s.submitted_at as timestamp)) - epoch(cast(s.started_at as timestamp)) d
 from fgu f join sgs s on s.uid=f.uid and s.submitted_at=f.ts where f.b='{LB}')
 select iid, count(*) attempts, median(d) med_s, count(*) filter (where grade>=99.9 and d<120) fast100,
   count(*) filter (where grade>=99.9) perfect from j where d >= 0 group by 1""")
nq = sql(f"select iid, mode(mx) nq from fgu where b='{LB}' group by 1")
quiz = qa_live.merge(dur, on='iid', how='left').merge(nq, on='iid', how='left')
quiz = quiz.merge(qa_prev[['iid', 'first_avg']].rename(columns={'first_avg': 'prev_first_avg'}) if len(qa_prev) else pd.DataFrame(columns=['iid', 'prev_first_avg']), on='iid', how='left')
items = items.merge(quiz[['iid', 'first_avg', 'learners', 'avg_att', 'first_perfect', 'med_s', 'fast100', 'attempts', 'nq', 'prev_first_avg']], on='iid', how='left')
quiz_out = items[items.kind.isin(['pq', 'gq'])][['ord', 'module', 'iname', 'kind', 'first_avg', 'prev_first_avg', 'learners', 'avg_att', 'first_perfect', 'med_s', 'fast100', 'attempts', 'nq']].copy()
for c in ['first_avg', 'prev_first_avg', 'avg_att', 'first_perfect', 'med_s']:
    quiz_out[c] = quiz_out[c].astype(float).round(2)
M['quizzes'] = json.loads(quiz_out.to_json(orient='records'))
M['quiz_attempts_live'] = int(scalar(f"select count(*) from fgu where b='{LB}'"))
gq = items[(items.kind == 'gq') & items.first_avg.notna()]   # graded items with attempt data (peer-graded ones have none)
fe = gq[gq.iname.str.contains('final', case=False)]
fe = fe.iloc[-1] if len(fe) else (gq.iloc[-1] if len(gq) else None)
M['final_exam'] = None if fe is None else dict(item=fe.iname, ord=int(fe.ord), first_avg=None if pd.isna(fe.first_avg) else round(float(fe.first_avg), 1),
    fast100=None if pd.isna(fe.fast100) else int(fe.fast100), attempts=None if pd.isna(fe.attempts) else int(fe.attempts),
    is_named_final=bool('final' in fe.iname.lower()))
M['fast100_all_graded'] = int(gq.fast100.fillna(0).sum())
# certificate holders without videos / labs (started in live)
r = con.sql("""with p as (select u from live_pass where u in (select u from live_users)),
  v as (select c.u, count(distinct c.iid) filter (where li.kind='video' and c.s='2') nv,
               count(distinct c.iid) filter (where li.kind='lab') nl from cp_live c join li on li.iid=c.iid group by 1)
  select count(*), count(*) filter (where coalesce(v.nv,0)=0), count(*) filter (where coalesce(v.nl,0)=0) from p left join v on v.u=p.u""").fetchone()
M['cert_no_video'] = dict(holders=int(r[0]), zero_videos=int(r[1]), zero_labs=int(r[2]),
                          zero_videos_pct=round(100 * r[1] / r[0], 1) if r[0] else None, zero_labs_pct=round(100 * r[2] / r[0], 1) if r[0] else None)
# lab skipping: reach(lab) vs reach(previous video)
labs = []
for i, r_ in items.iterrows():
    if r_.kind == 'lab':
        prevv = items[(items.ord < r_.ord) & (items.kind == 'video')]
        if len(prevv):
            pv = prevv.iloc[-1]
            if pv.reached:
                labs.append(dict(lab=r_.iname, ord=int(r_.ord), reached=int(r_.reached or 0), prev_video=pv.iname,
                                 prev_reached=int(pv.reached), ratio=round(100 * (r_.reached or 0) / pv.reached, 1)))
M['labs_vs_video'] = labs

# ---------- 6. ratings, enrolments, segments ----------
con.sql(f"create table fcr as select * from {T('feedback_course_ratings')} where feedback_ts like '20%'")
rt = sql("select course_branch_id b, count(*) n, avg(try_cast(feedback_rating as double)) avg from fcr group by 1")
def rating(b):
    if b is None: return None
    x = rt[rt.b == b]
    return None if not len(x) else dict(n=int(x.n.iloc[0]), avg=round(float(x.avg.iloc[0]), 2))
dist = sql(f"select feedback_rating r, count(*) n from fcr where course_branch_id='{LB}' group by 1 order by 1")
M['rating'] = dict(live=rating(LB), prev=rating(PB), all=dict(n=int(rt.n.sum()), avg=round(float((rt.n * rt.avg).sum() / max(rt.n.sum(), 1)), 2)),
                   live_dist={str(k): int(v) for k, v in zip(dist.r, dist.n)})
rev = sql(f"""select r.feedback_rating rating, c.feedback_ts ts, c.course_branch_id b, c.feedback_text txt
  from {T('feedback_course_comments')} c left join fcr r on r.{UID}=c.{UID} and r.course_branch_id=c.course_branch_id
  where c.feedback_ts like '20%'""")
rev['text'] = rev.txt.map(strip); rev['live'] = rev.b == LB
rev[rev.text.str.len() > 3].sort_values(['live', 'rating', 'ts'], ascending=[False, True, False])[['live', 'rating', 'ts', 'text']].to_csv(f'{out}/reviews.csv', index=False)
M['reviews'] = dict(live_texts=int((rev.live & (rev.text.str.len() > 3)).sum()))
# enrolments
en = sql(f"""select strftime(cast(course_membership_ts as timestamp), '%Y-%m') ym, count(distinct {UID}) n
  from {T('course_memberships')} where course_membership_role='LEARNER' and course_membership_ts like '20%' group by 1 order by 1""")
cur_month = export_date.strftime('%Y-%m')
en = en[en.ym < cur_month]
years = sorted({int(y[:4]) for y in en.ym})[-4:]
ser = {}
for y in years:
    ser[str(y)] = [int(en[en.ym == f'{y}-{m:02d}'].n.iloc[0]) if (en.ym == f'{y}-{m:02d}').any() else None for m in range(1, 13)]
M['enrol'] = dict(years=ser, partial_month=cur_month, total_by_month=dict(zip(en.ym, en.n.astype(int))))
# live-period monthly enrolments into the live branch (sessions)
ls = sql(f"select strftime(cast(st as timestamp), '%Y-%m') ym, count(*) n from live_users group by 1 order by 1")
M['enrol']['live_branch_by_month'] = {k: int(v) for k, v in zip(ls.ym, ls.n) if k < cur_month}
# never-started by country
con.sql(f"create table users as select {UID} u, country_cd from {T('users')}")
cty = sql("""select coalesce(nullif(us.country_cd,''),'??') c, count(*) n, avg((l.u is null)::int) never
  from live_users lu left join users us on us.u=lu.u left join lastev l on l.u=lu.u group by 1 having count(*)>=200 order by n desc limit 12""")
M['country'] = [dict(c=r.c, n=int(r.n), never_pct=round(100 * r.never, 1)) for r in cty.itertuples()]
# payment segments
try:
    pay = sql(f"""with p as (select {UID} u, any_value(was_payment) wp, any_value(was_finaid_grant) fa, any_value(was_group_sponsored) gs
      from {T('users_courses__certificate_payments')} group by 1)
      select case when gs='true' then 'Organisation (group-sponsored)' when wp='true' then 'Paid' when fa='true' then 'Financial aid' else 'Other / unknown' end seg,
       count(*) n, avg((l.u is not null)::int) started, avg((lp.u is not null)::int) passed
      from live_users lu left join p on p.u=lu.u left join lastev l on l.u=lu.u left join live_pass lp on lp.u=lu.u group by 1 order by n desc""")
    M['segments'] = [dict(seg=r.seg, n=int(r.n), started_pct=round(100 * r.started, 1), passed_pct=round(100 * r.passed, 1)) for r in pay.itertuples()]
except Exception as e:
    M['segments'] = []
# discussions in the live period
try:
    dq = sql(f"""select d.discussion_question_created_ts ts, d.course_item_id iid, d.discussion_question_title title, d.discussion_question_details det
      from {T('discussion_questions')} d where d.discussion_question_created_ts >= '{period_start.date()}' and d.discussion_question_created_ts like '20%'""")
    dq['details'] = dq.det.map(lambda s: strip(re.sub(r'"[a-zA-Z]+":', ' ', str(s)))[:600])
    dq = dq.merge(items[['iid', 'ord', 'iname']], on='iid', how='left')
    dq.sort_values('ts')[['ts', 'ord', 'iname', 'title', 'details']].to_csv(f'{out}/discussions.csv', index=False)
    M['discussions_live_period'] = int(len(dq))
except Exception as e:
    M['discussions_live_period'] = 0

# flags rate per 1k active learners per month (live vs prev)
def flag_rate(b, lo, hi):
    if b is None: return None
    r = sql(f"""with f as (select left(feedback_ts,7) ym, count(*) n from fic where course_branch_id='{b}' group by 1),
      a as (select left(c.course_progress_ts,7) ym, count(distinct c.{UID}) n from {T('course_progress')} c
            where c.{UID} in (select u from sess where b='{b}') and c.course_progress_ts like '20%' group by 1)
      select a.ym, coalesce(f.n,0) fl, a.n act from a left join f using(ym) where a.n >= 300 order by 1""")
    r = r[(r.ym < cur_month) & (r.ym >= lo) & (r.ym < hi)]
    if not len(r): return None
    rate = (1000 * r.fl / r.act)
    return dict(min=round(float(rate.min()), 1), max=round(float(rate.max()), 1), months=f"{r.ym.iloc[0]} – {r.ym.iloc[-1]}",
                median=round(float(rate.median()), 1))
M['flag_rate'] = dict(live=flag_rate(LB, str(period_start)[:7], cur_month), prev=None if PREV is None else flag_rate(PB, PREV.l[:7], str(period_start)[:7]))
M['flags_prev_total'] = None if PB is None else int(scalar(f"select count(*) from fic where course_branch_id='{PB}'"))

# ---------- 7. course map score ----------
n = items.likes + items.dislikes
E_THR = max(5.0, round(550 / len(items), 1))
M['exit_threshold'] = E_THR
items['E'] = items.exit_pct / E_THR
items['F'] = np.where(items['flags'] >= 2, items['flags_1k'].fillna(0) / 0.8, 0)   # a single flag is never a problem on its own
items['D'] = np.where(n >= 50, (items.dislike_pct.fillna(0) / 15).clip(upper=1) * 0.75, 0)
items['Q'] = np.where(items.first_avg.notna(), (90 - items.first_avg.astype(float)).clip(lower=0) / 15, 0)
items['score'] = items[['E', 'F', 'D', 'Q']].max(axis=1).round(3)
items['driver'] = items[['E', 'F', 'D', 'Q']].idxmax(axis=1).map({'E': 'exits', 'F': 'flags', 'D': 'dislikes', 'Q': 'quiz score'})
items['lvl'] = items.score.map(lambda s: 3 if s >= .85 else 2 if s >= .6 else 1 if s >= .35 else 0)
hot = items[items.lvl >= 2].copy(); hot['n'] = range(1, len(hot) + 1)
items = items.merge(hot[['ord', 'n']], on='ord', how='left')
M['problem_items'] = dict(k=int(len(hot)), critical=int((items.lvl == 3).sum()), watch=int((items.lvl == 1).sum()))
items.drop(columns=['lo', 'io']).to_csv(f'{out}/items.csv', index=False)
# top flagged items
tf = items.sort_values('flags', ascending=False).head(10)
M['top_flag_items'] = [dict(ord=int(r.ord), item=r.iname, flags=int(r.flags), kind=r.kind) for r in tf.itertuples() if r.flags > 0]
coach = items[items.kind == 'ai']
M['coach'] = [dict(ord=int(r.ord), item=r.iname, reached=int(r.reached or 0), compl_pct=None if pd.isna(r.compl_pct) else float(r.compl_pct),
                   exit_pct=float(r.exit_pct)) for r in coach.itertuples()]
json.dump(M, open(f'{out}/metrics.json', 'w'), indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
print('ok', course_name, 'live', LIVE.bname, 'items', len(items), 'flags', len(fl), 'problems', len(hot))
