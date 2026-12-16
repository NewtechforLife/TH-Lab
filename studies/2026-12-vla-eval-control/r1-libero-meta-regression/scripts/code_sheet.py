"""코딩 시트(통합): 벤치마크 표 + 필드별 전문 탐색(각 1건).

사용: python3 code_sheet.py ID [ID ...]
"""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
FULL = SRC / "fulltext"
sys.path.insert(0, str(BASE / "scripts"))
from fetch_fulltext import harvest  # noqa: E402

PATS = {
    "EPI": [r"\d+\s*(?:episodes?|trials?|rollouts?)\s*(?:per|for each|/\s*)\s*task",
            r"(?:per|each)\s*task\s*[^.]{0,30}?\d+\s*(?:episodes?|trials?|rollouts?)"],
    "STEP": [r"max(?:imum)?[ _-]?(?:episode[ _-]?|env(?:ironment)?[ _-]?)?steps?[^.]{0,50}"],
    "SEED": [r"\bseeds?\b[^.]{0,100}"],
    "CHUNK": [r"(?:action\s*(?:chunk(?:ing)?|horizon)|chunk\s*size|open[- ]loop\s*steps?|replan\w*)[^.]{0,70}"],
    "PARAM": [r"\d+(?:\.\d+)?\s*[BM]\s*(?:parameters?|params)", r"\d+(?:\.\d+)?\s?B[- ]?parameter"],
    "PROP": [r"propriocepti\w*[^.]{0,110}"],
    "WRIST": [r"wrist[^.]{0,110}"],
    "ENV": [r"(?:mujoco|robosuite)[^.]{0,50}?\d+\.\d+", r"simulator[^.]{0,40}version[^.]{0,40}"],
    "PREP": [r"(?:resize|center[- ]?crop|random\s*crop|augment)\w*[^.]{0,90}"],
    "FT": [r"(?:single|multi)[- ]task[^.]{0,110}"],
}


def get_text(aid):
    fp = FULL / f"{aid}.json"
    if not fp.exists():
        harvest(aid)
    rec = json.loads(fp.read_text())
    return rec, "\n".join(rec.get("paras") or [])


def bench_tables(rec, kind):
    out = []
    for t in rec.get("tables", []):
        txt = (t["caption"] + " " + " ".join(t["rows"])).lower()
        if kind == "L" and not re.search(r"libero|spatial", txt):
            continue
        if kind == "C" and "calvin" not in txt:
            continue
        if kind == "S" and not re.search(r"simpler|visual matching", txt):
            continue
        out.append(t)
    return out


for aid in [a for a in sys.argv[1:] if not a.startswith("--")]:
    rec, body = get_text(aid)
    print(f"### {aid} | {rec.get('title','')[:95]}")
    for kind in ["L", "C", "S"]:
        tabs = bench_tables(rec, kind)
        if not tabs:
            continue
        for t in tabs[:2]:
            print(f"  [{kind} T{t['n']}] {t['caption'][:100]}")
            for r in t["rows"][:12]:
                print("    " + r[:210])
    for f, pats in PATS.items():
        hit = ""
        for pat in pats:
            m = re.search(pat, body, re.I)
            if m:
                hit = body[max(0, m.start() - 90): m.end() + 110].replace("\n", " ")
                break
        print(f"  {f}: {hit[:250] if hit else '-'}")
    print()
