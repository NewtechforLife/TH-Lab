"""코딩 레코드(coding.jsonl + coding2.jsonl) → vla_60plus_extraction.csv + 파생 플래그.

파생 필드
  avg4_computed : 4 suite 평균(직접 계산)
  arith_flag    : 보고 평균과 계산 평균의 차이 > 0.55%p 이면 1
  ep_reported / seeds_reported / chunk_reported : 기재 여부
  citation_flag : 이 논문 표에 인용된 표준 모델 값이 1차 출처와 불일치하면 1 (citation_audit.json 사용)
"""
import csv, json, statistics
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
SRC_LISTS = [BASE / "coding.jsonl", BASE / "coding2.jsonl"]
rows = []
seen = set()
for p_ in SRC_LISTS:
    if not p_.exists():
        continue
    for l in p_.read_text().splitlines():
        if not l.strip():
            continue
        r = json.loads(l)
        if r["id"] in seen:
            raise SystemExit(f'duplicate id {r["cid"] if False else r["id"]}')
        seen.add(r["id"])
        rows.append(r)
audit = json.loads((SRC / "citation_audit.json").read_text())
# 최신 버전(프로토콜 규칙)과 v1(첫 투고) 연·월을 함께 남긴다. 연도 공변량의
# 버전 규칙 민감도(meta_regression.py J절)를 계산하려면 두 값이 모두 필요하다.
ARXIV = json.loads((SRC / "arxiv_meta_72.json").read_text())

# 논문별 인용 불일치 여부
drift = {}
CANON = {k: v["canonical_values"] for k, v in audit["provenance"].items()}
for k, v in audit["provenance"].items():
    for p in v["papers"]:
        vals = p["values"]
        if not all(abs(a - b) <= 0.25 for a, b in zip(vals, CANON[k])):
            drift.setdefault(p["id"], set()).add(k)

for r in rows:
    s, o, g, l = r["spatial"], r["object"], r["goal"], r["long"]
    if None not in (s, o, g, l):
        r["avg4_computed"] = round(statistics.mean([s, o, g, l]), 2)
        ref = r["avg"] if r["avg"] is not None else r["avg4_computed"]
        r["arith_flag"] = int(abs(r["avg4_computed"] - ref) > 0.55)
    else:
        r["avg4_computed"] = None
        r["arith_flag"] = None
    r["ep_reported"] = int(r["ep_per_task"] is not None)
    r["seeds_reported"] = int(r["seeds"] is not None)
    r["chunk_reported"] = int(r["chunk"] is not None)
    r["max_steps_reported"] = int(r["max_steps"] is not None)
    r["params_reported"] = int(r["params_b"] is not None)
    r["citation_drift"] = int(r["id"] in drift)
    r["citation_drift_models"] = ";".join(sorted(drift.get(r["id"], [])))
    r["url"] = f'https://arxiv.org/abs/{r["id"]}'
    m = ARXIV.get(r["id"])
    r["pub_v1"] = m["published_v1"][:7] if m else ""

COLS = ["id", "model", "pub", "pub_v1", "params_b", "backbone", "head", "chunk", "chunk_reported",
        "lib_tasks", "ep_per_task", "ep_reported", "seeds", "seeds_reported",
        "max_steps", "max_steps_reported", "preproc", "simver", "proprio", "wrist", "ft",
        "spatial", "object", "goal", "long", "avg", "avg4_computed", "arith_flag",
        "simpler", "calvin", "calvin_metric",
        "params_reported", "citation_drift", "citation_drift_models", "note", "table", "url"]
with (BASE / "vla_60plus_extraction.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
    w.writeheader()
    for r in sorted(rows, key=lambda x: x["pub"]):
        w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in COLS})
print("rows", len(rows), "cols", len(COLS))
print("by_year", {y: sum(1 for r in rows if r["pub"][:4] == y) for y in sorted({r["pub"][:4] for r in rows})})
print("heads", {h: sum(1 for r in rows if r["head"] == h) for h in sorted({str(r["head"]) for r in rows})})
print("avg4 available", sum(1 for r in rows if r["avg4_computed"] is not None))
print("arith flags", sum(1 for r in rows if r["arith_flag"] == 1), "of", sum(1 for r in rows if r["arith_flag"] is not None))
print("citation drift", sum(r["citation_drift"] for r in rows))
