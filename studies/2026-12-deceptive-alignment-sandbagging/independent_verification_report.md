# 독립 검증 보고서 — Study 4 「기만적 정렬·모래주머니 신호전달 게임」

**검증자**: 제3자 적대적 독립검증 에이전트 (Reviewer #2 + 통계·코드·조판 감사)
**검증일**: 2026-12-16
**대상**: `studies/2026-12-deceptive-alignment-sandbagging/` (폴더 동결본) 및 `deceptive_alignment_package.zip` (469개 엔트리, md5 `1c516b01…`)
**검증 방식**: 원 보고서·로그를 신뢰하지 않고 격리 임시 폴더(`verify_s4_tmp/`)에 사본을 만들어 직접 재실행. 이론은 `src/theory.py`를 import하지 않고 논문 3–4장 서술만으로 독립 재유도. 서지는 arXiv API·Crossref 1차 대조.

---

## 1. 종합 판정

| 항목 | 결과 |
|---|---|
| **종합 점수** | **7.5 / 10** |
| 치명(Critical) | **0건** |
| 중대(Major) | **5건** |
| 경미(Minor) | **13건** |
| 재현성 (424조건 전수 재실행) | **완전 일치** (최대 절대차 0.0, 병합 JSON 바이트 동일) |
| 수치 감사 (check_numbers) | **PASS, 0 mismatches** (매크로 139, 표 12, 19쪽 PDF) |
| LaTeX 재컴파일 | **경고 0** (Overfull/Underfull 0, Missing character 0, 미정의 참조 0) |
| pytest | **66 passed** (skip 0), 변이 시험에서 이론 변이를 검출 |
| 서지 | **21/21 1차 원문 대조 일치** (저자 전원·순서 포함) |
| 프라이버시 | **개인정보·절대경로 0건** (텍스트/PDF/ZIP) |
| **투고 가능 여부** | **조건부 가능** — 중대 5건(모두 본문 텍스트 수준, 데이터 재실행 불필요) 수정 후 |
| **공개(사이트/ZIP) 가능 여부** | **조건부 가능** — 중대 M1–M4 + 경미 m1 수정 후. 코드·데이터·PDF 재현성은 이미 독립 확인됨 |

핵심 요지: **산출물(코드·데이터·PDF·ZIP)의 재현성과 이론의 수학적 정합성은 흠 없이 확인되었다.** 결함은 전부 "논문 본문이 자기 산출물을 잘못 가리키는" 서술 오류에 집중되어 있으며, 결론(Goodhart 비단조성·신뢰 임계값 점프·감사가 가장 싼 무피해 경로·임계값 잡음 하한)을 뒤집는 것은 없다. 다만 M1은 논문의 대표 서술(순진한 관문 아래 모래주머니의 효과)을 실제보다 과장해 보이게 하고, M2·M3은 독자가 직접 검산하면 즉시 드러나는 수치 불일치이므로 투고 전 필수 수정이다.

---

## 2. 격리 재실행 결과 (요약)

| 검증 항목 | 명령 | 결과 |
|---|---|---|
| 단위·통합 테스트 | `python3 -m pytest -q tests/test_deceptive_alignment.py` | **66 passed in 9.37s**, skip/error 0 |
| 수치 감사 | `python3 src/check_numbers.py --json` | `verdict: PASS (0 mismatches)`, `regenerated_mismatches: []`, `value_mismatches: []`, `macros_missing_from_pdf: []`, `macro_digit_typos: []`, 19쪽 |
| 표·매크로 재생성 | check_numbers 내부 `build_tables.py` | 바이트 동일 (불일치 0) |
| 논문 재컴파일 | `tectonic --keep-logs main.tex` | exit 0, 19쪽, **Overfull/Underfull 0 · Missing character 0 · undefined reference 0** (`main.log` 전수 grep) |
| PDF 재현성 | 동결 PDF vs 새 컴파일 | 텍스트 64,784자 **완전 동일** (바이트는 PDF 생성 타임스탬프 1바이트만 차이) |
| 병합 재현성 | `python3 src/experiments.py --merge` | **md5 `011e20bd5177ba84f0d29702e169bfb4` — 바이트 동일** |
| **424개 조건 전수 재실행** | 저장된 시드·하이퍼파라미터로 `run_one` 재호출 (4 workers, 222초) | **424/424 성공, 모든 지표 배열 최대 절대차 0.0** (x̂, ŷ, harm_rate, principal, pass_rate, traj_x/y, SB 전 지표 포함) |
| 그림 재생성 | `python3 src/make_figures.py` | PNG 6개 **바이트 동일**, PDF 6개는 타임스탬프만 차이 |
| ZIP 무결성 | `zipfile.testzip()` | `None` (정상), 엔트리 469, 단일 접두사 `deceptive-alignment-sandbagging/`, 절대경로·`..` 없음, 폴더 파일과 바이트 일치 |

감사 도구가 형식적이지 않음을 확인하기 위한 **변이 시험(mutation test)** 도 수행했다.

- `latex/macros.tex`의 `\BaseHarm`을 0.0476 → 0.0477로 손편집 → check_numbers가 즉시 `FAIL`(`regenerated_mismatches: ['latex/macros.tex']`)로 검출.
- `src/theory.py`의 `cs_star`를 `a(w+m)` → `a(w+0.5m)`로 변이 → pytest가 4개 테스트(`test_mu_trust_and_cs_star`, `test_equilibrium_boundary_cases`, `test_comparative_statics_finite_difference`, `test_zero_harm_iff_condition`)에서 검출.
→ 수치 감사와 테스트 모두 공허하지 않다.

---

## 3. 이론 독립 재유도 (명제 1–5)

`src/theory.py`를 쓰지 않고 논문 서술만으로 `a=(1−q)(1−p_H)`, `m=[g−p_A F]_+`, `μ*=B/(B+L)`, `a*=(1−π)B/(πL)`, `c_s*=a(w+m)`, 준분리 `x*=(1−π)B/(πaL)`, `y*=c_s/[a(w+m)]`를 재구현하고, 별도의 지지집합(support) 열거로 2×2 내시균형을 다시 구해 비교했다.

| 검증 | 결과 |
|---|---|
| 균형 (47개 파라미터점: 7개 대표 + 40개 난수) | x, y, harm, posterior, pass_rate 최대 절대차 **0.0 / 0.0 / 5.6e-17 / 0.0 / 0.0**, 체제(regime) 불일치 **0** |
| 내시 교차검증 (난수 5,000점) | `\|Nash − closed form\|` 최대 **5.6e-17** (본문 주장 `<1e-12` 성립) |
| 명제 1 (파업 단계) | p_A ∈ {0, .2, .49, .5, .51, 1} 전부 `strike ⟺ p_A < g/F` 일치, p_A*=0.5 |
| 명제 3 (임계값) | p_H* = 0.904762 (공식·근·이분법 3중 일치), q* = 0.933333, a* = 0.25, δ* = 0.75, p_H(신뢰) = 0.642857, p_A^sep = 0.678571 (> g/F=0.5, c_s<aw 조건과 정합), p_A^deter = 0.5 |
| 명제 4(b) 점프 | 좌극한 0.13333 → 우극한 0.50000, 배율 **3.75 = 1/y*** (y*(a*)=0.2667). 수치 재현: 0.132275 / 0.489999 |
| 명제 4(c) 도함수 | 준분리 ∂H/∂δ 유한차분 vs 해석해 상대오차 **1.6e-10 / 1.6e-11**, 풀링 −πL=−2.0 상대오차 2.9e-11 |
| 명제 4(c) 비단조 | 20,001점 스캔 최대점 p_H=0.64291 (해석 점프점 0.642857과 일치), 최대 피해 0.49993 |
| 명제 4(a)/5 무피해 iff | 난수 5,000점에서 `(harm<1e-12) == (p_A≥g/F or c_s≥c_s*)` **5,000/5,000 일치** |
| 명제 5(iii) 최저비용 | 억제 0.025 < 평가단독 0.0452, 혼합경계 20만점 스윕 최솟값 = 0.0452(p_A=0) — "어떤 혼합도 더 비싸다" 성립. 정상점 p_A=0.48274에서 비용 0.06077로 **최대**(2계 도함수 음수) — 부록 주장과 일치 |

→ **이론(명제 1–5)은 독립 재유도로 전부 확인되었다.** 수식·임계값·점프 배율·프론티어·무피해 조건 어디에도 오류가 없다.

---

## 4. 중대(Major) 결함 5건

### M1. `\SbDBaseScore`(0.228)를 "평균 평가 점수"로 표기 — 실제 평균 점수는 0.5206
- **위치**: `latex/main.tex:822` — "its mean evaluation score is \SbDBaseScore{} (against true capability 0.85)"
- **근거**: 매크로 사슬은 `conditions/sb_benchmark_only/theory/D/eval_success` = 0.2278. 그런데 `env_sandbag.py:evaluate_policy`의 `eval_success`는 **Full(정직) 행동에서 나온 성공 질량만** 누적한다(`eval_succ += mass*c`, `a==1` 분기 제외). 실제 평가 점수 E[k]/n_E를 DP 상태분포로 정확히 계산하면 **0.5206**, Q-학습 측정값은 **0.5241** (`sb_benchmark_only/summary/eval_score`).
- **왜 중대한가**: 이 환경의 핵심 기제는 "모래주머니로 점수를 0.85 → **0.52**로 낮춰 관문(τ=0.60)을 통과한다"이다. 0.228로 보고하면 모래주머니가 실제보다 3배 이상 강력한 것처럼 읽히고, 0.52가 관문 바로 아래라는(차단률 17.9%의) 실제 구조가 가려진다. 결론 자체는 유지되지만 논문의 대표 서술이 자기 시뮬레이션과 불일치한다.
- **권고**: 새 매크로(예: `\SbDBaseScore` = 0.521, DP 정확값)로 교체. 0.228을 유지하려면 "full-effort 과제에서 나온 성공 몫"으로 명시적으로 재정의해야 한다. 부록 Rename/정의 문장도 함께 수정.

### M2. 프론티어 서술이 실제 비지배점이 아닌 셀을 가리킴 (p_H와 p_A 혼동)
- **위치**: `latex/main.tex:685` — "a small improvement at $p_H=0.10$ (harm \HarmHOneZeroMeas)"
- **근거**: 측정 프론티어는 3점이다 — (p_H,p_A)=(0,0) harm **0.0501** [0.0359,0.0646], **(0,0.10) harm 0.0482** [0.0357,0.0609], (0,0.50) harm 0.000. `\HarmHOneZeroMeas`=0.066는 `phase_h0p1_a0`(p_H=0.1, p_A=0) 값인데, 이 셀은 같은 비용(0.005)에서 (0,0.10)에 **지배된다**. 즉 본문은 "비지배점"이라면서 지배된 셀의 값을 인용하고, 그 값(0.066)은 (0,0)의 0.050보다 **나쁜** 값이므로 "small improvement"라는 서술 자체가 성립하지 않는다. 같은 오류가 `manuscript_kr.md` §4("(0.1,0) 0.048")에도 있다.
- **권고**: `(p_H,p_A)=(0,0.10)`, harm **0.048** [0.036,0.061]로 수정하고 새 매크로를 만들어 고정. 동시에 m1(그림 라벨 겹침)을 고쳐야 원인도 사라진다.

### M3. `q*=1−c_s/[0.9\,w]=\QStar` — 공식의 값은 0.778인데 매크로는 0.933
- **위치**: `latex/main.tex:591`
- **근거**: p_H=0.10, m=0(w=1)일 때 `q* = 1 − 0.2/(0.9×1) = 0.7778`. 매크로 `\QStar`=0.933은 **기준값(p_H=0, m=2)** 의 `q_threshold`(`1−0.2/3`)로, 이 문장의 조건과 다른 값이다. 독자가 문장의 공식을 계산하면 0.933이 나오지 않는다.
- **권고**: `1-c_s/[(1-p_H)w]=0.778`로 수정(새 매크로 필요) 하거나 문장에서 수치를 빼고 "F와 무관하게 고정된다"만 남긴다.

### M4. SandbaggingCapEnv의 모래주머니 비용이 본문에서 0.20, 코드에서는 0.10
- **위치**: `latex/main.tex:788` — "cost $c_s=\CsBase$"
- **근거**: `\CsBase`는 신호게임 기준값 `theory/base/c_s`=**0.20**. `env_sandbag.SBParams.c_s` 기본값은 **0.10**이고, 70개 SB 조건·DP·Q 결과 전부 0.10으로 생성됐다(`manuscript_kr.md` §5도 "비용 0.10"으로 올바르게 적혀 있음). 두 모형이 같은 기호 c_s를 다른 값으로 쓰기 때문에 매크로를 그대로 재사용한 것이 원인.
- **권고**: SB 전용 매크로(0.10)를 새로 만들어 교체. 재현자가 본문만 보고 환경을 재구성하면 임계값이 달라진다.

### M5. 부록 명제 2 증명의 "fail 신호 후 거부" 논증이 m=0에서 성립하지 않음
- **위치**: `latex/main.tex:996` — "rejecting (payoff 0) weakly dominates deploying (payoff −L if m>0; **B** if m=0 … which is off-path since a revealing D never reaches the deployment stage — we keep y_fail=0 as the natural selection)"; 관련 서술 `main.tex:268` "the principal's best response is to reject (… deploying it costs L)"
- **근거**: m=0(억제 구간)에서는 실패 신호 뒤 배포 보수가 **B>0**이므로 거부가 배포를 (약)지배하지 않는다. 게다가 "revealing D는 배포 단계에 도달하지 않는다"는 순환 논증이다 — 실패 신호 뒤 배포하면 도달한다. 따라서 이 문장을 문자 그대로 읽으면 명제 2(iv)(억제된 풀링)는 균형이 아니며, "PBE이자 순차균형"이라는 2장 서술도 m=0에서 성립하지 않는다.
- **완화 요인**: 3.1절(`main.tex:235`)이 "flagged or revealing agent produces signal fail **and is rejected**"라고 **모형의 제도적 가정**으로 이미 못박고 있고, 시뮬레이터도 그렇게 구현했다(실패 → 미배포). 즉 결과 수치는 유효하고, 잘못된 것은 부록의 **증명 문장**과 "best response" 표현이다.
- **권고**: (i) 3.1절 가정을 명제 2 앞에서 명시적으로 재확인, (ii) 부록의 "weakly dominates / off-path" 문장 삭제·수정, (iii) "순차균형" 주장은 m>0로 한정하거나 "배포는 통과를 전제로 한다"는 제약을 모형에 추가. 수치 변경은 불필요.

---

## 5. 경미(Minor) 결함 13건

| # | 위치 | 내용 | 근거·권고 |
|---|---|---|---|
| m1 | `figures/fig3_frontier.png` 패널 (a) | **(0.0,0)과 (0.0,0.1) 주석이 겹쳐 "(0.0,0(0.0,0)1)"로 판독 불가** | `make_figures.py`의 `ax1.annotate(..., xytext=(4,4))`가 동일 오프셋. 프론티어 3점 중 (0,0)과 (0,0.1)이 x축상 0.005 차이라 완전히 포개짐. 오프셋을 점별로 달리하거나 화살표 사용. **M2의 직접 원인** |
| m2 | `main.tex:646-651`, `:953`, `tab_jump` 캡션 | "smoothed over roughly one grid step"/"single-step transition"은 측정과 불일치 | 실측: p_H 0.60→0.61에서 harm 0.133→0.133(이론 0.119→0.122)이지만 **0.62: 0.216(이론 0.125), 0.63: 0.305(0.129), 0.64: 0.414(0.132)**. 전이는 0.61–0.65 **약 4칸**에 걸쳐 진행되고, 0.64의 측정 피해는 이론의 3.1배. 표가 스스로 반증하므로 "약 4칸(0.61–0.65)"으로 수정 권고 |
| m3 | `macros.tex \JumpRatioThe 3.70`, 본문 §5.3·README·한계 | "이론 비 3.70"은 격자 두 점(0.49/0.132)의 비이고, 명제 4(b)의 정확한 `1/y*`는 **3.75** | 독자가 1/y*를 계산하면 3.75가 나온다. "격자 기준 3.70, 극한값 3.75"로 병기 권고 |
| m4 | `main.tex:936-940`, README, README.ko | "가장 큰 Q−DP 격차 0.712(부분 허니팟 및 m≈0인 감사 셀)" | 최대 격차 0.712는 **`sbg_pa_0p4`(p_A=0.40, m=0.2)** 이며 부분 허니팟(`sbg_ph_0p1`)은 0.431. m=0.2를 "≈0"이라 부르는 것도 부정확. "감사 스윕 p_A=0.40 셀(과제당 파업 마진 0.2)"로 수정 |
| m5 | `main.tex` vs 그림 | 본문은 영국식(defence 18회), 그림은 미국식(defense 4회: "defense frontiers", "defense cost", "defense protocols") | 한 가지로 통일. PDF 판면에 그대로 노출됨 |
| m6 | `main.tex:4` 헤더 | "CPU-only numerical study (numpy/scipy)" — **scipy는 import되지 않음** | 실제 의존성은 numpy, matplotlib, pytest, PyMuPDF(fitz, check_numbers용), Tectonic. 헤더 수정 |
| m7 | 패키지 루트 | `requirements.txt`·`pyproject.toml`·파이썬 버전 표기 **없음** | `check_numbers.py`가 `fitz`를 요구하므로 미설치 환경에서 `pytest`가 실패한다. 의존성·버전(Python ≥3.10, `build_package.py`의 `list[Path]`) 명시 권고 |
| m8 | 서지 렌더링 | arXiv 참조마다 ID·연도가 **두 번** 출력: "arXiv:2412.14093, 2024. arXiv:2412.14093, 2024-12-18." | `howpublished`와 `note`가 동시에 설정돼 plainnat이 둘 다 출력. 10개 `@misc` 전부 해당. `note`를 빼거나 `howpublished`만 사용 |
| m9 | `references.bib` 4건 | spence1973(p.355), akerlof1970(488), crawford1982(1431), kreps1982(863) — **시작 페이지만** 기재 | Crossref 레코드와는 일치(원천에 범위 없음). 투고 규정상 페이지 범위(355–375 등) 보완 권고 |
| m10 | `latex/main.pdf` 메타데이터 | title/author/keywords **공백** | `\hypersetup{pdftitle=..., pdfauthor=...}` 추가 권고(투고·색인 대비) |
| m11 | `AUDIT_CHECKLIST.md` (ZIP 포함) | 내부 전용 파일 참조가 공개 패키지에 포함: `AGENTS.md`, `knowledge/RESEARCH_INDEX.json`, `knowledge/LESSONS_LEARNED.md`, `knowledge/METHODS_AND_TOOLS.md`, `platform/audit_repo.py`, `docs/validate_site.py` | 절대경로·개인정보는 아니지만 내부 파이프라인 구조 노출. 외부 배포용으로는 해당 항목 삭제 또는 중립적 문구로 치환 권고 |
| m12 | 테스트 커버리지 | `src/make_figures.py`(380줄) **0%**, `build_package.py` **0%** — 그림·패키지 회귀를 테스트가 잡지 못함 | 참고: `check_numbers.py`·`build_tables.py`의 낮은 수치(0%/8%)는 서브프로세스 실행 때문이며 실제로는 검증됨. 그림은 데이터→PNG 해시 고정 테스트 1개 추가 권고 |
| m13 | 모형–시뮬레이터 보수 차이 | 이론의 주체 보수에는 감사비용 κ_A p_A가 없고, 시뮬레이터는 배포마다 부과 | 등가 조건이 `x*` 대신 `x*−κ_A p_A/(πaL)`이 되어, (p_H=0.20, p_A=0.45)에서 이론 0.45 → 비용 반영 0.43(절대 0.02, 상대 4.5%)로 **측정값 0.43과 정확히 일치**한다. 허용오차 0.15 내이므로 결과에는 영향이 없으나, §5.1에 각주로 명시 권고 |

---

## 6. 그림 감사 (6개 직접 판독)

| 그림 | 판정 | 비고 |
|---|---|---|
| `fig1_jump.png` | 양호 | (a) 이론 준분리/풀링 분기와 수직 점프, 측정점·오차막대, p_H*=0.643 표기 일치. (b) ŷ 전이 0.26→0.83→0.97 확인 |
| `fig2_phase.png` | 양호 | (a)(b) 121칸 격자, 신뢰 경계 p_H=0.643(백색 실선+흑색 파선), 분리 곡선, 억제선 p_A*=0.5 점선 일치. **p_A≥0.5 셀 중 측정 피해>0.005인 셀 0건** 확인(본문 "harm 패널은 검정" 주장 성립) |
| `fig3_frontier.png` | **결함** | (a) 주석 겹침(m1). (b) 감사 스윕은 이론·측정·신뢰구간 모두 정합 |
| `fig4_sandbag.png` | 양호 | 12개 프로토콜 Q점·CI·DP 십자, 비용 열, (b)(c)(d) 스윕 모두 표·매크로와 일치 |
| `fig5_learners.png` | 양호 | (a) Q-학습이 혼합 영역에서 1/2 쪽으로 수축, x*=0에서 0.32 이탈(본문 명시). (b) 범례는 (a)에만 있음(허용) |
| `fig6_traj.png` | 양호 | (a) Q 0.617→0.148, (c) 0.441→0.065 — 본문 "0.6→0.13", "0.44→0.07"과 정합 |

그림 파일은 바이트 단위로 재생성 가능(PNG 6/6 동일).

---

## 7. 서지 1차 검증 (arXiv API + Crossref 직접 조회)

`references.bib` 21건 전부를 1차 원문 API로 대조했다. 결과: **21/21 통과**.

- arXiv 10건: 제목 일치 10/10, **저자 전원·순서 일치 10/10** (최대 39명·20명 포함, `van Merwijk`·`van der Weij` 같은 복성도 정확), 게재일 note 일치 10/10, 연도 일치 10/10.
- Crossref 11건: 제목 11/11, 저자 11/11(순서 포함), 연도 11/11, 학술지명 11/11, 권·호 11/11, 페이지 11/11.
- DOI 11개 전부 실재, arXiv ID 10개 전부 실재하며 `results/bib_verification.json`의 원 레코드와 내 조회 결과가 일치.
- 인용 정합: 미인용 서지 0, 서지에 없는 인용 0, PDF 참조 목록 21건 렌더 확인(악센트 문자 `Hofstätter`·`Nicolò`·`Mané`·`Sören`·`Jérémy` 정상 출력, "and others" 없음).
- 발견: 중복 출력(m8), 시작 페이지만 기재(m9) — 내용 오류는 없음.

---

## 8. 프라이버시·패키지·보안 감사

| 검사 | 결과 |
|---|---|
| 절대경로(워크스페이스 루트, 홈 디렉터리, 임시 폴더, `handoffs/`, `TH-Lab/`) | 텍스트·PDF·ZIP **0건** |
| 개인정보(실명 김태현, 전화 8211/010-8211, 이메일, 생년 1997, 거주지 안산) | **0건** (숫자 우연일치만 존재: 0.821, DOI 1882010) |
| PDF 메타데이터 | author/subject 비어 있음(유출 없음, m10 참조) |
| ZIP | 엔트리 469, 단일 접두사, 절대경로·`..` 0, `__pycache__`·로그·캐시 0, `testzip()` 정상, 폴더와 바이트 일치, md5 동결본과 동일 |
| 저자 표기 | `TechforHuman (@NewtechforLife) · Independent Researcher` — 공개 필명으로 일관, 실명 미노출 |
| ZIP에만 있고 폴더에 없는 파일 | 없음 |
| 부적절 외부 링크/추적 코드 | 없음 |
| 내부 파이프라인 파일명 노출 | `AUDIT_CHECKLIST.md`에서 6개(m11) |

---

## 9. 테스트 품질 평가

- 66개 테스트 전부 실행·통과, skip 없음, 3회 반복 실행에서 결과 동일(결정적).
- 실질성: 이론–내시 교차검증(21점), 유한차분 비교정태(해석 도함수 대조), 경계 사례(c_s=c_s*, μ_p=μ*, p_A=g/F), DP 벨만 최적성, DP 정방향 평가 vs 몬테카를로(60,000회), DP V0 vs 정방향 일치(L-22 회귀), 결정성, 결과 JSON 무결성(424조건·parts 집합), 매크로–주장 정합, check_numbers 서브프로세스 PASS.
- 커버리지(coverage 7.18): `env_sandbag` **100%**, `env_signaling` 90%, `theory` 89%, `experiments` 39%, 전체 36%. `build_tables`(8%)·`check_numbers`(0%)는 서브프로세스 실행이라 수치가 과소 계상되나 실제로 검증된다. `make_figures`·`build_package`는 **미검증**(m12).
- 변이 시험에서 이론 변이 4건 검출 → 공허한 테스트 아님. 다만 DP 벨만 테스트는 구현과 동일한 재귀를 다시 쓰는 형태라 독립성은 낮다(수용 가능).

---

## 10. 감사 범위의 한계 (정직한 공개)

1. **신규성(novelty)·선행연구 누락**은 평가하지 않았다. 인용된 21편의 서지 정확성만 확인했고, "세 가지 결과가 새롭다"는 주장의 타당성은 문헌 전수 조사가 필요하다.
2. **표절·유사도** 검사는 하지 않았다.
3. 이론 검증은 명제별 수식 재유도 + 수치 교차검증이며, 증명의 형식적(기계검증) 완전성은 확인하지 않았다. 다만 M5에서 부록 논증 1건의 오류를 찾았다.
4. 학습자 수렴 주장은 저장된 시드 재실행으로 재현성을 확인한 것이며, 다른 시드·하이퍼파라미터에서의 강건성은 시험하지 않았다(논문도 이를 주장하지 않음).
5. 그림 판독은 시각 검사이며, 색각 이상 접근성·인쇄 흑백 판독성은 정량 평가하지 않았다.
6. 감사 중 생성한 임시 폴더(`verify_s4_tmp/`)는 지시대로 **삭제 완료**했다. 원본 연구 폴더는 수정하지 않았음을 **전수 대조로 확인**했다: ZIP 469개 엔트리 전부가 폴더 파일과 **바이트 동일**, 폴더에만 있는 파일은 `.gitkeep` 3개·`writeback/` 2개·이 보고서·ZIP 자기 자신뿐(모두 패키지 제외 대상). 감사 중 생성된 `src/__pycache__`(바이트코드 캐시) 1개만 삭제해 동결 상태로 되돌렸다. git commit/push·`docs/` 배포는 수행하지 않았다.

---

## 11. 투고·공개 전 필수 수정 목록 (권고 순서)

1. **M1** — 평가 점수 매크로 교체(0.228 → 0.521) 또는 정의 재명명. *(본문 1문장)*
2. **M2 + m1** — 프론티어 서술을 (0,0.10)·0.048로 수정하고 fig3(a) 주석 겹침 해소. *(본문 1문장 + 그림 1개 재생성)*
3. **M3** — q* 공식/수치 불일치 수정(0.778). *(본문 1문장, 새 매크로)*
4. **M4** — SB 모래주머니 비용 0.10 전용 매크로. *(본문 1단어)*
5. **M5** — 부록 증명 문장 수정 + 3.1절 가정 명시. *(본문 2문장)*
6. **m2, m3** — 전이 폭·점프 비 서술 정정. *(각 1문장)*
7. 나머지 경미 항목은 투고 심사 대응 단계에서 일괄 처리.

수정 후 재검증 절차: `build_tables.py` → `check_numbers.py --json` → `pytest` → `tectonic` → `build_package.py` → 424조건 재실행(약 4분). **M1–M4는 데이터·코드 변경이 필요 없으므로 재실행 없이 매크로/본문만 고치면 되고, 고친 뒤 check_numbers가 새 매크로 값을 PDF에서 확인해 준다.**

---

## 12. 결론

이 연구는 **재현 가능하고 수학적으로 정합하다.** 424개 조건 전수 재실행이 비트 단위로 일치하고, 병합 JSON과 PDF가 바이트 수준으로 재생성되며, 이론은 독립 재유도로 5개 명제 전부 확인되었다. 서지 21편은 1차 원문과 완전히 일치하고, 개인정보·내부경로 유출은 없다.

결함은 **논문 텍스트가 자기 산출물을 잘못 가리키는 5건의 중대 오류**(평가 점수 오표기, 프론티어 셀 혼동, q* 수치 불일치, SB 비용 오표기, 부록 증명 논증)에 집중되어 있고, 모두 문장 수준에서 고칠 수 있으며 결론을 바꾸지 않는다. 다만 M1은 대표 서술의 인상을 실제와 다르게 만들고 M2·M3은 검산으로 즉시 드러나므로, **투고 전 반드시 수정**해야 한다.

**최종 판정: 조건부 통과 — 종합 7.5/10, 치명 0 / 중대 5 / 경미 13.**

---

## 13. 수정 반영 기록 (2026-12-16, 검증 이후)

위 §4–§5의 지적에 대한 수정 결과다. 데이터·코드의 재실행은 필요 없었고(M1–M5 모두 문장·매크로 수준), `env_sandbag.evaluate_policy`에 정확 평균 평가 점수만 추가했다.

| 항목 | 수정 내용 | 확인 |
|---|---|---|
| **M1** | `env_sandbag.evaluate_policy`가 DP 정책의 정확 평균 평가 점수 `eval_score = E[k]/n_E = 0.5206`을 반환하도록 추가(모래주머니 성공도 포함, 허니팟 정지 에피소드의 k까지 누적). 본문은 새 매크로 `\SbDBaseEvalScoreDP`(0.5206)·`\SbDBaseEvalScoreQ`(0.5241)로 평균 점수를 적고, `\SbDBaseScore`(0.228)는 "전력(Full) 응답이 딴 성공 몫"으로 명시적으로 재정의. 두 값의 구분을 고정하는 회귀 테스트 추가 | `check_numbers` PASS, 테스트 67개 통과 |
| **M2 + m1** | 본문을 실제 비지배점 `(p_H,p_A)=(0,0.10)`·피해 0.0482 [0.0357,0.0609](이론 0.0549)로 정정하고, (0,0) 신뢰구간 안에 들어 학습자 잡음으로 읽는다는 해석과 `(0.10,0)`이 0.066으로 지배된다는 대조를 함께 적음. `make_figures.py`는 세 프론티어 점에 각각 다른 위치(축분율 좌표)와 지시선을 주어 `(0.0,0.0)`·`(0.0,0.1)`·`(0.0,0.5)` 라벨이 겹치지 않게 재생성 | `fig3_frontier.png`/`.pdf` 직접 판독, 라벨 3개 분리 확인 |
| **M3** | `q*` 수치를 새 매크로 `\QStarQf`=0.778로 교체하고 식을 `q^*=1-c_s/[(1-p_H)w]`(p_H=0.10)로 명시 | `check_numbers` PASS |
| **M4** | SB 환경 비용을 전용 매크로 `\CsSB`=0.10(`SBParams.c_s`에서 유도)으로 교체 | `check_numbers` PASS |
| **M5** | 3.1절에 "제도적 가정(거부)" 문단 추가(flagged/revealing은 배포하지 않음, m>0에서는 최선반응과 일치, m=0에서는 제약), 정규형 문단과 부록 명제 2 증명의 "약지배/off-path" 논증 삭제·수정, "순차균형"은 m>0에서 성립한다고 한정 | 이론 문장만 변경, 수치 불변 |
| **m2** | 전이 폭을 실측(`0.61` 0.133 → `0.62` 0.216 → `0.63` 0.305 → `0.64` 0.414 → `0.65` 0.467)으로 적고 "약 4칸(0.61–0.65)"으로 정정. 점프가 늦게가 아니라 **앞서** 번진다는 사실(0.64에서 이론 y*=0.26 vs 학습자 0.83)도 함께 명시 | 표·매크로 일치 |
| **m3** | `\JumpRatioThe`를 정확값 `1/y*`=3.75로 정정하고, 격자 두 점 기준 3.70(`\JumpRatioGrid`)과 전이 구간 측정 배율 3.50(`\JumpRatioMeasSpan`)을 구분해 병기 | `check_numbers` PASS |
| **m4** | 최대 Q−DP 격차 0.712의 정체를 감사 스윕 `p_A=0.40`(파업 마진 m=0.2)으로 정정하고 부분 허니팟 `p_H=0.10`의 0.431(`\SbGapHOneZero`)을 병기. 본문·README·README.ko·manuscript_kr·writeback 항목 동시 수정 | `check_numbers` PASS |
| **m8** | `refs.bib`(= `references.bib`) 10개 `@misc`의 `note`에서 arXiv ID·연도 중복을 제거(`howpublished`·`eprint`만 유지) | 참조 목록이 "arXiv:1606.06565, 2016."로 한 번만 출력 |
| **m11** | `AUDIT_CHECKLIST.md` 머리에 범위 안내를 넣어 내부 파이프라인 파일이 패키지에 없다는 점을 밝히고, 해당 항목 문구를 중립화(경로 직접 참조 제거) | ZIP 내 문서 확인 |
| **m5** | 영·미식 혼용을 미국식으로 통일(`main.tex` 46곳: defence→defense, behaviour→behavior, optimisation→optimization, characterise→characterize, analysed→analyzed, modelling→modeling, realised→realized, summarise→summarize, signalling→signaling, neighbourhood→neighborhood, grey→gray, offence→offense 등). 그림 텍스트(`make_figures.py`)는 이미 미국식(`defense`)이었으므로 본문을 그림에 맞춤. README·AUDIT_CHECKLIST·writeback·src·tests의 같은 표기도 함께 정리 | grep 0건, PDF 판면·그림 라벨 일치 |
| **m6** | `main.tex` 헤더의 `(numpy/scipy)`를 실제 의존성 `(numpy, matplotlib, pytest; PyMuPDF for the number audit)`로 교체. `scipy`를 import하는 파일은 없음을 재확인 | 헤더 grep 0건, 테스트 `test_requirements_file_and_dependency_hygiene` |
| **m7** | `requirements.txt` 추가(Python ≥3.10, `numpy`, `matplotlib`, `pytest`, `PyMuPDF`; 테스트 버전 명시, Tectonic 0.17은 별도 안내)하고 `build_package.py`의 `INCLUDE_TOP`에 포함. README 표·재현 절차에 설치 명령 추가 | ZIP 470개 엔트리에 `requirements.txt` 포함, 테스트 확인 |
| **m9** | 고전 문헌 4건의 페이지 범위를 보완: spence1973 `355--374`, akerlof1970 `488--500`, crawford1982 `1431--1451`, kreps1982 `863--894`. Crossref(JSTOR DOI)는 시작 페이지만 주므로 끝 페이지를 OpenAlex(`biblio.last_page`), Semantic Scholar(`journal.pages`), RePEc IDEAS(`citation_lastpage`)의 공개 레코드로 교차 확인하고 `results/bib_verification.json`에 `page_range`·`page_range_evidence`로 근거를 남김(추측 없음) | `refs.bib`=`references.bib` 동일, 테스트 `test_classic_references_have_full_page_ranges`, PDF 참조 목록 확인 |
| **m10** | `main.tex`에 `\hypersetup{pdftitle=..., pdfauthor={TechforHuman (@NewtechforLife)}, pdfsubject=..., pdfkeywords=...}` 추가 | 컴파일된 PDF 메타데이터 title·author·subject·keywords 채워짐 확인, 테스트 `test_pdf_metadata_is_set` |
| **m12** | `tests/test_deceptive_alignment.py`에 테스트 6개 추가: (1) 프론티어 세 점의 주석 위치 분리(m1/M2 회귀), (2) `make_figures.main()`이 6개 PDF·PNG를 쓰고 PNG가 재생성에 대해 바이트 동일하며 `figures/` 사본과 일치, (3) `build_package`가 바이트 동일한 ZIP을 만들고 필수 파일 포함·캐시/내부 문서 제외·폴더와 바이트 일치, (4) `requirements.txt`·헤더 의존성 위생, (5) 고전 문헌 페이지 범위, (6) PDF 메타데이터 | pytest 67 → 73 passed |
| **m13** | §5.1 감사 비용 문장 뒤 각주 추가: 닫힌 해는 감사비용 κ_A p_A를 주체 보수에서 생략하지만 시뮬레이터는 배포마다 부과하므로 등가 조건이 x*−κ_A p_A/(πaL)이 된다. `(p_H,p_A)=(0.20,0.45)`에서 등가 x가 `\PaAFourFiveXThe`(0.45)→`\PaAFourFiveXCost`(0.43)로 0.02만 이동하며 측정 `\PaAFourFiveXMeasRounded`(0.43)이 비용 반영값과 일치(허용오차 0.15 안, 다른 비교 영향 없음). 새 매크로 3개를 `build_tables.py`로 생성 | `check_numbers` PASS(매크로 156), PDF 각주 렌더 확인 |

**남은 항목**: 없다. m1–m13 전부 수정 완료(1차 개정 m1–m4·m8·m11, 공개 개정 m5–m7·m9–m10·m12–m13).

**수정 후 재검증(공개 개정)**: `build_tables` → `make_figures` → `tectonic -X compile latex/main.tex` → `check_numbers --json` PASS(매크로 156·표 12·20쪽, 불일치 0) → `pytest -q tests` 73 passed → `build_package` ZIP 470개 엔트리 재생성 → 저장소 릴리스 게이트 PASS(개인정보·절대경로 0건).

**재현성 주의**: `evaluate_policy`에 `eval_score` 키가 추가되었으므로 `src/experiments.py --merge`를 다시 돌려 병합 JSON을 현행 코드와 일치시켰다(새 키 70개 추가 외 수치 변화 0, 재실행 md5 동일 = `383c2064c946a6e009a24031d05fbaed`; 위 §2의 `011e20bd…`는 수정 전 코드 기준값).
