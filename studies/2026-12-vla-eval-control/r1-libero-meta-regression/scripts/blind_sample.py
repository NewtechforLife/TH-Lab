"""블라인드 재코딩 표본 추출 (20편, 시드 고정).

원칙
 1. 표집 프레임은 코딩 72편의 **id 목록만** 읽어 만든다. 값 필드는 읽지 않는다.
 2. 단순 무작위(비층화)로 뽑는다. 연도로 층화하려면 `pub`(재코딩 대상 변수)을
    먼저 봐야 하므로, 재코딩 대상 변수의 정보가 표집에 새지 않도록 층화하지 않는다.
 3. 예외 2편을 프레임에서 제외한다. 2311.01378과 2406.09246은 표집 **이전에**
    코딩 CSV의 앞부분이 터미널 출력으로 한 번 노출되어 재코더가 그 두 행의 값을
    본 상태다. 두 편을 프레임에서 빼고, 사실을 여기 기록한다(프레임 70편).
 4. 시드 20261216(= 재코딩 실행일), `random.Random` + id 정렬 후 `sample`.

출력: ../sources/blind_recode_sample.json
"""
import csv, json, random
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CSV = BASE / "vla_60plus_extraction.csv"
OUT = BASE / "sources" / "blind_recode_sample.json"
SEED = 20261216
N = 20
EXCLUDED_PRENOTICE = ["2311.01378", "2406.09246"]

ids = sorted(r["id"] for r in csv.DictReader(CSV.open(encoding="utf-8")))
assert len(ids) == 72, len(ids)
frame = [i for i in ids if i not in EXCLUDED_PRENOTICE]
sample = random.Random(SEED).sample(frame, N)

record = {
    "seed": SEED,
    "rng": "random.Random(seed).sample(sorted_ids, 20)",
    "strata": None,
    "frame_size": len(frame),
    "frame_ids": frame,
    "excluded_before_sampling": EXCLUDED_PRENOTICE,
    "exclusion_reason": (
        "coding CSV head (2 rows) was printed to the terminal before the sample "
        "was drawn, so the recoder had seen those two coded rows"
    ),
    "coded_papers_total": len(ids),
    "n_sampled": len(sample),
    "sampled_ids": sorted(sample),
}
OUT.write_text(json.dumps(record, ensure_ascii=False, indent=1))
print(json.dumps({k: record[k] for k in ("seed", "frame_size", "n_sampled")}, ensure_ascii=False))
for i in record["sampled_ids"]:
    print(i)
