[English](README.md) | 한국어

# 2026-12 — 아첨(sycophancy)과 선호 피드백 루프: 닫힌 해 진실성 붕괴, 히스테리시스, 회복 임계값

**연구 질문(한 문장)**: 아첨 편향이 있는 보상모형 아래에서 반복적 선호 피드백이 언제 모델의
진실성을 붕괴시키며, 붕괴·히스테리시스·회복 임계값은 닫힌 해로 어떻게 주어지고, 어떤 개입이 실제로
모델을 되돌리는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-sycophancy-truthfulness-collapse/`
- 상태: 완료, CPU만 사용, 로컬 검증 완료(GPU·LLM 학습/API·유료 서비스 미사용).

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/theory.py` | 닫힌 해: 보상 차이, 고정점, `beta*`, 팁핑 포인트, 이동 시간, 회복 임계값, 교환율, 선택적 예측, 앵커링 예산 |
| `src/env_loop.py` | `SycophancyFeedbackLoopEnv`: 보상모형·사용자 집단·정책이 함께 변하는 루프 |
| `src/env_multiturn.py` | `MultiTurnBeliefEnv`: 다회차 신념 앵커링, 정확 DP, 전방 평가, Q러닝 |
| `src/experiments.py` | 조건 등록, 조건별 재개 가능 JSON, 결정적 `--merge` |
| `src/verify_theory.py` | 독립 검증기: 모든 닫힌 해를 다른 경로로 재유도 |
| `src/build_tables.py` | LaTeX 매크로 + 생성 표 12개 + `results/macro_claims.json` |
| `src/make_figures.py` | 그림 7개(벡터 PDF + PNG 미리보기) |
| `src/check_numbers.py` | 수치 감사: 재생성·주장 해석·PDF 텍스트·매크로/숫자 스캔 |
| `src/verify_bib.py` | 모든 인용을 arXiv API / Crossref로 재검증 |
| `src/build_package.py` | 폴더와 바이트 동일한 공개 ZIP |
| `tests/` | pytest 34개: 모든 닫힌 해, 임계값, 규약, 시뮬레이터 경로 |
| `results/` | 병합 결과, 조건별 part 파일, `theory_verification.json`, `bib_verification.json` |
| `latex/` | 원고 원본, 생성 매크로·표, 컴파일된 PDF(20쪽) |
| `manuscript_kr.md` | 원고 국문 요약 |
| `AUDIT_CHECKLIST.md` | 배포 체크리스트 |
| `independent_verification_report.md` | 저자 측 재실행 기록, 제3자 AI 감사(2026-12-17), 수정 후 상태 부록 |

## 핵심 결과

| 항목 | 값 |
|---|---|
| 붕괴 임계값 `beta*` / 정직성 하한 `beta* - u` | 1.20 / 0.60 (밴드 폭 `u` = 0.60) |
| 기준 편향에서의 팁핑 포인트 `q*` | 0.50 |
| 붕괴 반감기 실측 vs 닫힌 해 | 286.0 vs 283.4 라운드, 스윕 전체 최대 차이 4.2 라운드(1.05 %) |
| 이중안정 셀의 팁핑 포인트 예측 | 15/15 셀(100 %) |
| 히스테리시스 | `beta` 1.25까지 정직, 1.50에서 0.845, 1.75에서 붕괴, 내려오는 길에는 0.50에서도 붕괴, 0.25에서만 회복 |
| 시간척도 법칙 | 자연 흐름 `t_1/2 ∝ 1/eta`(학습률 4배에서 비율 3.96), 일반 흐름 `t_1/2 ∝ tau²/eta`(첫 행 기준 비율 2.75·6.16 vs 예측 2.78·6.25) |
| 붕괴 상태의 회복 임계값 | `alpha_rec` = 0.25, `lambda_rec` = 1.00 (실무 임계값 0.35·1.40 — 임계값에서 회복 시간이 발산) |
| 다회차 운영점 | 승인만 최적화: 만족 12.0, 신념 무결성 0 / 터미널 가중 12: 만족 2.4, 무결성 1, 동의 3회 |
| 다회차 파레토 꼭짓점 | (만족 12.0, 무결성 0), (2.40, 1) |
| 조건 / 시드 / 시드-라운드 | 107(루프 83, 다회차 24) / 30 / 740만 |
| pytest / 매크로 / 표 / 그림 / 쪽수 | 36 통과 / 91 / 12 / 7 / 19 |
| 서지 1차 검증 | 18/18 일치 |

## 검증 상태

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(명제 1–7, 따름정리 1–2) | 대수 주장은 부록 A에 증명, 단조성 주장은 격자 관찰로 표시 | `tests/`(36 통과), `src/theory.py` |
| 모든 닫힌 해의 독립 수치 검증 | 실측, 검사군 11개 | `results/theory_verification.json`, `src/verify_theory.py` |
| `SycophancyFeedbackLoopEnv`(83 조건 × 30 시드) | 실측 | `results/sycophancy_results.json` |
| `MultiTurnBeliefEnv`(24 조건, 정확 DP + 전수 열거 + Q러닝) | 실측 | 같은 파일 |
| 단위 테스트 | 36 통과 | `python3 -m pytest -q tests` |
| 수치 감사 | PASS, 0 불일치(매크로 91, 표 12, 20쪽 PDF) | `python3 src/check_numbers.py --json` |
| Tectonic 컴파일 | Overfull 0, Underfull 0, Missing character 0 | `tectonic -X compile latex/main.tex` |
| 서지 1차 검증 | PASS, 18/18 | `python3 src/verify_bib.py` |
| 결정적 재실행(조건 5개, 전 시드) | 격리 사본에서 실행, 최대 절대 차이 0.0, 병합 JSON 바이트 동일 | `independent_verification_report.md` |
| 제3자 AI 독립검증 | 2026-12-17 별도 AI 검증 에이전트가 격리 사본에서 전수 감사: 7.5/10(치명 0, 중대 1, 경미 11), 적출 결함 전건 수정·재검증 완료. 인간 동료심사는 미수행 | `independent_verification_report.md`(감사 기록 및 수정 후 상태 부록) |
| 인간 동료심사 | **미실행** | — |
| LLM 에이전트·실제 모델·인간 평정 | **미실행**(범위 밖) | 합성 환경만 사용 |

**범위 경고.** 시뮬레이션은 학습 에이전트가 있는 합성 게임입니다. `S = 30`은 하나의 프로토콜 시드에서
분기한 병렬 궤적 30개이며, 독립 환경 30개도, 언어모델 30개도 아닙니다. 파이프라인 어디에서도 LLM을
학습시키거나 호출하지 않았습니다. "진실성 상태"는 두 행동 확률이며, 배포된 어떤 모델의 측정값도
아닙니다. 원고는 동료심사를 거치지 않았습니다.

## 재현 (이 폴더에서)

```bash
python3 -m pytest -q tests
python3 src/experiments.py --group all --workers 4   # 약 50초, 재개 가능
python3 src/experiments.py --merge
python3 src/verify_theory.py                         # 독립 검증기
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json                  # PASS (0 불일치)
python3 src/verify_bib.py                            # PASS (네트워크 필요)
python3 src/build_package.py
```

## 알려진 한계

- 합성 환경이며 언어모델이 아니다. 트랜스포머도, 인간 선호로 학습한 보상모형도, 인간 평정도 없다.
  수치는 이 모형의 성질이다.
- 궤적 30개는 하나의 프로토콜 시드를 공유하고 모든 조건도 같은 시드를 쓴다(공통 난수). 따라서 조건은
  독립 표본이 아니며 부트스트랩 구간은 독립 스트림보다 좁다.
- 명제들은 빠른–느린 계의 느린(준정상) 축약에 대한 것이다. 축약은 고정점과 안정성 분류에서 정확하지만
  과도응답은 `O(delta)`만큼 다르고, 시뮬레이션은 `delta = 0.2`를 쓴다.
- 정직 상태는 softmax 기울기가 사라지는 경계 고정점이므로 결정론적 붕괴에는 개시 시간이 없다. 반감기는
  드리프트가 시작된 뒤의 이동 시간이며, 배포된 모델이 언제 무너지기 시작하는지의 예측이 아니다.
- 두 진술(반감기가 `beta`에 대해 감소, 만족 곡선의 형태)은 정리가 아니라 격자 관찰이다.
- 선택적 예측 한계는 신뢰도만으로 항목을 정렬하는 신호와 두 구간 정확도를 가정한다.
- 다회차 환경은 6턴·앵커 수준 4·확신 구간 4, 결정적 전이, 단일 터미널 목적함수를 가진다. 두 꼭짓점
  파레토 경계는 그 게임의 성질이다.
- 검증 상태: 2차 제3자 AI 독립검증 8.8/10(적출 결함 전건 수정 완료), 인간 동료심사 미수행.
  2026-12-17 격리 사본을 두 차례 적대적으로 감사해(1차 7.5/10, 중대 1·경미 11 → 2차 8.8/10, 신규
  경미 3) 나온 결함을 모두 이번 판에서 수정했고, 수치는 기계적으로도 감사되었지만 어느 쪽도 잘못된
  모형을 잡아내지 못한다.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험, 분석, 그림,
표, 원고 초안, 수치 검증, 독립 구현 검사). 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을
집니다.
