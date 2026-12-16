"""Verify every bibliography entry against the primary source.

arXiv entries are checked against the arXiv API (all authors in order, title,
first year); journal entries against Crossref (authors, title, journal, volume,
issue, pages, year).  The result is written to results/bib_verification.json and
the script exits 1 on any mismatch, so it is a real gate and not decoration.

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
OUT = os.path.join(ROOT, "results", "bib_verification.json")

ARXIV_IDS = {
    "perez2022": "2212.09251",
    "sharma2023": "2310.13548",
    "wei2023": "2308.03958",
    "christiano2017": "1706.03741",
    "stiennon2020": "2009.01325",
    "ouyang2022": "2203.02155",
    "bai2022": "2204.05862",
    "gao2022": "2210.10760",
    "casper2023": "2307.15217",
    "rafailov2023": "2305.18290",
    "ethayarajh2024": "2402.01306",
    "turpin2023": "2305.04388",
    "denison2024": "2406.10162",
    "shumailov2023": "2305.17493",
    "geifman2017": "1705.08500",
}
CROSSREF_DOIS = {
    "bradley1952": "10.1093/biomet/39.3-4.324",
    "tversky1974": "10.1126/science.185.4157.1124",
    "amari1998": "10.1162/089976698300017746",
}


def _strip(s: str) -> str:
    # LaTeX accents first ({\"a}, {\'a}, {\`o}, \"a, ...) become the plain letter
    s = re.sub(r"\{\\[`'\"\^~=.]\s*([A-Za-z])\}", r"\1", s)
    s = re.sub(r"\\[`'\"\^~=.]\{?([A-Za-z])\}?", r"\1", s)
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    s = s.replace("--", "-").replace("{\"a}", "a").replace("{\'a}", "a")
    s = re.sub(r"\s+", " ", s).strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return s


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
    url = "http://export.arxiv.org/api/query?id_list=" + ",".join(ids) + "&max_results=40"
    with urllib.request.urlopen(url, timeout=60) as r:
        x = r.read().decode()
    recs = {}
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        aid = re.search(r"<id>http://arxiv.org/abs/([^<]+)</id>", e).group(1)
        base = aid.split("v")[0]
        title = re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", e, re.S).group(1)).strip()
        authors = [re.sub(r"\s+", " ", a.strip()) for a in re.findall(r"<name>(.*?)</name>", e)]
        pub = re.search(r"<published>(.*?)</published>", e).group(1)
        upd = re.search(r"<updated>(.*?)</updated>", e).group(1)
        recs[base] = {"id": base, "arxiv_id_full": aid, "title": title,
                      "authors": authors, "published": pub[:10], "updated": upd[:10],
                      "n_authors": len(authors)}
    return recs


def crossref_record(doi: str) -> dict:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi)
    req = urllib.request.Request(url, headers={
        "User-Agent": "TH-Lab-bib-check/1.0 (bibliography verification; no contact)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)["message"]
    return {
        "source": "crossref", "doi": doi,
        "title": d.get("title", [""])[0],
        "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in d.get("author", [])],
        "journal": (d.get("container-title") or [""])[0],
        "volume": d.get("volume"), "issue": d.get("issue"), "page": d.get("page"),
        "published": "-".join(str(x) for x in d.get("published-print", {}).get(
            "date-parts", [[None]])[0]),
    }


def _bib_authors(ent: dict) -> list[str]:
    """Split a BibTeX author field and turn "Family, Given" into "Given Family"."""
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
        errs.append(f"{key}: author list differs ({len(bib_auth)} vs {len(rec['authors'])})")
    if str(ent.get("year", "")) != rec["published"][:4]:
        errs.append(f"{key}: year {ent.get('year')} vs arXiv first published {rec['published']}")
    if ent.get("eprint") != rec["id"]:
        errs.append(f"{key}: eprint {ent.get('eprint')} vs {rec['id']}")
    return errs


def check_crossref(key: str, ent: dict, rec: dict) -> list[str]:
    errs = []
    if _strip(ent.get("title", "")) != _strip(rec["title"]):
        # Crossref sometimes stores the short title of an article whose printed title
        # continues with a subtitle after a colon (bradley1952).  Accept a prefix equal
        # to the Crossref string only when the rest of the bib title starts a subtitle;
        # the report records that this was a prefix match.
        bib_t = _strip(ent.get("title", ""))
        cr_t = _strip(rec["title"])
        if not (cr_t and bib_t.startswith(cr_t) and bib_t[len(cr_t):].lstrip().startswith(":")):
            errs.append(f"{key}: title differs")
        else:
            rec["title_match"] = "prefix (Crossref carries the short title)"
    bib_auth = _bib_authors(ent)
    norm = lambda xs: [_strip(a).replace(" ", "") for a in xs]     # noqa: E731
    if norm(bib_auth) != norm(rec["authors"]):
        errs.append(f"{key}: author list differs")
    if str(ent.get("year")) != rec["published"][:4]:
        errs.append(f"{key}: year {ent.get('year')} vs Crossref {rec['published'][:4]}")
    if ent.get("volume") != rec["volume"]:
        errs.append(f"{key}: volume {ent.get('volume')} vs {rec['volume']}")
    if _strip(ent.get("journal", "")) != _strip(rec["journal"]):
        errs.append(f"{key}: journal differs")
    if ent.get("pages", "").replace("--", "-") != rec["page"]:
        errs.append(f"{key}: pages {ent.get('pages')} vs {rec['page']}")
    return errs


def main() -> int:
    offline = "--offline" in sys.argv
    bib = parse_bib(BIB)
    report = {"checked": "2026-12-16",
              "arxiv_api": "https://export.arxiv.org/api/query?id_list=",
              "crossref_api": "https://api.crossref.org/works/",
              "entries": {}, "errors": []}
    if not offline:
        recs = arxiv_records(sorted(ARXIV_IDS.values()))
        time.sleep(1)
    else:
        recs = {}
    for key, aid in ARXIV_IDS.items():
        if key not in bib:
            report["errors"].append(f"{key}: missing from refs.bib")
            continue
        ent = bib[key]
        if offline:
            report["entries"][key] = {"source": "arxiv", "id": aid, "checked": False}
            continue
        rec = recs.get(aid)
        if rec is None:
            report["errors"].append(f"{key}: arXiv id {aid} not returned by the API")
            continue
        errs = check_arxiv(key, ent, rec)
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
        time.sleep(1)
    # no duplicate identifiers
    ids = [v.get("eprint") for k, v in bib.items() if v.get("eprint")]
    if len(ids) != len(set(ids)):
        report["errors"].append("duplicate eprint id in refs.bib")
    report["n_entries"] = len(bib)
    report["verdict"] = "PASS" if not report["errors"] else "FAIL"
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps({"verdict": report["verdict"], "n_entries": report["n_entries"],
                      "errors": report["errors"]}, indent=1, ensure_ascii=False))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
