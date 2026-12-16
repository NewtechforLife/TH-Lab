"""PRISMA 1-2단계: arXiv 식별 + 제목/초록 스크리닝.

검색일: 2026-12-15 (KST). 대상 기간 2023-01-01 ~ 2026-12-15.
API는 질의를 URL 인코딩된 형태로 받으므로, 질의 문자열은 미리 인코딩해 둔다.
산출물: sources/search_raw.json, sources/prisma_flow.json
"""
import json, re, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "sources"
OUT.mkdir(parents=True, exist_ok=True)

QUERIES = {
    "Q1": ('abs:%22vision-language-action%22+AND+(abs:LIBERO+OR+abs:CALVIN+OR+abs:SIMPLER)',
           'abstract contains "vision-language-action" AND (LIBERO OR CALVIN OR SIMPLER)'),
    "Q2": ('abs:VLA+AND+(abs:LIBERO+OR+abs:CALVIN+OR+abs:SIMPLER)',
           'abstract contains "VLA" AND (LIBERO OR CALVIN OR SIMPLER)'),
    "Q3": ('(abs:%22robot+foundation+model%22+OR+abs:%22generalist+robot+policy%22+OR+'
           'abs:%22generalist+manipulation+policy%22)+AND+(abs:LIBERO+OR+abs:CALVIN+OR+abs:SIMPLER)',
           'robot foundation model / generalist policy AND (LIBERO OR CALVIN OR SIMPLER)'),
    "Q4": ('cat:cs.RO+AND+(abs:%22vision+language+action%22)+AND+(abs:LIBERO+OR+abs:CALVIN+OR+abs:SIMPLER)',
           'cs.RO AND "vision language action" AND benchmark'),
    "Q5": ('(abs:LIBERO+OR+abs:%22SimplerEnv%22)+AND+(abs:%22policy%22)+AND+(cat:cs.RO+OR+cat:cs.CV+OR+cat:cs.LG)',
           'LIBERO/SimplerEnv AND policy in cs.RO/cs.CV/cs.LG'),
}
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
START, END = "2023-01-01", "2026-12-15"


def fetch(url):
    for a in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return r.read().decode("utf-8")
        except Exception as e:
            print("  retry", a, e)
            time.sleep(6 * (a + 1))
    raise RuntimeError(url)


def page(q, start):
    url = f"https://export.arxiv.org/api/query?search_query={q}&start={start}&max_results=200&sortBy=submittedDate&sortOrder=descending"
    return fetch(url)


def parse(xml):
    root = ET.fromstring(xml)
    total = int(root.find("{http://a9.com/-/spec/opensearch/1.1/}totalResults").text)
    out = []
    for e in root.findall("a:entry", NS):
        eid = e.find("a:id", NS).text.rsplit("/abs/", 1)[-1]
        out.append({
            "id": re.sub(r"v\d+$", "", eid),
            "title": " ".join(e.find("a:title", NS).text.split()),
            "published": e.find("a:published", NS).text[:10],
            "summary": " ".join(e.find("a:summary", NS).text.split()),
            "primary": e.find("arxiv:primary_category", NS).get("term"),
            "categories": [c.get("term") for c in e.findall("a:category", NS)],
        })
    return total, out


records, per_query = {}, {}
for name, (q, desc) in QUERIES.items():
    total, start, got = None, 0, 0
    while True:
        t, data = parse(page(q, start))
        total = t if total is None else total
        got += len(data)
        for h in data:
            if h["id"] in records:
                records[h["id"]]["queries"].append(name)
            else:
                records[h["id"]] = {**h, "queries": [name]}
        if len(data) < 200 or got >= min(total, 1400):
            break
        start += 200
        time.sleep(3.5)
    per_query[name] = {"query": desc, "encoded": q, "totalResults": total, "retrieved": got}
    print(name, "total", total, "retrieved", got)
    time.sleep(3.5)

# 기간 필터
allrec = [r for r in records.values() if START <= r["published"] <= END]
for r in allrec:
    r["queries"] = sorted(set(r["queries"]))

# --- 스크리닝 규칙 (제목/초록, 재현 가능) ---
LNEG = re.compile(r"benchmark (for|of) (the )?(design|evaluation)|survey|dataset paper|position paper", re.I)
BENCH = re.compile(r"LIBERO|CALVIN|SIMPLER|SimplerEnv", re.I)
EVALW = re.compile(r"evaluat|benchmark|experiment|result|success rate|state-of-the-art|\bSOTA\b", re.I)
VLAW = re.compile(r"vision[- ]language[- ]action|\bVLA\b|robot (foundation|generalist) (model|policy)|"
                  r"manipulation polic|imitation learning|behavior( |-)?clon|policy learning|diffusion polic|flow matching", re.I)

screen = []
for r in allrec:
    txt = r["title"] + ". " + r["summary"]
    r["screen"] = {
        "bench": bool(BENCH.search(txt)),
        "eval": bool(EVALW.search(txt)),
        "vla": bool(VLAW.search(txt)),
        "robotics_cat": bool({"cs.RO"} & set(r["categories"])),
    }
    r["screen"]["pass"] = r["screen"]["bench"] and r["screen"]["eval"] and r["screen"]["vla"]

passed = [r for r in allrec if r["screen"]["pass"]]
passed.sort(key=lambda r: r["published"], reverse=True)

(OUT / "search_raw.json").write_text(json.dumps(allrec, ensure_ascii=False, indent=1))
(OUT / "prisma_flow.json").write_text(json.dumps({
    "search_date": "2026-12-15",
    "window": [START, END],
    "queries": per_query,
    "identified_total": len(allrec),
    "retrieved_total": sum(v["retrieved"] for v in per_query.values()),
    "after_dedup": len(records),
    "after_date_filter": len(allrec),
    "screen_pass": len(passed),
}, ensure_ascii=False, indent=1))
with (OUT / "candidates.csv").open("w", encoding="utf-8") as f:
    f.write("arxiv_id,published,primary,queries,title\n")
    for r in passed:
        f.write(f'{r["id"]},{r["published"]},{r["primary"]},"{";".join(r["queries"])}","{r["title"].replace(chr(34), chr(39))}"\n')
print("identified", len(allrec), "screen_pass", len(passed))
