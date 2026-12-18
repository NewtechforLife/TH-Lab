[English](README.md) | 한국어

# 2026-12 — 안전성 위장(Safetywashing)과 안전–능력 얽힘 감사 (Study 14)

**연구 질문(한 문장)**: 안전성 벤치마크 점수가 일반 능력과 얽혀 있을 때, 그 점수 가운데
능력이 차지하는 몫은 얼마이며, 능력을 통제하고 나면 안전 순위는 어떻게 바뀌고, 그러한
감사는 얼마나 편향되어 있으며 검정력은 어디까지인지, 과잉거부(over-refusal)는 어떻게
보정해야 하며, 여러 벤치마크를 묶은 감사는 언제 안전과 능력을 분리할 수 있는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 원고: `latex/main.pdf` (23쪽) · 국문 요약: `manuscript_kr.md`
- 패키지: `safetywashing_capability_entanglement_package.zip`
- 상태 (2026-12-18): 로컬에서 완료. 구버전에 대한 **1차 제3자 적대적 감사**(2026-12-18)가
  7.5/10를 주고 중대 4건·경미 8건을 적출했으며(`independent_verification_report.md`),
  이 개정판에서 전건 수정했다(`audit_response.md`). **수정본 재감사와 인간 동료심사는
  수행하지 않았다.** 실측 부분은 공개된 두 벤치마크 데이터셋을 재분석한 것이고, 이론 부분은
  합성 CPU 시뮬레이션으로 검증했다.

## 1. 연구 내용

안전성 리더보드는 흔히 일반 능력을 함께 보상하는 점수로 모델의 순위를 매긴다. 공개된
Safetywashing 벤치마크 행렬(Ren et al., 2024, arXiv:2407.21792; 저장소
`centerforaisafety/safetywashing`, MIT)로 26개 채팅 모델과 27개 베이스 모델에 대해
12개 안전·탈옥 벤치마크의 능력 설명 분산($R^2$), 능력 통제 후 순위 변동, 합성 지수의
Lindeman–Merenda–Gold 분해를 실측하고, 작은 외부 교차 검증(JailBench × Open LLM
Leaderboard v2, n=8)을 덧붙였다. 이어서 두 요인 측정모형에서 닫힌 해 명제 6개(얽힘
분해와 경계, 투자 균형, 잔차 감사 편향, 검정력 한계, 과잉거부 보정, 다중 벤치마크
분리 임계 조건)를 유도하고, 서로 다른 두 CPU 시뮬레이터(분포 수준 vs 에이전트 수준,
131개 조건 × 30 시드)로 모든 공식을 검증했다.

## 2. 연구 결과

| 결과 | 내용 | 기준값 |
|---|---|---|
| 공개 데이터 재현 | 12개 능력 벤치마크 PCA 능력 점수가 게시값 재현 | PC1 70.8%(채팅)/78.3%(베이스), 점수 최대차 0.005, 상관 최대차 0.06pp |
| 능력 설명 분산 | 안전 벤치마크별 $R^2$ | ETHICS 0.747, WMDP 0.737, SafetyBench 0.589 (채팅) |
| 순위 변동 | 원 순위 vs 능력 통제 잔차 순위 | ETHICS $\tau$=0.206, 상위 5 겹침 1/5, 최대 20위 이동 |
| 상쇄 효과 | 12개 균등 합성 지수가 얽힘을 숨김 | 채팅 $\rho$=−9.6% vs 윤리 +45.3%, 탈옥 −36.3% |
| LMG 분해 | 합성 지수의 능력 블록별 분해 | 채팅 윤리 합계 $R^2$=0.319 (지식 0.155, 추론 0.047, 언어 0.116); 베이스 탈옥 합계 0.761 |
| 외부 교차 검증 | JailBench 탈옥 리더보드 × Open LLM Leaderboard v2 | n=8, $\rho$=+4.8%, 정확 순열 $p$=0.935, $R^2$=0.002 (유의하지 않음) |
| 명제 1 | 분산 항등식, $W$, 경계 $\alpha^\star=\beta(\sqrt{1-\rho^2}-\rho)$, $\rho_c=1/\sqrt{2}$ | 기준 $W$=0.703, $\alpha^\star$=0.220 |
| 명제 2 | 개발자 투자 균형과 세이프티워싱 임계 | $c^\star$=0.90, $s^\star$=0.60, $W^\star$=0.556, $\gamma^\star$=0.22 |
| 명제 3 | 잡음 있는 능력 대리변수($\kappa<1$)의 잔차 감사 편향 | $r_{\rm aud}(1/2)$=0.666 vs 부분상관 0.592; $\beta=0$에서 허위 신호 |
| 명제 4 | 부분상관 감사의 검정력·표본 한계 (비중심 $t$ 근사; Fisher $z$ 분산 $1/(N-4)$) | $r_{\min}(26)$=0.535, 검정력(0.3, 26)=0.306, $N^\star(r_p{=}0.3)$=86 |
| 명제 5 | 과잉거부 보정 $t=-z(p_B)$, $d=z(p_H)-z(p_B)$ | $p_H$=0.655, $p_B$=0.212, 보정 후 0.328 |
| 명제 6 | 다중 벤치마크 분리 대조와 비례 적재 no-go | $\Delta$=0.28, $V_0$=0.445, $\mathrm{SNR}^2$=0.176, $N^\star$=448 |
| 시뮬레이션 | 131개 조건 × 30 시드, 이중 구현, 출처 해시 part | 최대 편차 0.0023(적률), 0.0105(에이전트 t검정); 재실행 바이트 일치 |
| 이론 검증 | 독립 경로 9개 그룹 | 644개 검사, 실패 0 |

## 3. 바뀌는 결정 (규칙 11)

- **기전.** 안전 점수는 두 요인(능력 $\theta$, 순수 안전 $\sigma$)의 선형 모형
  $Y=\alpha\theta+\beta\sigma+\varepsilon$으로 주어지고, 능력 설명 몫은
  $R^2_\theta=(\alpha+\beta\rho)^2/V$다. 능력 통제가 잡음 있는 대리변수이거나 감사의
  모델 수가 적으면($N=26$에서 80% 검정력은 부분상관 0.535 이상만), 통제된 비교는 중간
  수준의 얽힘을 놓치거나 — 대리변수가 불완전할 때 — 허위의 안전 신호를 만들어 낸다.
  또한 벤치마크 계열을 평균 내면 양(+)·음(−) 적재가 상쇄되어 얽힘이 사라진 것처럼 보인다
  (12개 합성 $\rho$=−9.6%, 반면 ETHICS +82.2%, TAP-T −42.8%).
- **수혜자.** 벤더의 안전성 주장을 신뢰하는 사용자, 모델을 평가·조달·심사하는 팀,
  벤치마크 저자 — 즉 안전성 리더보드의 소비자.
- **바뀌는 설계 결정.**
  1. 모든 안전 점수 옆에 능력 설명 몫 $R^2_\theta$(신뢰구간 포함)를 함께 보고한다.
  2. 능력 통제 순위 감사(Kendall $\tau$, 상위 5 변동, 최대 이동)를 보고한다. 공개 채팅
     행렬의 ETHICS는 상위 5 중 4개가 바뀌고 최대 20위 이동이 있다.
  3. 부호 인식 분해 없이 균등 합성 점수 하나만 보고하지 않는다. 양·음 적재 계열을 나눈다.
  4. 감사의 검정력을 밝힌다. $N=26$ 모델에서는 $|r_p|\ge 0.535$만 80% 검정력으로 탐지되며,
     상관이 0이라고 나왔다고 해서 독립을 뜻하지 않는다.
  5. 능력 대리변수의 신뢰도를 함께 밝힌다. $\kappa<1$이고 $\rho\ne 0$이면 순수 능력
     벤치마크($\beta=0$)도 "순수 안전"으로 인증될 수 있다.
  6. 유해 거부율($p_H$) 옆에 과잉거부율($p_B$)과 과잉거부 보정 점수를 함께 보고한다.
     $p_H$만 보면 판별 능력(능력)이 안전으로 계산된다.
  7. 다중 벤치마크 감사에서는 안전-대-능력 적재 비율이 서로 다른 벤치마크가 최소 둘
     필요하다. 비례 적재 묶음은 분리 능력이 0이다($\mathrm{SNR}^2=0$).
- **주장의 한계.** 측정모형은 양식화된 가우시안 두 요인 모형이다. 공개 분석은 26~27개
  모델에 대한 기술적 분석으로 신뢰구간이 넓고, 외부 교차 검증은 n=8로 유의하지 않다.
  시뮬레이션은 합성이며 두 환경이 같은 수학적 모형을 구현한다. 1차 제3자 적대적 감사에서
  중대 4건·경미 8건이 적출되어 이 개정판에서 전건 수정했으나, 수정본 재감사와
  인간 동료심사는 수행하지 않았다.

## 4. 산출물

| 경로 | 역할 |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/`, `latex/figures/` | 원고(23쪽, 생성 표 12개, 그림 7개); 모든 수치는 생성 매크로·표 셀 |
| `latex/refs.bib` | 참고문헌 38개(arXiv 37 + Crossref DOI 1), 전부 대조·인용 |
| `results/public_data/` | 실제 공개 데이터: Safetywashing CSV 행렬 + manifest, JailBench 표, Open LLM Leaderboard v2 추출; URL·SHA-256 기록 |
| `results/public_data_analysis.json` | 데이터셋 A/B 실측 분석(재현, 패널, 순위 감사, LMG, 외부 검증) |
| `src/public_data.py` | 공개 데이터 수집·검증·분석 |
| `src/theory.py` | 닫힌 해, 기준 매개변수, 임계값, 감사·검정력·거부·분리·균형 함수 |
| `src/env_meanfield.py` | 환경 A: 분포 수준/평균장 시뮬레이터 |
| `src/env_agent.py` | 환경 B: 에이전트/모델 단위 몬테카를로(문항 단위 거부, 적응형 개발자) |
| `src/experiments.py` | 조건 등록(131개), 실행, `--check`, `--merge`, `--force`, 출처 해시 |
| `src/verify_theory.py` | 독립 이론 검증 9개 그룹(644개 검사) → `results/theory_verification.json` |
| `src/formula_claims.py` | 인쇄 수식 21개 문장 수준 검사 |
| `src/build_tables.py`, `src/check_numbers.py` | 매크로·표 생성과 9관문 수치 감사 |
| `src/verify_bib.py` | arXiv·Crossref 대조(입력 해시 기록) |
| `src/make_figures.py`, `figures/` | 그림 7개(PNG) |
| `results/parts/`, `results/safetywashing_results.json` | 합성 시뮬레이션 결과(131개 part, 코드·조건 SHA-256 포함) |
| `tests/` | 단위 테스트 19개 |
| `AUDIT_CHECKLIST.md` | 실행·미실행 항목을 명시한 배포 체크리스트 |
| `independent_verification_report.md` | 1차 제3자 적대적 감사 보고서(2026-12-18; 7.5/10, 치명 0·중대 4·경미 8) |
| `audit_response.md` | 감사 적출 결함 전건의 수정 내역·재검증 근거 |

공개 실측 데이터는 `results/public_data/`에, 합성 시뮬레이션 출력은 `results/parts/`와
`results/safetywashing_results.json`에 두어 섞이지 않는다. 두 시뮬레이션 환경은 코드
경로가 독립적이지만 같은 수학적 모형을 구현하므로, 두 환경의 일치는 모형 가정에 대한
독립 증거가 아니다.

## 5. 검증 상태 (2026-12-18 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 공개 데이터 수집·해시 | **실측** | URL·SHA-256 manifest (`results/public_data/manifest.json`) |
| 공개 데이터 분석(데이터셋 A/B) | **실측** | `python3 src/public_data.py --analyze` → `results/public_data_analysis.json` |
| 핵심 시뮬레이션 | **실측** (CPU) | 131개 조건 × 30 시드 (`results/safetywashing_results.json`) |
| 이론 검증 | **실측** | `python3 src/verify_theory.py` → 9/9 그룹, 644개 검사 ($1/(N-4)$ Fisher $z$ 귀무 표준편차 몬테카를로 확인 포함) |
| 단위 테스트 | **실측** | `python3 -m pytest -q tests` → 19개 통과 |
| 수치 감사 | **실측** | `python3 src/check_numbers.py --json` → PASS, 0 불일치(9관문, 매크로 179, 수식 21, 표 12) |
| 결정적 재실행 | **실측** | `--force` 2회 전체 재실행, 병합 JSON 바이트 일치 (SHA-256 `acbb571270dca1e8dc2103c135e3bc4bc0a37c43be5bf9865d2d493988f862c4`) |
| part 출처 게이트 | **실측** | 모든 part에 코드·조건 SHA-256과 페이로드 해시(meas/hyper) 기록, `--check` PASS |
| 참고문헌 | **실측** | 38개(arXiv 37, DOI 1), 38개 대조, 38개 인용 |
| 제3자 적대적 감사(구버전) | **실측** | 1차 감사 2026-12-18: 7.5/10, 치명 0·중대 4·경미 8, 이 개정판에서 전건 수정(`audit_response.md`) |
| 수정본 재감사 | **미수행** | 1차 감사는 구버전을 대상으로 함 |
| 인간 동료심사 | **미수행** | — |
| 실제 LLM 평가·현장 데이터 | **미수행** | 실측 부분은 게시된 점수의 재분석이며 새 모델 평가는 하지 않음 |

## 6. 재현 (이 폴더에서)

```bash
python3 src/public_data.py --fetch      # 공개 데이터 내려받기·검증 (네트워크)
python3 src/public_data.py --analyze    # -> results/public_data_analysis.json
python3 src/experiments.py --check
python3 src/verify_theory.py
python3 src/verify_bib.py               # arXiv/Crossref 실시간 대조 (네트워크)
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

시뮬레이션 전체 재실행(4 CPU 작업자로 약 30초):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. 알려진 한계

- 측정모형은 선형 적재의 두 요인 가우시안 모형이다. 실제 벤치마크 점수는 유계이고
  잡음이 있으며 이산적일 수 있다.
- 실측 분석은 26개 채팅, 27개 베이스 모델과 12개 안전 열에 대한 기술적 분석으로
  신뢰구간이 넓고, 외부 교차 검증은 n=8이다.
- 안전 패널은 더 큰 행렬에서 고른 12개 핵심 열이며 합성 지수는 균등 가중이다.
- 시뮬레이션은 CPU 전용 합성이며 두 환경이 같은 모형을 구현한다.
- 개발자 균형은 이차 비용과 단일 대표 개발자를 가정한다.
- 과잉거부 모형은 등분산 가우시안 신호를 가정한다.
- 1차 제3자 적대적 감사(2026-12-18)에서 적출된 중대 4건·경미 8건은 이 개정판에서 전건
  수정했으나(`audit_response.md`), 수정본 재감사와 인간 동료심사는 수행하지 않았다.

## 8. AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험,
분석, 그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로
책임을 집니다.
