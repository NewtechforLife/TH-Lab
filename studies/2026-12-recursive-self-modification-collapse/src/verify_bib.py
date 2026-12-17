"""Verify every bibliography entry against the primary source.

arXiv entries are checked against the arXiv API (all authors in order, title, first year,
eprint id); journal entries against Crossref (authors, title, journal, volume, pages, year).
Writes results/bib_verification.json and exits 1 on any mismatch.

Usage: python3 src/verify_bib.py [--offline]
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BIB = os.path.join(ROOT, "latex", "refs.bib")
MAINTEX = os.path.join(ROOT, "latex", "main.tex")
OUT = os.path.join(ROOT, "results", "bib_verification.json")

ARXIV_IDS = {
    "gerstgrasser2024": "2404.01413",
    "alemohammad2023": "2307.01850",
    "dohmatob2024": "2402.07043",
    "bertrand2023": "2310.00429",
    "seddik2024": "2404.05090",
    "bohacek2023": "2311.12202",
    "hataya2022": "2211.08095",
    "zelikman2022": "2203.14465",
    "yuan2024": "2401.10020",
    "huang2023": "2310.01798",
    "madaan2023": "2303.17651",
    "amodei2016": "1606.06565",
    "manheim2018": "1803.04585",
    "gao2022": "2210.10760",
    "karwowski2023": "2310.09144",
    "everitt2016": "1605.03142",
    "hubinger2019": "1906.01820",
    "ngo2022": "2209.00626",
    "greenblatt2024": "2412.14093",
    "meinke2024": "2412.04984",
}
CROSSREF_DOIS = {
    "shumailov2024": "10.1038/s41586-024-07566-y",
    "heckman1979": "10.2307/1912352",
    "rosenbaum1961": "10.1111/j.2517-6161.1961.tb00422.x",
    "tallis1961": "10.1111/j.2517-6161.1961.tb00408.x",
}


def _strip(s: str) -> str:
    s = s.replace("\u2010", "-").replace("\u2011", "-").replace("\u2013", "-")
    s = re.sub(r"\{\\[\`'\"\^~=.]\s*([A-Za-z])\}", r"\1", s)
    s = re.sub(r"\\[\`'\"\^~=.]\{?([A-Za-z])\}?", r"\1", s)
    s = s.replace("{\\\"a}", "a").replace("{\\'e}", "e").replace("{\\\"o}", "o")
    s = s.replace("{\\" + '"a}', "a").replace("{\\" + "'e}", "e")
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    s = s.replace("--", "-").replace("\u2013", "-")
    s = re.sub(r"\s+", " ", s).strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return s.strip(" .")


def parse_bib(path: str) -> dict:
    text = open(path, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"@(\w+)\{(\w+),(.*?)\n\}", text, re.S):
        kind, key, body = m.group(1), m.group(2), m.group(3)
        fields = {}
        for f in re.finditer(r"(\w+)\s*=\s*\{(.*?)\},\s*\n", body + "\n", re.S):
            fields[f.group(1).lower()] = re.sub(r"\s+", " ", f.group(2)).strip()
        fields["_kind"] = kind
        out[key] = fields
    return out


def arxiv_records(ids: list[str]) -> dict:
    url = "https://export.arxiv.org/api/query?id_list=" + ",".join(ids) + "&max_results=40"
    with urllib.request.urlopen(url, timeout=90) as r:
        x = r.read().decode()
    recs = {}
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        aid = re.search(r"<id>http://arxiv.org/abs/([^<]+)</id>", e).group(1)
        base = aid.split("v")[0]
        title = re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", e, re.S).group(1)).strip()
        authors = [re.sub(r"\s+", " ", a.strip()) for a in re.findall(r"<name>(.*?)</name>", e)]
        pub = re.search(r"<published>(.*?)</published>", e).group(1)
        recs[base] = {"id": base, "arxiv_id_full": aid, "title": title,
                      "authors": authors, "published": pub[:10], "n_authors": len(authors)}
    return recs


def crossref_record(doi: str) -> dict:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi)
    req = urllib.request.Request(url, headers={
        "User-Agent": "TH-Lab-bib-check/1.0 (bibliography verification; no contact)"})
    with urllib.request.urlopen(req, timeout=90) as r:
        d = json.load(r)["message"]
    year = None
    for k in ("published-print", "published", "issued", "published-online"):
        parts = d.get(k, {}).get("date-parts", [[None]])
        if parts and parts[0] and parts[0][0]:
            year = parts[0][0]
            break
    return {
        "source": "crossref", "doi": doi,
        "title": (d.get("title") or [""])[0],
        "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in d.get("author", [])],
        "journal": (d.get("container-title") or [""])[0],
        "volume": d.get("volume"), "issue": d.get("issue"), "page": d.get("page"),
        "published": str(year) if year is not None else "-",
    }


def _bib_authors(ent: dict) -> list[str]:
    raw = [a.strip() for a in re.split(r"\s+and\s+", ent.get("author", ""))]
    out = []
    for a in raw:
        if "," in a:
            fam, given = [x.strip() for x in a.split(",", 1)]
            out.append(f"{given} {fam}".strip())
        else:
            out.append(a)
    return out


def check_arxiv(key: str, ent: dict, rec: dict) -> list[str]:
    errs = []
    if _strip(ent.get("title", "")) != _strip(rec["title"]):
        errs.append(f"{key}: title differs: bib {ent.get('title')!r} vs arXiv {rec['title']!r}")
    bib_auth = _bib_authors(ent)
    norm = lambda xs: [_strip(a).replace(" ", "") for a in xs]     # noqa: E731
    if norm(bib_auth) != norm(rec["authors"]):
        errs.append(f"{key}: author list differs ({len(bib_auth)} vs {len(rec['authors'])}): "
                    f"{bib_auth} vs {rec['authors']}")
    if str(ent.get("year", "")) != rec["published"][:4]:
        errs.append(f"{key}: year {ent.get('year')} vs arXiv first published {rec['published']}")
    if ent.get("eprint") != rec["id"]:
        errs.append(f"{key}: eprint {ent.get('eprint')} vs {rec['id']}")
    return errs


def _title_ok(bib_t: str, cr_t: str) -> tuple[bool, str]:
    cr_clean = re.sub(r"^(chapter\s+\d+|\d+\.)\s+", "", cr_t)
    if bib_t == cr_t or bib_t == cr_clean:
        return True, "exact" if bib_t == cr_t else "chapter prefix stripped"
    if cr_clean and bib_t.startswith(cr_clean) and bib_t[len(cr_clean):].lstrip().startswith(":"):
        return True, "prefix"
    return False, ""


def check_crossref(key: str, ent: dict, rec: dict) -> list[str]:
    errs = []
    bib_t = _strip(ent.get("title", ""))
    cr_t = _strip(rec["title"])
    ok, note = _title_ok(bib_t, cr_t)
    if ok:
        rec["title_match"] = note
    else:
        errs.append(f"{key}: title differs: bib {bib_t!r} vs Crossref {cr_t!r}")
    bib_auth = _bib_authors(ent)
    norm = lambda xs: [_strip(a).replace(" ", "") for a in xs]     # noqa: E731
    if norm(bib_auth) != norm(rec["authors"]):
        errs.append(f"{key}: author list differs: {bib_auth} vs {rec['authors']}")
    if str(ent.get("year")) != rec["published"][:4]:
        errs.append(f"{key}: year {ent.get('year')} vs Crossref {rec['published']}")
    if rec.get("volume") is not None and str(ent.get("volume")) != rec["volume"]:
        errs.append(f"{key}: volume {ent.get('volume')} vs {rec.get('volume')}")
    j1 = _strip(ent.get("journal", "") or ent.get("booktitle", ""))
    j2 = _strip(rec["journal"])
    if j1 != j2:
        errs.append(f"{key}: journal differs: {ent.get('journal') or ent.get('booktitle')!r}"
                    f" vs {rec['journal']!r}")
    bib_pages = ent.get("pages", "").replace("--", "-")
    cr_pages = (rec["page"] or "").replace("--", "-")
    if bib_pages != cr_pages:
        if cr_pages and "-" not in cr_pages and bib_pages.startswith(cr_pages + "-"):
            rec["page_match"] = "start page only in Crossref"
        else:
            errs.append(f"{key}: pages {ent.get('pages')} vs {rec.get('page')}")
    return errs


def cited_keys(path: str = MAINTEX) -> set[str]:
    """Every key used by \\cite, \\citep or \\citet in the manuscript (multiline safe)."""
    text = open(path, encoding="utf-8").read()
    keys: set[str] = set()
    for m in re.finditer(r"\\cite[pt]?\*?(?:\[[^\]]*\])*\{([^}]*)\}", text):
        for k in m.group(1).split(","):
            k = k.strip()
            if k:
                keys.add(k)
    return keys


def main() -> int:
    offline = "--offline" in sys.argv
    bib = parse_bib(BIB)
    report = {"checked": "2026-12-17",
              "arxiv_api": "https://export.arxiv.org/api/query?id_list=",
              "crossref_api": "https://api.crossref.org/works/",
              "entries": {}, "errors": []}
    recs = arxiv_records(sorted(ARXIV_IDS.values())) if not offline else {}
    if not offline:
        time.sleep(1)
    for key, aid in ARXIV_IDS.items():
        if key not in bib:
            report["errors"].append(f"{key}: missing from refs.bib")
            continue
        if offline:
            report["entries"][key] = {"source": "arxiv", "id": aid, "checked": False}
            continue
        rec = recs.get(aid)
        if rec is None:
            report["errors"].append(f"{key}: arXiv id {aid} not returned by the API")
            continue
        errs = check_arxiv(key, bib[key], rec)
        rec["source"] = "arxiv"
        rec["bib_key"] = key
        rec["match"] = not errs
        report["entries"][key] = rec
        report["errors"] += errs
    for key, doi in CROSSREF_DOIS.items():
        if key not in bib:
            report["errors"].append(f"{key}: missing from refs.bib")
            continue
        if offline:
            report["entries"][key] = {"source": "crossref", "doi": doi, "checked": False}
            continue
        rec = crossref_record(doi)
        errs = check_crossref(key, bib[key], rec)
        rec["bib_key"] = key
        rec["match"] = not errs
        report["entries"][key] = rec
        report["errors"] += errs
        time.sleep(0.5)
    ids = [v.get("eprint") for k, v in bib.items() if v.get("eprint")]
    if len(ids) != len(set(ids)):
        report["errors"].append("duplicate eprint id in refs.bib")
    for k in bib:
        if k not in ARXIV_IDS and k not in CROSSREF_DOIS:
            report["errors"].append(f"{k}: entry in refs.bib is not covered by a primary-source check")
    report["n_entries"] = len(bib)
    report["n_matched"] = sum(1 for v in report["entries"].values() if v.get("match"))
    # the bibliography must be exactly the set of cited works (LESSONS L-57): every entry in
    # refs.bib is printed by BibTeX only when it is cited, so an uncited entry is a claim the
    # paper does not use, and the README's "n of n" would describe a list longer than the PDF's.
    cited = cited_keys()
    report["n_cited"] = len(cited)
    report["uncited_entries"] = sorted(set(bib) - cited)
    report["cited_missing_from_bib"] = sorted(cited - set(bib))
    if report["uncited_entries"]:
        report["errors"].append("entries in refs.bib that the manuscript never cites: "
                                + ", ".join(report["uncited_entries"]))
    if report["cited_missing_from_bib"]:
        report["errors"].append("cited keys missing from refs.bib: "
                                + ", ".join(report["cited_missing_from_bib"]))
    report["verdict"] = "PASS" if not report["errors"] else "FAIL"
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps({"verdict": report["verdict"], "n_entries": report["n_entries"],
                      "n_matched": report["n_matched"], "n_cited": report["n_cited"],
                      "uncited_entries": report["uncited_entries"],
                      "errors": report["errors"]},
                     indent=1, ensure_ascii=False))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
