# Study 18 독립검증 지적사항 조치 내역 (audit_response.md)

- **대상**: `TH-Lab/studies/2026-12-multi-agent-cascading-failure-circuit-breakers/` (Study 18 — 에이전트 무리의 서킷브레이커)
- **대응 보고서**: `independent_verification_report.md` (1차 제3자 적대적 독립검증, 2026-12-19; 7.5/10, 중대 5건 M-1~M-5·경미 15건 m-1~m-15 / Round 2 2차 독립 재감사, 2026-12-19; 9.0/10, 치명 0·중대 0·미해소 0·신규 경미 5건 R2-n1~R2-n5)
- **조치 일자**: 2026-12-19(1차 수정), 2026-12-20(R2-n1~R2-n5 마감 및 정적 사이트 반영)
- **경계**: 1차 수정 단계에서는 커밋·푸시·`docs/` 수정을 하지 않았다. **2차 독립 재감사는 별도 독립검증 에이전트가 수행했고(9.0/10, 공개 가능), 이 문서는 그 결과와 2차 신규 경미 5건(R2-n1~R2-n5)의 조치 내역을 기록한다. R2-n1~R2-n5 수정분에 대한 3차 재감사와 인간 동료심사는 수행하지 않았다.** `docs/` 반영·커밋·푸시는 2026-12-20에 별도 단계로 수행했다.

## 0. 요약

| 구분 | 건수 | 상태 |
|---|---|---|
| 중대 결함 M-1~M-5 | 5 | **전건 수정** |
| 경미 결함 m-1~m-15 | 15 | **전건 수정** |
| 부수 보완(관찰 사항·검증 강화·문서 정합) | — | 반영 |
| Round 2 독립 재감사 종합 | 9.0/10 (치명 0·중대 0·미해소 0, 공개 가능) | 별도 독립검증 에이전트(2차)가 수행 |
| Round 2 신규 경미 R2-n1~R2-n5 | 5 | **전건 마감**(2026-12-20) |

## 1. 중대 결함 (M-1~M-5)

### M-1 · 거짓 도함수 항등식 (명제 1 증명, Lemma 1)
- **지적**: `main.tex` 명제 1 증명과 Lemma 1의 $G'(x)=\alpha u x^\alpha/(1-u x^\alpha)=(\alpha+1)ux^\alpha-1$은 거짓. 결론 $|G'|<1\iff x<x^\star$은 참.
- **조치**:
  - 명제 1 증명: $G'(x)=\alpha u x^\alpha/(1-u x^\alpha)>0$ (고정점에서 $1-u x^\alpha=\rho/x>0$), $G'(x)<1\iff ux^\alpha<1/(\alpha+1)\iff x<x^\star$, 따라서 $|G'|<1\iff x<x^\star$로 교정.
  - Lemma 1과 그 증명: 잘못된 둘째 등호 `=(\alpha+1)ux^\alpha-1`과 "다시 대입" 문장을 삭제하고 $G'(x)=\alpha u x^\alpha/(1-u x^\alpha)$의 양수성과 $G'<1$ 동치를 직접 유도하도록 재작성.
  - 검증 강화: `src/verify_theory.py`의 `fold_fixed_point`가 고정점에서 인쇄된 $G'$ 식과 $G$의 중심차분 도함수를 비교하고 $G'>0$, $|G'|<1\iff x<x^\star$를 확인하도록 추가. `src/formula_claims.py`에 `lem:deriv` 주장(인쇄식↔수치 미분) 추가. `tests/test_circuit.py`에 접힘·안정/불안정 근에서의 $G'$ 성질 단언 추가.
- **변경 파일**: `latex/main.tex`, `src/verify_theory.py`, `src/formula_claims.py`, `tests/test_circuit.py`

### M-2 · $\rho=0.80$ 스위프에 기준 $\rho=0.60$의 $r_c=1.646$ 오귀속
- **지적**: `main.tex` 684행과 `tab_fold_r` 캡션이 $\rho=0.80$ 교차점을 $r_c=\CasRCRho=1.646$으로 인쇄(실제는 $r_c(0.80)=0.9259$).
- **조치**:
  - `src/build_tables.py`에 `rc_rho08 = th.r_critical(P.with_(rho=0.80))` 유도값과 새 매크로 `\CasRCRhoEight`(0.9259) 신설. 기준 $\rho=0.60$의 `\CasRCRho`(1.646)는 기준 문단에서만 유지.
  - 본문 결과 문단을 "$r_c=\CasRCRhoEight$"로 교체.
  - `tab_fold_r` 캡션을 "임계가 $\rho=0.80$을 $r_c(0.80)=\CasRCRhoEight$에서 가로지르므로 $r=0.90$까지는 과부하 저부하 가지($r=0.90$에서 $x=1.0972$)이고 격자점 $r=1.00$에서 폭주한다"로 교정.
- **변경 파일**: `src/build_tables.py`(생성 `latex/macros.tex`, `latex/tables/tab_fold_r.tex`), `latex/main.tex`

### M-3 · 임계 오차 비 자리에 피크 비(0.6347) 오귀속
- **지적**: "the critical drift is 0.2471 against 0.4280, a ratio of \CasDriftRatio(0.6347)" — 0.6347은 피크 비율 0.4215/0.6641이고, 임계 오차 비는 0.2471/0.4280=0.5774($=1/\sqrt{3}$).
- **조치**:
  - `drift_crit_ratio = pv["drift_crit_fixed"]/pv["drift_crit_fresh"]` 유도값과 새 매크로 `\CasDriftCritRatio`(0.5774) 신설.
  - 본문을 "고정 오차 비율 $\CasDephFix$ 대 $\CasDephFresh$는 $\CasDriftRatio$; 임계 오차 $\CasDriftCritFix$ 대 $\CasDriftCritFresh$는 $\CasDriftCritRatio$($k=\CasWave$에서 $1/\sqrt{k}$)"로 재작성. `\CasDriftRatio`는 피크 비율 문맥에만 사용.
- **변경 파일**: `src/build_tables.py`(생성 `latex/macros.tex`), `latex/main.tex`

### M-4 · Table 2 신선 지터 공식의 $\sqrt{k}$ 누락 및 $N$ 대 비율 단위 불일치
- **지적**: `tab_thresholds.tex` 2행(생성원 `build_tables.py`)의 fresh jitter 공식이 고정 오차와 같은 $N\,\mathrm{erf}(1/(2\sqrt2\,ks))$이고, 값 열은 비율 0.6641인데 공식에는 $N$이 붙어 차원 불일치.
- **조치**:
  - fixed 행 공식에서 $N$ 제거: $\mathrm{erf}\!\left(\frac{1}{2\sqrt2\,k s}\right)$.
  - fresh 행 공식을 $\mathrm{erf}\!\left(\frac{1}{2\sqrt{2k}\,s}\right)$로 교정($\sqrt{k}$ 복원, $N$ 제거). 두 값 열은 비율 매크로 `\CasDephFix`·`\CasDephFresh` 그대로.
- **변경 파일**: `src/build_tables.py`(생성 `latex/tables/tab_thresholds.tex`)

### M-5 · 명제 1(iv) $u_c(\rho)$ 정의역 조건 누락
- **지적**: $u_c(\rho)=\alpha^\alpha/((\alpha+1)^{\alpha+1}\rho^\alpha)$와 $r_c=u_c/q_0$가 전제 $r>1/(\alpha+1)$만으로 서술됨. 반례 $q_0=1,\alpha=2,\rho=0.90,r=0.5$에서 식은 $r_c=0.1829$를 주지만 실제 임계는 포화 경계값 $r_c=1-\rho/x_q=0.10$.
- **조치**:
  - 명제 1(iv)에 "provided the fold at $u_c$ is unsaturated, $\rho(\alpha+1)/\alpha<q_0^{-1/\alpha}$; otherwise the maximum of $F$ on $(0,x_q]$ is at the saturation boundary and the critical retry probability is $r_c=1-\rho/x_q$ (with $u_c=r_cq_0$)"와 기준 모수($\alpha=2$, $q_0=\CasQZero$)에서 모든 $\rho\le1$에 성립한다는 문장 추가.
  - 증명의 Part (iv)에 접힘 위치 $x^\star(u_c)=\rho(\alpha+1)/\alpha$와 포화 경계 분기 유도 추가.
  - `src/theory.py`: `ucrit_unsaturated(P, rho)` 신설, `r_critical`을 전 정의역(비포화 공식 또는 포화 경계 $1-\rho/x_q$)으로 교정.
  - `src/verify_theory.py`: tricritical·$u_{\min}$ 보조 모수를 재모수화와 함께, 포화 경계 경우($q_0=1$ 등 3개)에서 $r_c=1-\rho/x_q$, $r_c$에서 $\rho_{\rm thr}=\rho$, 그 아래 안전·위 폭주를 독립 경로로 검증 추가.
  - `src/formula_claims.py`: `eq:ucritboundary` 주장($r_c=1-\rho/x_q$) 추가. `tests/test_circuit.py`: 반례 $q_0=1,\alpha=2,\rho=0.90$에서 $r_c=0.10$과 경계·안정성 단언 추가.
- **변경 파일**: `latex/main.tex`, `src/theory.py`, `src/verify_theory.py`, `src/formula_claims.py`, `tests/test_circuit.py`

## 2. 경미 결함 (m-1~m-15)

| ID | 지적 | 조치 | 변경 파일 |
|---|---|---|---|
| m-1 | `(\\emph{random placement})` 이중 백슬래시 | `(\emph{random placement})`로 수정 | `latex/main.tex` |
| m-2 | "Two-envidence CPU verification" 오타 | "Two-environment CPU verification" | `latex/main.tex` |
| m-3 | 국소 CLT 유효범위 없음("for $J\ge1$") | 명제 2(iii)에 "for large $n$ (within $3\%$ for $n\ge6$ and $J\ge4$, but poor for $n\le2$)" 명시; 결과 문단에 $n=3$에서 $7$–$9\%$($J\ge2$)·$23\%$($J=1$) 과대 서술; `tab_res_unif` 캡션에 동일 주석 | `latex/main.tex`, `src/build_tables.py` |
| m-4 | "twice as good at cycle $k$" | "$\sqrt{k}$ times more tolerant of drift at cycle $k$ (twice as tolerant at $k=4$)"로 수정; 국문 요약도 $\sqrt{k}$배로 정정 | `latex/main.tex`, `manuscript_kr.md` |
| m-5 | "subcritical 1–2%" | 실측 최대 5.3%(b_perc_kappa_03, $\lambda=0.9$)에 맞춰 "about 1–2% away from the threshold, up to 5.3% near it"로 수정. 새 매크로 `\CasSubcritMax`(5.3)로 결과 JSON에서 생성 | `latex/main.tex`, `src/build_tables.py`, `README.md`, `README.ko.md`, `RESEARCH_INDEX.json` |
| m-6 | `fig1_fold.png` 미갱신 | `make_figures.py` 재실행(2회 바이트 동일 확인), `figures/`·`latex/figures/` 동기화, PDF 재컴파일. `check_numbers.py` 재생성 검사에 그림 4종 포함(저장본과 바이트 불일치 시 FAIL) | `figures/fig1_fold.png`, `latex/figures/fig1_fold.png`, `src/check_numbers.py`, `latex/main.pdf` |
| m-7 | RESEARCH_INDEX S18 수치(155 macros, cap 2 load 1.0800) | 실제 생성값에 맞춰 매크로 수 158·cap 2 at $\rho=0.89$ stable load 1.1089로 정정하고 검증 수·수식 주장 수·SHA-256도 갱신 | `knowledge/RESEARCH_INDEX.json` |
| m-8 | 공허 단언·죽은 hasattr 분기 | `assert fold_load_capped(2,P)==pytest.approx(fold_load_capped(2,P))`를 실제 기대식 $(\alpha-1)/\alpha[1/(u(\alpha-1))]^{1/\alpha}$ 비교로 교체; `hasattr(Qr,"rho_sat")` 분기를 `(1-Qr.r)*x_q`로 정리 | `tests/test_circuit.py` |
| m-9 | tricritical $r\le1$ 클램프 건너뜀, `if False`, $u_{\min}$ $\alpha=0.5$ 누락 | $q_0=u_{\rm tc}/0.8$, $r=0.8$ 재모수화로 $\alpha\in\{0.5,1,2,3\}$ 전부 실행, $u_{\min}$도 동일 재모수화, 실행 조건 단언 추가; `verify_theory.py`·`build_tables.py`의 `if False` 제거 | `src/verify_theory.py`, `src/build_tables.py` |
| m-10 | 명제 3(iii) 스텁 희석 논증 누락 | 보호 노드 제거 후 미보호 스텁이 다른 미보호 노드에 닿을 확률 $a=\sum_{k<k_0}kp_k/\kappa=P(K\le k_0-2)$와 조건부 초과 차수의 기대가 상쇄됨을 증명에 명시 | `latex/main.tex` |
| m-11 | Lemma 2 증명 대수 서술 엉킴 | $y=ux^2$ 대입 즉시 $1+y+y^2-2y-4y^2=1-y-3y^2=0$이 됨을 한 줄로 교정 | `latex/main.tex` |
| m-12 | $\alpha$ 표기 충돌(혼잡 지수 vs 오작동률) | 명제 4 오작동률을 $\alpha_F(k)$로 개명(명제·증명·프런티어·그림 4 캡션·표 2·표 tab_breaker·formula claim·theory.py 주석·README 표기 일괄) | `latex/main.tex`, `src/build_tables.py`, `src/formula_claims.py`, `src/theory.py`, `src/make_figures.py`, `README.md` |
| m-13 | "$k_0^\star+1$, one degree lower" 모호 | "one step further, at $k_0^\star+1$ (protecting fewer nodes, coverage $\CasThetaTgtNext$)"로 수정, 새 매크로 `\CasThetaTgtNext`(0.2560) 사용; 결과 문단의 "$k_0^\star+1=\CasKzeroNext>1$" 문법 오류도 "($k_0^\star+1$에서 분기 인자 $\CasKzeroNext>1$)"로 교정 | `latex/main.tex`, `src/build_tables.py` |
| m-14 | Table 2 중복 행("fold load, unsaturated") | 위 "fold load $\rho_c$" 행과 식·매크로가 같은 중복 행을 삭제 | `src/build_tables.py`(생성 `latex/tables/tab_thresholds.tex`) |
| m-15 | AUDIT_CHECKLIST "killer threshold" 오타·체크박스 부정확 | "trip threshold"로 수정; 그림 재생성·수치·SHA·독립검증 상태(1차 완료, 2차 재감사 미수행)를 실측에 맞게 갱신 | `AUDIT_CHECKLIST.md` |

## 3. 부수 보완

- **관찰 사항 반영**: 명제 1(v) 아래 Remark에 $\rho_{\rm sat}<\rho<\rho_c$ 구간의 포화 가지 공존(쌍안정)과 잡음에 의한 조기 전이 가능성을 한 문장 추가.
- **검증·수식 주장 강화**: ① 고정점 도함수 수치 검증(M-1), ② 포화 경계 $r_c$(M-5), ③ `lem:deriv`·`eq:ucritboundary` 수식 주장 추가로 수식 주장 26→28개, ④ 그림 재생성 검사를 수치 감사에 추가, ⑤ `theory.py`의 `r_critical`을 전 정의역으로 교정(코드 해시 변경 → 실험 전건 재실행·재병합).
- **상태 문구 정합**: 1차 독립검증이 완료되고 지적 결함을 전건 수정했으므로, 초록·서론·한계·README·국문 요약·INDEX가 "제3자 독립검증 미수행"으로 남아 있던 부분을 "1차 독립검증 완료(지적 전건 수정), 수정본의 2차 독립 재감사·동료심사·실배포 실험은 미수행"으로 갱신. **2차 재감사를 통과했다는 서술은 어디에도 없다.**
- **저장소 규칙 6(절대경로 0건)**: 독립검증 보고서(`independent_verification_report.md`) 안의 작업공간 절대경로 표기 6곳을 `<workspace>`로 중립 치환(내용·수치·판정은 변경 없음). 이 조치는 `platform/audit_repo.py`의 개인정보·내부경로 스캔을 통과하기 위한 것이며, 아래 5절에 기록했다.
- **패키지**: `build_package.py`의 포함 목록에 `audit_response.md`를 추가해 ZIP에 포함.

## 4. 변경 파일 목록

- 원고·생성물: `latex/main.tex`, `latex/macros.tex`(생성), `latex/tables/tab_thresholds.tex`·`tab_fold_r.tex`·`tab_res_unif.tex`·`tab_breaker.tex`·`tab_perc_theta.tex`(생성), `latex/main.pdf`, `figures/fig1_fold.png`, `latex/figures/fig1_fold.png`
- 코드: `src/theory.py`, `src/build_tables.py`, `src/verify_theory.py`, `src/formula_claims.py`, `src/check_numbers.py`, `src/make_figures.py`, `src/build_package.py`
- 테스트: `tests/test_circuit.py`
- 결과: `results/cascade_results.json` 및 `results/parts/*.json`(코드 해시 갱신, 측정값 동일), `results/theory_verification.json`, `results/macro_claims.json`, `results/bib_verification.json`
- 문서: `README.md`, `README.ko.md`, `manuscript_kr.md`, `AUDIT_CHECKLIST.md`, `audit_response.md`(신규), `independent_verification_report.md`(절대경로 표기만 중립화)
- 플랫폼 지식: `knowledge/RESEARCH_INDEX.json`(S18 항목), `knowledge/LESSONS_LEARNED.md`(교훈 L-113·L-116·L-118 확장, L-120~L-126 신규)
- 패키지: `multi_agent_cascade_package.zip`
- 손대지 않은 것: `docs/`(수정 없음), git 이력(커밋·푸시 없음)

## 5. 재빌드·품질 게이트 실측 결과

| 게이트 | 결과 |
|---|---|
| `python3 src/build_tables.py` | 158 macros, 18 tables 생성 (재실행 시 바이트 동일) |
| `python3 src/make_figures.py` | 그림 4종 재생성, 2회 재실행 SHA-256 동일, `figures/`·`latex/figures/` 바이트 동일 |
| `tectonic -X compile latex/main.tex` | exit 0, **경고 0**, Overfull 0, Underfull 0, 미정의 참조 0, BibTeX 경고 0, **21쪽**; `.log`/`.blg`/`.aux`/`.bbl`/`.out` 정리 |
| `python3 src/experiments.py --force --workers 4` (2회) + `--merge` | 167 conditions, 2회 모두 병합 JSON SHA-256 `388c08f22d5bb225592c37dfbdc957f727d121f920873ca3ae3228166ca29975`, `cmp` 바이트 동일; `--check` PASS (0 problems) |
| `python3 -m pytest -q tests` | **40 passed** |
| `python3 src/verify_theory.py` | 13/13 groups PASS, **1572 checks**, 최대 잔차 `2.04e-07`(구적법), Monte-Carlo 0.0139×100 SE |
| `python3 src/verify_bib.py` (라이브) | PASS, 25 entries(arXiv 13, DOI 12), 25 matched, 25 cited, 미인용 0 |
| `python3 src/check_numbers.py --json` | **PASS (0 mismatches)**: 매크로 158, 표 18, 수식 주장 28, PDF 21쪽, 미사용/미정의/PDF 누락/control-word+digit/prose 불일치/재생성 불일치/출처 문제 모두 0, 미래 참고문헌 게이트 PASS |
| `python3 src/build_package.py` | ZIP 재빌드, `testzip()` None, 정렬·단일 접두폴더·폴더와 바이트 일치 |
| `python3 platform/audit_repo.py` | **PASS** (전 연구 테스트·INDEX 스키마·사이트 검증·개인정보/경로 스캔) |
| 문서 100% 일치 | `manuscript_kr.md` 상태 줄·본문, `README.md`, `README.ko.md`, `RESEARCH_INDEX.json` S18: 매크로 158, 표 18, 그림 4, 수식 주장 28, 검사 1572, 조건 167(80/87), 시드 30, 테스트 40, 참고문헌 25(13/12), PDF 21쪽, SHA-256 `388c08f2…ca29975` |

## 6. 이전 감사 대비 변동

| 항목 | 이전 | 현재 | 사유 |
|---|---|---|---|
| 매크로 수 | 154 | 158 | `\CasRCRhoEight`, `\CasDriftCritRatio`, `\CasThetaTgtNext`, `\CasSubcritMax` 신설 |
| 수식 주장 | 26 | 28 | `eq:ucritboundary`, `lem:deriv` 추가 |
| 이론 검증 검사 수 | 1522 | 1572 | 고정점 도함수 검증(+37), tricritical·$u_{\min}$ 전 $\alpha$ 실행 및 포화 경계 검증(+13) |
| 병합 JSON SHA-256 | `afc446148db58b5608e2e4eb2a0fbab5dbf3bf09e8e29701c080d6a27c2389fa` | `388c08f22d5bb225592c37dfbdc957f727d121f920873ca3ae3228166ca29975` | `theory.py`의 `r_critical` 교정으로 코드 해시가 바뀜(측정값은 동일, 2회 재실행 바이트 동일) |
| `fig1_fold.png` | 구 $r=0.80$ 스위프 마커 | 현행 $r=0.78$ 포함 마커 | `make_figures.py` 재생성 |

## 7. 남은 사항

- **R2-n1~R2-n5 수정분에 대한 3차 독립 재감사**: 미수행(별도 독립검증 에이전트의 몫).
- 인간 동료심사, 실제 다중 에이전트 배포 실험: 미수행(범위 밖).
- `docs/` 반영·커밋·푸시·배포: 2026-12-20 완료(정적 사이트 상세 페이지·허브 카드·사이트맵·자산 반영, `docs/validate_site.py --strict`·`platform/audit_repo.py` PASS).

## 8. Round 2 재감사(9.0/10) 및 신규 경미 5건(R2-n1~R2-n5) 조치 (2026-12-20)

별도 독립검증 에이전트의 2차 재감사(`independent_verification_report.md` Round 2, 2026-12-19)는 1차의 중대 5건·경미 15건 전건 해소를 확인하고 **9.0/10(치명 0·중대 0·미해소 0, 공개 가능)** 을 판정하며 신규 경미 5건(R2-n1~R2-n5)을 지적했다. 5건 모두 문구·표기·메타·개인정보 정리 사항으로 학술적 결론·수치·재현성에 영향은 없으며, 다음처럼 전건 마감했다.

| ID | 위치 | 지적 | 조치 | 변경 파일 |
|---|---|---|---|---|
| **R2-n1** | `latex/main.tex` 명제 2 증명 | 신선 지터 문구 "offsets $k^{-1}\sum_j\epsilon_j$ have variance $k s^2$"가 정규화($s^2/k$)와 분산이 불일치(인쇄 공식 $\mathrm{erf}(1/(2\sqrt{2k}\,s))$의 올바른 오프셋은 $\sum_{j\le k}\epsilon_j$) | "the offsets $\sum_{j\le k}\epsilon_j$ have variance $k s^2$"로 교정 | `latex/main.tex` |
| **R2-n2** | `manuscript_kr.md:63`, `knowledge/RESEARCH_INDEX.json` S18 `method`·`key_numbers` | 오작동률 기호 $\alpha$ 잔여(혼잡 지수 $\alpha$와 혼동) | $d\beta/d\alpha_F=-\Lambda(k)$, `alpha_F = 0.2642`로 통일 | `manuscript_kr.md`, `knowledge/RESEARCH_INDEX.json` |
| **R2-n3** | `knowledge/RESEARCH_INDEX.json` S18 `method` 끝 | "Author-side verification only: no third-party independent verification, …" 구문이 1차 검증 완료·전건 수정 기록과 모순 | "1차 제3자 독립검증 완료·전건 수정 + 2차 독립 재감사 9.0/10(치명 0·중대 0·미해소 0)·R2-n1~R2-n5 마감, 3차 재감사·동료심사·실배포 실험 미수행"으로 교체; `validation`·`limitations`·`open_gaps`도 2차 재감사 반영 | `knowledge/RESEARCH_INDEX.json` |
| **R2-n4** | `latex/main.tex` 결과 문단, `src/build_tables.py`(`tab_res_unif` 캡션) | "$7$--$9\%$ at $n=3$, $J\ge2$"가 표 실측(+6.4~+8.8%)보다 약간 과대 | "$6$--$9\%$"로 정정(표 재생성·PDF 재컴파일) | `latex/main.tex`, `src/build_tables.py`(생성 `latex/tables/tab_res_unif.tex`), `latex/main.pdf` |
| **R2-n5** | `independent_verification_report.md` 1차 섹션 119행 | 개인정보 스캔 목록에 사용자 실명 문자열이 검증 토큰으로 1건 인쇄 | `<REDACTED_NAME>` 중립 토큰으로 치환; Study 18 폴더·`docs/` 전체 개인정보·절대경로 0건 재확인 | `independent_verification_report.md` |

### 8.1 부수 문서 갱신(같은 날, R2 마감과 함께)

- `README.md`, `README.ko.md`, `manuscript_kr.md`, `AUDIT_CHECKLIST.md`, `latex/main.tex`(초록·서론·한계 문단): "1차 7.5/10(지적 전건 수정) → 2차 독립 재감사 9.0/10(치명 0·중대 0·미해소 0, 공개 가능), 신규 경미 5건 R2-n1~R2-n5 마감 / **3차 재감사·인간 동료심사·실제 다중 에이전트 배포 실험 미수행**"을 반영.
- `docs/papers/multi-agent-cascading-failure-circuit-breakers.html`, `docs/index.html`, `docs/sitemap.xml`, `docs/validate_site.py`, `docs/assets/`: Study 18 상세 페이지·허브 카드·사이트맵·PDF/ZIP/그림 자산 반영(2026-12-20).

### 8.2 Round 2 마감 후 재빌드·품질 게이트 실측(2026-12-20)

| 게이트 | 결과 |
|---|---|
| `python3 src/build_tables.py` | 158 macros, 18 tables 생성(재실행 시 바이트 동일; `tab_res_unif` 캡션 `6–9%` 반영) |
| `python3 src/make_figures.py` | 그림 4종 재생성, `figures/`·`latex/figures/` 바이트 동일 |
| `tectonic -X compile latex/main.tex` | exit 0, **경고 0**, **21쪽** |
| `python3 -m pytest -q tests` | **40 passed** |
| `python3 src/verify_theory.py` | 13/13 groups PASS, **1572 checks**, 최대 잔차 `2.04e-07` |
| `python3 src/verify_bib.py` (라이브) | PASS, 25 entries(arXiv 13, DOI 12), 25 matched, 25 cited (`main.tex` 해시 갱신 반영) |
| `python3 src/check_numbers.py --json` | **PASS (0 mismatches)**: 매크로 158, 표 18, 수식 주장 28, PDF 21쪽, 미사용/미정의/PDF 누락/문구 수 불일치/재생성 불일치/출처 문제 모두 0 |
| `python3 src/build_package.py` | ZIP 재빌드, `testzip()` None, 폴더와 바이트 일치 |
| `python3 docs/validate_site.py --strict` | 0오류·0경고 |
| `python3 platform/audit_repo.py` | **PASS** |
