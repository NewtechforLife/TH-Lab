"""필드별 정밀 탐색(전문 전체 대상, 절단 없음).

사용: python3 probe.py ID [ID ...]
각 필드에 대해 최대 2개 문장(±100자)을 출력한다. 문장이 없으면 `-`를 출력하므로
`unreported` 판정의 근거가 된다(단, 표 안에만 적힌 값은 별도 확인 필요).
"""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
FULL = SRC / "fulltext"
sys.path.insert(0, str(BASE / "scripts"))
from fetch_fulltext import harvest, from_html, get  # noqa: E402

PATS = {
    "EPI": [r"\d+\s*(?:episodes?|trials?|rollouts?)\s*(?:per|for each|/\s*)\s*task",
            r"(?:per|each)\s*task\s*[^.]{0,30}?\d+\s*(?:episodes?|trials?|rollouts?)",
            r"(?:evaluat|test)[^.]{0,60}?\d+\s*(?:episodes?|trials?|rollouts?)[^.]{0,40}"],
    "STEP": [r"max(?:imum)?[ _-]?(?:episode[ _-]?|env(?:ironment)?[ _-]?)?steps?[^.]{0,50}",
             r"(?:episode|horizon)[^.]{0,25}?(\d{3,4})\s*steps"],
    "SEED": [r"\bseeds?\b[^.]{0,120}"],
    "CHUNK": [r"(?:action\s*(?:chunk(?:ing)?|horizon)|chunk\s*size|open[- ]loop\s*steps?|replan\w*)[^.]{0,80}"],
    "PARAM": [r"\d+(?:\.\d+)?\s*B(?:illion)?[- ]?(?:parameter|param)?[^.]{0,40}",
              r"\d+(?:\.\d+)?\s*[BM]\s*(?:parameters?|params)"],
    "PROP": [r"propriocepti\w*[^.]{0,140}"],
    "WRIST": [r"wrist[^.]{0,140}"],
    "ENV": [r"(?:mujoco|robosuite)[^.]{0,60}?(\d+\.\d+(?:\.\d+)?)", r"simulator\s*version[^.]{0,60}"],
    "PREP": [r"(?:resize|crop|augment|normaliz)\w*[^.]{0,110}"],
    "FT": [r"(?:single|multi)[- ]task[^.]{0,140}", r"per[- ]suite[^.]{0,120}"],
    "TASK": [r"\b(?:40|130|10)\s*tasks?\b[^.]{0,80}"],
}


def text_of(aid):
    fp = FULL / f"{aid}.json"
    if not fp.exists():
        harvest(aid)
    rec = json.loads(fp.read_text())
    paras = rec.get("paras") or []
    tabtext = []
    for t in rec.get("tables", []):
        tabtext.append("[T%d] %s :: %s" % (t["n"], t["caption"], " || ".join(t["rows"][:14])))
    return rec, paras, "\n".join(tabtext)


for aid in [a for a in sys.argv[1:] if not a.startswith("--")]:
    rec, paras, tabtext = text_of(aid)
    print(f"### {aid} {rec.get('title','')[:90]}")
    body = "\n".join(paras)
    for f, pats in PATS.items():
        hits = []
        for pat in pats:
            for m in re.finditer(pat, body, re.I):
                s = body[max(0, m.start() - 100): m.end() + 120].replace("\n", " ")
                if s not in hits:
                    hits.append(s)
                if len(hits) >= 2:
                    break
            if len(hits) >= 2:
                break
        print(f"  {f}: " + (" || ".join(h[:260] for h in hits) if hits else "-"))
    print()
