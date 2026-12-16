"""전문(full text) 수집 + 1차 증거 추출.

arXiv HTML(LaTeXML)을 받아 (1) 본문 텍스트, (2) 표(table) 직렬화, (3) 프로토콜 관련
문장(에피소드 수·max steps·seed·파라미터·청크 등) 후보 문장을 저장한다.
HTML이 없으면 ar5iv, 그것도 없으면 PDF(PyMuPDF)로 대체한다.

산출물: sources/fulltext/{id}.txt  (표는 `[TABLE-n]` 블록), sources/fulltext_index.json
"""
import io, json, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from lxml import html as LH

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "sources" / "fulltext"
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-audit; contact: user)"}

PROTO = re.compile(
    r"(episode|trial|rollout|initial state|init state|seed|max(imum)?[ _-]?(episode[ _-]?)?step|"
    r"action (chunk|horizon)|chunk size|replan|open[- ]loop|proprio|wrist|resize|resolution|"
    r"parameter|billion|\bB params|mujoco|robosuite|version|no[- ]?op|filter|demonstration|"
    r"single[- ]task|multi[- ]task|fine[- ]?tun|average)", re.I)


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def from_html(txt):
    doc = LH.fromstring(txt)
    for bad in doc.xpath("//script|//style"):
        bad.getparent().remove(bad)
    blocks, tables = [], []
    for i, t in enumerate(doc.xpath("//table")):
        rows = []
        for tr in t.xpath(".//tr"):
            cells = [" ".join("".join(c.itertext()).split()) for c in tr.xpath("./td|./th")]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            cap = " ".join("".join(t.xpath("./caption//text()")).split()) if t.xpath("./caption") else ""
            tables.append({"n": i, "caption": cap, "rows": rows})
            blocks.append(f"\n[TABLE-{i}] {cap}\n" + "\n".join(rows) + "\n")
    # 본문 문단
    paras = []
    for p in doc.xpath("//p"):
        s = " ".join("".join(p.itertext()).split())
        if len(s) > 60:
            paras.append(s)
    title = " ".join("".join(doc.xpath("//h1//text()")).split())
    return title, paras, blocks, tables


def from_pdf(data):
    import fitz
    doc = fitz.open(stream=data, filetype="pdf")
    txt = "\n".join(p.get_text() for p in doc)
    paras = [s.strip() for s in re.split(r"\n{2,}", txt) if len(s.strip()) > 60]
    return "", paras, [], []


def harvest(aid):
    fp = OUT / f"{aid}.json"
    if fp.exists():
        return aid, "cached"
    rec = {"id": aid, "source": None, "title": "", "paras": [], "tables": []}
    for url, kind in [(f"https://arxiv.org/html/{aid}", "arxiv-html"),
                      (f"https://ar5iv.labs.arxiv.org/html/{aid}", "ar5iv")]:
        try:
            title, paras, blocks, tables = from_html(get(url))
            if len(paras) > 20:
                rec.update(source=kind, title=title, paras=paras, tables=tables)
                break
        except Exception:
            continue
    if rec["source"] is None:
        try:
            req = urllib.request.Request(f"https://arxiv.org/pdf/{aid}", headers=UA)
            data = urllib.request.urlopen(req, timeout=90).read()
            title, paras, blocks, tables = from_pdf(data)
            rec.update(source="pdf", title=title, paras=paras, tables=tables)
        except Exception as e:
            rec["source"] = f"error:{e}"
    fp.write_text(json.dumps(rec, ensure_ascii=False))
    return aid, rec["source"]


if __name__ == "__main__":
    ids = sys.argv[1:]
    if not ids:
        raw = json.loads((BASE / "sources" / "search_raw.json").read_text())
        ids = [r["id"] for r in raw if r["screen"]["pass"]]
    print("fetching", len(ids))
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, (aid, st) in enumerate(ex.map(harvest, ids), 1):
            if i % 50 == 0 or i == len(ids):
                print(i, aid, st, flush=True)
