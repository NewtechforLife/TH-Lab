"""논문 1편에서 정규식에 걸리는 문장만 뽑아 본다.

사용: python3 scripts/grep_paper.py 2410.15959 "proprio|robot state|input"
"""
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FT = BASE / "sources" / "fulltext"
EV = BASE / "sources" / "evidence"


def load(aid):
    p = FT / f"{aid}.json"
    if p.exists():
        d = json.loads(p.read_text())
        return d.get("paras") or [], d.get("tables") or []
    d = json.loads((EV / f"{aid}.json").read_text())
    return d.get("proto") or [], d.get("tables") or []


aid, pat = sys.argv[1], sys.argv[2]
lim = int(sys.argv[3]) if len(sys.argv) > 3 else 40
paras, tables = load(aid)
rx = re.compile(pat, re.I)
n = 0
for p in paras:
    for s in re.split(r"(?<=[.!?])\s+", p):
        s = s.strip()
        if rx.search(s):
            print("·", s[:600])
            n += 1
            if n >= lim:
                sys.exit()
for t in tables:
    for r in t.get("rows") or []:
        if rx.search(r):
            print(f"[T{t['n']}]", r[:600])
            n += 1
            if n >= lim:
                sys.exit()
