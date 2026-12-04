"""Parse the deck writer's LLM transcripts (work/llm_transcripts/<ms>_deck_<section>[_fix1|_fix2][_again]_<try>.json)
into section requests. One build = calls with gaps < GAP seconds. A request = one section in one build; its outcome:
  first_output   accepted at the first call (try 1, no number repair, no regeneration)
  rule_retry     accepted after the validator sent rule violations back (try 2 or 3)
  number_repair  accepted after unsupported numbers were sent back (_fix1/_fix2)
  regenerated    the section was asked again from scratch (_again)
Validator messages are the lines after "# Your previous answer had problems" in the retried prompt."""
import json, re, sys
from pathlib import Path

GAP = 300
PAT = re.compile(r"^(\d+)_deck_([a-z]+?)(_again)?(_fix(\d))?_(\d)\.json$")

def calls(work: Path):
    out = []
    for f in sorted((work / "llm_transcripts").glob("*_deck_*.json")):
        m = PAT.match(f.name)
        if not m:
            continue
        out.append(dict(ms=int(m[1]), section=m[2], again=bool(m[3]), fix=int(m[5] or 0), tryno=int(m[6]), path=f))
    return sorted(out, key=lambda c: c["ms"])

def builds(cs):
    b, last = [], None
    for c in cs:
        if last is None or c["ms"] - last > GAP * 1000:
            b.append([])
        b[-1].append(c); last = c["ms"]
    return b

def requests(build):
    by = {}
    for c in build:
        by.setdefault(c["section"], []).append(c)
    out = []
    for sec, cs in by.items():
        msgs = []
        for c in cs:
            if c["tryno"] > 1:
                u = json.load(open(c["path"]))["user"]
                k = u.rfind("# Your previous answer had problems")
                if k >= 0:
                    msgs += [x.strip()[2:] for x in u[k:].splitlines()[1:] if x.strip().startswith("- ")]
            if c["fix"]:
                u = json.load(open(c["path"]))["user"]
                m = re.search(r"These numbers in it are NOT in NUMBERS or FINDINGS: (.*?)\. Replace", u, re.S)
                if m and c["tryno"] == 1:
                    msgs.append("unsupported numbers: " + m[1])
        outcome = ("regenerated" if any(c["again"] for c in cs) else "number_repair" if any(c["fix"] for c in cs)
                   else "rule_retry" if any(c["tryno"] > 1 for c in cs) else "first_output")
        out.append(dict(section=sec, calls=len(cs), outcome=outcome, validator_messages=msgs,
                        seconds=round(sum(float(json.load(open(c["path"])).get("seconds") or 0) for c in cs), 1)))
    return out
