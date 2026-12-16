"""재추출 변경 이력 생성: sources/pre_reextraction 백업 ↔ 현재 코딩 레코드 비교.

scripts/apply_reextraction.py 의 CHANGES(근거 포함)와 arXiv 메타(연도 규칙)를
근거 사전으로 쓰고, 실제 값 차이는 백업과 현재 파일을 비교해 뽑는다.
출력: sources/reextraction_changelog.json, sources/reextraction_changelog.md
"""
import json
from pathlib import Path

from apply_reextraction import CHANGES, META

BASE = Path(__file__).resolve().parents[1]

EVIDENCE = {}
for rid, fields in CHANGES.items():
    for f, (_after, ev) in fields.items():
        EVIDENCE[(rid, f)] = ev

ORDER = ["id", "model", "pub", "params_b", "backbone", "head", "chunk", "ep_per_task", "lib_tasks",
         "seeds", "max_steps", "preproc", "simver", "proprio", "wrist", "ft",
         "spatial", "object", "goal", "long", "avg", "simpler", "calvin", "calvin_metric", "note", "table"]


def load(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def fmt(v):
    return "공란" if v is None else str(v)


def main():
    old = load(BASE / "sources" / "pre_reextraction" / "coding.jsonl")
    old.update(load(BASE / "sources" / "pre_reextraction" / "coding2.jsonl"))
    new = load(BASE / "coding.jsonl")
    new.update(load(BASE / "coding2.jsonl"))

    rows = []
    for rid, r in new.items():
        o = old[rid]
        for f in ORDER:
            if f in ("note", "table", "id", "model", "backbone", "calvin_metric"):
                continue
            a, b = o.get(f), r.get(f)
            if a == b:
                continue
            ev = EVIDENCE.get((rid, f))
            if ev is None and f == "pub":
                m = META[rid]
                ev = (f"arXiv {m['arxiv_id_version']} updated {m['updated_latest'][:10]} "
                      f"(v1 {m['published_v1'][:10]}); 프로토콜 4.1 '최신 버전 기준 게재 연·월'")
            rows.append({"id": rid, "model": r["model"], "field": f,
                         "before": a, "after": b, "evidence": ev or "(근거 미기록)"})

    rows.sort(key=lambda x: (ORDER.index(x["field"]), x["id"]))
    (BASE / "sources" / "reextraction_changelog.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1))

    L = []
    A = L.append
    A("# 72편 전수 재추출 변경 이력 (2026-12-16)\n")
    A("코딩 72편 전체를 원문(`sources/fulltext` 69편, 없으면 `sources/evidence` 3편)과 "
      "다시 대조한 결과다. 기계 점검은 `scripts/reextract_audit.py`(논문별 발췌는 "
      "`sources/reextract_review/`), 변경 반영은 `scripts/apply_reextraction.py`.\n")
    A("**사람 제2 코더가 아니라 AI 에이전트의 전수 재추출**이다. 블라인드 재코딩"
      "(`blind_recoding_report.md`)이 20편에서 찾은 누락 패턴을 72편 전체로 넓혀 확인했다.\n")
    from collections import Counter
    c = Counter(x["field"] for x in rows)
    A(f"변경 셀 **{len(rows)}개**, 영향 논문 **{len({x['id'] for x in rows})}편**.\n")
    A("| 필드 | 셀 수 |\n|---|---|")
    for f, n in sorted(c.items(), key=lambda kv: ORDER.index(kv[0])):
        A(f"| {f} | {n} |")
    A("")
    labels = {"pub": "출판 연·월", "chunk": "액션 청크", "proprio": "proprio", "wrist": "손목 카메라",
              "head": "액션 헤드", "spatial": "Spatial", "object": "Object", "goal": "Goal",
              "long": "Long", "avg": "인쇄 평균", "seeds": "시드", "ep_per_task": "태스크당 에피소드",
              "params_b": "파라미터"}
    for f in [k for k in ORDER if c.get(k)]:
        A(f"## {labels.get(f, f)}\n")
        A("| arXiv | 모델 | 이전 | 이후 | 근거 |\n|---|---|---|---|---|")
        for x in [r for r in rows if r["field"] == f]:
            ev = x["evidence"].replace("|", "\\|")
            A(f"| {x['id']} | {x['model'][:34]} | {fmt(x['before'])} | {fmt(x['after'])} | {ev} |")
        A("")
    (BASE / "sources" / "reextraction_changelog.md").write_text("\n".join(L) + "\n")
    print("rows", len(rows))
    print(c)


if __name__ == "__main__":
    main()
