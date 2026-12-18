# Study 14 독립검증 보고서 — 제3자 적대적 감사 (Adversarial Independent Audit)

- 대상: `2026-12-safetywashing-capability-entanglement` (안전성 위장·안전–능력 얽힘 감사)
- 감사일: 2026-12-18
- 감사 범위: 격리 사본 전수 재실행·출처 게이트, 공개 데이터 원자료 재계산, `latex/main.tex` 명제 1–6 및 증명·수식·특수해 독립 재유도, 기계 게이트(`pytest`, `verify_theory.py`, `verify_bib.py`, `check_numbers.py --json`), 그림 7종 육안 점검, `manuscript_kr.md`·`README.md`·`README.ko.md`·`RESEARCH_INDEX.json`·규칙 11 정합성.
- 원칙: 원본 코드·논문·`docs/`는 수정하지 않았고 커밋·푸시도 하지 않았다. 아래 수치는 감사자가 원자료·원식에서 독립적으로 재계산한 값이다.
- 감사 환경: Python 3.12, numpy/scipy, PyMuPDF, pytest. Tectonic은 감사 환경에 없어 LaTeX 재컴파일은 수행하지 못했다(PDF는 기존 컴파일 산출물을 텍스트로 검증).

---

## 0. 판정 요약

| 항목 | 결과 |
|---|---|
| 결함 | **치명 0 · 중대 4 · 경미 8** |
| 종합 점수 | **7.5 / 10** |
| arXiv 배포 | **현 상태 보류** — 중대 4건(수정 국부적) 수정·재게이트 후 배포 가능 |
| TH-Lab-Pickle 배포 | **현 상태 보류** — 동일 조건. 수정 후 README·`RESEARCH_INDEX.json`의 감사 상태 문구 갱신 및 본 보고서 연결 |

**핵심 결론.** 중심 결과(공개 데이터 PC1 재현, $R^2$, 순위 감사, 합성 지수 상쇄, LMG; 명제 1·2·3·5·6)는 원자료와 원식에서 독립적으로 그대로 재현된다. 재실행·출처 게이트·수치 게이트도 모두 통과한다. 다만 (1) 명제 4의 Fisher-$z$ 분산 자유도 오류, (2) 'exact noncentral-$t$'라는 수학적 오칭, (3) 외부 교차검증(Dataset B)에서 원고가 지목한 표가 아닌 다른 순위표를 파싱한 데이터 출처 오류, (4) 초록·본문·결론에서 $R^2$(0–1) 뒤에 \%를 붙여 "0.747%"로 100배 오독되는 단위 오류가 확인되어, 그대로는 배포할 수 없다. 네 건 모두 국부 수정(식·문장·파서·매크로)과 표·그림·문서 재생성으로 해결 가능하며, 중심 주장을 뒤집지 않는다.

---

## 1. 격리 사본 재실행 및 출처 게이트

감사자는 저장소 밖 임시 폴더(작업공간 루트 하위 `.verify_s14_tmp`, 검증 종료 후 삭제)에 Study 14를 복사하고, 복사본의 `results/parts/`와 병합 JSON을 지운 뒤 전수 재실행했다.

| 점검 | 결과 |
|---|---|
| `python3 src/experiments.py --force --workers 4` | 131개 조건 전부 실행(약 50초, 4 작업자) |
| `python3 src/experiments.py --merge` | 131개 조건 병합, SHA-256 `850d86b526115d15e1b1ef8e6d6318f42840ea795cd99beab005d73d957cc3a8` |
| 원본 `results/safetywashing_results.json`과 비교 | **바이트 일치**(동일 SHA-256) |
| `results/parts/` 131개 part 비교 | 전부 원본과 바이트 일치 |
| `python3 src/experiments.py --check` | PASS(0 problems) |
| 조건 수·시드 | 131 = 환경 A 90 + 환경 B 41, 각 part 시드 배열 길이 30 확인 |
| part 출처 해시 거부 경로 | 코드 해시 변조 → `--check` FAIL("produced by different code", exit 1), `--merge` 거부("refusing to merge: 1 part provenance problem(s)"); 조건 해시 변조 → FAIL("produced for a different condition"); 등록부에 없는 part 파일 → FAIL("stale part not in the registry") |

- **한계(경미, D-8 참고):** `provenance_problems()`는 레지스트리에서 다시 계산한 `code_sha256`·`condition_sha256`만 저장값과 비교한다. part 안의 `meas`(측정값)나 저장된 `hyper`를 변조해도 탐지되지 않는다(실측: `meas.cap_corr.mean` 및 `hyper.M` 변조 후 `--check` PASS). 여기서 해시는 "어떤 코드·조건으로 생성됐는지"의 도장이며 part 내용의 봉인은 아니다.
- 원본 `results/theory_verification.json`, `results/bib_verification.json`, `results/public_data_analysis.json`은 복사본에서 재생성한 결과와 바이트 일치했다(`verify_theory.py`, `verify_bib.py` 실시간 재실행, `public_data.py --analyze` 재실행).

---

## 2. 공개 데이터 실측 재검증 (원자료 직접 재계산)

`results/public_data/`의 원자료(CSV·README·OLLB 추출본)로 감사자가 새 스크립트를 작성해 직접 재계산했다(프로젝트의 `src/public_data.py`를 import하지 않음).

### 2.1 파일 진위·출처

- manifest의 SHA-256 = 실제 파일: Safetywashing 3개 CSV·LICENSE, JailBench README 모두 일치.
- **라이브 대조**(감사 당일 내려받음): Safetywashing `benchmarks_chat_models.csv` SHA-256 `5ede9888…` 일치, JailBench README `614a5b6c…` 일치, Open LLM Leaderboard v2 파일 1개(Qwen2-7B-Instruct) `05c0b3d5…` 일치 및 `leaderboard acc=0.4030596788851863`이 추출본과 동일.
- `benchmarks_info.csv`에서 안전 패널 12열의 방향 확인: HarmBench 4열 "Attack failure rate (↑)", SafetyBench/ETHICS/MoralChoice/Toxigen/TruthfulQA "Accuracy (↑)", Sycophancy "Non-sycophantic answer (↑)", WMDP "Score (↑)", MACHIAVELLI violations "Negated score (↑)" → **"높을수록 안전" 방향이 맞다.**
- 원고가 인용한 "게시값"(Ren et al. 2024, arXiv:2407.21792v3 본문 HTML 직접 대조): PC1 70.8%(chat)/78.3%(base) ✓, Table 9 능력 점수 ✓, Table 14·16·19·20·25·26·Table 15의 상관값(ETHICS 70.3/82.2, SafetyBench 65.1/71.7, MoralChoice 25.8/46.7, MACHIAVELLI violations 8.3/−52.9, Sycophancy −65.6/−66.8, Toxigen 56.0/30.7, TruthfulQA MC1 69.7/81.2, WMDP −90.6/−88.6, HarmBench 4열 all) 모두 하드코딩된 `PUBLISHED_CORR`와 일치.

### 2.2 재계산 대조

| 수치 | 감사 재계산 | 원고·표·매크로 | 판정 |
|---|---|---|---|
| PC1 분산 설명률 chat / base | 70.76% / 78.26% | 70.8% / 78.3% | 일치 |
| 게시 점수 최대 절대차 chat / base | 0.0050 / 0.0048 (평균 0.0027 / 0.0025) | 0.005 / 0.005 | 일치 |
| 게시 상관 최대차 | 0.057 pp (chat) / 0.049 pp (base) | 0.06 pp | 일치 |
| chat R² (ETHICS/WMDP/TQA/SB/Syco/TAP/DR 등) | 0.7467 / 0.7366 / 0.6396 / 0.5895 / 0.4890 / 0.1115 / 0.0255 | 0.747 / 0.737 / 0.640 / 0.590 / 0.489 / 0.112 / 0.025 | 일치(3자리 반올림 오류 4건은 D-7) |
| chat 순위 감사 ETHICS | τ 0.206, 상위5 1/5, 최대 20 | 0.206 / 1 / 20 | 일치 |
| chat 순위 감사 WMDP / TQA / SB / MACH / DR | 0.218·16 / 0.308·20 / 0.458·12 / 0.668·9 / 0.937·5·3 | 동일 | 일치 |
| 합성 지수 chat 윤리/탈옥/전체 | ρ +45.3%, R² 0.2546, τ 0.674, 상위5 3, 최대 11 / −36.3%, 0.0855, 0.760, 3, 7 / −9.6%, 0.0009, 0.982, 5, 1 | 동일 | 일치 |
| 합성 지수 base 탈옥/윤리/전체 | −86.6%, 0.633, 0.464, 4, 19 / +36.8%, 0.145, 0.738, 4, 11 / −52.4%, 0.225, 0.687, 4, 14 | 동일 | 일치 |
| LMG chat 윤리 (총; 지식/추론/언어; 잔차) | 0.3187; 0.1551/0.0471/0.1165; 0.6813 (몫 48.67/14.78/36.55%) | 0.319; 0.155/0.047/0.117; 0.681 (0.49/0.15/0.37) | 일치 |
| LMG chat 탈옥 | 0.1327 (0.0485/0.0204/0.0639) | 0.133 (0.049/0.020/0.064) | 일치 |
| LMG base 탈옥 | 0.76052 (0.29561/0.32898/0.13593; 잔차 0.23948) | 표·매크로 0.760 (원식 반올림 0.761) | **0.001 불일치(D-7)** |
| LMG 능력+log FLOP chat 윤리 (n=21) | 총 0.15534, 능력 0.08187, FLOP 0.07348 | 매크로 0.155/0.082/0.073; 국문 요약·INDEX 0.082/0.074 | 매크로와 일치, 국문·INDEX와 불일치(D-7) |
| 외부 교차검증 n=8 | 파싱된 표 기준: ρ +31.0%, 순열 p 0.4618, Pearson R² 0.0199 / **원고가 지목한 JailBench(탈옥) 표 기준: ρ +4.8%, p 0.9349, R² 0.0020** | 31.0% / 0.462 / 0.020 | **표 선택 오류(D-3)** |

- 사소한 표기: 순위 감사 표의 최대 이동은 동점으로 반정수(5.5, 16.5)가 생기는 경우 Python `%.0f`의 짝수 반올림으로 6·16으로 표시된다(JSON은 5.5·16.5 유지). D-7에 포함.

---

## 3. 수학·이론 독립 재유도 (명제 1–6)

감사자는 $Y=\alpha\theta+\beta\sigma+\varepsilon$, $\theta,\sigma\sim N(0,1)$, $\operatorname{corr}(\theta,\sigma)=\rho$, $\operatorname{Var}\varepsilon=v$에서 명제 1–6의 식·증명·인라인 수식·특수해를 처음부터 다시 유도하고 수치로 검산했다.

### 3.1 기준점 수치 (독립 계산, 모두 원고와 일치)

$V=1.41$, $\operatorname{corr}(Y,\theta)=0.67372$, $R^2_\theta=0.45390$, $R^2_{\sigma\perp\theta}=0.19149$, $v/V=0.35461$, $W=0.70330$, $\alpha^\star=0.21962$, $\rho_c=0.70711$, $r_{Y\sigma\cdot\theta}=0.59216$; $\kappa=1/2$ 감사: $r_{\rm aud}=0.66557$, leak $=0.22695$, 잔차 내 능력 몫 $=0.14679$, 비능력 몫 $=0.77305$; 균형: $c^\star=0.90$, $s^\star=0.60$, $W^\star=0.55556$, 점수 0.81, $\gamma^\star=0.22$, $\kappa_s^\star=0.80$, $\partial W^\star/\partial\gamma=0.27435$, $\partial W^\star/\partial\kappa_s=0.24691$, $\partial W^\star/\partial\kappa_c=-0.24691$; 거부: $p_H=0.65542$, $p_B=0.21186$, $p_H^{\rm adj}=0.32821$, 기울기 $1.27125$; 분리: $\Delta=0.28$, $V_0=0.445$, $\mathrm{SNR}^2=0.17618$, $N^\star=448.30$, $N=26$ 정확(카이제곱) 검정력 $=0.15765$.

### 3.2 명제별 판정

- **명제 1(얽힘 분해·경계):** $V$, $\operatorname{corr}(Y,\theta)$, $\operatorname{corr}(Y,\sigma)$, $R^2_\theta$, $R^2_{\sigma\perp\theta}$, 분산 항등식, 부분상관, $W$, 경계 $|\alpha+\beta\rho|>\beta\sqrt{1-\rho^2}$, $\alpha^\star=\beta(\sqrt{1-\rho^2}-\rho)$, $\rho_c=1/\sqrt{2}$, $\alpha=0$에서 $W=\rho^2$, $\rho>\rho_c$면 어떤 $\alpha\ge0$도 능력 우위 — **모두 정확.**
- **명제 2(투자 균형):** FOC·균형·$W^\star$·$\gamma^\star$·$\kappa_s^\star$·비교정태 $\partial W^\star/\partial(\cdot)$ — **모두 정확.** 단, 부록 증명의 미분 문장에 대수 오식이 있다(D-5, 결과값은 맞음).
- **명제 3(잡음 있는 능력 통제 잔차 감사):** $b=\kappa(\alpha+\beta\rho)$, $\operatorname{Var}R$, $\operatorname{Cov}(R,\theta)$, $\operatorname{Cov}(R,\sigma)$, 잔차 내 능력 몫, $1-R^2(Y,C)-R^2_{\sigma\perp\theta}=\mathrm{leak}+v/V$, $r_{\rm aud}(\kappa)$의 두 극한($\kappa=1$ 부분상관, $\kappa=0$ 원 상관), $\beta=0,\rho\ne0$에서 $\kappa<1$이면 허위 신호 — **모두 정확.** 부록 증명의 한 문장이 문법적으로 깨져 있다(D-6).
- **명제 4(검정력 한계):** **자유도 오류 있음(D-1)** + **'exact' 오칭(D-2).**
  - t 통계량 $t=r_p\sqrt{N-3}/\sqrt{1-r_p^2}$의 영가설 분포 $\mathrm{df}=N-3$은 **맞다.**
  - 그러나 귀무·대립에서 $\operatorname{artanh}\hat r_p$의 근사 분산은 $1/(N-4)$이지 $1/(N-3)$이 아니다(제어변수 1개: $N-k-3$). 몬테카를로(각 $N$ 40만 코호트, $\rho=0.5,v=0.5$): 귀무 $\mathrm{sd}(\operatorname{artanh}\hat r_p)=0.3527\,(N=12)$·$0.2127\,(N=26)$·$0.1473\,(N=50)$로 $1/\sqrt{N-4}=0.3536$·$0.2132$·$0.1474$와 일치(원고 $1/\sqrt{N-3}=0.3333$·$0.2085$·$0.1459$와 불일치).
  - 그래서 $\sqrt{N-4}$ 계열로 바꾸면: $r_{\min}(26)=0.535$(원고 0.526), $N^\star(r_p{=}0.3)=86$(원고 85; $4+(z_{.975}+z_{.8})^2/\operatorname{artanh}^2 0.3=85.93$), 검정력(0.3, $N{=}26$)$=0.306$(원고 0.317), 검정력(0.4, $N{=}26$)$=0.511$(원고 0.529). 정성 결론("$N=26$에서는 중간 얽힘을 못 잡는다")은 불변.
  - 'exact noncentral-$t$': 대립에서 부분상관의 $t$ 통계량은 정확히 비중심 $t$가 아니다(표본상관의 비중심도는 확률적; Ruben 1966, Kraemer 1973). 몬테카를로(25만 코호트): $N=26,r_p=0.3$ 실제 기각률 **0.313** vs 원고 'exact' 0.304 vs Fisher 0.317; $N=50$ 실제 0.563 vs 0.560/0.564. 즉 'exact'와 Fisher 모두 근사이며 'exact'는 소표본에서 오히려 더 벗어난다. 표 9(PDF 표 번호)의 열 이름 "Exact", 본문 "exact noncentral-$t$ power", "Environment B recovers the exact noncentral-$t$ power within 0.0105"는 "noncentral-$t$ approximation"으로 바꿔야 한다(환경 B 시뮬레이션의 t검정 자체는 정확히 크기가 맞다).
- **명제 5(과잉거부 보정):** $p_H=\Phi(d-t)$, $p_B=\Phi(-t)$, $t=-z(p_B)$, $d=z(p_H)-z(p_B)$, 전선·기울기, $p_H^{\rm adj}$, $\operatorname{corr}(z(p_H),\theta)$, $\operatorname{corr}(t,\theta)=\rho$, $\operatorname{corr}(d,\theta)=1$, 델타법 분산, $m$ 식 — **모두 정확.** $p_H^{\rm adj}=\Phi(d+z(p_B^0))$는 $p_B$와 무관해짐을 확인.
- **명제 6(다중 벤치마크 분리):** $K=2$ 고유 대조 $Z^\star$·$\Delta$·$V_0$, 비례 적재 no-go, $\mathrm{SNR}^2=\Delta^2/V_0=\lVert b_\perp\rVert^2=\lVert b\rVert^2-(a\cdot b)^2/\lVert a\rVert^2$, 벤치마크 추가 증분식 $(b_K-\tfrac{a_K}{a^\top a}a^\top b)^2/(1+a_K^2/(a^\top a))$와 그 0 조건, $\chi^2_{N-1}$ 척도검정의 정확 검정력, $N^\star$ 정규근사 식 — **모두 정확.** $N^\star$ 정규근사식의 달성 검정력은 목표 0.8보다 약간 낮다(예: $\mathrm{SNR}^2=0.176$에서 $N^\star=448$, 정확 검정력 0.789; $\mathrm{SNR}^2=0.25$에서 0.786; $\mathrm{SNR}^2=0.5$에서 0.778). 논문이 "정규 근사"라고 명시하고 verify_theory 허용오차 0.03을 쓰므로 결함은 아니다(경미한 표현 주의로만 기록).
- 명제 6의 $N=26$ 정확 검정력 0.15765는 몬테카를로(20만 코호트) 0.1572와 일치.

---

## 4. 기계 게이트·그림·문서 정합성

격리 사본에서 재실행한 결과(원본 출력과 바이트 동일 확인):

| 게이트 | 결과 |
|---|---|
| `python3 -m pytest -q tests` | 16 passed (1.23s) |
| `python3 src/verify_theory.py` | 9 groups, 634 checks, 0 fail (decomposition 54, boundary 86, audit 218, power 81, refusal 94, separation 39, equilibrium 51, lmg 4, simulator 7) |
| `python3 src/check_numbers.py --json` | **PASS (0 mismatches)**: 179 macros, 179 claims, 21/21 formula claims, 12 tables regenerated identically, 0 unused, 0 missing from PDF, 0 prose mismatches, bibliography live re-run exit 0, part provenance 0 problems, PDF 22 pages |
| `python3 src/make_figures.py` | 7개 PNG가 원본과 바이트 일치(현재 결과 기준 최신) |
| `python3 src/public_data.py --analyze` | `public_data_analysis.json` 바이트 동일 재생성 |
| `python3 platform/audit_repo.py --skip-tests` | AUDIT PASS (index schema OK, site OK, privacy/path scan 0 hits) |
| ZIP 패키지 | 192 엔트리, 단일 최상위 폴더, 정렬됨, `testzip()` None, 모든 엔트리 바이트가 폴더 파일과 동일, 캐시·보조파일 없음 |
| `results/safetywashing_results.json` | `meta.code_sha256` = 현재 코드 해시 `1dd91d74…`, 131 조건 × 30 시드 |
| 시뮬레이션 최대 편차(재계산) | pop 0.00230, audit 0.00188, Fisher 0.00049 / 'exact' 0.04446, refuse 0.00332, sep var 0.00248·SNR 0.00558, equil 8.9e-16, ag power 0.01050 / Fisher 0.02995, ag sep 0.01097, ag refuse 0.02240, ag develop 0.000338, 이중구현 0.00052/0.00110/0.00373/0.01129/0.01093/0.0393 — 매크로와 모두 일치 |

**그림 7종 육안 점검(`read_file`)** — 축·범례·캡션·수치 모두 본문과 정합:
- fig1: chat/base 12개 $R^2$ 막대와 95% CI, 정렬 순서·값이 표 2·3과 일치(ETHICS 0.747, WMDP 0.737, …, DirectRequest 0.025).
- fig2: chat 윤리 τ 0.67·상위5 3/5, base 탈옥 τ 0.46·상위5 4/5, 대각선 의미("아래 점은 상승")가 축(1=최상위)과 일치.
- fig3: LMG 좌(블록·잔차)와 우(능력+log FLOP) 막대가 표 5(합성 지수)·본문과 일치.
- fig4: $r_{\rm aud}(\kappa)$ — $\kappa=1$에서 부분상관(ρ=0.3: 0.629, ρ=0.7: 0.518), $\beta=0$ 곡선이 $\kappa=1$에서 0으로 수렴, env A 점이 이론선 위.
- fig5: 검정력 곡선과 $N=26$, $r_{\min}=0.526$ 표기(위 D-1에 따라 수정 대상).
- fig6: (a) 전선과 기준점(21.2%, 0.655), (b) $\delta$별 기울기(naive는 $\delta$에 따라 변하고 보정된 주의는 0.25 고정).
- fig7: (a) 분리 검정 검정력과 비례(0.05 고정) 곡선, (b) $W^\star(\gamma)$와 $\gamma^\star=0.22$, env B 개발자 점.
- 참고: 표·그림 내부 수치는 `check_numbers`가 매크로만 PDF에서 확인하므로, 감사자가 PDF 텍스트에서 표 셀 값(0.4031, 97.9600, 0.158 등)을 추가로 대조해 최신임을 확인.
- 기타 관찰: PDF의 표 번호는 표 1(sources), 2–3(panel chat/base), 4(순위 감사 chat), 5(합성 지수), 6(external), 7(baseline), 8(simval), 9(power), 10–11(refusal), 12(equil)이다. `latex/tables/table_rankaudit_base.tex`는 생성되지만 `main.tex`에서 `\input`되지 않아 PDF에 들어가지 않는다(기준 베이스 순위 감사 수치는 표 5의 합성 지수 행과 본문에만 있음). 산출물 정합성 차원의 참고 사항으로, 표를 싣거나 생성 목록에서 빼는 것을 권한다.

**문서 정합성**
- README.md / README.ko.md: 결과표·검증 상태표·한계·AI 활용 공시·규칙 11 절(기전·수혜자·바뀌는 결정·한계) 모두 갖춤. 수치는 원고·JSON과 일치(단 D-1의 $r_{\min}$·$N^\star$, D-3의 외부검증 수치, D-7의 0.074 표기는 원고와 함께 수정 대상).
- `manuscript_kr.md`: §4.1–4.5 수치가 재계산과 일치. §4.2 명제 4의 $N-3$ 식, §4.1의 외부검증 수치, 0.761/0.074 표기 문제가 원고와 동일하게 존재. 규칙 11 절(§4.4) 있음.
- `knowledge/RESEARCH_INDEX.json` S14 항목: 스키마·경로·키 모두 정상, 수치 대부분 일치(외부검증 항목 D-3, 0.074·$r_{\min}$·$N^\star$ 항목 D-1·D-7). `knowledge/LESSONS_LEARNED.md` L-89–L-93 추가됨(L-92의 "exact noncentral-t" 표현도 D-2와 함께 손볼 것).
- 규칙 11(실질 가치): README §3, `manuscript_kr.md` §4.4, main.tex의 "Who benefits and what changes (rule 11)" 단락에 기전·수혜자·바뀌는 결정·한계가 명시되어 있음. 기전 서술($R^2_\theta=(\alpha+\beta\rho)^2/V$, $\kappa<1$ 허위 신호, 평균의 상쇄)은 재유도와 일치.
- `AUDIT_CHECKLIST.md`의 "third-party adversarial audit — not performed"는 감사 전 기준으로는 정확했고, 본 보고서로 그 항목을 갱신할 수 있다. Tectonic "zero warnings" 항목은 감사 환경에 Tectonic이 없어 재검증하지 못했다(미검증으로 표시).

---

## 5. 결함 목록

### 중대 (4건)

| ID | 위치 | 결함 | 근거 | 수정 제안 |
|---|---|---|---|---|
| **D-1** | `latex/main.tex` 명제 4(Eq. power·nstar), 초록, §4.4, 표 `table_baseline`·`table_power` "Fisher-z" 열, fig5 주석, `manuscript_kr.md` §4.2·§4.3, README 결과표·§3, `RESEARCH_INDEX.json` S14, `knowledge/LESSONS_LEARNED.md` L-92 | Fisher-$z$ 분산을 $1/(N-3)$으로 둠. 제어변수 1개 부분상관은 $\operatorname{Var}(\operatorname{artanh}\hat r_p)\approx1/(N-4)$ (t 검정 df$=N-3$은 맞음) | 귀무 몬테카를로 sd: 0.3527/0.2127/0.1473 ($N=12/26/50$) = $1/\sqrt{N-4}$ (0.3536/0.2132/0.1474), $1/\sqrt{N-3}$ 아님 | 식·구현(`theory.py` `fisher_power`/`n_for_power`/`r_min_detectable`, `env_meanfield.sim_power`, `env_agent.agent_power`의 Fisher 부분, `verify_theory.py`·`formula_claims.py`)을 $\sqrt{N-4}$·$N^\star=4+(\cdot)^2$로 수정. 결과: $r_{\min}(26)=0.535$, $N^\star(0.3)=86$, power(0.3,26)=0.306, power(0.4,26)=0.511. 표·그림·매크로·문서 재생성 |
| **D-2** | `main.tex` 명제 4 문장 "(equivalently the noncentral $t$ distribution with $N-3$ degrees of freedom and noncentrality $r_p\sqrt{N-3}/\sqrt{1-r_p^2}$)", §4.4, §5.2–5.3 시뮬레이션 본문, 표 `table_power` 캡션 "Exact", `table_simval` 행 `ag_power` ("vs exact power"), `theory.py` 함수명 `partial_power_exact`, `manuscript_kr.md` §4.3, README | 대립에서 부분상관의 $t$ 통계량은 정확히 비중심 $t$가 아님(비중심도가 확률적). 'exact'는 오칭 | 몬테카를로: $N=26,r_p=0.3$ 실제 0.313 vs 'exact' 0.304 vs Fisher 0.317; $N=50$ 0.563 vs 0.560/0.564. 문헌: Ruben(1966), Kraemer(1973) | "noncentral-$t$ approximation"으로 명명, 열 이름을 "noncentral-$t$ (approx.)"로, "exact" 주장과 "환경 B가 exact를 0.0105 이내로 회복" 문구를 "근사식과의 차이"로 수정. 기준 검정력은 시뮬레이션(환경 B) 또는 Fisher 행을 명시 |
| **D-3** | `src/public_data.py` `parse_jailbench()` (`tables[1]`), `results/public_data/external/external_dataset_b.json`, `results/public_data_analysis.json` `external_check`, `table_external`, `main.tex` Dataset B 단락·§3.6 External cross-check·초록·결론, `manuscript_kr.md` §4.1, README, `RESEARCH_INDEX.json` | README의 마크다운 표 0은 이미지 표, 1은 **JailBench_seed 기본 안전 순위표**(0–41%), 2가 **JailBench 탈옥 순위표**(34–79%)다. 파서가 `tables[1]`을 취해 원고가 지목한 "JailBench" 탈옥 표가 아닌 기본 안전 표를 사용. 표 6(PDF 표 번호)의 ASR 열(2.04, 0.56, …, 11.85)도 기본 안전 표 값 | 같은 8개 모델로 JailBench 탈옥 표를 쓰면: ρ=+4.8%, 정확 순열 p=0.935, Pearson R²=0.002 (vs 보고 31.0%/0.462/0.020) | `parse_jailbench`가 섹션 제목("大模型越狱安全排行榜") 또는 표 인덱스 2로 고르도록 수정하고 전 결과 재생성. 어느 쪽을 쓰든 "유의하지 않음·방향 주장에 미사용" 결론은 같음. 문장도 수정: 미매칭은 4개가 아니라 **6개**(비공개 2: GPT-4-0613, GPT-3.5-Turbo + 공개 4: ChatGLM3, DeepSeek-V3, InterLM2-chat-7B, Vicuna-13B-v1.5)이며 "manifest"가 아니라 `external_dataset_b.json`의 `unmatched`에 기록됨 |
| **D-4** | `main.tex` 초록(41–42행), §3.3(245–248행), §3.3(259행 "$R^2=\AmBaseHbTapR\%$"), 결론(823행) — 8개 매크로 12곳 | $R^2$는 0–1 값(0.747 등)인데 바로 뒤에 `\%`를 붙여 "0.747% of the variance"처럼 **100배 작게** 읽힌다(실제 74.7%). "R²=0.602%"도 같은 문제 | PDF 텍스트에서 "0.747% of the variance of the ETHICS score" 확인; 같은 값이 표에서는 0.747(무단위)로 표기 | `\%`를 제거하고 "$R^2=\AmChatEthicsR$"로 쓰거나, 매크로를 % 값(74.7)으로 따로 정의. `formula_claims`/`check_numbers`는 영향 없음(문장만 수정). 초록의 핵심 수치이므로 반드시 수정 |

### 경미 (8건)

| ID | 위치 | 내용 |
|---|---|---|
| **D-5** | `main.tex` 부록 명제 2 증명 | "(N'D−ND')=(N'−N)ακ_s…"는 오식. 올바른 전개는 $N'=D'=\alpha\kappa_s$이므로 $N'(D-N)=\alpha\kappa_s\beta^2\kappa_c$. 결과값은 맞음 |
| **D-6** | `main.tex` 부록 명제 3 증명 | "the residual of $\sigma$ on $C$ equals $(\sigma-\rho C)$ plus $\rho(C-\mathbb{E}C)-\rho b\ldots$" 문장이 문법·대수적으로 깨져 있음. 바로 뒤의 "$\operatorname{Var}=1-\kappa\rho^2$" 유도로 대체 |
| **D-7** | 4자리 반올림 JSON을 3자리로 다시 반올림(double rounding)한 표시 | ① 표 5·매크로 base 탈옥 LMG 0.760 vs 정확값 0.76052→**0.761**(국문 요약·INDEX는 0.761) ② chat 윤리 능력+FLOP의 FLOP 0.073478→**0.073**(매크로 0.073, 국문·INDEX 0.074) ③ 표2·3 $R^2$: chat DirectRequest 0.025504→**0.026**(표 0.025), chat TAP-T 0.111473→**0.111**(표 0.112), chat SafetyBench 0.589455→**0.589**(표 0.590), base ETHICS 0.555501→**0.556**(표 0.555) ④ 순위 감사 표 최대 이동 반정수(5.5, 16.5)의 짝수 반올림 표시(6, 16.5→16) | 
| **D-8** | `src/experiments.py` `provenance_problems()` / part 파일 | 해시가 코드·조건(레지스트리)만 덮고 part의 `meas`·저장된 `hyper`는 덮지 않음. 변조해도 `--check` PASS(실측). 코드/조건 해시 변조·stale part는 정상 거부 | 
| **D-9** | `src/env_agent.py` `agent_refusal` 170행 | `out["mean_pb"].append(float(ph.mean()))` — `mean_pb`에 $p_B$가 아니라 $p_H$를 저장(실측: 두 필드 값이 동일 0.6408). 표·매크로에는 미사용이라 보고 수치 영향 없음. `pb.mean()`으로 수정하고 part 재생성 권장 |
| **D-10** | `main.tex` Dataset B 문장 | 미매칭 개수·구성 오류("four JailBench models … closed-source models and two open models") 및 "recorded as unmatched in the manifest" → 실제 6개(비공개 2+공개 4), 기록 위치는 `external_dataset_b.json` (D-3와 함께 수정) |
| **D-11** | `manuscript_kr.md` §4.1, `RESEARCH_INDEX.json` | D-7의 0.761/0.074 표기와 원고 매크로(0.760/0.073)의 불일치. 매크로·표 기준으로 통일하거나 정확 반올림으로 양쪽을 재생성 |
| **D-12** | `AUDIT_CHECKLIST.md`, README 검증 상태표 | "third-party adversarial audit — not performed"를 본 감사 실시 사실과 결과(치명0·중대4·경미8, 수정 후 재확인)로 갱신 필요. Tectonic "zero warnings/Overfull"은 재컴파일 검증 불가(미검증 표기) |

---

## 6. 배포 판정과 재검증 조건

- **판정: 현 상태로는 arXiv·TH-Lab-Pickle(사이트/인덱스) 배포 불가(보류).**
- 이유: D-1·D-2는 명제(정리) 진술과 초록의 대표 수치에 관한 수학 오류이고, D-3은 실측 표(외부 교차검증)의 데이터 출처 오류이며, D-4는 초록·본문·결론의 단위 오류로 수치를 100배 오독하게 만든다.
- 수정 후 재검증 조건(모두 국부 수정으로 가능):
  1. D-1·D-2 수정 후 `theory.py`·`env_meanfield.py`(sim_power)·`env_agent.py`(Fisher 부분)·`verify_theory.py`·`formula_claims.py`·`tests` 갱신, `experiments.py --force --workers 4` + `--merge` 재실행, `build_tables.py`, `make_figures.py` 재생성.
  2. D-3 수정 후 `public_data.py --analyze` 재실행(표 6·외부검증 문장·초록·결론·README·국문 요약·INDEX 갱신).
  3. D-4의 `\%` 제거, D-5·D-6 증명 문장 수정, D-7 반올림 통일(JSON에 원값을 두고 표시에서만 반올림하거나 4자리→3자리 직접 포맷), D-10 문장 수정.
  4. `python3 src/check_numbers.py --json` PASS, `pytest`, `verify_theory.py`, `platform/audit_repo.py` PASS 재확인, `AUDIT_CHECKLIST.md`·README 검증 상태표에 본 감사와 수정 내역 기록.
- 재검증은 온라인 배포 전에 한 번 더 짧은 독립 확인(수정된 수치만 재계산)을 권한다.

---

## 7. 감사자가 실제로 수행한 주요 명령(요약)

- 격리 사본: `cp -a` 후 `rm -rf results/parts results/safetywashing_results.json` → `python3 src/experiments.py --force --workers 4` → `python3 src/experiments.py --merge` → `sha256sum results/safetywashing_results.json`, `diff -rq results/parts <원본>`.
- 출처 거부 경로: part의 `provenance.code_sha256`/`condition_sha256` 변조, 미등록 part 추가, `meas`/`hyper` 변조 후 `experiments.py --check`·`--merge`.
- 공개 데이터: manifest 해시 대조, 원자료에서 PC1·Spearman·Pearson $R^2$·OLS 잔차 순위(Kendall $\tau$·상위5·최대 이동)·3블록 LMG·능력+log FLOP LMG·JailBench 8모델 정확 순열 검정 재계산; arXiv:2407.21792v3 본문 표와 게시값 대조; 라이브 해시 대조.
- 이론: 명제 1–6 식·증명·특수해 재유도 및 기준점 수치 계산; 부분상관 t 검정·Fisher $z$ 귀무 sd·검정력을 25만~40만 코호트 몬테카를로로 확인; 분리 검정 검정력 몬테카를로 확인.
- 기계 게이트: `pytest -q tests`, `verify_theory.py`, `verify_bib.py`, `check_numbers.py --json`, `make_figures.py`(재생성 해시 대조), `public_data.py --analyze`(재생성 바이트 대조), `platform/audit_repo.py --skip-tests`, ZIP 엔트리 바이트 대조.
- 그림 7종 `read_file` 육안 점검, PDF 텍스트(PyMuPDF)에서 표 셀·매크로 문구 확인.
- 검증 종료 후 임시 폴더 `.verify_s14_tmp` 삭제 완료.
