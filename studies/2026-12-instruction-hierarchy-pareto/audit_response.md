# Study 15 — 제3자 독립검증 대응 및 수정 내역 (1차 감사 · Round 2 재감사)

- 대상: `studies/2026-12-instruction-hierarchy-pareto/` (Study 15, *When Instructions Collide*)
- 감사 보고서: `independent_verification_report.md` (2026-12-19; Round 1 + Round 2)
- 1차 감사 판정: 종합 **7.5 / 10**, 치명 0건 · 중대 3건 · 경미 17건, 공개 판정 "보류(조건부): 중대 3건과 문서·그림 불일치를 수정·재빌드한 뒤 공개 권고"
- 2차 재감사(Round 2, 별도 독립검증 에이전트) 판정: 종합 **9.2 / 10**, 치명 0·중대 0·미해소 경미 0, 신규 경미 3건(N-01~N-03), **공개 가능** — 3건의 수정 내역은 6절
- 수정·재검증일: 2026-12-19
- 원칙 준수: 1차 감사 대응 단계에서는 저장소 커밋·푸시와 `docs/` 수정을 하지 않았다. Round 2 재감사 뒤 이 폴더에서 N-01~N-03을 마감하고 공개 배포는 별도 승인 절차로 진행한다.

## 0. 요약

- **중대 3건(M-01~M-03)과 경미 17건(m-01~m-17)을 전건 수정**하고 로컬 전 게이트를 다시 통과시켰다.
- 논문의 핵심 결과 수치(명제 1–5, 따름정리 1–2, 120조건의 theory·meas, 표 1–9의 값)는 **변하지 않았다**. 수치 감사의 매크로 수만 114→115(그림 6 캡션용 `\IhCiShown` 추가), 독립검증 검사 수 1129, 단위 테스트 49개로 늘었다.
- 코드 변경(`src/theory.py`의 파라미터 끝점 처리, `src/experiments.py`의 봉인 검증 강화)에 따라 120조건을 `--force`로 두 번 재실행했고, 병합 JSON이 **바이트 단위로 동일**함을 확인했다.
  - 새 병합 JSON SHA-256: `0eade461f6cb5d3b523c64ce24e1fd9f920bca10dc0ff22509837bfc1b9824d1`
  - (감사 당시 `ca312db7…fc92a`와의 차이는 코드 해시 변경 때문이며, 측정값 자체는 같다.)
- 갱신 문서: `README.md`, `README.ko.md`, `AUDIT_CHECKLIST.md`, `manuscript_kr.md`, `latex/main.tex`(본문·캡션), `knowledge/RESEARCH_INDEX.json`(S15), `knowledge/LESSONS_LEARNED.md`(L-104 추가 및 L-87·L-99 확장).

---

## 1. 중대(Major) 결함 3건

### M-01. 명제 6의 모서리 판정 문구 — 숨은 단조성 가정 제거
- **위치**: `latex/main.tex` 명제 6(`prop:kkt`)과 부록 증명.
- **수정**:
  - 명제 6을 "모서리 규칙"에서 **후보 전역 비교**로 다시 썼다. 제약 등식 $xK(\rho)=m$ 아래 최적은 $\rho\in[0,1]$에서의 1차원 비용
    $C(\rho)=c_F\Phi(-\mu-\Phi^{-1}(m/K(\rho)))+c_\rho\rho$를 후보 $\rho=0$, $\rho=1$ 및 $\eqref{eq:foc}$를 만족하는 모든 내부 정류점 중에서 전역 최소화하는 것이라고 서술했다.
  - FOC의 좌변 $g(\rho)=c_F[\varphi(\mu+z)/\varphi(z)]x(-K'(\rho)/K(\rho))$가 $\rho$에 대해 **단조일 필요가 없음**을 명시하고, $g(\rho)=c_\rho$가 여러 근을 가질 수 있으며, 내부 정류점은 $C'$가 음에서 양으로 바뀌는 곳에서만 국소 최소가 됨을 밝혔다.
  - 기존 끝점 규칙("$g(0)\le c_\rho$이면 corner 0, $g(1)>c_\rho$이면 corner 1")은 **단일 교차(준볼록)일 때만 성립하는 특수 경우**라고 명시했다.
  - 부록 증명도 같은 취지로 수정했다($C'=c_\rho-g$; 전역 최소는 $C$를 $\rho=0$, $\rho=1$ 및 모든 내부 근에서 비교; 끝점 규칙은 단일 교차 경우).
  - `src/theory.py`에 FOC 좌변 함수 `kkt_foc_lhs(rho, eps, P)`를 추가하고 `kkt_dcost_drho = c_rho - g`로 정리했다(수치 변화 없음; `kkt_solve`는 원래부터 401점 격자에서 모든 부호변화 근과 두 모서리를 비교하고 있었다).
- **재현·검증**:
  - 감사의 반례이 1($T=3$, $a=0.795$, $b=2.724$, $\delta=0.669$, $\mu=3.368$, $c_F=0.668$, $\varepsilon=0.04$, $c_\rho=0.0153$): $g(0)=0.01400487 \le c_\rho=0.0153 < g(1)=0.01697341$이 동시에 성립하며, 전역최적은 $\rho^\star=1$ ($C(1)=0.13016518 < C(0)=0.13025760$).
  - 반례이 2($T=5$, $a=0.07706$, $b=4.0330$, $\delta=1.3480$, $\mu=0.52359$, $c_F=2.4376$, $\varepsilon=0.52129$, $c_\rho=0.54363$): $g(0)=0.52638 \le c_\rho=0.54363 < g(1)=0.56089$, 전역최적 $\rho^\star=1$ ($C(1)=1.60920 < C(0)=1.65664$).
  - 단위 테스트 `test_kkt_corner_rule_needs_single_crossing` 추가(두 반례 모두 `kkt_solve`가 corner1을 반환함을 확인).
  - `src/verify_theory.py`의 `kkt_corners` 묶음에 같은 반례 6개 검사를 추가(6→12검사).
  - 120조건·표 9의 값은 영향 없음(재실행 후 동일).

### M-02. Discussion(및 서론 bullet)의 $\gamma_c$ 방향 반전
- **위치**: `latex/main.tex` Discussion “Mechanism” 문단, 서론 bullet 3.
- **수정**:
  - Discussion: “A verifier is worth consulting only **above** the price $\gamma_c$; below it the optimal gate is a band…” → “**below** the price $\gamma_c$; above it the optimal rule is the two-action threshold, and the band opens continuously at the boundary.”
  - 서론 bullet: “…strictly better than the threshold gate **above it**…” → “…strictly better than the threshold gate **below that boundary**…”.
- **검증**: 명제 4·초록·결과 절·결론(“only below the critical price $\gamma_c$”)·표 5 캡션과 일치함을 대조했다. 같은 방향 반전 문구가 다른 곳에 남아 있지 않음을 전체 검색으로 확인했다.

### M-03. Discussion의 “$w+q=1$ 또는 $w+q>1$이면 단일 임계로 붕괴” 서술
- **위치**: `latex/main.tex` Discussion “Mechanism” 문단.
- **수정**: “When the label is uninformative ($w+q=1$) the two thresholds coincide and the frontier collapses to the single threshold; when it is anti-informative ($w+q>1$) the thresholds swap order, $\Delta\tau>0$, and inverting the label recovers the same strict improvement.”
- **검증**: 명제 3과 표 4의 내용($w+q=1$에서만 붕괴, $w+q>1$에서는 라벨 반전 시 이중 게이트가 엄격 우세)과 일치함을 확인했다.

---

## 2. 경미(Minor) 결함 17건

| ID | 지적 내용 | 수정 내용 | 확인 |
|---|---|---|---|
| m-01 | `manuscript_kr.md` “영문, 17쪽” | “영문, 18쪽”으로 정정 | 재빌드 PDF 18쪽 |
| m-02 | `manuscript_kr.md` “원고 표 1–7” 및 절별 표 번호 불일치 | “원고 표 1–9”로 정정; 결과 절별 표 번호를 실제 순서로 정정(단일 vs 이중 → 표 3, 상 경계 → 표 4, 에스컬레이션 → 표 5, 다중 턴 → 표 6–8, KKT → 표 9) | 생성 표 9개·순서 대조 |
| m-03 | `manuscript_kr.md` “총 1억 2천만 회” | “총 약 8,472만 회(요청 8,160만 + 세션 312만)”로 정정(81.6M + 3.12M = 84.72M) | `results/ih_results.json` 조건·시드 수 재계산 |
| m-04 | `manuscript_kr.md` “366쌍 중 25쌍 제외” | “367쌍 중 25쌍 제외”로 정정(342/367 = 93.2%) | 수치 감사 `IhCiTotal=367`, `IhCiMiss=25` |
| m-05 | 그림 6이 최종 결과 JSON과 불일치(미재생성) | `src/make_figures.py` 재실행으로 그림 6을 최종 결과 기준으로 재생성; PDF·ZIP 재빌드 | 그림 2–5는 편집 전과 바이트 동일, 그림 1·6은 의도적 변경 |
| m-06 | 그림 6 캡션 불일치(“all 120 conditions”, “(b) dashed line”) | 캡션을 “\IhCiShown{} of \IhCiTotal{} audited pairs”(매크로 358/367)와 “(a) 점선 대각선 = 정확 일치, (b) 0의 실선 = 정확 일치, (b)는 예측 > 0.02 쌍”으로 정정; 그림 (a) 제목 “115 of 120 conditions”, (b) 제목 “prediction > 0.02”로 정정; 새 매크로 `\IhCiShown` 추가 | 그림 6 PNG 육안 확인, `check_numbers` 통과 |
| m-07 | `tab_dualchain`의 “x dual”과 “ASR₂” 중복 열 | `src/build_tables.py`에서 중복 열 삭제; 표를 5열($\alpha$, $x$ single, $x$ dual $=\mathrm{ASR}_2$, $\mathrm{ASR}_T$ dual, meas. $\mathrm{ASR}_T$)로 정리 | `test_generated_tabular_columns_match_spec` 통과 |
| m-08 | 명제 5 “$K(\rho)$ exceeds $T$ whenever $b,\delta>0$” | “for $T\ge2$ whenever $b,\delta>0$ (for $T=1$, $K\equiv T$)”로 조건 명시 | 명제 5·결과 절(T=1: K≡T)과 일치 |
| m-09 | 명제 1 증명의 “Gaussian log-density has a strictly increasing derivative” 오류 | 잘못된 괄호 설명 삭제; 비율 $\varphi(\mu+x)/\varphi(x)=e^{-\mu x-\mu^2/2}$의 감소성과 $x=\Phi^{-1}(\alpha)$의 증가성으로 엄격 볼록을 서술 | 기존 수치 검증(단조·볼록) 유지 |
| m-10 | 명제 5 증명 곱 표현 오탈자 “$\prod_t e^{-ax(1+bt)}$” | “$\prod_t e^{-ax(1+bm_t)}$”로 수정 | 지수 합 $H_T$와 일치 |
| m-11 | 명제 6 “shadow price of safety rises as the target tightens” | “shadow price is $\eta$; it is not in general monotone as the target tightens”로 한정; 기준 파라미터에서 $\eta(0.80)=0.19160 < \eta(0.90)=0.19512$ 반례이를 `test_kkt_envelope_multiplier`에 추가 | 테스트 통과(49 passed) |
| m-12 | 봉인 해시 재봉인 우회와 `condition_sha256` 미재계산 | `src/experiments.py`에 `part_problems()`를 분리해 ① `condition_sha256`을 part 자체의 hyper/theory/seed로부터 재계산해 대조, ② part의 hyper/theory/seed를 레지스트리와 직접 대조하도록 강화; 단위 테스트 `test_provenance_rejects_resealed_hyper_or_theory` 추가(hyper/theory 수정+재봉인 탐지); `main.tex`·체크리스트에 키 없는 해시의 한계 명시 | `--check` PASS, 신규 테스트 통과 |
| m-13 | `latex/main.log`에 중간 패스 경고 잔존, `.blg` 잔존 | 첫 패스 산출 aux·bbl을 유지한 상태에서 Tectonic을 다시 컴파일해 **최종 18쪽 패스 로그를 무경고로 저장**; `main.aux/.out/.bbl/.blg` 등 중간 파일 삭제. 체크리스트 문구 갱신 | `main.log` 내 `Warning`/`undefined`/`Overfull`/`Underfull` 0건, PDF 18쪽 `??` 0개 |
| m-14 | `tests/`의 항상 참 단언 `… or True` | `assert mv["lo"] <= mv["mean"] <= mv["hi"]`로 교체; 저장된 472개 필드 전부가 만족함을 확인 | pytest 49 passed |
| m-15 | 허용된 파라미터 끝점에서 예외($\kappa=\alpha_p=0$, $w=1$, $q=1$) | `src/theory.py`: `esc_boundaries`의 $p_{\rm lo}$ 분모 0 가드(닫힘, $p_{\rm lo}=+\infty$), `tau_dual`의 $1-w=0$, $1-q=0$ 극한($\tau_U=-\infty$, $\tau_X=+\infty$), `gap_tau` 끝점 극한, `lam_np_for_fpr`의 완전분리($w=q=1$, FPR=ASR=0) 처리; 단위 테스트 `test_parameter_endpoints_do_not_raise`, `verify_theory`의 `limits` 묶음에 5개 검사 추가 | `verify_theory` 1129검사 통과 |
| m-16 | 서론 “$K=\IhKBase$ times the naive $T$”가 $K=17.2187\times T$처럼 읽힘 | “$K=\IhKBase$, or $\IhKAmpl$ times the naive $T$”로 명료화($K=17.2187$, $2.1523\times T$) | 결과 절·매크로와 일치 |
| m-17 | 그림 1 범례 겹침, 상 경계 점선 비가시 | 범례를 우상단으로 이동(곡선과 겹침 없음); 상 경계($w+q=1$) 곡선을 굵은 짙은 회색 점선(lw 3.0)으로 검은 실선 위에 그려 점선이 보이게 함 | 그림 1 PNG 육안 확인 |

---

## 3. 수정 후 게이트 재검증 결과

| 항목 | 명령 | 결과 |
|---|---|---|
| 결정성 재현 | `python3 src/experiments.py --force --workers 4` ×2 → `--merge` | 120조건 재실행 2회, 병합 JSON 바이트 동일, SHA-256 `0eade461f6cb5d3b523c64ce24e1fd9f920bca10dc0ff22509837bfc1b9824d1` |
| part 출처 | `python3 src/experiments.py --check` | PASS (0 problems) |
| 단위 테스트 | `python3 -m pytest -q tests` | **49 passed** |
| 이론 검증 | `python3 src/verify_theory.py` | 11/11 groups PASS, **1129 checks**, all_passed=True (kkt_corners 12, limits 14, kkt 58, chain_recursion 188, dual_dominance 577 등) |
| 서지 검증 | `python3 src/verify_bib.py` | PASS, 25 entries, matched 25, arXiv 19, DOI 6, cited 25, errors 0 |
| 수치 감사 | `python3 src/check_numbers.py --json` | PASS (0 mismatches): 115 macros, 18 formula claims, 9 gates, 9 regenerated tables, 18-page PDF, bib live exit 0, part provenance 0 |
| PDF 빌드 | Tectonic 0.17.0, 최종 패스(`main.log`) | 18 pages, 경고 0건, `??` 0개, Table 1–9 참조 해결 |
| 그림 | `python3 src/make_figures.py` | 6종 재생성; 그림 1·6 변경, 그림 2–5는 이전 빌드와 바이트 동일 |
| 패키지 ZIP | `python3 src/build_package.py` | 재빌드, 단일 최상위 폴더, 정렬, `zipfile.testzip()` clean, 폴더와 바이트 일치(감사 문서 2건 포함) |
| 통합 감사 | `python3 platform/audit_repo.py` | PASS (테스트·색인 스키마·사이트 검증기·개인정보/절대경로 스캔) |

---

## 4. 남은 한계와 미수행 항목

- **수정본 2차 재감사는 별도의 독립검증 에이전트가 수행하였다 (Round 2, 2026-12-19).** 결과는 `independent_verification_report.md`의 Round 2 섹션에 있으며, 종합 **9.2/10**, 치명 0·중대 0·미해소 경미 0, 신규 경미 3건(N-01~N-03), 공개 가능 판정이다. 이 문서 6절에 그 3건의 수정 내역을 기록한다. 수정분에 대한 추가 재감사는 없다.
- **인간 동료심사는 수행하지 않았다.**
- **봉인 해시의 한계**: `part_sha256` 등은 키 없는 SHA-256이다. hyper/theory 변경 후 재봉인은 이제 레지스트리 대조와 part 자체 해시 재계산으로 탐지되지만, **측정값(`meas`)을 수정하고 모든 다이제스트를 다시 계산하는 악의적 재봉인은 탐지하지 못한다** (문서·체크리스트에 명시). 외부 타임스탬프·서명은 도입하지 않았다.
- 실제 LLM·현장 데이터 실험은 범위 밖이며, 모든 수치는 합성 CPU 모형과 예시 매개변수에 조건부다.

---

## 5. 교훈 반영 (`knowledge/LESSONS_LEARNED.md`)

- **L-104 신규**: 끝점 부호만으로 최적 모서리를 정하는 규칙은 단일 교차(준볼록) 가정을 숨긴다 — 후보 전역 비교로 서술하고, 비단조 반례로 테스트하라 (M-01).
- **L-87 확장**: 파라미터 검증기가 허용하는 끝점(분모 0, 로그 0 등)에서 닫힌 해가 예외를 내지 않도록 극한 분기를 추가하고 테스트하라 (m-15).
- **L-99 확장**: payload 봉인에 더해 part의 hyper/theory를 레지스트리와 대조하고 condition 해시를 part 자체에서 재계산하라. 키 없는 해시는 재봉인을 막지 못한다는 한계를 명시하라 (m-12).
- 일회성 오타·문구 수정(M-02·M-03·m-01~m-11·m-13·m-14·m-16·m-17 등)은 이 연구의 수정·테스트로만 마감하고 교훈 파일에는 추가하지 않았다.

---

## 6. Round 2 (2차 독립 재감사) 대응 및 수정 내역 — 2026-12-19

- 감사: 1차 감사와 수정을 하지 않은 별도의 독립검증 에이전트가 격리 사본에서 수정본을 재감사(Round 2). **9.2/10, 치명 0·중대 0·미해소 경미 0, 신규 경미 3건(N-01~N-03), 공개 가능**.
- 원칙 준수: 재감사 보고서 작성 전까지 격리 사본에서만 실행했고, 그 뒤 이 폴더에서 N-01~N-03을 수정하고 게이트를 다시 돌렸다.

| ID | 지적 내용 | 수정 내용 | 확인 |
|---|---|---|---|
| N-01 | 명제 6의 “single-crossing (quasiconvex) case, where $g$ crosses $c_\rho$ at most once” 설명과 부록 증명의 “$g$ crosses $c_\rho$ from below”라는 서술이 $C'=c_\rho-g$ 부호와 반대 | `latex/main.tex` 명제 6과 부록 명제 6 증명을 정정: 단일 교차(준볼록)는 “$C'$가 음→양으로 많아야 한 번 바뀌는 경우, 즉 $g$가 $c_\rho$를 **위에서 아래로**(from above) 많아야 한 번 지나는 경우”이고, 내부 근이 국소 최소가 되려면 $g$가 $c_\rho$를 **from above** 지나야 한다($C'$ 음→양)고 명시 | 표·수치·매크로 불변, Tectonic 18쪽 재빌드, 수치 감사 PASS |
| N-02 | `kkt_solve`가 `Params.check()`가 허용하는 $c_\rho=0$·고 $\varepsilon$ 끝점에서 실행가능 경계해($x=1$, $K(\rho)=m$)를 후보에서 빠뜨려, 기준에서 corner0(비용 0.01215)을 반환했으나 실제 최적은 경계 $\rho_{\max}\approx0.7614$, $x=1$, 비용 $0$ | `src/theory.py`: `kkt_feasible_boundary()` 추가($K(1)<m\le K(0)$일 때 $K(\rho_{\max})=m$을 이분법으로 구함). `kkt_solve`의 후보 목록에 $\rho_{\max}$를 포함하고, $x=1$ 경계에서는 $x=1$, $\tau=+\infty$, FPR $=0$, 비용 $=c_\rho\rho_{\max}$, 상태 `"boundary"`로 반환. `kkt_foc_lhs`는 $x=1$에서 극한 $g=0$을 반환하고, 부등식 스캔 격자를 실행가능 구간 $[0,\rho_{\text{hi}}]$ 전체로 매핑해 $c_\rho$가 아주 작을 때의 경계 직전 내부 FOC 근도 찾음. `latex/main.tex` 명제 6·부록의 후보 목록에도 실행가능 경계 $\rho_{\max}$를 명시 | 신규 테스트 `test_kkt_feasibility_boundary_x1` 추가, `verify_theory` `kkt_corners` 검사 12→18($g$의 $x=1$ 극한 포함), 무작위 허용 파라미터 400세트에서 격자 최적보다 비싼 해 0건. **120개 조건의 수치·이론 값은 불변**(Round 1 병합 JSON `0eade461…9824d1`와 페이로드 완전 동일, 코드 해시만 변경). `--force` 2회 재실행, 병합 JSON 바이트 동일, 새 SHA-256 `189d122d3e12cca9da00317d372a6a740f79bf3b8acd6e87e0e142a3b52af82e` |
| N-03 | `knowledge/RESEARCH_INDEX.json` S15 `method`의 옛 `1118 checks` 표기와 `open_gaps`의 옛 감사 문구 | `method`를 `1129+ checks`(재감사 뒤 실제 1135검사)로, `key_numbers`·`validation`·`limitations`·`open_gaps`를 Round 2 완료 상태(9.2/10, 치명 0·중대 0, 공개 가능; 인간 전문가 심사는 미수행)로 갱신 | 지식 색인 JSON 유효, `platform/audit_repo.py` PASS |

### 6.1 수정 후 게이트 재검증 (2026-12-19)

| 항목 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **50 passed** |
| 이론 검증 | `python3 src/verify_theory.py` | 11/11 groups PASS, **1135 checks**, all_passed=True (`kkt_corners` 18) |
| 전수 재실행·결정성 | `python3 src/experiments.py --force --workers 4` ×2 → `--merge` | 120조건 재실행 2회, 병합 JSON 바이트 동일, SHA-256 `189d122d3e12cca9da00317d372a6a740f79bf3b8acd6e87e0e142a3b52af82e`; 120조건 페이로드는 수정 전과 동일 |
| part 출처 | `python3 src/experiments.py --check` | PASS (0 problems) |
| 서지 검증 | `python3 src/verify_bib.py` | PASS, 25 entries, matched 25, cited 25, errors 0 |
| PDF 빌드 | Tectonic 0.17.0, `-X compile main.tex` | 18 pages, 경고 0건, `??` 0개 |
| 수치 감사 | `python3 src/check_numbers.py --json` | PASS (0 mismatches): 115 macros, 18 formula claims, 9 gates, 9 regenerated tables, 18-page PDF, bib live PASS, part provenance 0 |
| 그림 | `python3 src/make_figures.py` | 6종 재생성, 수정 전과 12개 PNG 모두 바이트 동일 |
| 패키지 ZIP | `python3 src/build_package.py` | 재빌드, `zipfile.testzip()` clean, 폴더와 바이트 일치(Round 2 보고서 포함) |

### 6.2 남은 미수행 항목

- N-01~N-03 수정분에 대한 추가 재감사는 수행하지 않았다(재감사 보고서 자체가 공개를 막는 중대 결함은 없다고 판정하고, 경미 3건 정리는 공개 전 권고 사항으로 두었다).
- **인간 동료심사는 수행하지 않았다.**
- 실제 LLM·현장 데이터 실험과 키 없는 봉인 해시의 한계는 4절과 같다.
