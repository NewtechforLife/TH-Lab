"""PRISMA 식별 보정: Q8을 구문 인용으로 교체, 2023–2025 VLA 모델 논문 전용 질의(Q10) 추가.

배경: `abs:SIMPLER`(비인용)는 16,795건으로 'simple' 계열 토큰까지 잡혀 노이즈가 크다.
또한 벤치마크명이 초록에 없는 2023–2025년 모델 논문(예: OpenVLA)을 보정하기 위해
기간을 2023-01~2025-12로 고정한 모델 논문 질의를 추가한다.
"""
import json, re, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "sources"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-audit)"}
NEW = {
    "Q8b": ('abs:%22SimplerEnv%22', 'abstract contains "SimplerEnv" (phrase)'),
    "Q10": ('(cat:cs.RO)+AND+(abs:%22vision-language-action%22+OR+abs:%22generalist+robot+policy%22+OR+'
            'abs:%22robot+foundation+model%22+OR+abs:%22generalist+manipulation%22)+AND+'
            'submittedDate:%5B202301010000+TO+202512312359%5D',
            'cs.RO VLA/generalist/foundation-model papers submitted 2023-01-01~2025-12-31'),
}


def api(q, start=0, n=200):
    url = f"https://export.arxiv.org/api/query?search_query={q}&start={start}&max_results={n}&sortBy=submittedDate&sortOrder=descending"
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read().decode()
        except Exception as e:
            print("  retry", a, e); time.sleep(6 * (a + 1))
    raise RuntimeError(url)


def parse(xml):
    root = ET.fromstring(xml)
    total = int(root.find("{http://a9.com/-/spec/opensearch/1.1/}totalResults").text)
    out = []
    for e in root.findall("a:entry", NS):
        eid = re.sub(r"v\d+$", "", e.find("a:id", NS).text.rsplit("/abs/", 1)[-1])
        out.append({"id": eid,
                    "title": " ".join(e.find("a:title", NS).text.split()),
                    "published": e.find("a:published", NS).text[:10],
                    "summary": " ".join(e.find("a:summary", NS).text.split()),
                    "primary": e.find("arxiv:primary_category", NS).get("term"),
                    "categories": [c.get("term") for c in e.findall("a:category", NS)]})
    return total, out


recs = {r["id"]: r for r in json.loads((OUT / "search_all.json").read_text())}
# Q8(비인용)로만 들어온 레코드 제거 → Q8b 결과와 합친다
q8_only = {r["id"] for r in recs.values() if r["queries"] and set(r["queries"]) == {"Q8"}}
for i in q8_only:
    del recs[i]
print("dropped Q8-only noise", len(q8_only))

flow = json.loads((OUT / "identification_flow.json").read_text())
flow.pop("Q8", None)
for name, (q, desc) in NEW.items():
    total, start, got = None, 0, 0
    while True:
        t, d = parse(api(q, start))
        total = t if total is None else total
        got += len(d)
        for h in d:
            if h["id"] in recs:
                recs[h["id"]]["queries"] = sorted(set(recs[h["id"]]["queries"] + [name]))
            else:
                recs[h["id"]] = {**h, "queries": [name]}
        if len(d) < 200 or got >= min(total, 1400):
            break
        start += 200
        time.sleep(3.5)
    flow[name] = {"query": desc, "totalResults": total, "retrieved": got}
    print(name, total, got, flush=True)
    time.sleep(3.5)

allrec = list(recs.values())
(OUT / "search_all.json").write_text(json.dumps(allrec, ensure_ascii=False))
flow["identified_total"] = len(allrec)
(OUT / "identification_flow.json").write_text(json.dumps(flow, ensure_ascii=False, indent=1))
print("total unique", len(allrec))
