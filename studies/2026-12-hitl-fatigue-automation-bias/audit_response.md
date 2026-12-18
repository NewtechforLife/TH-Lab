# 감사 대응 보고서 — Study 11 수정본

- 대상: `independent_verification_report.md` (2026-12-18, 독립검증 에이전트, 종합 7.6/10, 중대 5건·경미 13건)
- 원칙: 적출된 결함을 전부 수정하고, 각 결함마다 **재발을 막는 기계적 장치**(테스트·게이트·어서션)를 함께 넣었다. `git commit`/`git push` 없음, `docs/` 미수정.
- 수정 후 이 문서는 패키지 ZIP에 함께 들어간다.

---

## 1. 중대 결함 5건

### D-1 · 서지 "26/26 인용"이 거짓이고 `verify_bib.py` 재실행이 FAIL

| 항목 | 내용 |
|---|---|
| 수정 | `refs.bib`의 26편을 **원고에서 실제로 모두 인용**했다(초안은 12편만 인용). 추가한 14편과 자리: `mackworth1948`, `wickens2008`, `endsley1995`, `klingbeil2024`, `bucinca2021`, `schemmer2022`, `bansal2021`, `horowitz2023`, `steyvers2022`, `greenblatt2023`는 도입부의 선행연구 단락, `chow1970`은 모형 절의 ROC·기각 옵션, `geifman2017`, `jabbour2025`, `bondi2022`는 선택적 에스컬레이션 절. |
| 재검증 | `python3 src/verify_bib.py` → `verdict=PASS, n_entries=26, n_matched=26, n_arxiv=10, n_doi=16, n_cited=26, uncited_entries=[]` (실시간 arXiv/Crossref 조회). 컴파일된 PDF References 절에도 26편의 제목이 모두 실재함을 별도 스크립트로 확인. |
| 재발 방지 | (1) `results/bib_verification.json`이 이제 **입력 해시**(`refs.bib`·`main.tex`의 SHA-256)와 `cited_keys`, `bib_keys`를 남긴다 → 원고를 고치면 기록이 곧바로 "낡음"으로 판정된다. (2) `src/check_numbers.py`에 **8번 게이트(서지)**를 추가: `verify_bib.py`를 실제로 서브프로세스로 재실행해 종료코드 0을 요구하고, 해시 신선도·`n_entries`·`n_cited`·미인용 목록·인용 키 집합을 모두 대조한다. 네트워크가 없을 때만 `--skip-bib-live`로 실시간 재실행을 건너뛰며, 그때도 해시 검사는 남는다. (3) 게이트가 실제로 잡는지 확인: 기록의 `main_tex_sha256`과 `n_cited`를 인위적으로 훼손하니 문제 3건(`record is stale`, `record reports 12 cited keys, main.tex cites 26`, `cited-key list differs`)을 출력했다. |
| 결과 | 수치 감사 출력에 `bibliography: PASS, 26 entries / 26 cited, live re-run exit 0, problems 0`. |

### D-2 · ROC 위 교차점은 두 개

| 항목 | 내용 |
|---|---|
| 수정 | `theory.py`에 `roc_gap()`, `roc_crossings_f()`를 신설: ROC 전체(10⁻⁶~1)를 **로그 격자 4,000점으로 스캔**해 부호 변화를 모두 찾고 이분법으로 정련한다. `roc_crossing_f()`는 "상단 근(붕괴 경계)"만 돌려주도록 의미를 문서화했다. 두 근은 `f=0.00755`(λ=λ_c=4.4/h, p=0.673, q=0.295)와 `f=0.46680`(λ=97.0/h, p=0.085, q=0.827)이며, 참여 구간은 **0.00755 < f < 0.467**이다. |
| 반영 위치 | `latex/main.tex` 정적 구조 절(두 근과 구간, 하한 근의 의미), 그림 2(b) 캡션, `latex/tables/tab_roc.tex` 캡션(생성기가 값을 계산해 넣는다), `manuscript_kr.md`, `knowledge/RESEARCH_INDEX.json`, `figures/fig2_fold.png`((b)를 **로그 f축**으로 바꾸고 두 근에 수직선·라벨, 참여 구간 음영, 범례로 교차점 설명). 새 매크로 `\HfFcrossLow`, `\HfLamCrossLow`, `\HfPrecCrossLow`, `\HfQCrossLow`. |
| 검증 | 회귀 테스트 `test_roc_has_two_crossings_and_the_window_between_them`: 근이 정확히 2개, 각 근에서 `roc_gap≈0`, 구간 밖(0.001·0.8)은 붕괴, 구간 안(0.05~0.45)은 참여. |
| 남은 범위 | 모의한 ROC 스윕 9점은 모두 `f≥0.05`(구간 안)다. 하한 근 아래 구간(`0.00019`~`0.0076`)은 해석해로만 제시하고 시뮬레이션 조건은 두지 않았다 — 이 구간은 관문 가치가 0에 가까워 별도 조건의 정보량이 낮다고 판단했다(한계로 명시). |

### D-3 · 그림 1과 fold 조건 8개가 `q>1` 비물리 영역까지 외삽

| 항목 | 내용 |
|---|---|
| 수정 | (1) `experiments.py`의 fold 격자를 `0.20…1.30 λ_c` = 8.54~**55.50/h**로 재설계(최대 q=0.995). 기존 상위 4개 값(59.77/68.31/76.85/85.39/h, q=1.07~1.53)과 그것이 만든 8개 조건을 제거했다. (2) 조건 등록기 `add()`에 **`q=λp/(νπ)≤1` 어서션**을 넣어, 앞으로 같은 외삽을 하면 실험 실행 자체가 실패한다. (3) 접힘 스윕 조건의 `theory` 레코드에 `q`를 저장하고 표 캡션에 실현역(`λ≤νπ/p₀=55.80/h`, 스윕 최대 q=0.995)을 명시. (4) 그림 1의 x축을 `νπ/p₀=55.80/h`에서 자르고 `q=1` 선을 표시(캡션에 비물리 영역 설명 추가), 그림 2(a)도 같은 상한으로 정리. (5) 같은 문제가 남아 있던 **느린 램프의 최고점 60/h도 55/h로** 낮췄다(q=1.075 → 0.986). |
| 재실행 | `experiments.py --force`(122조건×30시드) 전수 재실행 후 병합. 접힘 스윕 12조건 모두 체제 일치, 램프 교차 47.6/h(과신 동역학 47.2/h), 최종 x=0.0002 — 접힘 지연·히스테리시스 서술은 유지된다. |
| 검증 | 회귀 테스트 `test_every_vigilance_condition_stays_roc_realizable`(모든 vigilance 조건이 q≤1), `verify_theory.py`의 `cost_by_enumeration` 그룹은 여전히 q>1점을 건너뛰고 q≤1만 대조. |

### D-4 · 명제 7(iii)의 등식에 실행가능 조건 누락

| 항목 | 내용 |
|---|---|
| 수정 | 명제 7(iii)을 "**For λ≥Λ\*** the gain of the optimal cap …"으로 고치고, `λ<Λ*`이면 실현 가능한 최적이 스트림 전체(`Λ=λ`)이므로 상한이 `C(1)`과 같아지고 이득은 명제 3의 `V(λ)`임을 한 줄 덧붙였다. 부록 증명에도 "이 유도는 `Λ*`에서 `J_cap`을 평가하므로 `Λ*≤λ`를 전제한다"를 명시. 본문에는 반례를 숫자로 넣었다: `λ=5/h`에서 이득 `V(5)=317.3` vs `Δ_cap=605.3`. |
| 검증 | `theory.cap_gain()`은 이미 `λ≤Λ*`에서 0을 돌려주며 docstring에 이유를 적었다. 회귀 테스트 `test_cap_gain_equality_needs_lambda_above_the_cap_optimum`: `λ=5/h<Λ*`에서 `cap_gain=0`, `J_cap(λ)=C(1)`, `C(0)−J_cap(λ)=V(λ)`, `λ=25/h>Λ*`에서 `Δ_cap`과 일치. |

### D-5 · "기준 스트림이 피로 구간 안"이라는 서술이 거짓

| 항목 | 내용 |
|---|---|
| 수정 | `main.tex`와 `manuscript_kr.md`를 "기준 스트림 `λ₀=34.72/h`는 구간의 **바로 아래**(`λ₀<λ_sus=36.47`)에 있고, 피로 부하 `Φ*=0.139`가 남기는 상한 `0.861`이 팁 `0.813`보다 높아 지속 가능하며 여유는 `λ₀/λ_sus=0.952`로 얇다. 피로 구간은 정적 관문은 참여를 원하지만 상한이 팁 아래로 내려가는 구간"으로 정정. 새 매크로 `\HfSusRatioZero`. |
| 검증 | 같은 문장 안의 부등호를 매크로 값으로 검산(`34.7 < 36.47 < 42.69`), 모의 자료(`fatigue_03` 참여·`fatigue_04` 붕괴)와 일치. |

---

## 2. 경미 결함 13건

| 번호 | 수정 내용 | 확인 |
|---|---|---|
| M-1 | 피로 상태를 `F`에서 **`\Phi`**로 바꿨다(정의 1, 느린 동역학 식, 명제 5, 부록 증명, 국문 요약, `theory.py`·`env_vigilance.py` docstring). 오탐 피해 `F`와의 충돌 해소. | PDF에서 `Φ`, `Φ*`, `\dotΦ` 렌더 확인 |
| M-2 | 단위 테스트 수를 **32**로 통일(README 2곳, README.ko 2곳, 국문 요약, 체크리스트). `\HfNumTests=32`. 문서 회귀 테스트 목록에 `HfNumTests` 추가. | `pytest -q tests` → 32 passed |
| M-3 | "the five figures / 그림 5개" → **6개**(README·README.ko). | `make_figures.py`가 fig1~fig6 생성 |
| M-4 | `b_{\rm end}\approx0.004` → 매크로 `\HfBEndTen`(=0.0017, `bdyn_00`의 `b_end` 평균). 수식 속 숫자도 매크로화. | 매크로 청구·PDF 대조 통과 |
| M-5 | "V(λ*)=605.3 (against a collapsed cost of 4738.3/h)" → **같은 스트림(`λ=λ*`)의 `C(0)=4863.8`**으로 고치고 매크로 `\HfCostColStar` 사용. λ₀의 4738.3과 혼용하지 않는다. | README·ko·국문 요약 동일 |
| M-6 | `env_vigilance.py` docstring의 `sigma = 0.02` → **0.002**(코드 기본값·원고와 일치). | docstring 육안 확인 |
| M-7 | `verify_theory.py`를 최종 소스로 재실행해 `theory_verification.json` 재생성. **벽시계 시간 매크로 `\HfVerifSecs`를 제거**(원고·README·국문 요약의 "0.05 s/초" 표기 삭제)해 PDF 바이트 재현이 기계 속도에 흔들리지 않게 했다. | 매크로 107개, 미사용 0 |
| M-8 | 명제 2(ii) "λ≥λ_c이면 x=0 전역 안정" → "**λ>λ_c**이면 전역 안정(λ=λ_c에서 x=1은 반발 고정점으로 남는다)", 부록 증명도 동일하게 수정. 초록의 같은 문장도 정정. | 부록·본문 일치 |
| M-9 | "체제 일치 120/120" 옆에 "**예측 체제가 없는 램프 2조건 제외**"를 초록·수치 절·README·README.ko·국문 요약·색인에 병기. | 6개 문서 확인 |
| M-10 | 감사 `a=0.5`는 **예시**임을 밝히고, 명제 9(ii)에 따른 최적 `a=1`의 비용 **5115.0/h(−66.9%)**를 본문·표(`tab_policies`에 "blind audit (optimum) a=1" 행, 모의 미수행 표기)·README·ko·국문 요약에 병기. | 매크로 `\HfCostAuditOne`, `\HfCostDropAudOne` |
| M-11 | 체크리스트가 주장하던 검사를 **실제로 추가**: `verify_theory.py` `fatigue_sustain` 그룹에 `∂λ_sus/∂α_f<0<∂λ_sus/∂ρ_f` 중앙차분 검사(독립 필사식과 대조), `blind_audit` 그룹에 `a≥a_max`에서 `λ_c(a)≤0`·`λ_c(a_max)=0` 경계 검사. 테스트에도 `test_fatigue_rate_partials_have_the_stated_signs`, `test_audit_window_closes_at_a_max`. | 검사 134 → **138** |
| M-12 | 명제 1(ii) "Δ<0" → "**Δ≤0**(λ>0에서는 강부등호, 등호는 λ=0에서만)", 부록에 근거 한 줄. | 본문·부록 일치 |
| M-13 | `q_audit_eng` 계열을 `f=0.30` → **0.36**, 감사율 (0, 0.25, 0.5), 시작 `x₀=0.99`로 바꾸고 **예측에 분지 조건 `x_tip`을 포함**했다. 이제 `a=0.5`에서 실제 체제 전환이 나타난다: 측정 x=0.0000, 해석해 5689.2 대 실측 5689.1. (예측은 `x_star`와 `x_pred`를 함께 저장 — L-73.) | 조건 3개 재실행·확인 |

---

## 3. 재검증 결과 (모두 로컬·CPU)

| 게이트 | 결과 |
|---|---|
| `python3 -m pytest -q tests` | **32 passed** |
| `python3 src/verify_theory.py` | **PASS**, 12그룹 **138검사**, 최대 격차 3.22(표준오차 단위, roc_identities)·그 외 4.2e-4 이하 |
| `python3 src/verify_bib.py` | **PASS**, 26/26 matched, **26/26 cited**, arXiv 10 + Crossref 16 |
| `python3 src/experiments.py --force` → `--merge` | 122/122 재실행, 병합 SHA-256 `5578cd35…`가 두 번의 실행에서 동일 |
| `tectonic -X compile latex/main.tex` | 성공, **19쪽**, Overfull/Underfull 0, 미정의 참조·인용 0 |
| `python3 src/check_numbers.py --json` | **PASS, 불일치 0**: 재생성 0, 매크로 107/청구 107, 미해결 0, 미사용 0, PDF 누락 0, 산문 수치 0, 수식 청구 19건 0, 서지 게이트 0 |
| `python3 src/build_package.py` | ZIP 재빌드, 전 엔트리 폴더와 바이트 동일, `testzip()` None |
| `python3 platform/audit_repo.py` | **AUDIT PASS**, 개인정보·내부경로 0건 |
| 그림 6종 | `make_figures.py`로 전부 재생성 후 **직접 열람**: 범례 축 밖, 곡선 가림 없음, fig1·fig2(a)는 `q=1`에서 절단, fig2(b)는 로그축·두 교차점·참여구간 음영 |

## 4. 이 수정본이 아직 하지 않은 것 (정직 표기)

- **수정본 자체의 제3자 재감사**: 미수행. 1차 감사는 이전 판본에 대한 것이고, 그 결함은 모두 위와 같이 수정·답변했다.
- **인간 동료심사**: 미수행.
- **현장·임상 실측**: 미수행(범위 밖).
- ROC 하한 교차점(`f≈0.0076`) 아래 구간은 해석해로만 제시했고 시뮬레이션 조건을 두지 않았다.
- 감사율 `a=1`(bang-bang 최적)은 해석해만 제시하고 모의하지 않았다(모의 스윕은 `a≤0.5`; `a=1`은 `c/(1-a)`가 발산해 점근 축약이 필요하다).
