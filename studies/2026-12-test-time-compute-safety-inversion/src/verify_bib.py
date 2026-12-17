"""Verify every bibliography entry of Study 10 against the arXiv API.

Each entry is an arXiv record: the checker re-fetches the record by eprint id and compares
the title, the *complete* author list in order and the first-published year, then requires
that the bibliography is exactly the set of keys the manuscript cites (an uncited entry is a
claim the paper does not use).

Usage: python3 src/verify_bib.py [--offline]
Writes results/bib_verification.json and exits 1 on any mismatch.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BIB = os.path.join(ROOT, "latex", "refs.bib")
MAINTEX = os.path.join(ROOT, "latex", "main.tex")
OUT = os.path.join(ROOT, "results", "bib_verification.json")


def _strip(s: str) -> str:
    s = s.replace("\u2010", "-").replace("\u2011", "-").replace("\u2013", "-")
    s = re.sub(r"\{\\[`'\"^~=.]\s*([A-Za-z])\}", r"\1", s)
    s = re.sub(r"\\[`'\"^~=.]\{?([A-Za-z])\}?", r"\1", s)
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
    url = "https://export.arxiv.org/api/query?id_list=" + ",".join(ids) + "&max_results=60"
    x = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                x = r.read().decode()
            break
        except Exception:                                  # noqa: BLE001
            print(f"  arXiv retry {attempt}", file=sys.stderr)
            time.sleep(20)
    if x is None:
        raise RuntimeError("arXiv API unavailable")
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


def cited_keys(path: str = MAINTEX) -> set[str]:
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
              "entries": {}, "errors": []}
    ids = [v.get("eprint") for v in bib.values()]
    if len(ids) != len(set(ids)):
        report["errors"].append("duplicate eprint id in refs.bib")
    recs = arxiv_records(sorted(i for i in ids if i)) if not offline else {}
    for key, ent in bib.items():
        aid = ent.get("eprint")
        if not aid:
            report["errors"].append(f"{key}: no eprint id (not an arXiv entry)")
            continue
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
    cited = cited_keys()
    report["n_entries"] = len(bib)
    report["n_matched"] = sum(1 for v in report["entries"].values() if v.get("match"))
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
                      "errors": report["errors"]}, indent=1, ensure_ascii=False))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
