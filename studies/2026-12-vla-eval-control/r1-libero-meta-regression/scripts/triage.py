"""표본 1차 분류(triage): 논문 유형과 벤치마크 표 유무를 한 줄씩 출력."""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
raw = {r["id"]: r for r in json.loads((SRC / "search_all.json").read_text())}
samp = json.loads((SRC / "eligibility_and_sample.json").read_text())["sample"]

for s in sorted(samp, key=lambda x: x["published"]):
    aid = s["id"]
    rec = json.loads((SRC / "evidence" / f"{aid}.json").read_text())
    meta = raw.get(aid, {})
    abst = (meta.get("summary") or " ".join(rec.get("proto", [])[:1]))[:230].replace("\n", " ")
    lib = [t for t in rec["tables"] if re.search(r"libero|spatial", (t["caption"] + " ".join(t["rows"])).lower())]
    cal = [t for t in rec["tables"] if "calvin" in (t["caption"] + " ".join(t["rows"])).lower()]
    sim = [t for t in rec["tables"] if re.search(r"simpler|visual matching", (t["caption"] + " ".join(t["rows"])).lower())]
    hdr = ""
    for t in lib:
        for r in t["rows"][:4]:
            if sum(k in r.lower() for k in ["spatial", "object", "goal", "long"]) >= 3:
                hdr = r[:120]; break
        if hdr: break
    print(f'{s["published"]} {aid} L{len(lib)}C{len(cal)}S{len(sim)} | {s["title"][:95]}')
    print(f'    abs: {abst}')
    if hdr: print(f'    hdr: {hdr}')
