[English](README.md) | 한국어

# 2026-12 — VLA 평가 재현성: 감사 · 이론 · 통제 실험

**질문 하나로 묶인 세 축**: *같은 체크포인트·같은 벤치마크인데 논문마다 LIBERO 성공률이 다른
이유는 무엇이고, 그 차이는 얼마나 큰가?*

| 축 | 폴더 | 방법 | 상태 |
|---|---|---|---|
| **R1** 문헌 감사 | [`r1-libero-meta-regression/`](r1-libero-meta-regression/) | PRISMA식 식별(2,692편) → 72편 항목 코딩 → 결측 진단·메타회귀·LMG 분해 | 실측 완료 (사람 이중 코딩 미실행) |
| **R3** 이론·시뮬레이션 | [`r3-chunk-latency/`](r3-chunk-latency/) | 닫힌 형태 한계 유도 + 1,053셀×20시드 CPU 실험 | 실측 완료 (학습 정책·물리엔진 미사용) |
| **Kit** 통제 실험 설계 | [`vla-controlled-repro-kit/`](vla-controlled-repro-kit/) | 18셀(7,900 에피소드), 요인 1개씩 바꾸는 짝지은 설계, Docker + CPU 테스트 | CPU 검증 완료 / GPU 미실행 |

논문 PDF: [R1 32쪽](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r1-libero-audit.pdf) ·
[R3 19쪽](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r3-chunk-latency.pdf)

---

## R1 — `r1-libero-meta-regression/`

LIBERO 결과를 보고한 arXiv 논문의 **보고 관행**을 감사하고, 프로토콜 요인과 모델 요인 중
무엇이 성공률 차이를 더 잘 설명하는지 메타회귀로 분해한 연구입니다.

주요 산출물:

| 파일 | 내용 |
|---|---|
| `paper/main.pdf` · `paper/main.tex` | 논문(NeurIPS D&B 스타일), 표·그림 소스 포함 |
| `vla_60plus_extraction.csv` | 72편 코딩 원자료(부록 A) |
| `meta_regression_results.json` · `.out` | 회귀·분산 분해·민감도 분석 전체 출력 |
| `prisma_protocol_and_screening.md` | 질의 문자열, 단계별 편수, 적격성, 이탈 기록 |
| `sources/prisma_final.json` · `sources/reextraction_changelog.md` | 최종 PRISMA 수치, 셀 단위 재추출 변경 이력 |
| `blind_recoding_report.md` · `blind_recoding_results.json` | AI 블라인드 재코딩(20편) 일치율·κ·불일치 원인 |
| `coding.jsonl` · `coding2.jsonl` | 블라인드 1차·2차 코딩 기록 |
| `scripts/` | 검색·식별·적격성·증거추출·코딩표 생성·회귀·PRISMA·블라인드 비교 스크립트 |
| `tests/test_meta_regression.py` | 분석 스크립트 단위 테스트 41개 |

재현:

```bash
cd studies/2026-12-vla-eval-control/r1-libero-meta-regression
python3 -m pytest tests -q                     # 분석 단위 테스트
python3 scripts/meta_regression.py             # 회귀·LMG 분해 재생성
python3 scripts/prisma_flow.py                 # PRISMA 최종 편수 검증
python3 scripts/blind_compare.py               # 블라인드 재코딩 일치율 재계산
```

네트워크가 필요한 단계(`arxiv_search.py`, `fetch_fulltext.py`)는 arXiv API를 호출하므로
결과가 시점에 따라 달라질 수 있습니다. 커밋된 JSON이 그 시점의 산출물입니다.

---

## R3 — `r3-chunk-latency/`

추론 지연이 있는 **행동 청킹** 실행에서 정체(starvation)·노후(staleness)·경계 저크의
닫힌 형태 한계를 유도하고, CPU 시뮬레이션으로 이론과 실측을 대조한 연구입니다.

| 파일 | 내용 |
|---|---|
| `paper/main.pdf` · `paper/main.tex` | 논문, LaTeX 표·매크로 포함 |
| `src/` | 이론(`theory.py`), 시뮬레이터(`sim_core.py`), 로봇팔(`arm_dynamics.py`), 실험·그림·표 생성, 수치 감사 |
| `tests/` | 47개 테스트 (이론·시뮬 일관성) |
| `results/r3_results.json` · `.csv` · `params.json` · `macro_claims.json` | 1,053셀×20시드 결과와 논문 수치 대조표 |
| `literature_params.csv` | 문헌에서 확인한 지연·청크 파라미터 |
| `manuscript_r3.md` | 원고 마크다운판 |

재현(단일 코어 약 160초):

```bash
cd studies/2026-12-vla-eval-control/r3-chunk-latency
python3 src/run_experiments.py      # 1,053 셀
python3 src/make_figures.py         # 그림 PDF + PNG
python3 src/build_tables.py         # LaTeX 표 + 매크로
python3 -m pytest tests -q          # 47 tests
python3 src/check_numbers.py        # 논문 수치 감사 (불일치 0이면 exit 0)
```

---

## Kit — `vla-controlled-repro-kit/`

같은 체크포인트(π0.5, OpenVLA-OFT, SmolVLA)를 두고 **프로토콜 요인 하나만** 바꿔 성공률이
몇 %p 움직이는지 분리 측정하는 설계입니다. 18셀 / 7,900 에피소드 / 약 46.8 GPU·h(추정).

- `configs/experiment_matrix.yaml` — 셀 정의(기준 S00에서 한 요인씩 변경)
- `src/reprokit/` — 매트릭스 로더, 러너, 통계, 카드 생성, 지문(fingerprint)
- `src/eval_libero_controlled.py`, `src/analyze_causal_effects.py` — 1-command 실행·분석
- `tests/` — CPU에서 69개 테스트
- `Dockerfile`, `docker-compose.yml`, `Makefile` — GPU 서버 실행 환경
- `schema/` — 에피소드 로그 스키마, Reproducibility Card v1.1
- `MANIFEST.json` — 배포 zip의 31개 파일 SHA-256
- `vla_controlled_repro_kit.zip` — 사이트에서 내려받는 것과 같은 패키지

```bash
cd studies/2026-12-vla-eval-control/vla-controlled-repro-kit
python3 -m pytest -q tests                    # CPU에서 69개
python3 src/eval_libero_controlled.py --grid core --dry-run
python3 src/eval_libero_controlled.py --grid smoke --backend mock --out runs/smoke
```

⚠️ **Docker 빌드와 GPU 실측은 아직 하지 않았습니다.** 46.8 GPU·h는 비용 모델에 의한 추정치이고,
`src/`의 평가 경로는 실제 체크포인트와 MuJoCo LIBERO 없이 실행되지 않습니다.
`tests/test_package_zip.py`는 `MANIFEST.json`과 zip 내용의 일치를 검사합니다.

---

## 이 폴더에 없는 것

- 서드파티 논문 전문·저장소 원문: 재배포 라이선스 문제로 커밋하지 않았습니다. `sources/`에는
  우리가 만든 산출물(PRISMA 수치, 변경 이력)만 있습니다.
- 원자료 코딩 시트의 대용량 원본 검색 결과(`search_all.json` 등): 필요하면 스크립트로 재생성합니다.
