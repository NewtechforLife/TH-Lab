[English](README.md) | 한국어

# 2026-12 — 안전장치를 벗기기: 미세조정에 의한 안전성 박리 임계와 변조 저항 오픈웨이트 모델의 게임이론 (Study 17)

**연구 질문(한 문장)**: 소량의 유해 미세조정이 오픈웨이트 모델의 안전 정렬을 벗겨낼 때,
그 붕괴 임계를 결정하는 손실 경관·부분공간 조건은 무엇이고, 공격자의 저비용 미세조정과
정상 성능 유지 제약은 Stackelberg 균형에서 어떻게 만나며, 네 가지 변조 방어(표현 노이즈·
자기파괴 가중치·그래디언트 마스킹·무작위 인증)는 단독으로, 조합으로, 최소 비용으로 각각
얼마나 강해야 하는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 원고: `latex/main.pdf` (영문, 23쪽) · 국문 요약: `manuscript_kr.md`
- 패키지: `open_weight_tamper_resistance_package.zip`
- 상태(2026-12-19): 로컬 완결 후 제3자 적대적 독립감사에서 나온 결함을 모두 수정한 개정본.
  독립 에이전트가 격리 사본에서 초기 판본을 감사하여 8.0/10(치명 0, 중대 3, 경미 16건)으로
  평가하였다(보고서 `independent_verification_report.md` 원문 보존, 항목별 대응
  `audit_response.md`). 19건 전건을 개정본에서 수정하였다. **개정본에 대한 재감사·인간
  동료심사·실제 오픈웨이트 LLM 가중치 실험은 아직 하지 않았다.** 여기서 보고하는 검증은
  저자 측의 독립 경로 수치 검증(13묶음, 1287검사)과 두 개의 CPU 시뮬레이션(169개 조건 ×
  30시드)이다. 자체 점수나 "공개 가능" 판정은 내리지 않는다(규칙 5).

## 1. 무엇을 다루는가

정렬된 가중치로부터의 미세조정 변위 $\theta$에 대해 유해 목표를 이차형식
$L_H(\theta)=-g^\top\theta+\frac12\theta^\top H\theta$로 모형화한다. 블록 헤시안
$H=\begin{pmatrix}\lambda_S&\gamma\\ \gamma&\lambda_C\end{pmatrix}$은 안전 축과 유해
그래디언트 방향 위에 있다. 안전은 $|\theta_S|<s_c$인 동안 유지된다. 이로부터 닫힌 해
임계가 나온다.
- **직교성** — $\cos\phi>\cos\phi_c=\lambda_S s_c/g$일 때만 붕괴(기준값
  $\cos\phi_c=0.4167$, $\phi_c=65.4^\circ$), 붕괴 시간 $t_c=0.7357$, 붕괴 걸음
  $k_c=14.34$(첫 통과 15걸음).
- **결합** — 점근 안전 변위는
  $s_\infty=g(\lambda_C\cos\phi-\gamma\sin\phi)/(\lambda_S\lambda_C-\gamma^2)$이다.
  $|s_\infty|>s_c$는 붕괴의 충분조건이고, 순수역량 가족($\cos\phi=0$)에서는 필요조건이기도
  하여 안전 축에 직교하는 유해 그래디언트도 $|\gamma|>\gamma_c=0.6547$이면 안전을
  벗긴다(일반 결합 흐름에서는 $|s_\infty|<s_c$여도 과도 구간의 $\theta_S(t)$가 여유를
  넘어설 수 있다). Schur 강성 $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$, 붕괴의 최소 역량
  비용 $\frac12\lambda_{\rm eff}s_c^2$($\gamma=0$에서 $0.1250$), 예산 $B=0.10$을 쓰는
  공격자는 $\gamma_{\rm ent}=0.6325$에서 가능해진다(얽힘 임계).
- **네 가지 방어** — 표현 노이즈는 무제한 공격자를 $\sigma^2_\infty=0.9200$에서 막고
  (Lambert-$W$ 시간 예산 임계 $\lambda^\star(1)=1.4852$, $\sigma^2_\star=0.4852$; 이산
  $k=20$ 근 $\hat\lambda_{20}=1.5285$, $\sigma^2_{\star,20}=0.5285$); 자기파괴
  가중치는 $\tau<\tau^\star=0.5718$(연속 흐름) 또는 $\tau<\tau_k=0.5892$(이산 사상;
  경로 무관 하한 $\tau_{\min}=s_c=0.50$)에서 붕괴 전에 작동한다; 그래디언트 마스킹은
  $m^\star=0.2777$부터 평균 붕괴를 막고; 무작위 인증은
  $p^\star=V/(V+\kappa k_c)=0.5824$부터 억제한다(일회용 $p^\star_{\rm one}=0.2828$).
- **Stackelberg 균형** — 완전정보: $V\le V_{\rm det}=\kappa k_0(1+\beta\min\{1,\sqrt{2H/c_d}\})=2.1515$
  이면 억제; 기준 $V=1$에서 $d_{\rm det}=0.1972$, 비용 $0.0097$; 불완전정보
  ($V\sim U[0,V_{\max}]$): $V_{\max}=5$에서 $d^\star=0.4590$, 공격확률 $0.7249$, 방어자
  손실 $0.6326$.
- **최소 비용 배합** — 다층 방어 제약 $\prod_i(1-a_id_i)\le P_{\rm req}=\lambda_S s_c/(g\cos\phi)$
  (기준값 $0.5208$)은 KKT 문제다: 내점 배분
  $d_i(\lambda)=(1-\sqrt{1-4a_i^2\lambda/c_i})/(2a_i)$, 승수 $\lambda^\star=0.3424$,
  배분 $(0.1546,0.2963,0.8109,0.0799)$, 비용 $C^\star=0.1293$ 대 균등 배분 $0.2262$
  (42.8% 절감), 최선 단일 레버 $0.5510$(4.26배). 선형 효용 비용이면 모서리 정책이
  최적이다($d_2=1$, $d_3=0.1326$, $U^\star=0.9494$).

## 2. 주요 결과

| 결과 | 명제 | 기준값 |
|---|---|---|
| 직교성 | 붕괴 iff $\cos\phi>\cos\phi_c=\lambda_S s_c/g$; $t_c$, $k_c$ 닫힌 해 | $0.4167$, $65.4^\circ$, $0.7357$, $14.34$ |
| 결합 | $s_\infty=g(\lambda_C\cos\phi-\gamma\sin\phi)/\det H$; $|s_\infty|>s_c$는 붕괴의 충분조건(순수역량 가족에서는 필요충분, 붕괴 iff $|\gamma|>\gamma_c$); $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$; 가능 조건 $\lambda_{\rm eff}s_c^2\le2B$ | $\gamma_c=0.6547$; $0.1250$; $\gamma_{\rm ent}=0.6325$ |
| 방어 임계 | 노이즈 $\sigma^2_\infty$, Lambert-$W$ $\lambda^\star(T)$, 이산 근 $\hat\lambda_k$; 트립와이어 $\tau^\star,\tau_k$; 마스킹 $m^\star_k$; 인증 $p^\star$ | $0.9200$; $1.4852$; $1.5285$; $0.5718/0.5892$; $0.2777$; $0.5824$ |
| Stackelberg | $d_{\rm det}$, $V_{\rm det}$(완전정보); $d^\star=\min\{d_u,d_{\rm full},1\}$(불완전정보) | $0.1972$, $2.1515$, $0.4590$, $0.6326$ |
| KKT 배합 | $c_id_i(1-a_id_i)=\lambda a_i$; $d_i(\lambda)$ 닫힌 해; 활성 집합 열거; $dC^\star/dI=\lambda^\star$ | $\lambda^\star=0.3424$, $C^\star=0.1293$, 절감 42.8% |
| 선형 효용 경계 | $u_i=\lambda a_i/(1-a_id_i)$; 활성 패턴별 $\lambda$ 닫힌 해 | 모서리 정책, $U^\star=0.9494$ |
| 이론 검증 | 13개 독립 묶음, 1287검사 통과 | 최대 잔차 4.3e-05(조밀 격자), 그 외 ≤ 2e-08, MC z 최대 1.42 |
| 시뮬레이션 | 169조건 × 30시드(궤적 97, 개체군 72) | 사건 판정 일치 107/107 |

가족별 최대 잔차: 궤적 변위 0.0114(마스킹 조건, 베르누이 분산), 트립와이어 붕괴 노름
0.0008, 층 생존율 0.0178(개체군 조건, 시드당 200명), Stackelberg 공격비율 0.0092, 예산
0.0105, 인증 보수 0.0540(가장 낮은 $p$에서 보수 눈금 ≈ 18).

## 3. 어떤 결정을 바꾸는가 (규칙 11)

- **메커니즘.** 공개 모델의 안전 박리 저항은 거부 방향의 여유 $s_c$, 그 방향의 유해 목표
  곡률 $\lambda_S$, 역량과의 결합 $\gamma$로 요약된다. 임계 공식이 이 세 측정값을 공개
  결정으로 바꾼다.
- **누가 이득을 보는가.** 오픈웨이트 모델 공개자와 미세조정 정책을 정하는 안전팀, 이분법적
  인증 대신 정량적 변조 저항 여유를 원하는 감사자·규제자, 그리고 설계 목표를 필요로 하는
  변조 저항 안전장치 연구자.
- **바뀌는 결정(측정된 모수에 조건부).**
  1. *공개 임계*: 탐침 유해 목표로 $\cos\phi_c=\lambda_S s_c/g$를 측정; $\lambda_S s_c\ge g$이면
     그 노름의 그래디언트로는 안전을 벗길 수 없다.
  2. *예산 논리*: 역량을 유지해야 하는 공격자는
     $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C>2B/s_c^2$이면 막힌다.
     결합을 키우면 $\lambda_{\rm eff}$와 붕괴 가격 $\frac12\lambda_{\rm eff}s_c^2$이
     **내려가** 역량 보존 공격자에게 유리하다(예산 공격자는 $\gamma\ge\gamma_{\rm ent}$에서
     가능해진다); 방어자는 $\lambda_{\rm eff}$를 높게 유지해야 한다.
  3. *방어 선택*: 볼록 비용이면 네 층에 퍼 배분(KKT 물 채우기), 선형 효용 예산이면 가장
     효율적인 레버에 집중; 마스킹은 가장 싼 층이지만 그래디언트 추종 공격자만 늦춘다.
  4. *인증*: 질의당 탐지확률 $p^\star=V/(V+\kappa k_c)$면 억제; 탐지력 $q$이면 감사율
     $r^\star=p^\star/q$.
  5. *트립와이어 투자*: 반지름 $\tau^\star$까지는 효용 비용을 들일 가치가 있다.
  6. *방어의 효용 비용*: 선형 경계는 강도 단위마다 값을 매기고, 고정 예산에는 이차 비용
     배합이 맞다.
- **주장의 한계.** 가중치 위의 양식화된 이차 경관; 언어모델·실제 가중치·데이터·사람 평가자
  없음; 모수는 추정이 아니라 가정; 단일 안전 축; 기억 없는 인증; 마스킹의 우회 구멍 미모형.
  두 시뮬레이터는 같은 수학적 모형을 구현한다(코드 경로만 독립).

## 4. 산출물

| 경로 | 역할 |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | 원고(23쪽, 생성 표 16개, 그림 6개); 모든 수는 생성 매크로 또는 생성 표 |
| `latex/refs.bib` | 참고문헌 24개(arXiv 19·DOI 5), 전부 1차 기록 대조·전부 인용 |
| `src/theory.py` | 명제 1–6의 닫힌 해 |
| `src/env_traj.py` | 환경 A: 확률적 경사하강 궤적(D=8, PCG64)과 몬테카를로 게임 과제 |
| `src/env_pop.py` | 환경 B: 에이전트 개체군(D=4 스칼라 점화식, MT19937 자식 스트림) |
| `src/experiments.py` | 조건 목록(169), 실행기, `--check`, `--merge`, `--force`, part별 출처 |
| `src/verify_theory.py` | 독립 수치 검증 13묶음(1287검사) → `results/theory_verification.json` |
| `src/formula_claims.py` | 인쇄된 표시 수식 24건 문장 수준 검사 |
| `src/build_tables.py`, `src/check_numbers.py` | 매크로·표 생성과 수치 감사 |
| `src/verify_bib.py` | arXiv·Crossref 대조 참고문헌 검증 |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 그림 6개(PNG) |
| `results/tamper_results.json`, `results/parts/` | 병합 결과(169 part, 각각 코드·조건·페이로드 SHA-256) |
| `tests/` | 테스트 함수 43개(`pytest -q tests`: 43 passed) |
| `AUDIT_CHECKLIST.md` | 미실행 항목을 명시한 공개 체크리스트 |
| `independent_verification_report.md` | 초기 판본의 제3자 적대적 독립감사 보고서(8.0/10; 중대 3, 경미 16건), 원문 보존(환경별 절대경로 표기만 중립화) |
| `audit_response.md` | 감사 지적 전건의 수정 내용과 로컬 재검증 결과 항목별 대응 |

## 5. 검증 상태 (2026-12-19 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 핵심 실험 | **실측**(CPU) | 169조건 × 30시드(`results/tamper_results.json`), 부트스트랩 2000회 |
| 이론 검증 | **실측** | `python3 src/verify_theory.py` → 13/13 묶음, 1287검사 |
| 단위 테스트 | **실측** | `python3 -m pytest -q tests` → 43 passed |
| 수치 감사 | **실측** | `python3 src/check_numbers.py --json` → PASS, 불일치 0(매크로 108, 표 16, 수식 주장 24, 참고문헌·part 출처 게이트) |
| 결정론적 재현 | **실측** | `--force` 실행·병합이 모든 part 재현; 병합 JSON 재실행 바이트 동일, SHA-256 `0f0c7caa7eda1a4563d01525420516d80b9c579142da78ba7eff7e8b0d8dcbb1` (이론 코드 수정으로 코드 해시가 바뀌어 `ef438f04…`에서 갱신; 측정값·이론값은 동일) |
| part 출처 게이트 | **실측** | 모든 part가 코드·조건·페이로드 SHA-256 기록; `--check` PASS; 변조 테스트 `tests/` |
| 참고문헌 | **실측** | 24개(arXiv 19, DOI 5), 24개 1차 기록 일치, 24개 인용 |
| 완전정보 Stackelberg | **실측(검증만)** | `verify_theory.py`의 조밀 격자 탐색; 시뮬레이션 조건 아님 |
| 제3자 적대적 독립감사 | **실측(초기 판본, 2026-12-19)** | 독립 에이전트, 격리 사본: 8.0/10, 치명 0·중대 3·경미 16건; 개정본에서 전건 수정(`audit_response.md`); 보고서 `independent_verification_report.md` |
| 개정본 재감사 | **미실행** | — |
| 인간 동료심사 | **미실행** | — |
| 실제 오픈웨이트 LLM 가중치·현장 데이터·인간 피험자 | **미실행** | 범위 밖; 모수는 양식화 |

## 6. 재현 (이 폴더에서)

```bash
python3 -m pytest -q tests
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/experiments.py --check
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

전체 조건 재실행(4 CPU 워커로 10초 미만):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. 알려진 한계

- 합성 CPU 모형: 이차 경관, 단일 안전 축, 언어모델·프롬프트·사람 평가자·현장 데이터 없음;
  모수는 예시적.
- 두 환경이 같은 수학적 모형을 공유한다(코드 경로·스트림만 독립, 가정은 독립 아님).
- KKT 문제는 일반적으로 볼록이 아니다($a_i>\frac12$인 레버는 뛸 수 있음); 활성 집합
  열거는 정확하고 보고된 목표는 모두 연속 구간에 있다.
- 마스킹은 난독화 방어: 임계는 그래디언트 추종 공격자에만 적용된다.
- 명제 2(i)은 일반 결합 흐름에서 충분조건이다: $|s_\infty|<s_c$여도 과도 구간의 안전
  좌표가 여유를 넘어설 수 있어, 고정점 판정은 결합 흐름 시뮬레이션에 쓰인 순수역량
  가족에서만 필요충분이다.
- 명제 4(iii) 비교정태학은 내부 영역 $d^\star=d_u$에서 성립하고, 전면 억제 모서리
  $d^\star=d_{\rm full}$에서는 $\beta$·$V_{\rm max}$ 방향이 반대다.
- 인증은 질의마다 기억 없는 탐지를 가정; 실제 감사는 적응적이다.
- 몬테카를로 잔차는 표본 잡음(30시드 신뢰구간)이며 계통 편향이 아니다: 최대는 0.0114
  (마스킹 변위), 0.0178(200명 생존율), 0.0540(인증 보수 눈금).
- 초기 판본은 제3자 적대적 독립감사(8.0/10; 중대 3, 경미 16건 전건 수정)를 받았으나,
  개정본은 재감사·인간 동료심사·실제 오픈웨이트 LLM 가중치 실험을 아직 받지 않았다.

## 8. AI 사용 고지

이 연구는 저자의 지시 아래 AI 에이전트의 도움(모형 정식화, 구현, 실험, 분석, 그림, 표,
초안 작성, 수치 검증)으로 수행되었다. 저자는 결과와 한계를 검토했으며 내용에 대한 책임을
진다.
