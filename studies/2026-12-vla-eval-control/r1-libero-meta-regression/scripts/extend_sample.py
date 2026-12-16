"""표본 확장(2차): 원 표본과 동일한 seed·동일 절차를 이어서 실행한 '다음 블록'.

원 표본(63편)은 그대로 보존한다. 같은 RNG 객체에서 2023·2024 전수 → 2025 15 →
2026 15 를 먼저 재현한 뒤, 스트림을 이어 2025·2026 잔여 풀에서 추가 블록을 뽑는다.
결과는 sources/sample_extension.json 에 기록한다.
"""
import json, random
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
elig = json.loads((SRC / "eligibility_and_sample.json").read_text())
orig = {s["id"] for s in elig["sample"]}
rows = elig["eligible"]

rng = random.Random(elig["seed"])
by_year = {}
for r in rows:
    by_year.setdefault(r["year"], []).append(r)
orig_pick = {}
for y in sorted(by_year):                       # 원 표본 재현
    grp = sorted(by_year[y], key=lambda x: x["id"])
    if y in ("2023", "2024"):
        orig_pick[y] = grp
    else:
        orig_pick[y] = rng.sample(grp, min(15, len(grp)))
drawn = {s["id"] for v in orig_pick.values() for s in v}
assert drawn <= orig, "원 표본 재현 실패"   # 4편 known-item 추가분은 표집 스트림 밖

ADD = {"2025": 8, "2026": 16}                   # 확장 블록 크기(사전 고정)
added = {}
for y in sorted(ADD):
    grp = sorted(by_year[y], key=lambda x: x["id"])
    rest = [r for r in grp if r["id"] not in orig]
    added[y] = rng.sample(rest, min(ADD[y], len(rest)))

out = {"seed": elig["seed"], "rule": "원 표본 재현 후 같은 RNG 스트림에서 잔여 풀 무작위 표본(연도 층화)",
       "add_by_year": {y: len(v) for y, v in added.items()},
       "added": [dict(r, stratum=y) for y in sorted(added) for r in added[y]]}
(SRC / "sample_extension.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
for y in sorted(added):
    for r in added[y]:
        print(y, r["id"], f'L{int(r["lib"])}C{int(r["cal"])}S{int(r["sim"])}', r["title"][:80])
print("total added", len(out["added"]))
