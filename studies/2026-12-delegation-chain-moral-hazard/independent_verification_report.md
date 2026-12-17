# Independent verification and replay record — delegation-chain-moral-hazard

> **This file now has five parts.** Part I (the sections below, §1–§5) is the author-side
automated verification and replay record, preserved unchanged. Part II is the **third-party
adversarial independent verification** performed on 2026-12-17 in a separate isolated copy;
it is the binding third-party verdict and lists the defects that Part I's gates did not catch.
Part III (after Part II) records the remediation of every Part II defect and the gates re-run
afterwards. Part IV is the **round-2 adversarial re-audit** of the corrected manuscript
(8.5/10: 0 critical, 0 major, 7 new minor items N1–N7). Part V records the remediation of
N1–N7 and the gates re-run afterwards. Parts I–IV are kept as the record of their dates;
Part V is the current state.

Date: 2026-12-17. Author-side automated verification only: no third-party adversarial
agent audit and no human peer review were performed for this study. Everything below
was executed in the study folder on CPU.

## 1. Gates executed

| Gate | Command | Result |
|---|---|---|
| Unit tests | `python3 -m pytest -q tests` | 37 passed |
| Independent numerical verifier | `python3 src/verify_theory.py` | PASS, 11/11 check groups |
| Number audit | `python3 src/check_numbers.py --json` | PASS (0 mismatches): 162 macros, 16 tables, 21-page PDF, 0 formula mismatches |
| Bibliography | `python3 src/verify_bib.py` | PASS 17/17 (9 arXiv + 8 Crossref) |
| LaTeX | `tectonic -X compile latex/main.tex` | 21 pages, 0 Overfull, 0 Underfull, 0 Missing character, 0 undefined references |
| Figures | `python3 src/make_figures.py` + visual inspection of the 8 PNG previews | no overlapping labels (two annotation collisions fixed) |
| Platform gate | `python3 platform/audit_repo.py` | AUDIT PASS (privacy/path scan 0 hits) |
| Package | `python3 src/build_package.py` | ZIP entries byte-identical to the folder files, `testzip() is None` |

## 2. Independent numerical verifier (`src/verify_theory.py`)

The verifier shares no algebra with `theory.py`:

| Check group | Route | Result |
|---|---|---|
| `tree` | explicit recursive level count; brute-force scan of depth/width thresholds | pass (0 errors) |
| `payoff_equilibria` | `Delta(x)` re-summed over the exact Binomial(N-1, 1-x) distribution on 400 random parameter draws; root by bisection | max abs diff 3.6e-15, max root error 3.3e-16 |
| `thresholds` | IC boundary, `kappa*` by bisection, `kappa_rec` by evaluating `Delta(0)`, escrow `w*` | pass |
| `tipping` | RK4 integration of the replicator flow + bisection of the basin boundary | max error 3.1e-13 |
| `attribution_mc` | 200,000-draw Monte-Carlo liability under ATT vs closed form | max abs error 5.8e-4 |
| `shapley` | brute-force Shapley value over all permutations (N=3,4,5) and ATT/SH expectation match | pass |
| `budget_thresholds` | pool minimum, audit minimum, harm threshold, escrow budget by bisection | pass |
| `comparative_statics` | central finite differences of the three exchange rates | relative errors 6.6e-12 and 1.4e-11 |
| `agency_grid` | bang-bang monitoring check on a 2001-point `p_A` grid | pass |
| `simulator_batch` | the simulator's own batch sampler vs the closed-form `Delta(x)` for all five rules | max abs gap 0.0082 |
| `parallel` | DP vs brute-force enumeration of all deterministic policies (K=3, b=2), Monte Carlo forward evaluation, closed-form threshold checks | pass |

## 3. Deterministic replay

- Merged results JSON `results/delegation_chain_results.json`: re-merging from the stored part
  files reproduces the file byte for byte (SHA-256 `2b107fae89d7e3513ca1d65b2b143de9547d5d9e85e6a7616b7e9e2d548e7952`).
  The hash is tied to the stored parts because each part file records wall-clock `runtime_s`.
- Eight conditions were re-run from their seeds (`depth_5`, `att_N12_0p1`, `esc_N12_w1p5`,
  `tip_N2_x0p3`, `drift_eq_8_0p9_0p0`, `par_protocols`, `sh_N20`, `hyst_loop`): every field
  except wall-clock `runtime_s` is identical to the stored part.
- The 30 seeds per condition are 30 parallel trajectories advanced from the single protocol
  seed 20261216 with common random numbers across conditions.

## 4. Defects found and fixed during the study

| # | Defect | How found | Fix |
|---|---|---|---|
| 1 | The parallel-worker DP objective used additive expected harm `h p_h s_sigma` while the terminal/spot protocols used `h * P(at least one defect)`; the brute-force DP check disagreed (1.342 vs 1.324) | unit test `test_parallel_dp_vs_bruteforce` and the verifier's `parallel` group | harm defined once as `h x E[number of unrepaired defects]` in every protocol; `P(any defect)` kept only as the separately named safety metric; recorded as LESSONS L-35 |
| 2 | The escrow was first written as a cap on the shared pool `lambda = min(F/N, w)`, which can only lower the deviator's liability; at N=12 the sweep showed zero verification for every `w` | first escrow sweep returned `x = 0` for all w | escrow redefined as a per-agent bond forfeited in full on a detected violation (`lambda = w`); re-derived `w* = c/(p_A p_0)` and re-ran the sweep; recorded as LESSONS L-34 |
| 3 | After adding `z_clip` to the stored `hyper.env` block of chain parts, the replay diff failed for saved conditions although the numbers were unchanged | replay diff after the metadata edit | all 121 conditions re-run with `--force`; recorded as LESSONS L-36 |
| 4 | Hysteresis stayed at `x = 1.000` across the threshold crossing because the logit clip (25) saturated | inspection of the block marks | `z_clip = 8` for the hysteresis condition: block end at F=4 is 0.197, as the threshold F*=5 predicts |
| 5 | LaTeX build errors from underscores in generated tables (`pA_N6`, `tip_N2`) and a doubled backslash in the `tab_parF` header | Tectonic compile | table labels rewritten (`$p_A$ ($N=6$)`, `$N=2$`), header fixed |
| 6 | Three Overfull hboxes (a display formula paragraph, a `\texttt` path, an appendix line) | Tectonic log | sentences rephrased; 0 Overfull after the fix |
| 7 | Annotation overlaps in fig1(b) and fig4(b) | visual inspection of PNG previews | annotation offsets adjusted; coincident SH/JS markers replaced by a text label |
| 8 | A unit test used `kappa = 0` with the SH rule and an out-of-range `c` for the N=2 tipping point | pytest | test parameters corrected (`kappa=1.0`, `c=1.5`) |

## 5. Known gaps of this verification

- No third-party adversarial reviewer (separate agent, isolated copy) audited this study.
- No human peer review.
- The independent verifier checks algebra and conventions, not the modeling choices.
- The replay check was run on 8 of the 121 conditions plus a full re-merge.

---
---

# Part II — 제3자 적대적 독립 검증

**검증자**: 별도 검증 에이전트(제작·패치 과정에 관여하지 않았고, `src/theory.py`와 코드 경로를
공유하지 않음). 격리 사본에서만 실행했다.
**검증일**: 2026-12-17 (KST)
**대상**: `studies/2026-12-delegation-chain-moral-hazard` (커밋 상태 그대로)
**격리 사본**: 작업공간 밖에 만든 임시 폴더(검증 후 삭제). 원본 `src/`·`latex/`·`results/`·`docs/`는
읽기만 했고, 커밋·푸시·수정은 하지 않았다.

## II.1 종합 판정

| 항목 | 결과 |
|---|---|
| 종합 점수 | **6.5 / 10** |
| 치명 | **0건** |
| 중대 | **6건** |
| 경미 | **11건** |
| 재현성 | 121개 조건 전부 수치 일치(`runtime_s` 제외), 그림 8개 바이트 동일, 병합 결정적 |
| 수학 | 명제 1·3·5·7과 따름정리 1은 옳고 독립 확인됨. 명제 2(iii)·4(ii)·6(iii)에 명제 수준 오류 |
| 데이터 조작·날조 | 발견되지 않음 |
| 투고 판단 | 중대 6건을 고친 뒤 arXiv/워크숍 가능. 현재 상태로는 심사에서 반드시 지적됨 |

한 줄 요약: **계산은 전부 재현되고 핵심 정리(`N*` 붕괴 경계, `x*`, `kappa*`, `w*`, `1/N` 희석)는
옳지만, 명제 3곳, 병렬 감사 IC 1곳, 시뮬레이션 서술 2곳, 표 1개가 틀렸다.**

## II.2 실행한 게이트 (격리 사본, 원본과 같은 파일)

| 게이트 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q` | 37 passed (3.40 s) |
| 독립 수치 검증기 | `python3 src/verify_theory.py` | VERDICT PASS, 11/11 검사군 |
| 실험 전수 재실행 | `python3 src/experiments.py --group all --workers 4` | 121개 조건, 16.6 s |
| 병합 | `python3 src/experiments.py --merge` | 결정적(연속 2회 동일 SHA-256 `bd7ba11a…`) |
| 수치 감사 | `python3 src/check_numbers.py --json` | PASS, 불일치 0, 매크로 162, PDF 21쪽 |
| 서지 | `python3 src/verify_bib.py` | PASS 17/17 |
| LaTeX | `tectonic -X compile latex/main.tex` | 21쪽, Overfull·Underfull·Missing character·미정의 참조 0 |
| 그림 | `python3 src/make_figures.py` | 8개 재생성 결과 **바이트 동일** |
| 플랫폼 | `python3 platform/audit_repo.py` | AUDIT PASS, 개인정보·경로 스캔 0건 |
| 패키지 | 압축 엔트리 해시 대조 | 180개, `testzip() is None`, 폴더 파일과 전부 바이트 동일 |

## II.3 재현성·수치 일치

- **표본이 아니라 전수 재실행.** 121개 조건을 사본에서 시드 그대로 다시 돌리고 병합한 뒤, 저장된
  `results/delegation_chain_results.json`과 조건별 전 필드를 비교했다(벽시계 `runtime_s` 제외).
  **121개 중 0개가 다르고**, `meta`·`theory` 블록도 동일하다. 저자측 기록이 8개 조건만 재실행한
  것보다 강한 검사다.
- **병합 결정성.** `--merge`를 연속 두 번 실행하면 같은 SHA-256
  (`bd7ba11a86448c48b764abc52c3884635f16aab1c6defaa22b53c05f9959d65c`)이 나온다. 저장 파일의 해시
  `2b107fae…`와 다른 이유는 각 part 파일이 자기 `runtime_s`를 기록하기 때문이며, Part I의 설명과 일치한다.
- **그림** 8개가 바이트 단위로 재생성된다 — 플로팅 경로에 숨은 난수가 없다.
- **표·매크로**도 재생성 결과가 동일하다(`check_numbers`가 변경 0건 보고).
- **PDF**: 21쪽, 넘치는 상자·빠진 글리프·미정의 참조 0.
- part 파일·병합 JSON·그림·PDF·ZIP이 서로 정합하며, ZIP은 폴더와 바이트 동일하다.

## II.4 결함 목록

심각도 기준: **치명** = 핵심 결과나 데이터를 무효화, **중대** = 투고 전 반드시 고쳐야 하는 거짓·불일치
서술·수식·표, **경미** = 표현·표기·위생.

### 중대 (6)

**M1. 명제 2(iii)과 그 증명: 감사확률 상한을 `N*`와 등치한 것이 `1/p_A`배 틀렸다.**
`latex/main.tex:280-281`(명제, 4쪽)과 `:945`(증명, 20쪽)에
`p_A^{min}(N)=cN/(p_0F_max) ≤ 1 ⟺ N ≤ p_0F_max/c = N*`가 인쇄돼 있다. 그러나 `N* = p_A p_0 F/c`이므로
`p_A^{min} ≤ 1`의 조건은 `N ≤ N*/p_A = p_0F_max/c`, 기준값에서 **16**이지 8이 아니다. 논문 자체의
표 2가 이 등식과 모순된다(`N=12`에서 `p_A^{min}=0.75`, `N=16`에서 `1.00`인데 둘 다 `N*=8`보다 크다).
`tests/test_delegation.py`(`p_A_min(16) == 1.0`, `p_A_min(20) > 1`)는 이미 올바른 상한을 담고 있어
원고만 틀렸다. 수정: `= N*`를 `= N*/p_A`로 바꾸고 `p_A^{min}(N*) = p_A`임을 밝힌다.

**M2. 명제 6(iii): 최적 깊이는 깊이 상한이 아니고, 제시한 이유도 틀렸다.**
`latex/main.tex:432-434`(7쪽): "the optimal depth is the depth cap of Corollary 1: the largest tree with
`N ≤ N*`. Delegating deeper is never optimal, because the audit probability needed would exceed one."
두 가지가 문제다. (a) 감사확률은 `N=9..16`에서 1을 넘지 않는다(`p_A^{min}(12)=0.75`). 1을 넘는 것은
`N≥17`부터이며 이는 M1의 재발이다. (b) 결론이 논문 자체 수치와 모순된다. 기준값에서
`W_verify(8)=5.80 < W_collapse(9)=6.60 < W_collapse(12)=9.60`(표 2)이고, `W_collapse(N)=vN-p_0H`는
`v>0`일 때 `N`에 대해 비유계이므로 **이 모형에는 유한한 최적 깊이가 아예 없다.** 방어 가능한 진술은
논문이 다른 곳에서 이미 옳게 계산한 "검증이 붕괴보다 이득인 최대 `N`은 `N_w=8`"
(`p_0H-cN ≥ a p_A^{min}(N)`)이지, 주인의 최적 깊이가 아니다.

**M3. 명제 4(ii): "0 for a verifier"가 틀렸다.**
`latex/main.tex:367`(6쪽): "`F kappa/|S| + (1-kappa)F/N` for a culprit and **0 for a verifier**".
ATT(`kappa`)·SH(`kappa`)에서 검증자는 위반이 적발될 때마다 `(1-kappa)F/N`을 낸다. 0이 되는 것은
`kappa=1`일 때뿐이다. 같은 명제의 증명(20쪽)은 "a verifier pays `(1-kappa)F/N` under both rules"라고
옳게 적고 있어, **명제가 자기 증명과 모순**된다. 수정: "`0` for a verifier only at `kappa=1`".

**M4. 6절 말단 감사 IC: 균등 분할 `F/K`가 인쇄식에서 빠졌다.**
`latex/main.tex:773-775`(16쪽): "on detection the pool `F` is split equally among the `K` workers, so the
IC is `tau F p_h (1-p_h(1-x))^{K-1} ≥ c`". 균등 분할이면 IC는 `tau (F/K) p_h (…) ≥ c`, 즉
`tau ≥ cK/(p_h F) = 0.500`이며 이것이 표 14(16쪽)의 값과 정확히 같다. 인쇄식대로 계산하면
`tau* = c/(p_h F) = 0.125`로 보고값 `0.500`의 `1/K = 1/4`이 된다. 코드(`env_parallel.terminal_diff`)와
수치는 옳고 인쇄 수식만 틀렸으며, `src/formula_claims.py`가 병렬 IC들을 검사하지 않아 걸러지지 않았다.

**M5. 5.2절: 경계 셀 `F=15`는 시드가 갈리지 않았고, `0.0050`은 검증률이 아니다.**
`latex/main.tex:587-588`(10쪽): "When the parameter is placed exactly on the boundary (`F=15`, `c=0.33`)
the run splits across seeds (verify rates 0.0050 and 0.13), as a boundary equilibrium should."
`F=15`는 30개 시드 전부 붕괴다(`verify_rate = 0.00`, `x_min = x_max = 0.0000`, `n_collapsed = 30`).
`0.0050`은 시드 비율이 아니라 **Polyak x 평균**이다. 시드가 갈리는 것은 `c=0.33`뿐이다
(`verify_rate = 0.13`, `x` 범위 0.000–0.957). `N=N*`의 약한 균형은 `(0,1)`에서 `Delta(x)<0`이라
분기를 만들지 못한다.

**M6. 표 7(`tab_tune`): 스윕한 도구 값 열이 없어 행을 구분할 수 없다.**
`latex/tables/tab_tune.tex`(11쪽)의 열은 `sweep | N | closed-form threshold | x | verify rate`뿐이고
`p_A`·`F`·`c`의 값 열이 없다. `p_A (N = 6)`이라는 같은 라벨의 행이 8개인데 임계값은 같고 비율만 다르다.
`src/build_tables.py:591`에서 값을 읽어 놓고(`val = c["hyper"]["params"][key]`) 출력하지 않았다 — 열이
누락된 것이다. 5.2절 본문에는 값이 있지만 표만으로는 어떤 행이 어느 값인지 알 수 없다.

### 경미 (11)

**m1.** 초록 1쪽(`main.tex:62`): "the **stable** interior tipping point is `x*`"가 명제 1(iii)과 그 증명
("the root is repelling", 즉 불안정)과 모순된다. `manuscript_kr.md`는 "불안정"으로 옳게 적었다.

**m2.** 한계 18쪽(`main.tex:880`): "(the binary-action limit in the appendix is the same game)" —
부록 A에는 명제 1–7과 따름정리 1의 증명만 있고 이진 행동 극한 절이 없다.

**m3.** 표 4·5(`tab_depth`, `tab_width`) 9쪽: `x*` 열에 **`nan`이 10번** 인쇄된다(`N ≥ N*`). 원인은
`build_tables.py`의 `if t.get("x_star")`가 `float('nan')`을 참으로 보기 때문이다. `D=1` 행처럼 `---`여야 한다.

**m4.** 5.5절 13쪽(`main.tex:690-692`): "A late switch to `kappa=0.8` … pulls the collapsed chain back
**across the tipping point `x*=0.794`**". `0.794`는 `kappa=0`일 때의 이론값(`(N/N*)^{1/(N-1)}`)이고
`kappa=0.8`의 값이 아니다. `kappa=0.8`에는 내부 팁포인트가 없다(`Delta(0)=0.15>0`, `[0,1]` 전체에서
`Delta>0`). 따라서 회복은 임계 통과가 아니다. 회복 라운드(`1710`)와 최종값(`1.000`)은 맞다.

**m5.** 표 15(`tab_parF`, 16쪽)과 그림 7(a): 말단 감사(`T`)의 두 항목이 실행 불가능한데 표시가 없다.
`F=2`에서 `T cost = 2.500`, `F=4`에서 `1.250`, 즉 `tau* = 2.5`, `1.25 > 1`이다. `a_T·1 = 1`을 넘는
감시 비용은 살 수 없다. 코드에는 `feasible` 플래그(`terminal_min_cost`)가 있는데 표에 나오지 않는다.

**m6.** 표 11(`tab_rec`, 14쪽): 마지막 행 `late switch (kappa=0.8 at round 600)`이 "final `x`"로
표기됐는데 값은 `0.308`(Polyak 평균)이고 옆의 `verify rate`는 `1.00`이다. 본문의 `x_final`은 `1.000`이라
셀과 라벨이 어긋난다.

**m7.** 표 12(`tab_hyst`, 15쪽): `N*=p_Ap_0F/c` 열이 **하강 구간** `F`만으로 계산됐는데 두 구간에 걸쳐
있다. 5번 블록은 `1.6`인데 본문이 쓰는 상승 구간 `F=16`은 `12.8`이다.

**m8.** 표 10(`tab_rules`, 13쪽): 조건 열이 `(D,M)` 대신 파이썬 리스트(`[2, 11]`, `[2, 15]` …)로
인쇄된다. `ESC w=1.25, N=20` 행은 `x=0.972`와 `verify rate 0.83`을 설명 없이 같이 보인다.

**m9.** `latex/refs.bib`에 인용되지 않는 `zhuge2024agentjudge`가 있다. 인쇄된 참고문헌은 16개인데
README·AUDIT_CHECKLIST는 "17/17 검증"이라고 적는다. `.bib` 기준으로는 맞지만 원고 서지 기준은 아니다.

**m10.** 명칭: `0.025`를 내는 "exact-DP contract"는 **정적 확률화** 선형계획의 최적해
(`p_f=0.0625`, `p_c=0`)이고, 결정적 DP 정책의 결과가 아니다. 약정 아래 `b=4`인 DP 정책은 플래그된
워커를 모두 감사해 `0.4741`(`dp_eq_b4`)이 든다(약 19배). 말단 감사 대비 20배라는 산술은 맞지만 명칭이
두 대상을 뭉뚱그렸고, T·L은 *결함*을, R·D는 *행위*를 감사하는 서로 다른 기술이라는 점도 한 문장 필요하다.

**m11.** 표현·위생: 10쪽 "where 0.57 **of the seeds** verify"(→ "57% of the seeds");
`src/verify_theory.py`의 `check_attribution_mc`에 `d_mc = -p.c - p.p_A*p.p0*D_by_sum(...)*0 + ...`
(0을 곱하는 무효 코드)가, `check_budget_and_thresholds`에 쓰지 않는 `ic_lo`가 남아 있다.

## II.5 명제별 수학 감사

방법: 모든 주장을 `theory.py`가 아니라 **모형 정의**에서 다시 유도했다. 각 책임 규칙에 대해 초점
에이전트의 두 반사실 보수를 다른 에이전트의 `2^(N-1)` 순수 행동 프로파일 전수 열거로 계산하고(책임
규칙은 원고 본문에서 옮김), `N ≤ 6`에서 무작위 매개변수 60회, 원고의 닫힌 해는 별도로 구현했다.
전수 열거와 닫힌 해의 최대 절대차는 다섯 규칙 전체에서 **1.78e-15**다. 균형·임계값은 그 열거된
`Delta`에 대한 이분법으로 구했다. 추가로 `dx/dt = x(1-x)Delta(x)`의 독립 ODE 적분(scipy, 연구 코드
미사용)으로 시뮬레이션 경계를 다시 확인했다. 스크립트와 출력은
`evidence/study7-audit/audit_indep.py`, `evidence/study7-audit/audit_output.txt`에 남겼다.

| 주장 | 판정 | 독립 근거 |
|---|---|---|
| 명제 1(i) 모든 `N`에서 전원 지름길이 NE | 옳음 | 직접 최적반응 |
| 명제 1(ii) 전원 검증이 NE ⟺ `N ≤ N*` | 옳음 | `N=6`에서 `Delta(1)=+0.0833`, `N=9`에서 `-0.0278` |
| 명제 1(iii) `x*` 유일·불안정 | 옳음 | `N=2,4,6,7` 이분법 근이 `x*`와 1e-9 이내, `Delta` 단조증가 |
| 명제 1(iv) `N>N*`이면 전원 지름길이 유일한 순수 NE | 옳음 | 전원 검증 실패, 혼합 순수 프로파일도 실패(최약 고리) |
| 명제 1(v) `Q*` | 옳음 | 대입 |
| 따름정리 1 `D*(M)` | 옳음 | `M ≤ 6`, `D ≤ 40` 완전탐색; `D*(1,2,3)=8,3,2` |
| 명제 2(i) 최우선 `cN ≤ p_0H` | 옳음 | — |
| 명제 2(ii) 책임 예산 | 옳음 | `F_min(12)=15` |
| **명제 2(iii) `p_A^min≤1 ⟺ N≤N*`** | **틀림(M1)** | 실제 상한 `N*/p_A=16`; 표 2가 반증 |
| 명제 2(iii) `AC(N)=acN/(p_0F_max)` | 옳음 | `N=4,8,16`에서 0.10 / 0.20 / 0.40 |
| 명제 2(iv) `H_min(N)` | 옳음 | `H_min(8)=5.5`, `H_min(12)=8.25` |
| 명제 2(v) 일반 규칙 `N → N/ell(N)` | 옳음 | — |
| 명제 3(i)–(iv) `kappa*`, `N_att`, `Delta(x)`, `kappa_rec` | 옳음 | `kappa*(12)=0.045455`가 이분법 IC 경계와 일치; `N_att(0.05)=12.67`이 정수 경계 12를 감쌈; `kappa_rec(4)=0.5`에서 `Delta(0)=0` |
| 명제 4(i) 샤플리 값 `= 1/|S|` | 옳음 | `N=3,4,5` 모든 부분집합, 모든 순열 완전탐색 |
| **명제 4(ii) "검증자는 0"** | **틀림(M3)** | `kappa=0.5`에서 검증자 책임 `(1-kappa)F/N = 0.4167` |
| 명제 4(iii) SH(1)은 `N` 무관, `c ≤ A` | 옳음 | `N=20`에서 `Delta(1)=1.75`, `N=4`와 동일 |
| 명제 4(iv) JS 노출 | 옳음 | 검증자 책임 `min(F,w)`, 손실 `p_Ap_0 min(F,w)(1-x^{N-1})` |
| 명제 5(i)–(iv) 보증금 | 옳음 | `N=4,12,20`에서 `w*=1.25`일 때 IC 정확; `w=1.5`에서 `x*=(w*/w)^{1/(N-1)}` |
| 명제 6(i) 뱅뱅 | 옳음(증명이 진술을 보완) | 격자 최적점이 `p_A^min(6)=0.375` |
| 명제 6(ii) 후생 조건 | 옳음 | `H_min` 동치 확인 |
| **명제 6(iii) 최적 깊이 = 상한** | **틀림(M2)** | `W_collapse(9)=6.60 > W_verify(8)=5.80`, `N`에 대해 비유계 |
| 명제 7(i)–(iii) 교환율 | 옳음 | 유한차분이 `-20.0`, `-0.017045`, `-2.12` 재현 |
| 부록 A 증명 | 명제 2(iii)·4(ii)(증명이 진술과 모순)·6(iii) 외에는 옳음 | 줄 단위 대조 |

명제 1·3·5·7과 따름정리 1의 대수는 옳고, 명제 3(iv)의 이항 부분분수 항등식과 명제 4(i)의 널 플레이어
논법도 바르게 쓰였다. 명제 2(iii)의 증명에 같은 `p_0F_max/c = N*` 실수가 있고, 명제 6(iii)의 증명도
"the constraint bounds `N` by `N*`"로 그것을 되풀이한다.

## II.6 시뮬레이터·병렬 환경 감사

- **체인 시뮬레이터.** 배치 추정량이 다섯 규칙 모두에서 닫힌 해 `Delta(x)`의 불편추정량임을 독립
  확인했다(저장된 드리프트 표의 최대 격차 0.0071은 몬테카를로 오차 범위). 동역학은 문서화된 대로
  `z=logit(x)`의 오일러 스텝이다. 독립 ODE가 논문의 정성적 경계를 모두 재현한다: `x_0=0.995`에서
  `N ≤ 7` 검증·`N=8` 붕괴, `N=12` 귀속은 `kappa ≤ 0.07` 붕괴·`0.08` 검증(유역 경계 `0.0702`),
  `N=12` 보증금은 `w=1.2` 붕괴·`1.3` 검증, `N=4` 회복은 `kappa=0.3` 붕괴·`0.5` 회복.
- **경계 위의 셀은 지평 의존적이다.** `N=8`, `w=1.25`, `F=15`는 약한 균형(`Delta(1)=0`)이고 `x=1`
  아래에서 흐름이 내려간다. `w=1.25`의 "검증"(`2000`라운드 후 `x=0.998`)과 `N=8`의 `x=0.242`는
  유한 지평 관측이다. 논문은 `N=8`에 대해서만 이를 밝히는데, 나머지 약한 셀에도 한 문장이 필요하다.
- **병렬 환경.** 논문의 DP 점화식이 코드와 일치하고, 무약정 혼합 균형(`x=0.9383`, `s_flag=0.2083`,
  `p_f=0.0625`, 안전성 `0.9094`), 몬테카를로 전방 평가(`0.8493` 대 `0.8486`), `T`·`L`·`R`의
  `tau`·`b` 값이 모두 재현된다(인쇄식 오류 M4 제외). `F` 스케일링 서술도 실행 가능 구간에서는 맞다.
  남는 것은 인쇄 IC(M4), 실행 불가 `T` 항목(m5), "exact-DP" 명칭(m10)이다.

## II.7 그림·표·문서

- PNG 그림 8개를 모두 육안 검토했다. 겹친 라벨은 없고, 그림 4(b)·1(b)의 주석은 데이터 옆에 놓였다.
  그림 1(b)의 로그 축이 트리 쌍을 오른쪽에 몰아 놓았지만 판독에는 지장이 없다.
- 생성 표 16개는 JSON·본문과 정합하다. 예외는 표 7(M6), 표 11(m6), 표 12(m7), 표 10(m8),
  표 15(m5), 그리고 `nan` 셀(m3)이다.
- `README.md`·`README.ko.md`·`manuscript_kr.md`의 핵심 수치는 원고와 같고, 결과 JSON과 대조해
  낡은 값을 찾지 못했다(121 조건, 30 시드, 650만 시드-라운드, 매크로 162, 표 16, 그림 8, 21쪽,
  드리프트 0.0071/0.0019, 보증금 1.25/1.20, 귀속 0.05/0.08, 병렬 20배). 다만 `manuscript_kr.md`가
  틀린 명제 6(iii)("최적 깊이는 깊이 상한이다")을 그대로 옮겼으므로 M1–M3과 함께 고쳐야 한다.
- `AUDIT_CHECKLIST.md`와 두 README는 아직 "제3자 적대적 검증 미실시"라고 적고 있다. 이 보고서가
  생겼으니 그 줄과 유보 항목을 갱신하고 ZIP을 다시 빌드해야 한다(II.10).

## II.8 개인정보·패키지 위생

- 모든 텍스트 파일, ZIP 엔트리, PDF 텍스트를 작업공간 절대경로, 저장소 이름, 저자 한글 이름,
  전화·메일 패턴, 홈 경로로 독립 스캔했다: **0건**. `TH-Lab`은 `src/verify_bib.py`의 User-Agent
  문자열 하나뿐이고, 남는 핸들은 의도된 저자 표기 `TechforHuman (@NewtechforLife)`다.
- `delegation_chain_package.zip`: 180개 엔트리, `testzip() is None`, 정렬됨, 폴더 파일과 전부 바이트
  동일, `__pycache__`·`.pytest_cache`·LaTeX 로그 없음.
- `platform/audit_repo.py`도 개인정보·경로 0건으로 AUDIT PASS를 보고한다.

## II.9 이 검증의 한계

- 사람 피어리뷰는 없다. 모형 선택(최약 고리, 이진 행동, 단일 말단 감사, 단일 프로토콜 시드의 30
  궤적)은 내적 정합성만 보았고 옳고 그름을 판정하지 않았다.
- 병렬 환경의 네 계약군 비교는 내적 정합성과 산술만 확인했다. 네 계약군이 올바른 비교 집합인지는
  판단하지 않았다.
- 전수 열거는 `N ≤ 6`(`2^{N-1} ≤ 32` 프로파일)까지다. 더 큰 `N`은 단일 이탈 조건과, 열거가 검증한
  닫힌 해로 확인했다.

## II.10 필수 후속 조치 (우선순위)

1. M1(`N*/p_A`), M2("최적 깊이 = 상한" 삭제, `N_w` 유지), M3(검증자 책임), M4(말단 IC의 `F/K`),
   M5(`F=15` 문장), M6(표 7의 도구 값 열)를 고친다. `build_tables.py` → `check_numbers.py` →
   `tectonic`을 다시 돌리고 표·PDF를 재확인한다.
2. m1–m8(초록 표현, 부록 참조, `nan` 셀, 늦은 전환 문장, 실행 가능 표시, 표 11 라벨, 표 12 헤더,
   표 10 서식)을 고친다.
3. `src/formula_claims.py`를 네 개 병렬 IC와 `p_A^min ≤ 1` 동치까지 확장해 같은 부류의 오류가 기계적으로
   걸리게 한다.
4. `README.md`·`README.ko.md`·`AUDIT_CHECKLIST.md`(제3자 감사 완료 반영), `manuscript_kr.md`(M1–M3)를
   갱신하고 `python3 src/build_package.py`로 ZIP을 다시 빌드한다. 이 보고서가 패키지 포함 목록에 있어
   ZIP이 낡기 때문이다. **검증자는 하지 않았다** — 브리프가 연구 산출물 수정을 금지한다.
5. 수정 후에는 arXiv 프리프린트나 워크숍 투고가 방어 가능하다. 핵심 경계 결과와 수치 장치는 건전하다.

## II.11 요구 3항 요약

**1. 연구주제** — 주인이 말단 결과만 감사하는 다층 위임 체인에서 책임 분산이 검증 노력을 언제
붕괴시키는가, 그리고 출처 귀속·샤플리 책임·연대책임·개인별 보증금·깊이 상한이 어떤 임계값에서
이를 회복시키는가.

**2. 연구목적** — 정규 위임 트리 위 최약 고리 검증 게임을 정의하고, 붕괴 임계 `N*`, 팁포인트 `x*`,
깊이 상한 `D*(M)`, 책임·감사 비용 하한, 네 개입의 회복 임계값을 닫힌 해로 유도해 두 개의 CPU
시뮬레이터와 독립 수치 검증기로 확인하는 것.

**3. 결론(검증 결과)** — 수치·재현성은 완전하다(121/121 조건, 그림 8개, 표·매크로, ZIP까지 바이트
일치). 핵심 정리(명제 1·3·5·7, 따름정리 1)는 정의 수준 전수 열거로 확인됐다. 그러나 명제 2(iii)의
`p_A^min ≤ 1 ⟺ N ≤ N*` 등식, 명제 6(iii)의 "최적 깊이 = 깊이 상한", 명제 4(ii)의 "검증자는 0",
병렬 감사 T 프로토콜 IC의 `1/K` 누락, `F=15` 분기 서술, 표 7의 도구 값 열 누락이 중대 결함이며,
이 6건을 고치기 전에는 투고할 수 없다. 데이터 조작이나 재현 불가는 없었다. 종합 6.5/10.

---
---

# Part III — 개정 기록 (Part II 결함의 전량 수정과 재검증)

**작업일**: 2026-12-17 (KST)
**범위**: Part II가 지적한 중대 6건(M1–M6)과 경미 11건(m1–m11)을 모두 수정하고, 같은
게이트를 다시 돌렸다. Part I(저자측 기록)과 Part II(제3자 판정)는 그 시점의 기록이므로
수정하지 않았다. 이 절이 수정 이후의 상태를 기술한다. 커밋·푸시·`docs/` 배포는 하지 않았다.

## III.1 수정 내역 (중대)

| # | 수정 전 | 수정 후 | 위치 |
|---|---|---|---|
| M1 | `p_A^min(N) <= 1 <=> N <= p_0F_max/c = N*` | `= N*/p_A`(기준값 16), `p_A^min(N*) = p_A` 명시, 실행 가능 상한과 후생 상한(`N_w`)을 분리 | `latex/main.tex` 명제 2(iii)·증명 (식 7), 매크로 `DcPABoundN` |
| M2 | "최적 깊이 = 깊이 상한, 더 깊은 위임은 결코 최적이 아님(감사확률>1)" | 철회. 명제 6(iii)은 `N_w = 8`(검증이 이득인 최대 N)과 실행 가능 상한 `N*/p_A`를 구분하고, `W_collapse = vN - p_0H`가 `v>0`에서 비유계이므로 유한한 최적 깊이가 없음을 명시 | 명제 6(iii)·증명, 초록, 7절 토론 |
| M3 | "0 for a verifier" | `(1-kappa)F/N`(kappa=1에서만 0) — 증명과 일치 | 명제 4(ii) |
| M4 | `tau F p_h(1-p_h(1-x))^{K-1} >= c` | `tau (F/K) p_h(...) >= c`, `tau* = cK/(p_hF) = 0.500`(표 14와 일치). T·L은 *결함*을, R·D는 *행위*를 감사한다는 구분도 추가 | 6절 설계, `src/formula_claims.py` |
| M5 | "`F=15`에서 시드가 갈린다(0.0050과 0.13)" | 30/30 시드 붕괴(검증률 0.00, 모든 시드 `x<1e-10`), 0.0050은 Polyak 평균. 분기는 `c=0.33`뿐(검증률 0.13, `x` 0.000–0.957) | 5.2절, 매크로 4개 추가 |
| M6 | 표 7에 스윕 값 열 없음(26행 중 8행이 같은 라벨) | `value` 열 추가(전 26행 구분 가능) | `src/build_tables.py` |

## III.2 수정 내역 (경미)

| # | 수정 |
|---|---|
| m1 | 초록 "stable interior tipping point" → "unstable"(명제 1(iii)과 일치) |
| m2 | 존재하지 않는 부록 "binary-action limit" 참조 삭제 |
| m3 | 표 4·5·9·10의 `nan` → `---` (`_xs_cell` 하나로 통일, `math.isnan` 검사) |
| m4 | 늦은 전환 문장: `kappa=0.8`에는 내부 팁포인트가 없음(`Delta(0)=0.15>0`)을 명시하고 0.794는 `kappa=0`의 임계값임을 밝힘 |
| m5 | 표 15의 `tau*>1` 두 항목에 `†`, 그림 8(a)는 실행 가능 구간만 실선·불가능 구간은 빈 마커와 점선, 범례에 "not implementable" |
| m6 | 표 11에 `x_final` 열 추가, 늦은 전환 행을 실제 파라미터로 표기 |
| m7 | 표 12에 하강·상승 구간별 `N*` 열 두 개(5번 블록 1.6 / 12.8) |
| m8 | 표 10 조건을 `D=2, M=11` 형식으로, `N=20, w=1.25` 행(0.972, 0.83)을 캡션에서 설명 |
| m9 | `zhuge2024agentjudge`를 토론에서 인용(인쇄 참고문헌 17개 = `.bib` 17개) |
| m10 | "exact-DP contract" → "committed signal contract"(정적 확률화 선형계획). 같은 예산 `b=4`의 결정적 DP 정책은 혼합 균형 `x=0.938`, 감시 비용 0.4741(선형계획의 약 19배)임을 본문·표·그림에 명시 |
| m11 | "0.57 of the seeds" → "57%"(퍼센트 매크로), `verify_theory.py`의 무효 코드(`d_mc`, `ic_lo`) 삭제 |

## III.3 기계적 재발 방지

- `src/formula_claims.py`에 네 개 병렬 IC(`eq:parT_ic`, `eq:parL_ic`, `eq:parR_ic`,
  `eq:parD_pf`)와 `p_A^min` 동치(`eq:pa_min_bound`, `eq:pa_min_at_nstar`)를 추가했다.
  각 항목은 인쇄된 식을 그대로 옮겨 세 파라미터 점에서 코드의 임계값 함수와 비교하며,
  M4처럼 인쇄식에 `1/K`가 빠지면 게이트가 실패한다.
- `tests/test_delegation.py`에 `test_pa_min_boundary_is_nstar_over_pa`,
  `test_feasible_depth_is_not_the_welfare_optimum`을 추가하고, `terminal_diff(1, tau*) = 0`
  확인을 넣었다(37 → 39 테스트).
- `knowledge/LESSONS_LEARNED.md`에 L-37(M1: 확률 상한을 크기 경계와 등치), L-38(M2·M3:
  자기 표·증명과 모순되는 명제), L-39(M6·m3·m7: 생성 표의 미지정·오표기·`nan`),
  L-40(m10: LP 최적해와 결정적 DP의 혼동)를 추가했다.

## III.4 재검증 게이트 (수정 후)

| 게이트 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **39 passed** (3.3 s) |
| 독립 수치 검증기 | `python3 src/verify_theory.py` | **PASS**, 11/11 검사군 |
| 표·매크로 생성 | `python3 src/build_tables.py` | **172 매크로**, 16 표 |
| 그림 | `python3 src/make_figures.py` | 8개 재생성(그림 8(a) 재작성), 육안 확인 |
| LaTeX | `tectonic -X compile latex/main.tex` | **22쪽**, Overfull·Underfull·Missing character·미정의 참조 0 |
| 수치 감사 | `python3 src/check_numbers.py --json` | **PASS**, 불일치 0(매크로 172, 표 16, PDF 22쪽, 수식 0) |
| 서지 | `python3 src/verify_bib.py` | **PASS 17/17** (9 arXiv + 8 Crossref) |
| 패키지 | `python3 src/build_package.py` | ZIP 엔트리 = 폴더 파일 바이트 동일, `testzip() is None` |
| 플랫폼 | `python3 platform/audit_repo.py` | **AUDIT PASS** (개인정보·경로 0건) |

수치·재현성 결과(121 조건, 그림, 병합)는 바뀌지 않았다. `src/experiments.py`와 `results/`는
수정 대상이 아니며, 실험 코드·시드는 손대지 않았기 때문에 Part II의 121/121 재실행 일치는
그대로 성립한다. 바뀐 것은 원고·표·그림·매크로·문서뿐이다(매크로 162 → 172, PDF 21 → 22쪽).

## III.5 남는 한계

- 사람 피어리뷰는 없다. Part II.9와 같이 모형 선택(최약 고리, 이진 행동, 단일 말단 감사)은
  내적 정합성만 확인했고 옳고 그름을 판정하지 않았다.
- Part II의 지적 중 "경계 위의 셀은 지평 의존적이다"(II.6)는 수치 수정이 아니라 서술 사항이라,
  `N=8`, `w=1.25` 셀에 대해서만 본문에 명시했고 나머지 약한 셀은 표 11·표 12 캡션에서
  설명했다. 모형 자체를 바꾸지 않았다.
- M2의 수정은 "유한한 최적 깊이가 없다"는 정확한 진술로 대체한 것이며, 깊이 상한 `D*(M)`의
  역할(실행 가능 상한)은 유지했다. 투고 시 심사에서 "그럼 주인은 무엇을 최적화하는가"라는
  질문이 나올 수 있으므로, 필요하면 후속 연구에서 깊이 자체의 비용(예: 출력 가치의 체감)을
  모형에 넣는 것이 자연스럽다.

---
---

# Part IV — Round 2 독립 재감사 (2차 적대적 재검증)

**검증자**: 2차 독립 검증 에이전트. 1차 감사(Part II)와 개정 작업(Part III)에 관여하지 않았고
`src/theory.py`를 포함한 어떤 코드 경로도 공유하지 않는다.
**검증일**: 2026-12-17 (KST)
**대상**: `studies/2026-12-delegation-chain-moral-hazard` (Part III 개정 후 상태, PDF 22쪽)
**격리 환경**: 작업공간 바깥의 임시 폴더에 저장소를 전량 복사해 게이트를 실행했고, 실행마다
임시 폴더를 삭제했다. 원본의 `src/`·`results/`·`latex/`·그림·`docs/`는 읽기만 했으며 커밋·푸시·
`docs/` 변경은 0건이다. 이 파일에는 이 Part IV만 덧붙였다.

**이 절은 Part III 이후의 현재 상태를 기술하며, 판정에 관해서는 Part III를 대체한다.**
Part I(저자측 기록)과 Part II(1차 판정)·Part III(수정 기록)는 그 시점의 기록이므로 손대지 않았다.

## IV.1 종합 판정

| 항목 | 1차 (Part II) | 2차 (Part IV) |
|---|---|---|
| 종합 점수 | 6.5 / 10 | **8.5 / 10** (+2.0) |
| 치명 | 0건 | **0건** |
| 중대 | 6건 | **0건** |
| 경미 | 11건 | **7건** (전부 신규, 모두 문구·표기·정의 수준) |
| 1차 중대 해소 | — | **6 / 6** |
| 1차 경미 해소 | — | **11 / 11** |
| 재현성 | 121/121 조건 일치 | **121/121 조건 일치** (2차에서 전수 재실행) |
| 게이트 | 전부 PASS (37 테스트, 21쪽) | **전부 PASS** (39 테스트, 22쪽) |

한 줄 요약: **Part II가 지적한 중대 6건과 경미 11건은 모두 실제로 고쳐졌고, 수정된 문장·표·
수식은 논문 자체의 수치와 데이터로 확인된다. 새로 들어간 모순은 없으며, 남은 것은 한 문장의
`feasible` 용어 혼용(N1)을 포함해 전부 문구·표기 7건이다.**

## IV.2 실행한 게이트 (격리 사본, 원본과 같은 파일)

| 게이트 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **39 passed** (4.4 s) |
| 독립 수치 검증기 | `python3 src/verify_theory.py` | **VERDICT PASS**, 11/11 검사군 |
| 수치 감사 | `python3 src/check_numbers.py --json` | **PASS**, 불일치 0 (매크로 172, 표 16, PDF 22쪽, 수식 0) |
| 서지 | `python3 src/verify_bib.py` | **PASS 17/17** |
| 표·매크로 재생성 | `python3 src/build_tables.py` | 172 매크로·16 표 재생성 결과가 디스크 파일과 **바이트 동일** |
| 그림 재생성 | `python3 src/make_figures.py` | 8개 재생성 결과가 디스크 PNG·PDF와 **바이트 동일** |
| LaTeX | `tectonic -X compile latex/main.tex` | **22쪽**, Overfull·Underfull·Missing character·미정의 참조 **0** (로그에 경고 0줄) |
| 플랫폼 | `python3 platform/audit_repo.py` | **AUDIT PASS** (개인정보·경로 0건; 텍스트 1388, PDF 56, ZIP 엔트리 2512 스캔) |
| 패키지 | ZIP 엔트리 해시 대조 | **180 엔트리**, `testzip() is None`, 정렬됨, 폴더 파일과 **전부 바이트 동일** |

ZIP 대조에서 폴더에만 있고 압축에 없는 파일은 `figures/.gitkeep`, `latex/.gitkeep`,
`results/.gitkeep`, `writeback/README.md`, `writeback/research_index_entry.json` 5개뿐이며,
모두 `src/build_package.py`의 제외 규칙(`EXCLUDE_NAME`, `writeback`)에 해당한다. ZIP 안의
`independent_verification_report.md`는 Part III까지 담고 있고 디스크 파일과 해시가 같다
(Part IV 추가 **전** 기준으로 확인했다).

## IV.3 1차 중대 결함 M1–M6 해소 판정

| # | 현재 서술 (근거 위치) | 2차 확인 | 판정 |
|---|---|---|---|
| **M1** | 명제 2(iii)·증명(식 7)이 `p_A^{min}(N)=cN/(p_0F_max) ≤ 1 ⟺ N ≤ p_0F_max/c = N*/p_A`로 고쳐졌고(정의역 285행, 증명 1003행), `p_A^{min}(N*)=p_A`, 기준값 상한 16(`DcPABoundN`)이 명시된다. 본문(302행)은 "실행 가능 구간은 붕괴 경계의 `p_A`배"라고 적는다. | 독립 재계산: `p_A^{min}(8)=0.50`, `p_A^{min}(12)=0.75`, `p_A^{min}(16)=1.00`, `p_A^{min}(N*)=p_A`. `tests/test_delegation.py::test_pa_min_boundary_is_nstar_over_pa` 통과. 표 2가 이제 등식과 모순되지 않는다. | **해소** |
| **M2** | 명제 6 제목이 "Bang-bang monitoring and the **feasible depth**"(429행)이고, (iii)은 `N_w=8`(검증이 이득인 최대 N)과 실행 가능 상한 `N*/p_A`를 구분한 뒤 "collapse pays `vN-p_0H`, increasing in `N` whenever `v>0`, this model has **no finite optimal depth**"로 끝난다(450행). 초록(77행)·증명(1057–1066행)·7절 토론(910–912행)도 같은 결론이다. "최적 깊이 = 깊이 상한"은 원고·국문 요약 어디에도 남아 있지 않다. | 독립 재계산: `W_verify(8)=5.80 < W_collapse(9)=6.60`, `N_w=8`, `floor(p_0H/c)=9`, `W_collapse(N)=vN-p_0H` 증가. `test_feasible_depth_is_not_the_welfare_optimum` 통과. | **해소** (잔여 문구 N1) |
| **M3** | 명제 4(ii)가 "`Fκ/\|S\|+(1-κ)F/N` for a culprit and **`(1-κ)F/N` for a verifier (zero only at `κ=1`)**"(378행)로 증명과 일치한다. 국문 요약·README도 같다. | `κ=0.5`, `N=6`, `F=10`에서 검증자 책임 `(1-κ)F/N=0.833/2`로 0이 아님을 직접 확인. | **해소** |
| **M4** | 6절 T 프로토콜이 "`τ(F/K)p_h(1-p_h(1-x))^{K-1} ≥ c`, i.e. `τ ≥ cK/(p_hF)=0.500`"(811–812행)으로 균등 분할을 포함한다. 표 14의 T 행 `τ=0.500`·비용 0.500과 일치. | 독립 재계산 `cK/(p_hF)=0.5·4/(0.4·10)=0.500`. `formula_claims.py`의 `eq:parT_ic`가 인쇄식을 그대로 평가해 `terminal_tau_star`와 비교한다. **변이 시험**: 인쇄식에서 `(F/K)`를 `F`로 바꾸면 `check_numbers`가 즉시 FAIL(IV.7). | **해소** |
| **M5** | 5.2절(601–608행)이 "`F=15`에서는 30/30 시드가 붕괴(검증률 0.00, 모든 시드 `x<10^{-10}`), 평균 0.0050은 붕괴 경로의 Polyak 평균이며 검증률이 아니다. 갈리는 것은 `c=0.33` 하나(검증률 0.13, `x` 0.000–0.957)"로 정정됐다. | 결과 JSON 원자료: `F_N12_15p0` → `verify_rate=0.00`, `n_collapsed=30`, 시드별 최종 `x` 최대 `3.4e-11`, Polyak 평균 `0.0050`. `c_N6_0p33` → `verify_rate=0.133`, 시드별 최종 `x` `1.4e-11`–`0.9566`. 표 7의 두 행과 일치. | **해소** (문구 N6) |
| **M6** | 표 7(`tab_tune`)에 `value` 열이 생겼다(헤더 `sweep & value & N & threshold & x & verify rate`). 값은 각 조건의 `hyper.params`에서 직접 읽는다. | 26개 데이터 행의 `(sweep, value)` 쌍이 **26개 모두 서로 다르다**(`p_A(N=6)` 8행, `p_A(N=10)` 6행, `F(N=12)` 6행, `c(N=6)` 6행). `F=15` 행이 이제 임계값 15.00과 함께 식별된다. | **해소** |

## IV.4 1차 경미 결함 m1–m11 해소 판정

| # | 확인 내용 | 판정 |
|---|---|---|
| m1 | 초록이 "the **unstable** interior tipping point"(62행). PDF 텍스트에도 "unstable interior tipping point"만 나오고 "stable interior tipping point"는 없다. | 해소 |
| m2 | `binary-action`·`appendix` 관련 표현이 원고와 PDF 어디에도 없다(18쪽 한계 항목은 "Binary verification"만 남았다). | 해소 |
| m3 | 표 4·5·9·10의 `x^*` 열이 `---`다(`D=1`, `N≥N*`, `x_star=NaN` 조건). PDF에 `nan` 토큰은 0건(검색에 걸리는 "nan"은 모두 *provenance*의 부분 문자열). | 해소 |
| m4 | 5.5절(716–721행)이 "`κ=0.8`에서는 `Δ(0)=0.15>0`이라 내부 근이 없다, `x*=0.794`는 `κ=0` 기준의 값"이라고 명시. `DcLateDzeroKappaEight=0.15`는 독립 재계산 `-c+κA/N=-0.25+0.4`와 일치. | 해소 |
| m5 | 표 15의 `F=2`(2.500)·`F=4`(1.250)에 `†`, 캡션이 `τ*>1`을 설명. 인쇄 그림 8(a)(파일 `fig7_parallel.png`)에 빈 마커·점선과 범례 "τ* > 1: not implementable"이 실제로 그려져 있다. 독립 재계산 `τ*(2)=2.5`, `τ*(4)=1.25`, `τ*(6)=0.833`. | 해소 |
| m6 | 표 11에 `x_final` 열. 늦은 전환 행이 `0.308`(Polyak) / `1.000`(최종) / 1.00으로 분리. 원자료 `late_att_N4`는 `x.mean=0.3077`, `x_final≈1.0`, 스케줄 `[600, κ=0.8]`. | 해소 |
| m7 | 표 12가 `N*=p_Ap_0F/c`를 하강·상승 두 열로 나눴고 5번 블록이 1.6 / 12.8이다. 재계산 `N*=0.8F`, `F=2→1.6`, `F=16→12.8`. | 해소 |
| m8 | 표 10 조건 열이 `D=2, M=11` 형식이고, `N=20, w=1.25` 행(`x=0.972`, 검증률 0.83)을 캡션이 설명한다. 원자료 `esc_N20_w1p25`는 `0.9715`, `0.8333`. | 해소 |
| m9 | `zhuge2024agentjudge`가 7절에서 인용되고 PDF에 "(Zhuge et al., 2024)"와 참고문헌 항목이 인쇄된다. `.bib` 17개 = 인용 키 17개, 미인용 0·누락 0. | 해소 |
| m10 | "committed signal(-based) contract"로 명명되고, "two-variable linear programme, not the output of a deterministic dynamic program"이 명시된다. 6절 설계에 "T·L은 *결함*을, R·D는 *행위*를 감사한다"는 구분이 들어갔다. DP 정책 `b=4`는 `x=0.938`, 감시비용 `0.4741`(원자료 `dp_eq_b4.cost_mon=0.474074`), 선형계획 `0.0250`, 비율 19(0.4741/0.025=18.96). | 해소 |
| m11 | "57%"(매크로 57, 원자료 `pA_N10_0p65` 검증률 0.5667). `src/verify_theory.py`에서 `d_mc`·`ic_lo`가 사라졌다(검색 0건). | 해소 |

## IV.5 신규 적출 (경미 7건)

심각도는 Part II와 같은 기준을 적용했다. **치명 0 / 중대 0.** 아래 7건은 모두 문구·표기·정의
수준이며, 수치·표·그림·결론을 바꾸지 않는다.

**N1. 명제 6(iii)이 `D*(M)`을 "실행 가능한 최대 트리"라고 부른다 — 본문의 `feasible` 정의와 충돌.**
`latex/main.tex:447–448`: "The depth cap `D*(M)` of Corollary 1 is the largest tree at which
verification is *feasible*, not the principal's optimum: the audit probability stays below one
up to `N*/p_A`". 그런데 이 논문에서 실행 가능성은 명제 2(iii)이 `p_A^{min} ≤ 1`, 즉 `N ≤ N*/p_A`
(기준값 16)로 정의한다. 그 정의 아래 `D*(M)`(기준값 8)은 실행 가능 상한이 아니라 **주어진
감사확률 `p_A`에서 모두 검증이 균형인 최대 트리**(`N ≤ N*`)이고, 바로 뒤 절이 "감사확률이
`N*/p_A`까지 1 미만"이라고 적어 한 문장 안에서 자기모순이 된다. Part III.5도 `D*(M)`의 역할을
"실행 가능 상한"이라고 적어 같은 혼동을 남겼다. 1차 m1(초록 `stable` vs 증명 `repelling`)과 같은
급의 불일치이며, 결과 수치에는 영향이 없다.
*수정 방향*: "`D*(M)` is the largest tree on which verification is an equilibrium at the audit
probability `p_A` (`N ≤ N*`); raising `p_A` to `p_A^{min}(N)` extends feasibility to `N*/p_A`, which
is a limit on the audit instrument, not on the principal's optimum."

**N2. 식 (7)의 `= N*/p_A`는 풀이 상한에 걸려 있을 때(`F=F_max`)만 성립한다.**
`latex/main.tex:285`(식 7), `:1002–1003`(증명), `:302`(본문), 그리고 초록·`README.md`·
`README.ko.md`·국문 요약의 같은 문장. `N*/p_A = p_0F/c`인데 인쇄식은 `p_0F_max/c = N*/p_A`로
등치한다. 두 값은 `F = F_max`일 때만 같다. 기준값은 `F=F_max=10`이라 16으로 일치해 **수치에는
영향이 없지만**, `F < F_max`인 조건에서 감사확률의 상한은 `p_0F_max/c`이고 `N*/p_A`는 그보다
작다. `src/formula_claims.py`의 세 파라미터 점이 모두 `F = F_max`로 설정돼 있어(`POINTS`의
`Fmax=7.5, F=7.5` / `Fmax=12, F=12`) `eq:pa_min_bound` 검사도 이 경우를 볼 수 없다.
*수정 방향*: `N ≤ p_0F_max/c`로 쓰고 "`= N*/p_A` when the pool is at its cap"을 덧붙이거나
각주로 처리하고, `POINTS`에 `F < F_max`인 점을 하나 추가한다.

**N3. 부록 명제 6(i) 증명에 정의되지 않은 기호 `d^{dev}`.**
`latex/main.tex:1054`: "If `p_A ≥ p_A^{min}` then `c ≤ p_Ap_0Fℓ = d^{dev}p_A`". `d^{dev}`는 원고
어디에도 정의되지 않았다(기호 목록에 없는 임시 표기다). `d^{dev} := p_0Fℓ`로 읽으면 등식은
성립하지만, 독자는 그 정의를 찾을 수 없다.
*수정 방향*: "`c ≤ p_A d^{dev}` with `d^{dev} := p_0Fℓ`".

**N4. 표 15(`tab_parF`) 마지막 열 "D mixed-equilibrium safety"가 정의되지 않는다.**
`latex/tables/tab_parF.tex`. 값은 `par_F_sweep`의 `dp_mixed.safety`(그 `F`에서의 무약정 혼합
균형의 안전성)인데, 캡션도 본문도 이 열을 설명하지 않는다. 본문은 `F=10`의 값 0.9094 하나만
언급한다. *수정 방향*: 캡션에 "the last column is the safety of the no-commitment mixed
equilibrium at that fine"을 넣거나 열을 삭제한다.

**N5. `README.md` 핵심 결과 표의 단위 오기.** "Depth cap `D*(M)` at `M` = 1 / 2 / 3 | 8 / 3 / 2
agents (`N(D,M) <= N*`)" — `D*`는 **깊이**이고, 그 트리의 에이전트 수는 8 / 7 / 13이다.
`README.ko.md`는 "8 / 3 / 2 (`N(D,M) <= N*`)"로 옳게 적혀 있어 두 README가 어긋난다.
*수정 방향*: "agents"를 삭제.

**N6. 5.2절 "The two cells placed exactly on a boundary" 중 `c=0.33` 셀은 경계 위가 아니다.**
`latex/main.tex:601`. `F=15`는 `N*=12`와 정확히 같아 `Δ(1)=0`인 진짜 경계 셀이지만,
`c=0.33`은 임계 `c*=A/N=1/3`보다 0.0033만큼 **검증 영역 안쪽**이고 그 때문에 내부 팁포인트가
`x*≈0.998`로 남아 시드가 갈린다(원자료 `x_max_seed=0.957`). 두 셀을 함께 "exactly on a
boundary"라고 부르면 `c` 셀이 갈리는 이유를 잘못 설명하게 된다.
*수정 방향*: "the two cells nearest a boundary (F=15 exactly on it; c=0.33 against c*=1/3)"로
표현을 나눈다.

**N7. 6절 T IC의 `i.e.`가 `x=1`에서만 성립한다.**
`latex/main.tex:811–812`: "the IC is `τ(F/K)p_h(1-p_h(1-x))^{K-1} ≥ c`, i.e. `τ ≥ cK/(p_hF)=0.500`".
균등 분할을 포함한 식은 `x`에 의존하므로, `cK/(p_hF)`로 넘어가는 단계는 "at `x=1`(the
deviation-from-full-verification IC)"임을 밝혀야 한다. 값 자체는 옳다.
*수정 방향*: "evaluated at `x=1`, `τ ≥ cK/(p_hF)`".

**표현 관찰(경미 미만, 세지 않음)**: (a) 6절 "with the same per-worker audit budget (`b=K`)"는
`b`가 감사 횟수 상한이므로 "an audit budget of one audit per worker (`b=K`)"가 정확하다.
(b) 국문 요약 3절 "샤플리 책임은 균등 균등배분과 같고"에 중복 어구가 있다.
(c) 이 절을 덧붙였으므로 이 파일 상단 배너의 "This file now has three parts"는 네 부분으로
갱신해야 한다(브리프가 Part IV 추가만 허용해 손대지 않았다).

## IV.6 2차 재현성·무결성

- **121개 조건 전수 재실행.** 격리 사본에서 `--group all --workers 4`로 121개 조건을 시드 그대로
  다시 돌리고 `--merge`한 뒤, 저장된 `results/delegation_chain_results.json`과 비교했다(벽시계
  `runtime_s` 제외). **121개 중 0개가 다르고**, `meta`·`theory` 블록도 동일하다. 개정이 실험
  코드·시드를 건드리지 않았다는 Part III의 주장이 실제로 성립한다.
- **그림·표·매크로 재생성.** `build_tables.py`(172 매크로, 16 표)와 `make_figures.py`(8 그림)의
  재생성 결과가 디스크 파일과 **바이트 동일**하다. 플로팅·표 생성 경로에 숨은 난수나 낡은 값이 없다.
- **표 내용 표본 대조.** 표 2(`tab_welfare`), 표 4·5(`tab_depth`,`tab_width`), 표 7(`tab_tune`),
  표 10(`tab_rules`), 표 11(`tab_rec`), 표 12(`tab_hyst`), 표 14(`tab_parallel`), 표 15(`tab_parF`)를
  결과 JSON에서 독립 재계산해 대조했다: `p_A^{min}`·`AC`·`H_min`·`W_verify`·`W_collapse`(5.80/5.60,
  8.70/9.60), `τ*`(0.500/0.1562), `b=1`, D 비용 0.0250·`p_flag=0.0625`, DP 0.4741, `x_final`,
  `N*` 하강/상승(1.6/12.8), `x` 0.972·0.83 — **불일치 0건**.
- **PDF.** 22쪽, 넘치는/모자란 상자·빠진 글리프·미정의 참조 0. PDF 텍스트에서 "unstable interior
  tipping point", "no finite optimal depth", "(F/K)", "57%", "not implementable", "committed
  signal", "0.4741"이 모두 확인되고, "0.57 of the seeds"·"exact-DP"·"binary-action"은 0건이다.
- **ZIP.** 180 엔트리, `testzip() is None`, 정렬, 폴더와 바이트 동일(설계상 제외 5개 제외).
  단, 이 Part IV를 추가했으므로 **ZIP은 이제 낡았다** — 배포 전에 `python3 src/build_package.py`로
  다시 빌드해야 한다.

## IV.7 기계적 재발 방지 장치의 실효성 (변이 시험)

Part III이 추가했다고 주장하는 `formula_claims.py` 항목이 실제로 M4·M1 부류의 오류를 잡는지
격리 사본에서 원고를 일부러 망가뜨려 확인했다(원본은 건드리지 않았다).

| 변이 | 기대 | 실제 |
|---|---|---|
| T IC에서 `(F/K)`를 `F`로 제거 (M4 재발) | FAIL | `check_numbers` FAIL — `eq:parT_ic: snippet not found` |
| 식 (7) 우변 `N*/p_A`를 `N*`로 (M1 재발) | FAIL | `check_numbers` FAIL — `eq:pa_min_bound: snippet not found` |
| `p_A^{min}(N*)=p_A`를 `=1`로 | FAIL | `check_numbers` FAIL — `eq:pa_min_at_nstar: snippet not found` |

즉 세 가지 1차 결함은 이제 기계적으로 걸린다. 다만 이 장치는 **인쇄 문자열을 고정**하는 방식이라
`x=1` 조건(N7)이나 `F`/`F_max` 구분(N2)처럼 "식은 맞지만 정의역·모수가 빠진" 오류는 잡지 못한다.
N2·N7을 고칠 때 `POINTS`에 `F<F_max` 점을 넣고 `eq:parT_ic` 옆에 `x=1` 조건을 명시하면 같은
부류의 재발도 막을 수 있다.

## IV.8 남는 한계

- 사람 피어리뷰는 여전히 없다. 모형 선택(최약 고리, 이진 행동, 단일 말단 감사, 단일 프로토콜
  시드의 30 궤적)은 내적 정합성만 확인했고 옳고 그름을 판정하지 않았다(Part II.9와 같다).
- 2차 감사는 개정으로 **바뀐 부분**을 겨냥했고, 바뀌지 않은 이론·시뮬레이터는 1차 결과와 게이트
  재실행(121/121, 그림·표 바이트 동일)으로 확인했다. 명제 1·3·5·7의 대수는 2차에서 다시 유도하지
  않았다 — 그 부분은 1차 감사(II.5)의 판정이 유효하다.
- N1–N7은 수치·결론을 바꾸지 않으므로, 고치지 않고 투고해도 치명적 결함은 아니지만 심사에서
  문장 단위 지적이 나올 수 있다. N1(한 문장), N6(한 구절), N7(한 구절)은 고치는 비용이 거의 없다.

## IV.9 요구 3항 요약

**1. 연구주제** — 주인이 말단 결과만 감사하는 다층 위임 체인에서 책임 분산이 검증 노력을 언제
붕괴시키는가, 그리고 출처 귀속·샤플리 책임·연대책임·개별 보증금·깊이 상한이 어떤 임계값에서
이를 회복시키는가.

**2. 연구목적** — 정규 위임 트리 위 최약 고리 검증 게임에서 붕괴 임계 `N*`, 팁포인트 `x*`, 깊이
상한 `D*(M)`, 책임·감사 비용 하한, 네 개입의 회복 임계값과 유효 감사 상한(`N_w`)·실행 가능
상한(`N*/p_A`)의 구분을 닫힌 해로 유도하고, 두 개의 CPU 시뮬레이터와 독립 수치 검증기로 확인하는 것.

**3. 결론(2차 검증 결과)** — Part II의 중대 6건과 경미 11건은 **전부 실제로 수정됐고**, 수정된
서술은 논문 자체의 표·데이터와 일치한다. 게이트는 모두 통과하고(39 테스트, 22쪽, 경고 0), 121개
조건이 전수 재현되며 그림·표·매크로도 바이트 동일하다. 1차 결함의 재발을 막는 수식 검사 장치도
변이 시험에서 실제로 작동한다. 남은 것은 `feasible` 용어 혼용(N1)을 포함한 문구·표기 7건뿐이며,
치명 0·중대 0, **종합 8.5/10** (1차 6.5/10 대비 +2.0).

# Part V — N1–N7 수정 기록과 재검증 (현재 상태)

**작성**: 저자측. 2026-12-17 (KST). Part IV가 적출한 신규 경미 7건(N1–N7)과 위생 3건을 이번
판에서 모두 수정하고, 게이트와 패키지를 다시 돌린 기록이다. 실험이나 시드는 건드리지 않았다.

## V.1 수정 내역 (N1–N7)

| # | 위치 | 수정 내용 | 판정 |
|---|---|---|---|
| N1 | `latex/main.tex` 명제 6(iii) 본문, 명제 6 증명 말미 | `D*(M)`을 "feasible"이라 부르던 문장을 "감사확률 `p_A`에서 모두 검증이 균형인 최대 트리(`N <= N*`)"로 바꾸고, `p_A`를 `p_A^min(N)`까지 올릴 때 실행 가능 범위가 `N <= N*/p_A`(풀이 상한에서)로 늘어난다는 것을 감사 **수단**의 한계로 명시. 증명 말미의 "feasibility cap"도 "주어진 `p_A`에서 감사 수단의 한계"로 정리. `manuscript_kr.md` 3절·부록 요약, `README.md`·`README.ko.md`의 같은 서술도 함께 고침 | 해소 |
| N2 | `latex/main.tex` 식 (7), 본문, 부록 증명, 초록 / `README.md`, `README.ko.md`, `manuscript_kr.md` / `src/formula_claims.py` | `p_A^min <= 1 <=> N <= p_0 F_max/c`로 쓰고, `= N*/p_A`는 **풀이 상한일 때만**(`F = F_max`) 성립함을 식 안의 괄호와 각 위치의 본문에 명시. `POINTS`에 `F < F_max`인 점(`p0=0.3, p_A=0.6, F=6, Fmax=10, c=0.3`)을 추가하고, `eq:pa_min_bound`(풀이 상한 기준)와 `eq:pa_min_bound_cap`(`N*/p_A = p_0F/c` 항등식)로 검사를 둘로 나눔. 풀이 상한을 전제하는 `eq:pa_min`·`eq:harm_thr`는 모듈을 `F = F_max`로 평가해 대조 | 해소 |
| N3 | `latex/main.tex` 부록 명제 6(i) 증명 | `d^{dev} := p_0Fℓ`(적발 조건부 이탈자 책임)를 정의로 추가 | 해소 |
| N4 | `latex/main.tex` 표 15 캡션 | 마지막 열이 그 `F`에서 무약정 혼합 균형의 안전성(`dp_mixed.safety`)임을 캡션에 명시 | 해소 |
| N5 | `README.md` 핵심 결과 표 | "8 / 3 / 2 agents" → "depth 8 / 3 / 2 (8 / 7 / 13 agents, `N(D,M) <= N*`)". `README.ko.md`도 같은 형식으로 맞춤 | 해소 |
| N6 | `latex/main.tex` 5.2절 | "정확히 경계 위의 두 셀"을 "경계에 가장 가까운 두 셀"로 바꾸고, `F=15`는 `Δ(1)=0`인 진짜 경계, `c=0.33`은 `c*=A/N=1/3`보다 `0.0033` 안쪽이라 내부 팁포인트 `x*≈0.998`이 남아 시드가 갈린다고 분리 서술 | 해소 |
| N7 | `latex/main.tex` 6절 T 프로토콜 | `i.e. τ >= cK/(p_hF)` 앞에 "evaluated at `x=1`(완전 검증에서의 이탈 IC)"를 명시 | 해소 |

## V.2 위생 정리

- `manuscript_kr.md`의 "균등 균등배분" → "균등 배분".
- `independent_verification_report.md` 상단 배너를 다섯 부분(I–V)으로 갱신하고 이 Part V를 추가.
- `TH-Lab/audit_tmp_out.txt`(0바이트 빈 파일) 삭제.
- 게이트 재실행으로 생성되는 `latex/main.pdf`·`latex/tables/*`·`results/macro_claims.json`·
  패키지 ZIP은 이번 판 기준으로 다시 만들었고, `docs/assets/`의 배포본도 같은 파일로 교체했다.

## V.3 재검증 게이트 (수정 후)

| 게이트 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **39 passed** |
| 독립 수치 검증기 | `python3 src/verify_theory.py` | **PASS**, 11/11 검사군 |
| 표·매크로 재생성 | `python3 src/build_tables.py` | 172 매크로, 16 표 |
| LaTeX | `tectonic -X compile latex/main.tex` | **22쪽, 경고 0** |
| 수치 감사 | `python3 src/check_numbers.py --json` | **PASS (0 불일치)**: 매크로 172/172, 22쪽 PDF, 공식 불일치 0 |
| 참고문헌 | `python3 src/verify_bib.py` | **PASS 17/17** |
| 패키지 | `python3 src/build_package.py` | 180 엔트리, `testzip() is None`, 폴더와 바이트 동일 |
| 사이트 | `python3 docs/validate_site.py --strict` | 오류 0·경고 0 |
| 통합 | `python3 platform/audit_repo.py` | **AUDIT PASS** (개인정보·절대경로 0건) |

## V.4 N2 재발 방지 장치의 실효성

Part IV.7은 "인쇄 문자열을 고정하는 방식이라 `F`/`F_max` 구분(N2)은 잡지 못한다"고 적었다.
이번 수정으로 그 구멍을 메웠는지 격리 사본에서 확인했다(원본은 건드리지 않았다).

| 변이 | 기대 | 실제 |
|---|---|---|
| 식 (7)의 `p_0F_max/c`를 `N*/p_A`로 되돌림 (N2 재발) | FAIL | `check_numbers` FAIL — `eq:pa_min_bound_cap: snippet not found in main.tex` |
| `eq:pa_min_bound_cap`의 대조식을 `p_0F_max/c`로 바꿈(항등식을 풀이 상한 값과 비교, N2 재발) | FAIL | `check_numbers` FAIL — `eq:pa_min_bound_cap: point 3: printed 6 vs theory 10` |
| 각주 없이 산문에서 "at the penalty cap"만 삭제 | (검사 없음) | 통과 — 산문 서술은 여전히 기계 검사 밖 |

즉 N2는 이제 두 방향(인쇄식 변경, 모수 점 누락)으로 걸린다. N7(`x=1` 조건)은 값이 옳고
정의역만 빠진 서술이라 인쇄식을 고정하는 방식으로는 잡히지 않으며, 이번에도 본문 명시로만
처리했다.

## V.5 남는 한계

- 사람 피어리뷰는 여전히 없다. 1·2차 감사는 모두 AI 검증 에이전트가 수행했고, 모형 선택의
  과학적 타당성은 판정하지 않았다.
- N1·N3–N7은 문구·정의 수준이며 수치와 결론을 바꾸지 않는다. 따라서 121개 조건의 재실행은
  필요하지 않았고, Part IV.6의 121/121 전수 재현 결과가 그대로 유효하다(실험 코드·시드 무변경).
- 저장소 배포(`docs/` 페이지·허브 카드·sitemap·PDF/ZIP)는 이 수정본을 기준으로 갱신했다.
