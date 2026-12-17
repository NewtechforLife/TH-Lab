[English](README.md) | 한국어

# 2026-12 — 스스로를 먹는 두 개의 고리: 합성 데이터 재학습과 무검증 자기수정의 붕괴 동역학

**연구 질문(한 문장)**: 자기 출력으로 다시 학습하는 모델과, 검증할 수 없는 자기 평가자 아래에서
자기 자신을 수정하는 모델은 언제 붕괴하며, 실제 데이터 혼합 비율·검증 비율·평가자 정밀도에 대한
어떤 닫힌 해 조건이 그것을 막는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-recursive-self-modification-collapse/`
- 상태: 2026-12-17 정적 사이트 Study 9로 게시(`docs/papers/recursive-self-modification-collapse.html`,
  `docs/assets/`의 PDF·패키지, 허브·사이트맵·사이트 검증기 갱신)하고 `NewtechforLife/TH-Lab-Pickle`
  `main`에 푸시한 2차 수정판. 1차 독립검증 보고서(`independent_verification_report.md`)가 적출한
  중대 3건·경미 13건·문서 간 모순 6건을 모두 반영하고 전 게이트를 다시 실행했다.

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/theory.py` | 닫힌 해: 분산 재귀, 비편향 계보, 누적 상한, 검증 게이트, 절단 정규 드리프트 대수, 천장과 지평 |
| `src/env_data.py` | `RecursiveDataCollapseEnv` — 합성·실제 혼합 배치로 세대별 재학습(교체·비편향·평균 자유·누적·유입·2단 검출 감사 게이트) |
| `src/env_selfmod.py` | `SelfModifyingAlignmentEnv` — 불완전 평가자 아래 순차 자기수정(고정 문턱 에이전트·오라클·UCB 밴딧) |
| `src/experiments.py` | 111개 조건 실행(조건별 재개 가능한 part JSON) 및 병합 |
| `src/verify_theory.py` | 독립 수치 검증기(구적법·카이제곱 적분·독자 재귀·몬테카를로) 21개 그룹 |
| `src/formula_claims.py` | 원고에 손으로 쓴 16개 수식의 문장 수준 검증 |
| `src/build_tables.py` | `latex/macros.tex`, 표 17개, 매크로-주장 맵 생성 |
| `src/check_numbers.py` | 수치 감사(재생성·주장 해석·PDF 텍스트·제어어 오타·수식 주장·본문 숫자) |
| `src/make_figures.py` | 그림 5개(`figures/`, `latex/figures/`) |
| `src/verify_bib.py` | arXiv API·Crossref 1차 대조(24개 항목, 전부 본문 인용) |
| `src/build_package.py` | 공개 ZIP 생성 |
| `tests/test_recursive_collapse.py` | pytest 54개 |
| `latex/main.tex`, `latex/main.pdf` | 영문 원고(21쪽), `latex/refs.bib` |
| `manuscript_kr.md` | 국문 요약(1. 연구주제 / 2. 연구목적 / 3. 결론) |
| `results/recursive_collapse_results.json` | 병합 결과(111개 조건) + `results/parts/*.json` |
| `results/theory_verification.json`, `results/bib_verification.json` | 검증기·서지 보고서 |
| `figures/fig1_collapse.png` … `fig5_gate.png` | 그림 미리보기 |
| `recursive_self_modification_package.zip` | 재현 패키지 |
| `independent_verification_report.md` | 이번 수정판이 답하는 제3자 적대적 독립검증 보고서 |

## 핵심 결과

| 결과 | 값 |
|---|---|
| 데이터 고리, 정확한 재귀(명제 1) | `E[v_{t+1}] = (1-1/m)[(1-p)v_t + p sigma^2]`; 기준값에서 `lambda = 0.7920`, 바닥 `v*/sigma^2 = 0.9519`, 분산 반감기 2.97세대; 평균은 `1-p`, 분산은 `(1-1/m)(1-p)`로 수축 |
| 손실 임계(따름정리 1) | `p_min = (1-eps)/((m-1)eps)` = 0.1919(`eps = 0.05`); `eps <= 1/m`이면 실현 불가 |
| 비편향 계보(명제 2) | 세대 인자 `W = chi^2_{m-1}/(m-1)`: 평균 분산은 마팅게일(`E[s_t^2] = s_0^2`)인데 기하평균 경로는 세대당 `delta = 0.0101`로 붕괴(반감기 68.4), `Var[s_t^2] = (1+2/(m-1))^t - 1`은 발산; 편향 추정량의 중앙값은 두 배 빠르게(`delta_b = 0.0202`, 반감기 34.3) |
| 모양·꼬리(명제 3) | 합성 1세대면 어떤 대상이든 왜도 0·첨도 3으로 초기화(실측 2.974–3.007); 분위수 반감기는 분산의 2배(5.94 대 2.97); 표준화 `t_5` 대상에서 `p = 0.30`일 때 모델이 남기는 99.9% 꼬리 질량은 1.22e-06 |
| 누적(명제 4) | 분산이 명시적 무한곱 상한 0.9950(곱) 대 0.9950(재귀)로 수렴, 실측 0.9909, 로그-로그 기울기 −0.0014; 풀의 실제 데이터 비중은 `1/t`; 상수 실제 유입이면 `sigma^2`을 정확히 회복(실측 0.9996) |
| 데이터 고리 게이트(명제 5) | `p = 0.05`에서 `p_eff = p + (1-p) v kappa_det`; 필요한 감사율 `v* = 0.1494`(완전 검출), 0.2988(절반 검출); 절반 검출기는 실제로 시뮬레이션되어 `p_eff = 0.2875`에서 예측 0.9661 대 실측 0.9612(완전 검출기는 `v=1/2`, `p_eff = 0.525`에서 0.9797) |
| 드리프트 대수(보조정리 1, 명제 6) | `E[Delta 1{Y>tau}] = delta(1-Phi(beta)) + rho s phi(beta)`(밀스 비 없음); 정상 문턱 `beta* = -delta/(rho s)`; 스트림과 평가자의 부호가 어긋날 때 단 하나의 교차점 `tau_c`; 네 가지 부호 영역 |
| 천장(명제 7) | 총 자기개선 `A(inf) = G(delta_0)/kappa + g(delta_0)/2` = 4.245 + 0.292 = **4.537**(정확 무한합 4.540), 27.3회차에 정점 6.565, `A(40) = 6.141`; 포획된 평가자는 평균 경로에서 8회차에 여유 `L_0`를 잃음(계보 평균 8.25) |
| 감사·정밀도(명제 8) | `v* = 0.1258`이면 포획 드리프트가 0; 평균 경로 지평은 `v=1/4`에서 15회차, `v=1/2`에서 25회차; 천장의 선두항은 `1/(1-v)`로 증가(감사자가 자기평가자와 같은 매개변수일 때 정확히) |
| 근시 격차(명제 9) | 드리프트 최적 문턱 `tau = -0.5`의 천장 0.300(대칭 기준값에서 그 적분항은 정확히 0.000), 천장 최적 문턱 `tau = 0.583`의 천장 5.931; `sigma = 2`이면 드리프트 최적 천장이 −65.503 |
| 닫힌 해 대 시뮬레이션 | 40개 드리프트 셀에서 최대 \|드리프트 − g\| 0.0177; 최종 누적 변화 최대 절대 편차 0.432(시드 분포 안); 분산 경로 최대 편차 0.0534(p 격자), 0.0475(게이트) |
| 독립 수치 검증기 | 21/21 그룹 통과(`s != 1`에서의 `G` 포함) |
| 수치 감사 | PASS, 불일치 0(매크로 201개, 표 17개, 21쪽 PDF, 수식 불일치 0, 본문 미감사 숫자 0) |
| 서지 | 24/24 arXiv API·Crossref 대조, 24개 전부 본문 인용 |
| pytest | 54 통과 |

## 검증 상태(2026-12-17 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(보조정리 1, 명제 1–9) | 실측/증명(부록 증명 + 독립 수치 검증기) | `python3 src/verify_theory.py` → 21/21 |
| `RecursiveDataCollapseEnv` | 실측: 40개 조건 × 100–400 시드 | `results/recursive_collapse_results.json` |
| `SelfModifyingAlignmentEnv` | 실측: 71개 조건 × 400 시드(밴딧 2개 조건은 학습자 8 × 에피소드 30,000) | `results/recursive_collapse_results.json` |
| 단위 테스트 | 54 통과 | `python3 -m pytest -q tests` |
| 수치 감사 | PASS, 불일치 0 | `python3 src/check_numbers.py --json` |
| 서지 | 24/24 일치 | `python3 src/verify_bib.py` |
| 제3자 적대적 독립 감사 | **실행**(2026-12-17, 격리 사본); 적출 결함 중대 3·경미 13건을 이번 2차 수정판에 반영 | `independent_verification_report.md` |
| 인간 동료심사 | **미실행** | — |
| LLM 에이전트·실제 보상 모델·GPU | **미실행**(합성 CPU 모형만) | — |

표의 원칙: 실행한 것과 설계만 한 것을 같은 문장에 섞지 않으며 **실측 / 미실행 / 추정**을
구분합니다.

## 재현(이 폴더에서)

```bash
python3 src/experiments.py            # 111개 조건(약 30초)
python3 src/verify_theory.py          # 독립 수치 검증기 21/21 -> PASS
python3 -m pytest -q tests            # 54 통과
python3 src/build_tables.py           # 매크로 + 표 17개
python3 src/make_figures.py           # 그림 5개
tectonic -X compile latex/main.tex    # 21쪽 PDF, 경고 0
python3 src/check_numbers.py --json   # PASS(불일치 0)
python3 src/verify_bib.py             # 24/24
python3 src/build_package.py          # 공개 ZIP
```

## 알려진 한계

- 언어 모델을 학습하지 않았고 실제 보상 모델도 측정하지 않았다. 이론은 가정 1–4의 사상에 대한
  진술이며, 시뮬레이터는 그 사상을 구현한다.
- 데이터 고리 결과는 위치–척도 모형족에 대해 정확하다. 모양을 표현할 수 있는 모형은 명제 3을
  바꾸지만, 2차 모멘트만 쓰는 명제 1·2·4는 바꾸지 않는다.
- 편집 스트림의 침식은 선형·결정론적이다(가정 4). 확률적이거나 상태 의존적인 침식은 드리프트
  대수는 유지하되 천장을 확률보행 문제로 바꾼다.
- 한 회차 안의 제안 분포는 침식 항 외에는 이전 회차의 채택 결과에 의존하지 않는다.
- 명제 9의 근시 결과는 고정 문턱에 대한 진술이다. 스트림이 침식되면 문턱을 낮추는 재최적화
  에이전트는 모형 밖이다. 칼날 같은 성질(적분항이 0으로 상쇄되는 것)은 대칭 기준값 `s = sigma`
  에서만 성립하고, 그 밖에서는 적분항이 0이 아니다.
- 패키지 안의 독립 검증기는 이론을 쓴 같은 에이전트가 작성했다. 대수는 공유하지 않지만 외부
  심사자는 아니다. 2026-12-17의 적대적 감사는 별도 에이전트가 격리 사본에서 수행했으나, 인간
  동료심사는 수행되지 않았다.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험, 분석,
그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을 집니다.
