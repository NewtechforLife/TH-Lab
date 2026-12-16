"""적격성 판정 + 코딩 표본 추출.

적격 기준
  E1 검색일 기준 arXiv 최신 버전이 2023-01-01~2026-12-15 게재
  E2 cs.RO 카테고리 포함(로봇/조작 연구)
  E3 전문에 LIBERO(4 suite)·CALVIN·SIMPLER 성공률 표가 존재
  E4 전문 확보 가능(HTML/ar5iv/PDF 중 하나)

표본: 연도 층화. 2023–2024 전수, 2025·2026 무작위 추출(seed 20261215).
무작위 추출은 결과와 무관하게 고정 규칙으로 수행하고, brief에 명시된 known-item은
표본에 없더라도 적격이면 추가 포함한다(known-item oversampling으로 기록).
"""
import json, random, re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "sources"
raw = {r["id"]: r for r in json.loads((SRC / "search_all.json").read_text())}
seeds = json.loads((SRC / "seed_verification.json").read_text())
LIB_TOK = ["spatial", "object", "goal", "long"]


def has_libero_table(rec):
    for t in rec["tables"]:
        cap = t["caption"].lower()
        if "libero" in cap:
            return True
        for row in t["rows"]:
            s = row.lower()
            if sum(k in s for k in LIB_TOK) >= 3 and re.search(r"avg|average|mean", s):
                return True
    return False


def has_calvin_table(rec):
    return any("calvin" in (" ".join(t["rows"]) + t["caption"]).lower() for t in rec["tables"])


def has_simpler_table(rec):
    return any(re.search(r"simpler|visual matching", (" ".join(t["rows"]) + t["caption"]).lower())
               for t in rec["tables"])


rows, excl = [], {"no_primary": 0, "out_of_window": 0, "not_robotics": 0, "no_bench_table": 0, "no_fulltext": 0}
for f in (SRC / "evidence").glob("*.json"):
    rec = json.loads(f.read_text())
    meta = raw.get(rec["id"], {})
    pub = meta.get("published", "")
    cats = set(meta.get("categories") or [])
    if not pub:
        excl["no_primary"] += 1; continue
    if not ("2023-01-01" <= pub <= "2026-12-15"):
        excl["out_of_window"] += 1; continue
    if str(rec["source"]).startswith("error") or rec["source"] is None:
        excl["no_fulltext"] += 1; continue
    if "cs.RO" not in cats:
        excl["not_robotics"] += 1; continue
    lib, cal, sim = has_libero_table(rec), has_calvin_table(rec), has_simpler_table(rec)
    if not (lib or cal or sim):
        excl["no_bench_table"] += 1; continue
    rows.append({"id": rec["id"], "published": pub, "year": pub[:4],
                 "lib": lib, "cal": cal, "sim": sim,
                 "queries": meta.get("queries", []), "title": meta.get("title", rec["title"])})

rng = random.Random(20261215)
by_year = {}
for r in rows:
    by_year.setdefault(r["year"], []).append(r)
sample = []
for y in sorted(by_year):
    grp = sorted(by_year[y], key=lambda x: x["id"])
    if y in ("2023", "2024"):
        sample += grp
    else:
        k = 15 if y == "2025" else 15
        sample += rng.sample(grp, min(k, len(grp)))

# known-item(brief 명시) 중 적격인데 표본에 없으면 추가
eligible_ids = {r["id"] for r in rows}
seed_add = []
for aid, m in seeds.items():
    if m.get("exists") and aid in eligible_ids and aid not in {s["id"] for s in sample}:
        r = next(x for x in rows if x["id"] == aid)
        r = dict(r); r["known_item"] = True
        sample.append(r); seed_add.append((aid, m["label"]))

for s in sample:
    s.setdefault("known_item", False)
out = {"eligible_total": len(rows), "by_year": {y: len(v) for y, v in by_year.items()},
       "exclusions": excl, "sample_size": len(sample),
       "sample_by_year": {y: sum(1 for s in sample if s["year"] == y) for y in sorted(by_year)},
       "known_item_added": seed_add, "seed": 20261215,
       "eligible": sorted(rows, key=lambda x: x["id"]), "sample": sample}
(SRC / "eligibility_and_sample.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps({k: v for k, v in out.items() if k not in ("eligible", "sample")}, ensure_ascii=False, indent=1))
print("SAMPLE")
for s in sorted(sample, key=lambda x: x["published"]):
    print(f'  {s["published"]} {s["id"]} L{int(s["lib"])}C{int(s["cal"])}S{int(s["sim"])} {"*KNOWN*" if s["known_item"] else ""} {s["title"][:78]}')
