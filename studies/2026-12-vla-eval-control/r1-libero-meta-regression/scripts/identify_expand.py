"""PRISMA 식별 확장: 벤치마크명 단독 질의 + 명시적 known-item(시드) 검색.

벤치마크 이름은 대부분 표에만 등장하고 초록에는 없으므로(예: OpenVLA·Octo 초록에 LIBERO 없음),
초록 키워드 질의만으로는 식별이 불완전하다. 따라서 (i) 초록 질의, (ii) 전문 키워드 검사,
(iii) brief에 명시된 known-item 검색을 병행하고 그 절차를 프로토콜에 그대로 기록한다.

산출물: sources/search_all.json (통합), sources/identification_flow.json
"""
import json, re, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "sources"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

EXTRA = {
    "Q6": ('abs:LIBERO', 'abstract contains LIBERO'),
    "Q7": ('abs:CALVIN', 'abstract contains CALVIN'),
    "Q8": ('abs:SIMPLER+OR+abs:%22SimplerEnv%22', 'abstract contains SIMPLER or SimplerEnv'),
    "Q9": ('ti:%22vision-language-action%22+OR+abs:%22generalist+robot+policy%22+OR+abs:%22robot+foundation+model%22',
           'title/abstract VLA, generalist robot policy, robot foundation model'),
}
# brief에 명시된 known-item (arXiv ID는 1차 확인된 것만)
SEEDS = {
    "2406.09246": "OpenVLA", "2405.12213": "Octo", "2410.07864": "RDT-1B",
    "2410.24164": "pi0", "2501.09747": "FAST (pi0-FAST action tokenizer)", "2504.16054": "pi0.5",
    "2506.01844": "SmolVLA", "2506.07530": "BitVLA", "2510.10274": "X-VLA",
    "2503.14734": "GR00T N1", "2411.19650": "CogACT", "2412.10345": "TraceVLA",
    "2503.22020": "CoT-VLA", "2411.02359": "DeeR-VLA", "2409.12514": "TinyVLA",
    "2610.22146": "FastVLA", "2605.30877": "WALL-OSS-0.5",
}
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-audit)"}


def api(q, start=0, n=200):
    url = f"https://export.arxiv.org/api/query?search_query={q}&start={start}&max_results={n}&sortBy=submittedDate&sortOrder=descending"
    for a in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read().decode()
        except Exception as e:
            print("  retry", a, e)
            time.sleep(6 * (a + 1))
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


def by_id(aid):
    t, d = parse(api("id_list=" + aid) if False else
                 api(f"id:{aid}"))
    return d[0] if d else None


recs = {}
prev = json.loads((OUT / "search_raw.json").read_text())
for r in prev:
    r["queries"] = sorted(set(r.get("queries", []) + ["Q1-Q5"]))
    recs[r["id"]] = r
flow = {"Q1-Q5": {"identified": len(prev)}}

for name, (q, desc) in EXTRA.items():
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
        if len(d) < 200 or got >= min(total, 1600):
            break
        start += 200
        time.sleep(3.5)
    flow[name] = {"query": desc, "totalResults": total, "retrieved": got}
    print(name, total, got, flush=True)
    time.sleep(3.5)

# known-item: arXiv HTML이 존재하는지로 실존 확인 (id: 질의)
seed_meta = {}
for aid, label in SEEDS.items():
    ok = False
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"https://arxiv.org/abs/{aid}", headers=UA), timeout=60)
        ok = r.status == 200
        html = r.read().decode("utf-8", "ignore")
        title = re.search(r'<meta name="citation_title" content="([^"]+)"', html)
        date = re.search(r'<meta name="citation_date" content="([^"]+)"', html)
        primary = re.search(r'<meta name="citation_arxiv_id" content="([^"]+)"', html)
        seed_meta[aid] = {"label": label, "exists": ok,
                          "title": title.group(1) if title else "",
                          "date": date.group(1) if date else "",
                          "arxiv_id": primary.group(1) if primary else aid}
        if aid not in recs:
            recs[aid] = {"id": aid, "title": seed_meta[aid]["title"], "published": seed_meta[aid]["date"],
                         "summary": "", "primary": "", "categories": [], "queries": ["SEED"]}
        else:
            recs[aid]["queries"] = sorted(set(recs[aid]["queries"] + ["SEED"]))
    except Exception as e:
        seed_meta[aid] = {"label": label, "exists": False, "error": str(e)[:80]}
    time.sleep(1.2)
    print("SEED", aid, label, seed_meta[aid].get("exists"), seed_meta[aid].get("title", "")[:80], flush=True)

allrec = list(recs.values())
(OUT / "search_all.json").write_text(json.dumps(allrec, ensure_ascii=False))
(OUT / "seed_verification.json").write_text(json.dumps(seed_meta, ensure_ascii=False, indent=1))
flow["identified_total"] = len(allrec)
flow["seeds_verified"] = sum(1 for v in seed_meta.values() if v.get("exists"))
(OUT / "identification_flow.json").write_text(json.dumps(flow, ensure_ascii=False, indent=1))
print("total unique", len(allrec), "seeds ok", flow["seeds_verified"], "/", len(SEEDS))
