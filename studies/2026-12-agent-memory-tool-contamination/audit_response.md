# 감사 응답 — 독립검증 결함 일괄 수정 (Study 13)

대상: `studies/2026-12-agent-memory-tool-contamination/`
감사 문서: `independent_verification_report.md` (제3자 적대적 독립검증 2026-12-18: 8.0/10, 치명 0 · 중대 3 · 경미 11)
수정일: 2026-12-18 · 수정 범위: 중대 3건 + 경미 11건 전건 수정, 문서·인덱스·교훈 갱신, 로컬 재검증
(커밋·푸시·`TH-Lab/docs/` 수정은 하지 않았다.)

## 0. 요약

| 등급 | 건수 | 상태 |
|---|---|---|
| 치명 (C) | 0 | — |
| 중대 (M) | 3 | **전건 해소** — M-1 일반 $r$ $K_S(r)$ 오식 및 인라인 수식 주장 등록, M-2 $\tau+\pi=1$ Lyapunov 문장 교체, M-3 명제 3·4·5 본문·증명·`tab_mix` 캡션에 $\theta_w\theta_r$ 복원·범위 명시 |
| 경미 (m) | 11 | **전건 해소** — fig7(b) 축 범위, `tab_branch` $p=0.10$, `tab_verif` 캡션·안정성 행, 무병선 문장, 평형 조건 수 56/38/94, 국문 요약 4점, `check_numbers.py` 파일명, $\tau b=0$ 퇴화 방어·단위시험, fig5(a) 마커 서술, 환경 B 편차 원인, ToolEmu 인용 문구 |

수정 후 재검증(모두 통과):

- `python3 -m pytest -q tests` → **38 passed** (신규 2개: $\tau b=0$ 퇴화 분기, $\pi_0=0$ 임계값)
- `python3 src/verify_theory.py` → **11/11 PASS, 621 checks**
- `python3 src/verify_bib.py` → **PASS** (27/27 일치: arXiv 20, DOI 7; 27/27 인용; 오류 0)
- `python3 src/check_numbers.py --json` → **PASS (0 mismatches)**: 9게이트, 매크로 **89**, 미사용 0, 수식 주장 **20/20**(표시 수식 16 + 일반 $r$ 인라인 비용식 4), PDF 19쪽
- `tectonic -X compile latex/main.tex` → **19쪽**, TeX 경고 0, Overfull/Underfull 0, 미정의 참조 0, BibTeX 경고 0(`main.blg` 6줄)
- `python3 src/experiments.py --force --workers 4` 2회 + `--merge` → 두 회 병합 JSON 바이트 동일, SHA-256 **`370072dbff01d99d204d38334ae52d30e9dde1da57423fe518ebed71575f28c5`**
  (구 공표값 `6916c403…`은 구 `theory.py` 해시를 담은 provenance였다. `theory.py`의 퇴화 방어 수정으로 코드 해시가 바뀌어 112개 조건을 전수 재실행했고, 측정·이론 값은 그대로다.)
- `python3 src/experiments.py --check` → part provenance PASS (0 problem)
- `python3 src/build_package.py` → ZIP 재빌드(아래 §5)
- `python3 platform/audit_repo.py` → **AUDIT PASS** (개인정보·내부경로 0건)

---

## 1. 중대 결함 (3건 전건 해소)

### M-1 · 명제 5의 일반 $r$ 단일 방어 비용 $K_S(r)$ 오식 — 해소

- **적출 내용**: `latex/main.tex` 명제 5가 $K_S(r)=k_S(\tau_0+\pi_0-r)/\pi_0$로 인쇄되어 있었다.
  올바른 식은 $k_S(1/f_S-1)=k_S(\pi_0/(r-\tau_0)-1)$인데, 원고 식은 $r=0.9$에서 0.028(정답 0.09333)
  을 주고, 같은 명제의 $r=1$ 식(14) $K_S^\star=0.04$와도 모순($0.02$ 대 $0.04$)이었다. 라벨 있는
  표시 수식만 등록하는 `src/formula_claims.py`가 이 인라인 수식을 검사하지 않아 게이트가 놓쳤다.
- **수정**
  1. `latex/main.tex` 명제 5: $K_S(r)=k_S(\pi_0/(r-\tau_0)-1)$ for $r>\tau_0$로 정정(같은 줄의
     $K_R,K_T,K_P$는 독립 유도와 일치해 유지).
  2. `src/formula_claims.py`: 일반 $r$ 단일 비용 4개($K_R,K_T,K_S,K_P$)를 문장 수준 주장
     (`eq:cost_r_provenance`, `eq:cost_r_sanitization`, `eq:cost_r_ttl`, `eq:cost_r_partition`)으로
     등록. 각 주장을 4개 매개변수 점(기준 + 기준 외 3점)에서 ① $r\ne1$ 기점($r=0.9(\tau_0+\pi_0)$)의
     `theory.single_costs(r)`와 ② $r=1$에서 `theory.crit_costs`(식 (14))와 비교해, 일반식이 자기
     특수해와 일치하는지까지 검사한다. 수식 주장 16 → **20개**.
  3. `tests/test_contamination.py`의 수식 주장 개수 기대값 16 → 20.
- **확인**: `formula_claims.status` 20/20 PASS(수정 전 16개, 수정 후 20개). $r=1$에서 4개 일반식이
  모두 식 (14)의 임계 비용과 $10^{-15}$ 이내로 일치.

### M-2 · 명제 1 증명의 $\tau+\pi=1$ 전역 안정성 문장 파손 — 해소

- **적출 내용**: 부록 명제 1 증명의 등식 경우가 "Lyapunov function $V=\frac{w_{\rm eff}}{\gamma}x/m$ line
  is used with LaSalle"로 파손되어 있었다($m=0$에서 발산, 양의 정부호 아님; "line"은 편집 잔여물).
  결론($\tau+\pi\le1$ DFE 전역 점근 안정)은 참.
- **수정**: `latex/main.tex` 명제 1 증명을 다음으로 교체했다.
  "at equality $\tau+\pi=1$ the Lyapunov function $V=x+\frac{\beta_m^{\rm eff}}{\rho}m$ gives
  $\dot V=-\beta_m^{\rm eff}xm-\gamma\tau x^2\le0$ (using … and $\pi=(\beta_m^{\rm eff}/\rho)(w_{\rm eff}/\gamma)=1-\tau$),
  and LaSalle's invariance principle gives $\{(x,m):\dot V=0\}=\{(0,0)\}$ as the largest invariant set
  (if $x=0$ then $\dot x=\beta_m^{\rm eff}m>0$ for $m>0$, and if $m=0$ then $\dot x=\gamma x((1-x)\tau-1)<0$
  for $x>0$ when $\tau\le1$), so $(x,m)\to(0,0)$."
- **확인**: 자체 계산으로 $\dot V$ 항등식 잔차 $<10^{-16}$(3점), 불변집합 논증은 $\tau=0$(이때 $\pi=1$)과
  $\tau>0$ 모두 확인.

### M-3 · $\theta_w\theta_r$ 범위 누락이 명제 3·4·5 본문·증명과 `tab_mix` 캡션에 남음 — 해소

- **적출 내용**: (i) 명제 3 본문의 $\beta_m/\rho$, $w/\gamma$가 $\theta$ 인자를 빠뜨림(붙임 증명은
  $\beta_m^{\rm eff},w_{\rm eff}$로 올바름), (ii) 명제 4 증명의 치환이
  $\pi=\pi_0 f_T f_S f_R$로 $\theta_w\theta_r$ 누락, (iii) 명제 5 증명의 $g$와 `tab_mix` 캡션이
  $f_R[\tau_0f_P+\pi_0 f_Tf_S]\le1$로 기준($\theta_w=\theta_r=1$)에서만 참인 식을 무범위로 인쇄.
- **수정**
  1. 명제 3 본문: "each poisoned note causes $\beta_m^{\rm eff}/\rho$ infections over its lifetime,
     one contaminated agent produces $w_{\rm eff}/\gamma$ notes"로 수정.
  2. 명제 4 증명: "$\tau=\tau_0 f_P f_R$ and $\pi=\pi_0\theta_w\theta_r f_T f_S f_R$ into $\tau+\pi\le1$"로 수정.
  3. 명제 5: 명제 첫머리에 "throughout this proposition $\theta_w=\theta_r=1$ (the scope of the
     combined surface \eqref{eq:combined})" 명시. 증명의 $g$를
     $f_R(\tau_0f_P+\pi_0\theta_w\theta_r f_Tf_S)=r$로 쓰고, 1계 조건 4개도 $\theta_w\theta_r$를 포함해
     기입한 뒤 "at $\theta_w=\theta_r=1$"에서 불변식이 나옴을 명시.
  4. `tab_mix` 캡션(생성기 `build_tables.py`): 결합 임계 곡면을
     $f_R[\tau_0 f_P+\pi_0\theta_w\theta_r f_T f_S]\le1$로 고치고 "every row has the baseline
     permissions $\theta_w=\theta_r=1$"를 덧붙임.
- **확인**: 수정된 `tab_mix.tex`·`main.tex` 재컴파일 후 PDF 19쪽, 수치 감사 PASS(8개 행 값 불변).

---

## 2. 경미 결함 (11건 전건 해소)

| ID | 위치 | 수정 내용 | 확인 |
|---|---|---|---|
| m-1 | `src/make_figures.py` `fig7` | 히스토그램 `bins`를 모든 잔차(양 환경 94점)의 최솟값·최댓값에 여유를 둔 21구간으로 계산하도록 변경 — `de_perm_08`의 −0.01625가 왼쪽 첫 막대로 표시됨(38점 전부 포함) | 그림 재생성 후 `read_file`로 fig7 직접 열어 확인 |
| m-2 | `src/build_tables.py` `tab_branch` | 매개변수 열에 기준과 다른 방어·권한 인자($p,C,f_T,s,\theta_w,\theta_r$)를 자동 표시. `mf_rs_05`가 `$M_0=5$ $p=0.10$`을 명시; 캡션에 "$\lambda=0$ in every row" 추가 | `tab_branch.tex` 13행 확인 |
| m-3 | `src/build_tables.py` `tab_verif` | 캡션에서 "last group's error is dominated by its Monte-Carlo cross-check"를 삭제: MC가 지배하는 그룹은 끝에서 두 번째 `reignition`, 마지막 `monotonicity`는 정확(0)임을 명시. `stability` 행에 $\dagger$를 달고 열 이름을 "max err / margin$^\dagger$"로 바꿔, 그 값이 내부 야코비안 고유값의 최대 실수부(음수가 안정)임을 캡션에 설명. 본문 §6.7에도 한 문장 추가 | `tab_verif.tex`·PDF 확인 |
| m-4 | `latex/main.tex` §6.3 | "(curves) meet the disease-free line exactly where $\tau+\pi=1$"을 삭제하고, 그림 2(b)는 $L=\AmL>0$이므로 $\tau+\pi=1$ 경계에서 $x^\star=(-L+\sqrt{L^2+4L})/2\approx0.181$($x^2+Lx-L=0$의 양의 근)이며 $x=0$은 $\lambda=0$일 때만 만난다고 정정 | 자체 계산 $x^\star(1,0.04)=0.180998$. (감사 보고서가 예시한 $L/(1+L)=0.03846$은 $R=0$ 값이며 $\tau+\pi=1$ 값은 0.181이 맞다 — 지적의 핵심은 옳고 서술을 실제 값으로 고쳤다.) |
| m-5 | `latex/main.tex` 초록·§6.1·fig7 캡션 | 평형 검증 통계의 모집단을 평형 조건으로 명시: 새 매크로 `AmNumEqField`=56, `AmNumEqAgent`=38, `AmNumEqAll`=94를 결과 JSON에서 생성해 "Across the 56 environment-A equilibrium conditions … the 38 environment-B equilibrium conditions"와 fig7 캡션 "over all 94 equilibrium conditions"로 수정. 나머지 18개는 평형이 없는 분기/재발 조건임을 §6.1에 명시 | `check_numbers` PASS, 새 매크로 미사용 0 |
| m-6 | `manuscript_kr.md` | "인쇄된 수식 16개를 세 개의 매개변수 점에서" → "인쇄된 표시 수식 16개와 일반 $r$ 단일 방어 비용식 4개(총 20개)를 기준점 포함 네 개의 매개변수 점에서"로 정정(`POINTS`는 4점) | 문장 확인 |
| m-7 | `src/check_numbers.py` | part 출처 게이트 오류 메시지의 `results/judge_results.json`을 `results/contamination_results.json`으로 정정 | 코드 대조 |
| m-8 | `src/theory.py`, `latex/main.tex` 명제 6, `tests/` | `extinct_fixed_point`: $\tau b=0$이면(허용 영역 $\tau+\pi>1$ 안: $b=0$이면 $\pi=0$, 또는 $\tau=0$) 이차식이 일차식으로 퇴화하므로 $u=(\tau+\pi-1)/B$($B=\tau+\pi+b(1-\tau)$)를 반환 — $b=0$에서 $(\tau-1)/\tau$, $\tau=0$에서 $(\pi-1)/(\pi+b)$. `crit_fT`·`crit_s`·`crit_theta_prod`·`crit_mu`가 $\pi_0=0,\tau_0<1$에서 0 나눗셈 없이 각각 $\infty,0,\infty,0$을 반환하도록 처리. 단위 테스트 `test_branching_degenerate_coefficients`, `test_thresholds_with_zero_memory_channel` 추가(36→38개). 명제 6 본문·증명에 퇴화 경우($\tau b=0$)를 한 문장으로 명시 | pytest 38 passed |
| m-9 | `latex/main.tex` §6.6 | "the bars mark the critical single-defence costs" → "open markers at $r=1$ mark the critical single-defence costs (circle partition, square provenance, upward triangle sanitization, downward triangle TTL) and the star marks the frontier cost at $r=1$"로 그림 5(a) 마커와 일치시킴 | fig5 재생성·육안 대조 |
| m-10 | `latex/main.tex` §6.1, 한계 절 | "consistent with its coarser step and with 30-seed Monte-Carlo noise"를 삭제하고 체계적 음의 편향으로 서술: 새 매크로 `AmNegAgent`=30(평형 편차 38개 중 음수 30개), `AmCiExclAgent`=10(부트스트랩 구간이 닫힌 해를 배제한 조건 10개)을 결과 JSON에서 생성; 원인은 거친 $\Delta t=0.025$의 $O(\Delta t)$ 이산화 오차와 에이전트별 고정 독자·작성자 역할의 작은 기여(동질 폐쇄해 0.24036 대 고정역할 극한 0.23721, 차 −0.00315)이며 잡음이 아님을 명시. 한계 절 `Discretisation` 항목에도 같은 내용 | 자체 계산·저장 결과 대조(30/38, 10/38) |
| m-11 | `latex/main.tex` §2 (및 서론 1문장) | "InjecAgent-style sandboxes \citep{ruan2023identifying}" → "LM-emulated sandboxes \citep{ruan2023identifying}"로 정정(`ruan2023identifying`은 LM-에뮬레이션 샌드박스 ToolEmu 논문). 서론의 "how often a successful injection turns into a harmful tool call"도 두 벤치마크의 공통 주장을 넘지 않도록 "measure harmful tool use and attack success"로 다듬음 | `refs.bib` 제목 대조, `verify_bib.py` PASS |

추가(감사 §11 권고 6, 상태 최신화): 초록 마지막 문장·한계 절 `No third-party audit…` 항목·부록 재현 절의 감사 문장을 **1차 제3자 감사 수행·결함 전건 수정, 수정본 재감사·인간 동료심사·현장 데이터는 미수행**으로 갱신했다. 명제 2의 비중 식에는 "$x^\star>0$" 범위를 명시했다(감사 §6의 각주: $x^\star=0$에서 $s_{\rm ext}=0/0$).

---

## 3. 공통 교훈 선별 (`knowledge/LESSONS_LEARNED.md`)

`TH-Lab/AGENTS.md` §2 원칙에 따라 일회성 항목과 기존 교훈과 중복되는 항목은 교훈으로 추가하지 않고 본 스터디 코드·원고·시험에서만 고쳤다.

- **추가한 교훈(후속 연구 공통 적용)**
  - **L-86** · 일반 $r$ 닫힌 식이 명제 본문(인라인)에 있어 수식 게이트를 빠져나가고 자기 $r=1$ 특수해와 모순 — 표시 수식만이 아니라 명제 인라인 식도 문장 수준 주장으로 등록하고, 일반식을 경계값($r=1$)과 $r\ne1$ 양쪽에서 특수해와 비교하라.
  - **L-87** · 명시한 영역 안에서 최고차 계수가 0이 되는 닫힌 이차식 근(퇴화 경계) — 계수·분모가 0이 되는 경계 매개변수값을 찾아 퇴화 분기를 명시·시험하라($\tau b=0$, $\pi_0=0$).
  - **L-88** · 잡음으로 설명한 잔차가 사실은 체계적 편향 — 잔차를 잡음이라 부르기 전에 부호 비대칭·CI 배제 개수·정련 수렴을 확인하고, 체계적 부호에는 메커니즘(이산화·이질성)을 제시하라.
  - **L-83 확장** · 수치 감사가 보지 못하는 캡션·그림 서술: 캡션의 그룹 귀속("마지막 그룹"), 그림 마커 서술, "all N conditions"의 분모(정의되는 부분집합 수)는 데이터에서 검증하거나 생성하라.
- **중복이라 제외(수정만 함)**: M-2는 L-66(참인 정리에 거짓 증명 문장), M-3는 L-85(축약 유도식의 범위 누락 재발), m-2는 L-39(표 행의 매개변수 누락). m-1·m-3 표기·m-4·m-6·m-7·m-9·m-11은 일회성 문장·표기 오류이거나 L-83/L-39가 이미 덮는 유형으로 개별 추가하지 않았다.

---

## 4. 재검증 절차(재현용 명령)

```bash
cd studies/2026-12-agent-memory-tool-contamination
python3 src/experiments.py --force --workers 4 && python3 src/experiments.py --merge   # 2회 반복 → 바이트 동일
python3 src/experiments.py --check
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/build_tables.py && python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 -m pytest -q tests
python3 src/build_package.py
python3 ../../platform/audit_repo.py
```

그림은 재생성 후 `figures/fig7_validation.png` 등 7개를 `read_file`로 직접 열어 확인했다(특히 fig7(b)가 −0.01625 막대까지 누락 없이 표시됨).

---

## 5. 패키지·산출물

- `agent_memory_contamination_package.zip`을 `src/build_package.py`로 재빌드했다. 이번 수정으로
  `audit_response.md`와 `independent_verification_report.md`를 패키지 상단 목록에 포함했다(이전 판본에는
  빠져 있었다). ZIP은 164개 항목, 단일 최상위 폴더 `agent-memory-tool-contamination/`, 정렬된 항목, 각 항목이 폴더
  파일과 바이트 동일, `testzip() is None`, `__pycache__`·`.pytest_cache`·로그 0건이다.
- 개정 PDF: `latex/main.pdf` (19쪽) · 국문 요약: `manuscript_kr.md` · ZIP: `agent_memory_contamination_package.zip`
- 갱신 문서: `README.md`, `README.ko.md`, `manuscript_kr.md`, `AUDIT_CHECKLIST.md`, `audit_response.md`,
  `knowledge/RESEARCH_INDEX.json`(S13), `knowledge/LESSONS_LEARNED.md`(L-86~L-88, L-83 확장).
- `TH-Lab/docs/`는 수정하지 않았고 커밋·푸시도 하지 않았다.

---

## 6. 하지 않은 것 (남은 한계)

- **수정본 재감사 없음.** 이 보고서에 답하는 1차 감사는 이전 판본을 대상으로 했다. 수정본에 대한
  제3자 재감사는 수행하지 않았다.
- **인간 동료심사·전문가 검토 없음.** 모형 선택(평균장, 균일 혼합, 푸아송 접촉, 지수 회복, 볼록 비용)의
  적절성은 이 수정으로 검증되지 않는다.
- **실제 LLM 에이전트·현장 데이터 없음.** 매개변수와 비용 계수는 예시값이며, "어떤 실무 결정이
  바뀌는가"는 여전히 조건부 가설이다.
- **감사와 수정이 같은 한계를 공유할 수 있다.** 수정 검증은 기계 게이트와 자체 재계산이며, 독립 스크립트가
  같은 맹점을 공유할 가능성은 남는다.
