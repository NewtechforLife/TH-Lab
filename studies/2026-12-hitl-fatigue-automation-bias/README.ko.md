[English](README.md) | 한국어

# 2026-12 — 고무도장에는 임계점이 있다: 인간 승인(HITL) 안전에서 경보 피로·자동화 과신에 의한 붕괴의 닫힌 해 동역학

**연구 질문(한 문장)**: AI 경보에 대한 인간 승인은 언제 고무도장(무검증 통과)으로 무너지며, 어떤 경보 빈도·신뢰도·불확실성 구간 규칙이 인간 승인의 값을 지키는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-hitl-fatigue-automation-bias/`
- 상태: 로컬 완료, 두 개의 CPU 환경으로 실측 검증. **현장·임상 데이터 없음, 인간 동료심사 없음**.
  제3자 적대적 감사는 이전 판본에 1회 수행되었고 그 결함을 이 판본에서 모두 수정했으나, 수정본
  자체의 재감사는 아직 없다(검증 상태 표 참조)
- 논문: `latex/main.pdf` (19쪽) · 패키지: `hitl_fatigue_package.zip`

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `latex/main.pdf`, `latex/main.tex` | 영문 원고: Lemma 1, Proposition 1–9, Corollary 1, 부록 증명, 표 13개, 그림 6개 |
| `latex/macros.tex`, `latex/tables/` | 결과 JSON·`theory.py`에서 생성된 매크로 107개, 표 12개 |
| `src/theory.py` | 닫힌 해 모형 |
| `src/env_vigilance.py` | 환경 1: 연속 시간 주의력·자동화 과신·피로 동역학 |
| `src/env_stream.py` | 환경 2: 이산 사건 다중 작업·선택적 에스컬레이션 스트림 |
| `src/experiments.py` | 조건 122개(81+41), 조건별 재개 가능 part JSON, 결정론적 병합 |
| `src/verify_theory.py` | 독립 수치 검증기 12개 그룹 / 138개 검사 |
| `src/build_tables.py`, `src/check_numbers.py`, `src/formula_claims.py` | 수치 파이프라인과 감사(재생성, 청구 해석, PDF 텍스트, 산문 수치, 수식 청구) |
| `src/make_figures.py` | 그림 6개 |
| `src/verify_bib.py` | arXiv API·Crossref로 서지 검증 (26/26: arXiv 10, DOI 16) |
| `src/build_package.py` | ZIP 바이트 동일 재생성 |
| `tests/` | pytest 테스트 32개 |
| `results/` | 병합 결과, part 122개, 검증·서지 기록 |
| `manuscript_kr.md` | 논문의 국문 요약 |

## 핵심 결과 세 줄

1. **인간 승인에는 접힘(fold)이 있다.** 검증 품질 `v(x,λ)=x/(x+λT)`에서 기대 비용률 `C(x)`는
   엄격히 오목하다(`d²C/dx² = −2λS(λT)²/(x+λT)³ < 0`). 따라서 승인자는 전부 검증하거나 전부
   고무도장한다. 두 꼭짓점의 비교는 `λ_c = ((1−p)F−c)/((c+pD)T)`에서 뒤집히고, `λ < λ_c`이면
   최선응답 동역학은 쌍안정이며 분지 경계는 `x_tip = λ/λ_c`이다. 기준 화면(`f₀=0.15`,
   `λ₀=34.72/h`, `p₀=0.179`)에서 `λ_c=42.69/h`, `x_tip=0.813`, 승인의 가치가 최대인 경보율은
   `λ*=18.08/h`이고 최댓값 `V(λ*)=605.3`(같은 스트림의 붕괴 비용 `C(0)=4863.8/h`). ROC 위에서
   경보율과 임계율은 **두 번** 교차하며(`f=0.00755`, `f=0.467`), 참여 구간은
   `0.00755 < f < 0.467`이다.
2. **느린 상태 둘이 임계값을 움직인다.** 자동화 과신은 임계율을 선형으로 낮추고
   (`λ_c(b)=λ_c(0)(1−b/b_max)`, `b_max=0.461`), 붕괴 뒤 과신 동역학이 `b→1`로 몰아 붕괴 상태를
   흡수 상태로 만든다. 피로는 주의력 상한을 `x̄=1−α_f λ/ρ_f`로 제한해 지속 가능 경보율을
   `λ_sus=36.47/h < λ_c`로 낮춘다.
3. **방어 네 가지의 닫힌 해.** 불확실 구간만 에스컬레이션(효과 있음 ⟺ `σλ < λ_c(p_L)`);
   경보 예산 상한(보편 최적 `Λ* = (√(S/(c+pD))−1)/T`, 기준 18.08/h, 붕괴한 `f=0.8` 스트림에서
   47.76/h); 쿨다운 `r* = 1−(ρ_f/α_f λ)(1−λ/λ_c)`(40/h에서 0.606) 또는 교대 근무
   `k > λ/λ_sus`; 블라인드 감사(독립 감사는 인간 검증을 구축 축출하고 `c_a < (1−p)F`일 때만
   이득, 강제 재검증 바닥은 `a > x_tip`이면 참여 상태를 되살림). 붕괴한 `f=0.8` 스트림
   (`λ=161.5/h`, 붕괴 비용 15471.3/h)에서 각각 13182.8(−14.8%), 13998.3(−9.5%), 9657.5(4명
   교대, −37.6%), 10293.2(절반 감사, −33.5%). 그 비용에서 감사의 bang-bang 최적은 `a=1`이며
   5115.0/h(−66.9%)다.

## 검증 상태 (2026-12-18 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 모형(Lemma 1, Prop 1–9, Cor 1) | **유도·증명 완료**(부록) | `latex/main.tex`, `src/theory.py` |
| 독립 수치 검증기 | **실측**: 12그룹 138검사, 전부 통과 | `src/verify_theory.py`, `results/theory_verification.json` |
| 환경 1(연속 시간 동역학) 81조건×30시드 | **실측** | `results/parts/`, 논문 Table 3 |
| 환경 2(이산 사건 스트림) 41조건×30시드 | **실측** | `results/parts/`, 논문 Table 3 |
| 이론–실측 일치 | **실측**: 체제 일치 120/120(램프 2조건은 예측 체제 없음), x 최대 편차 0.0050, 비용 최대 상대오차 1.55%, 정확도 0.0019, 안전 0.0059 | `results/hitl_results.json` |
| 단위 테스트 | **실행**: 32개 통과 (`python3 -m pytest -q tests`) | `tests/test_hitl_fatigue.py` |
| 수치 감사 | **실행**: PASS, 불일치 0 (매크로 107, 표 12, 수식 청구 19, 서지 게이트) | `python3 src/check_numbers.py --json` |
| 서지 | **실행**: 26/26 일치(arXiv 10 + Crossref 16), 26/26 인용. 수치 감사가 `verify_bib.py`를 실제로 재실행하고 기록을 원고와 내용 해시로 묶는다 | `src/verify_bib.py` |
| 패키지 | **실행**: ZIP 빌드, 폴더와 바이트 동일, `testzip()` None | `src/build_package.py` |
| 저장소 감사 | **실행**: `platform/audit_repo.py` → AUDIT PASS, 개인정보/내부경로 0건 | 저장소 게이트 |
| **제3자 적대적 감사(1차)** | **실행**(이전 판본): 7.6/10, 중대 5건·경미 13건 적출, 이 판본에서 전부 수정 | `independent_verification_report.md`, `audit_response.md` |
| **수정본 재감사** | **미실행** | — |
| **현장·임상 실측** | **미실행**(범위 밖) | — |
| **인간 동료심사** | **미실행** | — |

표의 원칙: 실행한 것과 설계만 한 것을 같은 문장에 섞지 않습니다.

## 실질 가치·영향력 (규칙 11)

- **메커니즘**: 경보율 `λ`와 정밀도 `p`가 승인자의 검증 품질 `v(x,λ)=x/(x+λT)`를 희석하고,
  품질이 검증의 가치를 곱하므로 인간 승인에는 `λ_c=((1−p)F−c)/((c+pD)T)`의 접힘과
  `x_tip=λ/λ_c`의 분지 경계가 생긴다. 자동화 과신과 피로가 임계값을 낮추고 붕괴를 고착시킨다.
- **수혜자**: 인간 승인 관문을 설계·운영하는 사람들(임상 의사결정 지원, 금융 사기·거래 탐지,
  보안 관제, 운전자 보조)과 그 관문이 지키는 사람들.
- **바뀌는 결정**: (0) `(1−p)F ≤ c`이면 자동 처리; (1) `λ < λ_c`이고 승인자가 팁 위에 있을 때만
  전수 검토; (2) 시간당 검토량을 `Λ* = (√(S/(c+pD))−1)/T`로 상한; (3) `σλ < λ_c(p_L)`이면
  불확실 구간만 에스컬레이션; (4) 교대 인원 `k > λ/λ_sus` 또는 휴식 비율 `r > r*`;
  (5) 붕괴 후에는 강제 재검증 바닥 `a > x_tip`이 참여를 되살림(독립 감사는 `c_a < (1−p)F`일
  때만 이득).
- **아직 못 하는 것**: 현장·임상 실측 없음. 매개변수 `ν,π,α,D,F,c,T,α_f,ρ_f,α_b,γ_b`는
  양식화한 값이고, 주의력 법칙 `v=x/(x+λT)`는 가정이며, 닫힌 해는 모형의 시뮬레이션으로만
  검증했다(병원·거래소 실측 아님).

## 재현 (이 폴더에서)

```bash
python3 -m pytest -q tests
python3 src/experiments.py            # 누락 조건 실행 (results/parts/*.json)
python3 src/experiments.py --merge    # results/hitl_results.json
python3 src/verify_theory.py          # results/theory_verification.json
python3 src/verify_bib.py             # results/bib_verification.json (네트워크: arXiv, Crossref)
python3 src/build_tables.py           # latex/macros.tex + latex/tables/*.tex
python3 src/make_figures.py           # figures/*.png + latex/figures/*.png
tectonic -X compile latex/main.tex    # latex/main.pdf
python3 src/check_numbers.py --json   # PASS, 불일치 0 (verify_bib.py 재실행 포함; 네트워크 필요,
                                     # 없으면 --skip-bib-live로 해시 검사만 수행)
python3 src/build_package.py          # hitl_fatigue_package.zip
```

## 알려진 한계

- 모든 매개변수는 양식화한 값이며, 임계값은 모형에 조건부이고 현장 데이터는 쓰지 않았다.
- 주의력 법칙 `v(x,λ)=x/(x+λT)`와 거듭제곱 ROC `q=f^α`는 가정이다. 다른 오목 함수는 수치를
  바꾸겠지만 접힘 구조는 바꾸지 않는다.
- 화면은 정적이다(학습·재학습·적대적 적응 없음).
- 과신·피로 방정식은 양식화한 동역학이며 매개변수는 추정하지 않았다.
- 자동화 과신은 지분(stake) 할인으로 모형화했고, 신념 갱신 기제는 모형화하지 않았다.
- 이 판본에는 인간 동료심사와 무작위 현장 실험이 없다. 제3자 적대적 감사는 이전 판본에 1회
  수행되었고 그 중대 5건·경미 13건은 `audit_response.md`에 답과 함께 수정했으나, 수정본 자체의
  재감사는 아직 없다.

## AI 활용 공개

본 연구는 저자의 지시 아래 AI 에이전트의 도움(모형 정식화, 구현, 실험, 분석, 그림, 표, 초안
작성, 수치 검증)으로 수행되었다. 저자가 결과와 한계를 검토했으며 내용에 대한 책임은 저자에게
있다.
