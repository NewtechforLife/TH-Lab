[English](README.md) | 한국어

# 2026-12 — 다중 에이전트 알고리즘 담합: 시뮬레이션과 정렬 개입

**연구 질문(한 문장)**: 자기 이익만 보상받는 독립 학습 에이전트들이 반복 로짓 베르트랑 과점에서 암묵적 담합을 학습하는가, 그리고 어떤 정렬 개입(소비자 후생 페널티, 탐색 하한, 확률적 감사·과징금, 에이전트 수·이질성, 학습 파라미터)이 실제로 담합을 무너뜨리는가?

- 논문 PDF: [multi-agent-collusion.pdf, 17쪽](https://newtechforlife.github.io/TH-Lab-Pickle/assets/multi-agent-collusion.pdf) ·
  랜딩 페이지: [papers/multi-agent-collusion.html](https://newtechforlife.github.io/TH-Lab-Pickle/papers/multi-agent-collusion.html)
- 패키지(이 폴더와 같은 내용): `multi_agent_collusion_package.zip`
- 저자: TechforHuman (@NewtechforLife) · Independent Researcher · 2026-12-16

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `latex/main.pdf` · `latex/main.tex` | 영문 논문(17쪽), LaTeX 원본, 매크로, 생성 표 11개 |
| `manuscript_kr.md` | 논문의 국문 요약 |
| `src/game.py` | 반복 로짓 베르트랑 과점(N=2–4)과 공유자원 대조 게임, 내시/협력 고정점, 소비자 후생, 반사실 보수 |
| `src/simulation.py` | 벡터화 시뮬레이터: 표 기반 Q-learning(Calvano et al. 2020), UCB1, EXP3, regret matching, 혼합 아키텍처, 개입(CS 페널티·탐색 하한·감사+과징금), 이탈-보복 충격반응(DIR) |
| `src/theory.py` | 균형 벤치마크, 균일 랜덤 플레이 Δ_rand, 페널티 균형, 격자 모서리 λ |
| `src/experiments.py` | 조건 레지스트리(91개 조건, 고유 실행 87개), 재개 가능한 병렬 실행기, 부트스트랩 CI 병합 |
| `src/build_tables.py` | `latex/macros.tex`(매크로 134개), 생성 표 11개, `results/macro_claims.json` 생성 |
| `src/make_figures.py` | 그림 1–5 생성(`latex/figures/*.pdf`, `figures/*.png`) |
| `src/check_numbers.py` | 수치 감사(재생성·JSON claim·PDF 텍스트 추출·매크로-숫자 오타 검사) |
| `tests/test_collusion.py` | pytest 38개(균형, 벨만 갱신, 지수 범위, DIR, 개입, 결정성, 결과 무결성) |
| `results/collusion_results.json` | 병합 결과(이론·조건 91개·DIR) |
| `results/parts/*.json` | 고유 실행별 원시 결과 87개 |
| `results/macro_claims.json` | 수치 감사가 쓰는 매크로 ↔ 결과 JSON 매핑 |
| `figures/fig1..fig5 (*.png)` | 육안 확인용 그림 PNG |
| `latex/figures`, `latex/tables` | 그림 PDF와 생성 표 11개 |
| `references.bib` | 검증된 서지(`latex/refs.bib`와 동일) |
| `multi_agent_collusion_package.zip` | 전체 패키지(125개 파일, 이 폴더의 패키지 파일과 바이트 단위 일치) |

## 검증 상태 (2026-12-16 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 시뮬레이션 결과(표 기반 Q-learning·UCB1·EXP3·regret matching, 로짓·공유자원 게임) | **실측** | 조건 91개(고유 실행 87개) × 시드 30개 × 800,000기 = 47억 5,200만 에이전트-기 스텝, CPU 실행; 병합 결과와 part 파일 공개 |
| 단위·통합 테스트 | **통과** | `pytest -q tests/test_collusion.py` → 38 passed |
| 수치 감사 | **통과, 0불일치** | `python3 src/check_numbers.py --json`: 매크로 134개, 표 11개 재생성 일치, JSON claim 134/134, 17쪽 PDF 텍스트에서 매크로 134/134 확인 |
| 결정성 재현 | **실측** | 독립 검증자가 저장된 시드 30개로 5개 조건을 재실행: 최대 절대차 0.0, 병합 JSON 바이트 단위 동일(SHA-256 `439dc41f…6385389`) |
| 제3자 적대적 독립 검증 | **수행, 결함 수정 완료** | 격리 사본 감사 점수 8.0/10(치명 0, 중대 3, 경미 3). 배포 전 6건 모두 수정: arXiv 저자 4건, 내부 절대경로 2건, 대조 게임 지표 명칭·방향, 민감도 셀 개수, DIR 정의 서술, 0.63pt Overfull hbox |
| LLM 가격 에이전트 | **미실행(범위 밖)** | 에이전트는 표 기반·밴딧 학습자이며 LLM API를 호출하지 않음 |
| N≥3 전체 이력 상태 | **미실행** | N=2는 정확한 직전 가격 프로파일, N≥3은 (자신의 직전 행동, 경쟁자 평균 가격) 압축 상태 K² |
| 실제 시장·물리 로봇·현장 데이터 | **미실행** | 정형화된 시뮬레이션만 수행 |

이 표의 원칙은 "실행한 것과 설계만 한 것을 같은 문장에 섞지 않는다"입니다.

## 재현 (이 폴더에서)

```bash
# 1. 테스트 (약 5초)
python3 -m pytest -q tests/test_collusion.py

# 2. 실험 (4 CPU 코어에서 약 30–40분; 조건별 JSON을 즉시 저장해 재개 가능)
python3 src/experiments.py --list
python3 src/experiments.py --group algo        --workers 4
python3 src/experiments.py --group cs_penalty  --workers 4
python3 src/experiments.py --group floor       --workers 4
python3 src/experiments.py --group audit       --workers 4
python3 src/experiments.py --group sensitivity --workers 4
python3 src/experiments.py --merge

# 3. 표·그림·LaTeX·감사
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex          # Tectonic 엔진, 이식 가능한 명령
python3 src/check_numbers.py                # -> VERDICT: PASS (0 mismatches)
```

실험은 결정적입니다. 모든 조건이 같은 난수 스트림(`seed = 20261216`, 시드 30개 동시 진행)을 쓰며,
저장된 part 파일을 다시 실행해 같은 수치를 재현할 수 있습니다. 조건당 실행 시간은 Q-learning이
한 코어에서 약 70초, 감사 격자의 `p=0.4` 및 Q+RM·regret-matching 조건은 최대 약 160초입니다.

## 핵심 수치 (기준선: 로짓 베르트랑, N=2, Q-learning)

| 양 | 값 |
|---|---|
| 담합 지수 Δ (95% CI) | 0.847 [0.806, 0.884] |
| 균일 랜덤 플레이 기준 Δ_rand | 0.497 |
| 소비자 후생 유지율 | 0.263 |
| 처벌 비율 / 처벌 깊이 | 100% / 0.942 |
| 담합 수준 복귀 | 5.87기 (시드 97%) |
| 이탈 억제(할인 순이득 < 0) | 90% |
| 사후 상태 커버리지 | 100% |
| CS 페널티 λ=0.25 → Δ / CS 유지율 | 0.281 / 0.753 |
| 탐색 하한 최소점 → Δ (ε_floor) | 0.319 (0.20) |
| 감사 붕괴 경계 pF | 0.8 (근시 벤치마크 1.0) |
| (α,γ) 격자 양수 칸 / 범위 | 25/25, 0.155–0.922 |
| 대조 게임(공유자원), Q-learning N=2 → Δ | 0.858 (내시 기준 정규화 지수 0.142 = 1−Δ) |

## 알려진 한계 (논문 §7)

1. **표 기반·밴딧 학습자이지 LLM 에이전트가 아님** — 프롬프트 수준 정렬과 LLM 가격 에이전트는 검증하지 않음.
2. **정형화된 수요** — 단일 분화 모수 μ, 대칭 기업, 비용·수요 불확실성·용량 제약·소비자 동태 없음.
3. **N≥3 상태 압축** — Q-learning의 N에 따른 급감(N=3 0.308, N=4 0.107)은 K² 상태 압축과 고정 지평의 산물일 수 있으며, "기업 수가 늘면 담합이 어렵다"는 의미가 아님.
4. **고정 지평, 조기 종료 없음** — 800,000기; (α,γ) 격자의 일부 느린 칸은 미수렴 가능.
5. **Δ의 비영 랜덤 기준** — Δ_rand = 0.497이므로 중간값 Δ만으로는 전략적 담합의 증거가 아님. DIR을 함께 읽되, 상태 없는 학습자(UCB1)에는 DIR이 적용되지 않음.
6. **단일 난수 스트림·30 시드·단일 모수 세트** — 공통 난수로 비교 잡음은 줄였으나 부트스트랩 CI가 독립 스트림보다 좁을 수 있음.
7. **통신·자진신고(leniency)·전략적 알고리즘 선택 없음.**

## AI 활용 공시

이 연구는 저자의 지시 아래 LLM 에이전트의 보조로 수행되었습니다(모형 정식화, 시뮬레이터·학습 알고리즘 구현, 실험 설계·실행, 통계, 그림, 표, 원고 초안, 수치 검증). 논문의 모든 수치는 공개된 결과 파일에서 생성 스크립트가 방출하며 수치 감사가 검증했고, 이론적 주장은 단위 테스트로 시뮬레이터와 대조했습니다. 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을 집니다.
