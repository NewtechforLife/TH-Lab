[English](README.md) | 한국어

# 2026-12 — AI 통제 프로토콜의 파레토 프런티어: 고의적 태업 방어의 닫힌 해와 이중 CPU 시뮬레이션

**연구 질문(한 문장)**: 강한 미신뢰 모델이 태업할 수 있는 배포에서 약한 신뢰 감시자와 제한된 감사 예산이 방어할 때, AI 통제 프로토콜들(신뢰 감시, 신뢰 위임, 신뢰 편집, 재샘플링, 혼합, 지연·집중 감사)은 어떤 닫힌 해의 안전성–유용성–감사비용 프런티어를 달성하며 언제 서로를 지배하는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-ai-control-protocol-pareto/`
- 상태: 2026-12-17 공개(TH-Lab 사이트 8번째 연구, `NewtechforLife/TH-Lab-Pickle` `main`, GitHub Pages)

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/theory.py` | 닫힌 해 이론: 거듭제곱 ROC, 프로토콜 결과, 프런티어, 우세 전환, 그림자 가격 최적해, 정확 DP |
| `src/env_control.py` | `ControlProtocolGameEnv` — 단일 과제 몬테카를로 제어 게임 |
| `src/env_sequential.py` | `SequentialDeploymentControlEnv` — M단계 경성 예산 게임, 적응적 Red, 블록 집중 감사, 표 형식 Q-학습 |
| `src/experiments.py` | 374개 조건 실행(조건당 재개 가능한 part JSON)과 병합 |
| `src/verify_theory.py` | 독립 수치 검증기(구적법·최적화·정책 전수 열거) |
| `src/formula_claims.py` | `latex/main.tex`의 모든 전시 수식 진술 단위 검사 |
| `src/build_tables.py` | `latex/macros.tex`, 표 17개, 매크로 청구 맵 생성 |
| `src/check_numbers.py` | 수치 감사: 재생성·청구 해석·PDF 텍스트·제어어 타이포·수식 청구·산문 숫자(범위: `main.tex` 본문 산문의 수식 밖 숫자) |
| `src/make_figures.py` | 그림 7개(`figures/`, `latex/figures/` 사본) |
| `src/verify_bib.py` | 참고문헌 arXiv API/Crossref 대조 |
| `src/build_package.py` | 공개 패키지 ZIP 생성 |
| `tests/test_ai_control.py` | pytest 69개(전체 71개, `tests/test_skeleton.py` 포함) |
| `latex/main.tex`, `latex/main.pdf` | 원고(22쪽), `latex/refs.bib` |
| `manuscript_kr.md` | 국문 요약(1. 연구주제 / 2. 연구목적 / 3. 결론) |
| `results/ai_control_results.json` | 병합 결과(조건 374개) + `results/parts/*.json` |
| `results/theory_verification.json`, `results/bib_verification.json` | 검증기·문헌 보고 |
| `figures/fig1_frontier.png` … `fig7_learn.png` | 그림 미리보기 |
| `ai_control_protocol_pareto_package.zip` | 공개 재현 패키지 |
| `AUDIT_CHECKLIST.md` | 배포 체크리스트 |

## 핵심 결과

| 결과 | 값 |
|---|---|
| 프로토콜 공식(명제 1) | TM `S=min(a,t), U=1`; DTT `S=t, U=1-(1-r)f`; TE `S=et, U=1-δf`; RS `S=t^K, U=1-(1-r)f^K`; HYB `S=t, U=1-(1-r)max(0,f-a)`; DCA `S=ρ·min(1,κa), U=1`; 모든 프로토콜에서 Red 최적은 전작업 공격 |
| 감사 예산 상한(명제 2) | `S_TM = min(a,t)`; 예산 희석형 `q(x)=min(1,a/D(x))`는 구속 구간에서 볼록해 최댓값이 `x=1` |
| 우세(명제 3–4) | HYB는 TM·DTT를 약하게 지배; RS는 `K≥2, α>1`에서 DTT를 모든 안전 수준에서 엄격히 지배; TE vs DTT는 `δ ≤ (1-r)f(e)`이면 TE, `δ ≥ e(1-r)`이면 DTT, 중간은 단일 교차(`e=0.5, δ=0.1, α=3`에서 `S*=0.4537`); DCA는 `κa ≤ 1`에서 `ρκ ≥ 1`이면 TM을(`κa ≥ 1`에서는 `ρ ≥ min(a,t)`), `ρκ > g(a)/a`이면 HYB의 무비용 구간을 이김 |
| 그림자 가격(명제 5–8) | `f*_DTT = 1-((1-r)/(αλ))^{1/(α-1)}`, `f*_TE = 1-(δ/(eαλ))^{1/(α-1)}`, `f*_HYB = max(a, f*_DTT)`, `a* = 1-(μ/(λα))^{1/(α-1)} = 0.6349`; 고정 예산 껍데기 전환 λ = 0.0883, 11.8470 (HYB→RS→HYB, DCA는 껍데기에 오르지 않음; 같은 예산에서 DCA의 `S=0.1500` < HYB 무비용 `S=g(a)=0.271`); 예산 최적화 껍데기 우승자는 (λ,μ)=(0.50,0.20)에서 RS(값 1.3581) |
| 순차 배포(명제 9–10) | `V(n,b) = n - E[min(b, X_n)]`, `X_n ~ Bin(n,t)`; 모든 상태에서 전작업 공격이 최적; 블록 집중 감사는 이항 격차 회수(안전성 이득 0.0347, t=0.25, a=0.25); 지연 전환 조건 `ρκ ≷ 1` |
| 닫힌 해 vs 시뮬레이션 최대 오차 | 임계값 스위프 0.0011, 예산 0.0015, 재샘플링 0.0010, 편집 0.0011, DCA 0.0027, 공격 스위프 0.0012 |
| 독립 수치 검증기 | 14/14 검사군 통과, 최대 수치 격차 1.0e-07 |
| 수치 감사 | PASS, 불일치 0 (매크로 137개, 표 17개, 22쪽 PDF, 수식 불일치 0, 산문 숫자 미감사 0 — 범위는 `main.tex` 본문 산문이며, 수식 안의 숫자와 생성 표는 결과 JSON 재생성으로 감사) |
| 참고문헌 | 18/18 arXiv API·Crossref 대조 |
| pytest | 71 passed |

## 제3자 감사 후 수정 (2026-12-17)

독립 검증 에이전트가 `independent_verification_report.md`(수정 전 7.7/10)로 중대 3건·경미 12건을 적출했고, 이번 작업에서 전건을 수정했습니다. 이어 수정본에 대한 2차 독립 재감사가 9.4/10을 주고 신규 경미 14건(N-1~N-14, 보고서 §10.6)을 더 적출했으며, 이번 판에서 14건을 모두 닫았습니다.

| 번호 | 결함 | 수정 |
|---|---|---|
| N-1 | 두 README의 한계 문장이 “제3자 에이전트 감사는 수행하지 않았다”고 남아 검증 표와 모순 | 1차·2차 두 차례 감사(7.7/10 → 9.4/10)를 수행했고 빠진 것은 인간 동료 검토뿐이라고 수정 |
| N-2 | 두 README의 D-1 행이 “그림 4(b)”를 지목(실제 수정 대상은 그림 5(b)) | 두 README 모두 정정 |
| N-3 | `README.ko.md` 재현 블록에 `build_package.py`가 두 줄 중복 | 중복 줄 삭제 |
| N-4 | `manuscript_kr.md` §2가 “13개 검사군”, §3·검증기는 14개 | 14개로 정정 |
| N-5 | `knowledge/RESEARCH_INDEX.json` S8 `method`·`validation`에 73 매크로·24 수식 청구·54 테스트·“no third-party AI audit”가 남고 `not_run`에 “human peer review” 중복 | 137 매크로·27 수식 청구·71 테스트·감사 2회 수행으로 갱신, 중복 제거 |
| N-6 | `AUDIT_CHECKLIST.md`가 교훈 L-48까지·다음 id L-49로 적었으나 실제 파일은 L-41~L-50, 다음 L-51 | 정정 |
| N-7 | `knowledge/LESSONS_LEARNED.md` L-42가 검증 산포도를 “Figure 7”로 지칭(실제 그림 2) | 정정 |
| N-8 | `Params.mu` 기본값 0.30과 논문 기준 μ=0.20의 불일치, `build_tables.py` 주석은 반대로 기재 | 기본값을 논문 기준 0.20으로 바꾸고 주석 명시(파이프라인은 계속 명시적으로 대입) |
| N-9 | §8의 “`1-(1-S)^{1/α}`가 `K^{1-1/α}`배로 줄어든다”는 서술이 거짓(1로 수렴) | 정확한 서술로 교체: 재샘플링의 잔여 격차 `(1-S^{1/K})^{1/α}`가 위임의 `(1-S)^{1/α}`보다 `K^{-1/α}`배 작다 |
| N-10 | 부록 명제 3(ii) 증명 끝에 존재하지 않는 “인쇄본 귀납”을 가리키는 교정 메모 문장 | 메모 문장 삭제, 증명은 부등식이라는 사실로 끝맺음 |
| N-11 | 그림 5(b)의 “W−1 (zoom)” 제목이 범례와 겹치고, λ₂ 부근에서 HYB·RS 곡선이 겹쳐 전환이 보이지 않음 | 두 삽입 그림 위치 조정, 전환 가격 값 표시, `W_HYB − W_RS` 차이 곡선 삽입으로 영점 교차(=λ₂)를 드러냄 |
| N-12 | 그림 2(a)의 `max|Δ| = 0.0078`(공격 스위프 x=0.1)이 그룹별 오차보다 큰 이유 설명 부재 | 캡션에 “공격된 10분의 1 표본만의 평균이라 잡음이 √10배, 부트스트랩 구간이 닫힌 해를 포함”을 추가 |
| N-13 | 산문 숫자 검사가 `main.tex`만 스캔하는데 “0 unaudited prose numbers”에 범위 표기가 없음 | 검사기 docstring·JSON 보고·README·체크리스트·국문 요약에 범위 명시(표는 재생성으로 감사) |
| N-14 | 명제 4(i)의 `κa > 1` 분기(반례 `a=0.80, t=0.85, ρ=0.75, κ=2`)를 고정하는 테스트 없음 | `test_dca_vs_tm_threshold_above_one` 추가: 반례, `ρ = min(a,t)`의 동점, 격자에서의 필요충분조건까지 고정 |

| 번호 | 결함 | 수정 |
|---|---|---|
| D-1 | 명제 7(i) 껍데기: `f*_DTT < a`에서도 `W_DTT+(1-r)a`를 써 지지함수가 1.03(λ=0.04)이 되는 불가능한 값이 나왔고, DCA를 공통 예산 `a`가 아닌 모서리 `1/κ`로 평가해 `λ1=0.0400`, `λ2=0.6009`가 틀렸음 | `value_with_cost`가 `f*_DTT ≥ a`일 때만 DTT 분기를 쓰고 DCA는 `optimize_budget=True`가 아니면 `a`로 평가; 명제 5(ii)에 경우 구분(식 13) 명시; 껍데기는 HYB→RS→HYB, `λ1=0.0883`, `λ2=11.8470`, DCA는 껍데기에 없음(`S=0.1500` < `g(a)=0.271`); 매크로·그림 5(b)(`fig5_shadow.png`, 컴파일된 PDF에서는 그림 4)·명제 7(i)·README·국문 요약 갱신; `W ≤ 1+λ`·브루트포스 껍데기 회귀 테스트와 14번째 검증기 검사군 추가 |
| D-2 | 명제 4(i) "DCA가 같은 예산에서 `ρκ ≥ 1`이면 TM을 이긴다"가 `κa > 1`에서 거짓(감사 격자 반례 84건) | `κa ≤ 1`이면 `ρκ ≥ 1`, `κa ≥ 1`이면 `ρ ≥ min(a,t)`로 조건을 나누고 반례(`a=0.80`, `t=0.85`, `ρ=0.75`, `κ=2`)를 명시; 초록·§7(vi)·논의·결론·국문 요약 정합 |
| D-3 | 명제 3(ii) 부록 귀납의 부등호 방향 오류(명제 자체는 참) | `ψ(z)=1-(1-z)^{1/α}`의 곱셈 보조정리 `ψ(xy) ≥ ψ(x)ψ(y)`를 1변수 단조성 논증으로 증명하고 `K`에 대한 귀납으로 교체; 테스트·검증기에서 수치 재확인 |
| M-1~M-12 | 그림 5(b) HYB 곡선(D-1 파급), 그림 6(a) 블록 손해가 1단계에 찍힘, 그림 7(a) 캡션의 훈련 곡선/그리디 평가 혼동, 그림 3(a) DTT 가시성, 그림 2 패널 라벨, 명제 10(iii) 문장 깨짐, 국문 요약의 `e=0.75`/`e=0.5` 혼용과 본문 미인쇄 수치(0.1110/0.225/0.4537), `check_numbers.py` docstring의 다른 연구 이름·구조적으로 항상 참인 미사용 매크로 검사·산문 숫자 미감사, 초록 "10,000 tasks"의 순차 조건 미구분, 초록의 `κa ≤ 1` 누락, `tab_seq_block`의 `th.` 열 머리글 | 코드·생성 그림·표·본문에서 각각 수정; 집중 감사 궤적은 블록 종료 시점에 기록(`run_pooled`), TE/DTT 세 수치는 매크로로 본문에 인쇄, 미사용 매크로는 삭제 대신 경고, 본문 산문 숫자 검사 신설 |

## 검증 상태 (2026-12-17 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(명제 1–10) | 측정/증명(부록 증명 + 독립 수치 검증기) | `python3 src/verify_theory.py` → 14/14 |
| ControlProtocolGameEnv(단일 과제) | 측정: 단일 과제 316개 조건 × 30시드 × 10,000 과제 | `results/ai_control_results.json` |
| SequentialDeploymentControlEnv + 정확 DP + Q-학습 | 측정: 순차 58개 조건 × 30시드 × 2,000 에피소드 | `results/ai_control_results.json` |
| 단위 테스트 | 71 passed | `python3 -m pytest -q tests` |
| 수치 감사 | PASS, 불일치 0 | `python3 src/check_numbers.py --json` |
| 참고문헌 | 18/18 일치 | `python3 src/verify_bib.py` |
| 제3자 적대적 독립 감사 | **2회 수행**(2026-12-17, 7.7/10 → 9.4/10; 1차 중대 3건·경미 12건, 2차 경미 14건 적출 → 전건 수정·재검증) | `independent_verification_report.md` |
| LLM 에이전트·실제 감시자·GPU | **미실행**(합성 CPU 모형만) | — |

표의 원칙: 실행한 것과 설계만 한 것을 같은 문장에 섞지 않으며 **측정 / 미실행 / 추정**을 구분합니다.

## 재현 (이 폴더에서)

```bash
python3 src/experiments.py            # 374개 조건 (~25 s), results/parts 와 병합 JSON 생성
python3 src/verify_theory.py          # 독립 수치 검증기 14/14 -> PASS
python3 -m pytest -q tests            # 71 passed
python3 src/build_tables.py           # macros.tex + 표 17개
python3 src/make_figures.py           # 그림 7개
tectonic -X compile latex/main.tex    # 22쪽 PDF, 경고 0
python3 src/check_numbers.py --json   # PASS (불일치 0)
python3 src/verify_bib.py             # 18/18 arXiv API·Crossref 대조
python3 src/build_package.py          # 공개 ZIP (testzip 통과, 바이트 일치)
```

## 알려진 한계

- 감시자는 단일 매개변수 거듭제곱 ROC 족(정직 `U(0,1)`, 태업 `Beta(α,1)`)이며 점수는 i.i.d.이다. LLM을 쓰지 않았고 실제 감시자도 측정하지 않았다.
- 유용성은 정직한 과제에서 측정하는 표준 AI-control 관례를 따랐고, 단일 분포의 "배포 정확도"는 보고하지 않았다.
- 혼합 프로토콜의 예산 관례는 실현된 플래그율 `D(x)`에 기반한다(기대 감사 ≤ a). 최악의 경우를 대비한 고정 감사 확률도 같은 안전성 상한에 도달한다.
- DCA의 이점은 점수 순위가 완전한 평균장·유한 블록 명제이다. 동점·점수 잡음·감시자에 대한 적응 공격은 모형화하지 않았다. ρ=0이면 지연 감사는 손해를 줄이지 못한다.
- 순차 게임에서 Q-학습 정책은 모든 상태에서 문자 그대로 전작업 공격은 아니지만 그 가치는 정확 DP 값과 0.00063 이내로 일치한다.
- 인간 동료 검토는 아직 하지 않았다. 2026-12-17에 제3자 적대적 AI 감사를 1차·2차 두 차례 수행했고(7.7/10 → 9.4/10, `independent_verification_report.md`), 적출된 결함은 이번 판에서 전건 수정했다. 나머지 검사는 기계적이다(수치 감사, 독립 수치 검증기, 결정적 재현).

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험, 분석, 그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을 집니다.
