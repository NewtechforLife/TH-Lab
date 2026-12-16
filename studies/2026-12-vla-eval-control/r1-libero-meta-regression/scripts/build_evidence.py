"""경량 전문 증거 추출(전 후보 대상).

fulltext/{id}.json(전문)이 있으면 재사용하고, 없으면 받아서 벤치마크 관련 표와
프로토콜 문장만 남긴 경량 레코드(sources/evidence/{id}.json)를 만든다.
"""
import json, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from lxml import html as LH

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
FULL = SRC / "fulltext"
EVI = SRC / "evidence"
EVI.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-audit)"}

BENCH = re.compile(r"libero|calvin|simpler|spatial|object|goal|long|abc", re.I)
PROTO = re.compile(
    r"(episode|trial|rollout|initial state|seed|max(imum)?[ _-]?(episode[ _-]?)?steps?|"
    r"action (chunk|horizon)|chunk size|replan|open[- ]loop|propriocept|wrist|"
    r"parameters?|\d+(\.\d+)?\s?B\b|billion|mujoco|robosuite|no[- ]?op|single[- ]task|multi[- ]?task)", re.I)


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def html_parts(txt):
    doc = LH.fromstring(txt)
    for bad in doc.xpath("//script|//style|//nav|//footer"):
        bad.getparent().remove(bad)
    paras = [" ".join("".join(p.itertext()).split()) for p in doc.xpath("//p")]
    paras = [p for p in paras if len(p) > 50]
    tables = []
    for i, t in enumerate(doc.xpath("//table")):
        rows = []
        for tr in t.xpath(".//tr"):
            cells = [" ".join("".join(c.itertext()).split()) for c in tr.xpath("./td|./th")]
            if any(cells):
                rows.append(" | ".join(cells))
        cap = " ".join("".join(t.xpath("./caption//text()")).split()) if t.xpath("./caption") else ""
        joined = cap + " " + " ".join(rows)
        if rows and BENCH.search(joined):
            tables.append({"n": i, "caption": cap, "rows": rows})
    title = " ".join("".join(doc.xpath("//h1//text()")).split())
    return title, paras, tables


def pdf_parts(data):
    import fitz
    d = fitz.open(stream=data, filetype="pdf")
    txt = "\n".join(p.get_text() for p in d)
    paras = [s.strip() for s in re.split(r"\n{2,}", txt) if len(s.strip()) > 50]
    return "", paras, []


def build(aid):
    fp = EVI / f"{aid}.json"
    if fp.exists():
        return aid, "cached"
    rec = {"id": aid, "source": None, "title": "", "tables": [], "proto": []}
    full = FULL / f"{aid}.json"
    if full.exists():
        f = json.loads(full.read_text())
        if f.get("source", "").startswith(("arxiv-html", "ar5iv")):
            tabs = []
            for t in f["tables"]:
                joined = t["caption"] + " " + " ".join(t["rows"])
                if BENCH.search(joined):
                    tabs.append({"n": t["n"], "caption": t["caption"], "rows": t["rows"]})
            rec.update(source=f["source"], title=f["title"], tables=tabs,
                       proto=[p for p in f["paras"] if PROTO.search(p)][:40])
            fp.write_text(json.dumps(rec, ensure_ascii=False))
            return aid, "from-cache"
    for url, kind in [(f"https://arxiv.org/html/{aid}", "arxiv-html"),
                      (f"https://ar5iv.labs.arxiv.org/html/{aid}", "ar5iv")]:
        try:
            title, paras, tables = html_parts(get(url))
            if len(paras) > 15:
                rec.update(source=kind, title=title, tables=tables,
                           proto=[p for p in paras if PROTO.search(p)][:40])
                break
        except Exception:
            continue
    if rec["source"] is None:
        try:
            data = urllib.request.urlopen(urllib.request.Request(f"https://arxiv.org/pdf/{aid}", headers=UA),
                                          timeout=90).read()
            title, paras, tables = pdf_parts(data)
            rec.update(source="pdf", title=title, tables=tables,
                       proto=[p for p in paras if PROTO.search(p)][:40])
        except Exception as e:
            rec["source"] = f"error:{str(e)[:60]}"
    fp.write_text(json.dumps(rec, ensure_ascii=False))
    return aid, rec["source"]


if __name__ == "__main__":
    raw = json.loads((SRC / "search_all.json").read_text())
    B = re.compile(r"LIBERO|CALVIN|SIMPLER|SimplerEnv", re.I)
    ids = [r["id"] for r in raw
           if B.search(r["summary"]) or {"SEED", "Q10"} & set(r["queries"])]
    ids = [i for i in ids if "2023-01-01" <= next(r["published"] for r in raw if r["id"] == i) <= "2026-12-15"]
    print("to build", len(ids), flush=True)
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, (aid, st) in enumerate(ex.map(build, ids), 1):
            if i % 200 == 0 or i == len(ids):
                print(i, aid, st, flush=True)
