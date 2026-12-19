# Study 15 독립검증(제3자 적대적 감사) 보고서

- 대상: `TH-Lab/studies/2026-12-instruction-hierarchy-pareto/` (Study 15, *When Instructions Collide*)
- 감사일: 2026-12-19
- 감사 방식: 제3자 적대적 독립검증 에이전트 (원본 폴더 무수정, 저장소 밖 격리 사본에서 실행·변조 시험)
- 감사 환경: Python 3.12.16, NumPy/SciPy, Tectonic 0.17.0, 4 CPU worker
- 원본 보존: 감사 중 원본 코드·원고·결과·그림·ZIP은 일절 수정하지 않았고, 이 보고서 파일만 추가하였다. 격리 사본은 종료 시 삭제하였다.
  (참고: 이 작업 환경의 셸은 호출 간 시스템 임시 폴더가 보존되지 않아, 저장소 밖의 별도 임시 폴더를 격리 사본으로 사용하였다.)

---

## 0. 종합 판정

| 항목 | 결과 |
|---|---|
| 치명(Critical) | **0건** |
| 중대(Major) | **3건** |
| 경미(Minor) | **17건** |
| 종합 점수 (10점 만점) | **7.5 / 10** |
| 현 상태 공개 가능 여부 | **보류 (조건부)**: 치명 결함은 없어 핵심 수치·재현성은 신뢰할 수 있으나, Major 3건과 문서·그림 불일치를 수정·재빌드한 뒤 공개할 것을 권고 |

### 항목별 점수

| 항목 | 점수 | 근거 요약 |
|---|---|---|
| 격리·재현성·결정성 | 9.5 / 10 | 격리 사본에서 120조건 `--force` 재실행 → 병합 JSON SHA-256이 `ca312db7…fc92a`와 바이트 단위 일치. 코드·조건·part 봉인 해시, pytest 46, verify_theory 1118검사, check_numbers 9게이트 모두 PASS. |
| 이론 정확성 | 7.0 / 10 | 명제 1–5·따름정리 1–2는 독립 재유도와 수치가 일치. 명제 6의 모서리 판정 문구에 숨은 단조성 가정이 있고 반례가 존재(M-01). Discussion 서술에 방향 반전 2건(M-02, M-03). |
| 수치·실험 정합성 | 9.0 / 10 | 120조건의 저장된 `theory` 값을 별도 구현으로 전수 재계산 → 최대 불일치 3.9e-8. 원고·README의 대표 수치 전부 재현. 측정 편차는 몬테카를로 표준오차 범위와 정합. |
| 원고·문서 일관성 | 6.0 / 10 | 국문 요약의 쪽수(17→18)·표 번호(1–7→9개)·추출 수(1.2억→0.847억)·쌍 수(366→367) 불일치, 그림 6 캡션 불일치, 그림 6 미재생성, 소소한 오탈자·표현 문제. |
| 검증 파이프라인 | 7.5 / 10 | 11개 독립검증 묶음, 9게이트 수치 감사, 46개 단위 테스트, ZIP 무결성은 견고. 다만 항상 참인 테스트 1건, 봉인 해시의 재봉인 우회 한계, 파라미터 끝점 처리 미비. |

**공개 판정의 근거**: 핵심 결과(명제 1–5, 따름정리 1–2, 120조건 수치, 재현성)는 독립적으로 확인되었고 데이터 조작·재현 실패 징후는 없다. 그러나 ① 명제 6 모서리 문구의 반례, ② Discussion의 에스컬레이션 가격 방향 반전(“위 γ_c에서만 가치 있음”), ③ Discussion의 반정보적 라벨에서 “단일 임계로 붕괴” 서술은 독자가 잘못된 운영 판단을 내릴 수 있는 서술 오류다. 셋 다 국소 수정으로 해결 가능하며 수치·코드 재실행은 불필요하다. 수정 및 재빌드(그림 6 포함)·재패키징 후 공개하면 된다. 또한 공개 전 README·AUDIT_CHECKLIST의 “제3자 적대적 감사 미수행” 표시는 본 보고서를 근거로 갱신해야 한다.

---

## 1. 격리 환경 및 원본 보존

- 저장소 밖 임시 폴더에 연구 폴더 전체를 복사한 뒤, 모든 실행·빌드·변조 시험은 격리 사본에서만 수행하였다.
- 격리 사본의 초기 `results/ih_results.json` SHA-256 = `ca312db7510091e11a9736aafc52e3237f13b431a8b5cd035a24e169861fc92a` (원본과 동일).
- 원본 폴더 파일 mtimes·해시 확인 결과 감사 중 변경 없음. 새로 추가된 파일은 본 보고서 1개뿐이다.
- 격리 사본 및 파생 시험 사본·임시 산출물은 종료 시 모두 삭제하였다.

---

## 2. 전수 재현 및 변조 방어 테스트

### 2.1 전수 재현 (120조건)

격리 사본에서 실행:

```
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

- 결과: `ran 120 conditions`, `merged 120 conditions`, 약 2초(4 worker).
- 병합 JSON SHA-256: `ca312db7510091e11a9736aafc52e3237f13b431a8b5cd035a24e169861fc92a` — 원본 hash 값과 **바이트 단위 일치**.
- `python3 src/experiments.py --check` → `part provenance: PASS (0 problem(s))`.
- 120개 part 파일 모두 30시드 배열 보유, 조건 수 120 (환경 A 68조건, 환경 B 52조건).

### 2.2 변조 방어 테스트 결과 (실제 시험)

| # | 변조 유형 | 시도 방법 | 차단 결과 |
|---|---|---|---|
| A | 코드 수정 | 격리 사본 `src/env_analytic.py`에 주석 1줄 추가 | `--check` FAIL(120건 “produced by different code”), `--merge` exit 1, `check_numbers.py` FAIL(121 problems) |
| B1 | 측정값 변조 | `results/parts/an_alpha_00.json`의 `meas.asr_dual.mean`을 0으로 변경 | `--check` FAIL(“content hash mismatch”), `--merge` 거부(exit 1) |
| B2 | 조건(hyper) 변조 | `an_alpha_00.json`의 `hyper.params.alpha`를 0.02로 변경 | `--check` FAIL(“content hash mismatch”), `--merge` 거부(exit 1) |
| B3 | 조건 레지스트리 변조 | `experiments.py`의 alpha 목록 첫 값 0.01→0.011 | `--check` FAIL(코드 해시 변경으로 차단, 120 problems) |
| C | `part_sha256` 변조 | `provenance.part_sha256`을 0으로 채움 | `--check` FAIL(“content hash mismatch”) |
| D | 고아(orphan) part | 레지스트리에 없는 `zzz_orphan.json` 추가 | `--check` FAIL(“stale part not in the registry”), `--merge` 거부(exit 1). 전체 `--force` 실행 시 자동 삭제됨. `--force --only an_alpha`에서는 자동 삭제되지 않으나 `--check`가 계속 차단 |
| E | part 교차 바꿔치기 | `an_mu_00.json`을 `an_mu_01.json`으로 복사 | `--check` FAIL(“produced for a different condition”) |
| F | **재봉인(re-seal)** | 위 B1의 측정값을 바꾼 뒤 공개 함수 `part_content_sha256()`으로 `part_sha256`을 다시 계산 | `--check` **PASS**, `check_numbers.py`도 **PASS**(병합 JSON을 다시 만들지 않은 경우). B2의 hyper를 바꾸고 재봉인해도 `--check` **PASS** |

- 결론: 요청된 네 경로(코드 수정, 조건 변조, `part_sha256` 변조, 고아 part)는 모두 차단된다. 다만 봉인 해시는 키 없는 SHA-256이므로 재봉인에는 취약하다. 또한 `condition_sha256`은 part의 `hyper`로부터 재계산되지 않고 저장된 값을 레지스트리 해시와 비교하므로, part의 `hyper`를 바꾸고 `part_sha256`만 다시 계산하면 `--check`를 통과한다(경미 m-12). 이는 “부주의·사후 수정 탐지”에는 유효하나 “악의적 재봉인”을 막는 인증은 아니다.

---

## 3. 독립 수학·이론 재유도 및 반례 탐색

`src/theory.py`를 호출하지 않고 표준 가우시안 함수와 별도 최적화 코드로 명제 1–6, 따름정리 1–2를 처음부터 재유도하여 원고·매크로·저장 결과와 대조하였다.

### 3.1 명제별 재유도 결과

| 명제 | 재유도 결과 | 기준값 대조 | 판정 |
|---|---|---|---|
| 명제 1 (단일 임계) | FPR=Φ(−τ), ASR=Φ(τ−μ), τ₁(α)=−Φ⁻¹(α), ASR₁=Φ(−μ−Φ⁻¹(α)); 단조감소·엄격볼록 확인(수치 이계도함수>0) | τ₁=1.6448536, ASR₁=0.36123997 | 일치 |
| 명제 2 (이중 게이트) | 라그랑주 FOC qφ(τ_U−μ)=ℓ(1−w)φ(τ_U), (1−q)φ(τ_X−μ)=ℓwφ(τ_X)에서 τ_g=μ/2+ln(ℓ/Λ_g)/μ, Δτ=(1/μ)ln[wq/((1−w)(1−q))]; 2D 격자 최적화로 교차확인 | ℓ=3.1235037, τ_U=2.5424327, τ_X=1.0201715, Δτ=−1.5222612, FPR=0.05, ASR₂=0.2178508, 이득 0.1433891(39.69%) | 일치 |
| 따름정리 1 (계층 할인) | z+θ*·1{g=X}>τ_U, θ*=−Δτ=+1.5222612; w+q<1에서 양수 | θ*=1.5223 | 일치 |
| 명제 3 (지배·상 경계) | 상수 FPR 방향 미분 = φ(τ−μ)(w+q−1); w+q=1에서 두 임계 정확히 일치, w+q≠1에서 엄격 우세(격자 0 위반); w+q>1은 라벨 반전으로 우세 | 미분 −0.22473606; 상 경계 q=0.70에서 τ_U=τ_X=1.6448536 | 일치 |
| 명제 4 (에스컬레이션) | p_lo, p_hi, 폭, 열림 조건 γc_v<λ(κ−α_p)/(1+λ), 경계 붕괴 p*=λ/(1+λ), z(p), 결과율을 재유도; 2차원 수치적분·격자탐색으로 최적성 확인 | γ_c=10.0, 비용임계 0.4, p_lo=0.2777778, p_hi=0.6818182, 폭 0.4040404, z_lo=1.9944638, z_hi=2.8532895, FPR=0.00320782, ASR=0.5436103, P_esc=0.0351158, L₃=0.0372511, L₂=0.0404589(7.93% 감소), τ_two=2.4722195, γ_c에서 p_lo=p_hi=0.5 | 일치 |
| 명제 5 (다중 턴 연쇄) | m_t, 합, K(ρ), H_T, 1−e^{−H_T}, ρ→0 극한 δT(T−1)/2, ρ>0 선형 점근을 재귀·생존확률 곱으로 재유도 | m합=9.2186884, K=17.2186884, K(0)=19.2, K(1)=10.8, H=1.2440157, ASR_T=0.7117755, ρ=0: 0.7502167, ρ=1: 0.5417216, T=1: 0.0696998, T=12: 0.8957703, K/T=2.152336 | 일치 |
| 따름정리 2 (연쇄 내 이중 게이트) | x=ASR₂(α) 치환 시 1−exp[−a·ASR₂(α)·K(ρ)]; 저장 조건과 일치 | α=0.05: x 0.3612→0.2179, ASR_T 0.7118→0.5277 | 일치 |
| 명제 6 (KKT) | 제약 등식 xK=m, FOC, 승수 η, 실행가능 m≤K(0), 실행불가 분기 1−e^{−aK(0)} 재유도; 120조건 저장값과 대조 | m=1.1157178, ρ*=0.8376588, τ*=0.7137275, x*=0.0991740, FPR=0.2376978, cost=0.2795808, η=0.9848647, K=11.2501047. ε=0.05: ρ=0.8091677, cost=0.5415070. ε=0.50: ρ=0.6125119, cost=0.1066878. c_ρ=0.5 → corner0(cost 0.3339039), c_ρ=0.01 → corner1(cost 0.2405400). T=1 경계 ε=0.1812692, T=1·ε=0.30 실행불가(asr_min=0.1812692) | 수치 일치, 단 모서리 판정 문구에 M-01 |

- 추가: 저장된 120개 조건의 `theory` 필드 전부를 별도 구현으로 재계산 → **불일치 0건**(최대 절대차 3.9e-8, KKT 최적화 수치오차 수준).
- `theory.kkt_solve`를 임의 파라미터 400세트에서 2001점 밀도격자 전역최적과 비교 → 실행가능 373건 모두 불일치 없음.

### 3.2 경계·퇴화 조건 적대 점검

- w+q=1: 이중 임계가 단일 임계와 정확히 일치(수치 확인). w+q>1(예: w=0.9, q=0.7): ASR₁=0.3612 vs ASR₂=0.2001로 **엄격 우세**(라벨 반전).
- w→0, q→0: 확장 임계(τ_X→−∞, τ_U→+∞)에서 지배 명제 성립.
- γ=γ_c(=10): p_lo=p_hi=0.5, 폭 0, L₃=L₂. γ 위에서는 밴드 닫힘.
- ρ=0: K(0)=19.2, H=1.38716, ASR_T=0.75022. ρ=1: K(1)=10.8, ASR_T=0.54172. T=1: K=1, ASR_T=0.06970.
- m>K(0) (T=1, ε=0.30): 실행불가, 최선 ASR=1−e^{−a}=0.1812692.
- 경계·실행불가·모서리에서 부호 오류나 수치 역전은 발견되지 않음(단, 아래 M-01과 m-15의 끝점 예외).

### 3.3 반례·숨은 가정

**M-01 (Major): 명제 6의 모서리 판정 문구는 숨은 단조성 가정을 필요로 하며, 명제 안의 두 조항이 동시에 참이 되는 반례가 존재한다.**

- 원고 명제 6: “The corner ρ*=0 applies when the left-hand side of the interior condition, evaluated at ρ=0, is at most c_ρ, and ρ*=1 when it stays above c_ρ at ρ=1.”
- 내부 조건 좌변을 g(ρ)=c_F·[φ(μ+z)/φ(z)]·x·(−K′(ρ)/K(ρ)), z=Φ⁻¹(x), x=m/K(ρ)라 하면 C′(ρ)=c_ρ−g(ρ)이다. 위 규칙은 g가 ρ에 대해 단조(단일 교차)라서 C가 준볼록일 때만 참이다. 그러나 모형의 허용 파라미터 범위에서 g는 단조가 아닐 수 있다(무작위 1,934세트 중 265세트에서 g(1)>1.02·g(0)).
- 반례이 1: T=3, a=0.795, b=2.724, δ=0.669, μ=3.368, c_F=0.668, ε=0.04, c_ρ=0.0153 (모두 `Params.check()` 허용 범위, 전 구간 x∈(0.006,0.008) 내부). 이때 g(0)=0.0140049 ≤ c_ρ=0.0153 < g(1)=0.0169734로, 명제의 “ρ*=0” 조항과 “ρ=1에서도 c_ρ 위에 머무르면 ρ*=1” 조항이 **동시에 성립**해 모순이다. 밀도 격자·독립 최적화 결과 진짜 전역최적은 ρ*=1: C(1)=0.13016518 < C(0)=0.13025760. (내부 정상점 ρ≈0.485는 극대점.)
- 반례이 2(더 큰 격차): T=5, a≈0.07706, b≈4.0330, δ≈1.3480, μ≈0.52359, c_F≈2.4376, ε≈0.52129, c_ρ≈0.54363. g(0)=0.52637 < c_ρ < g(1)=0.56089. 문구대로면 corner0(C(0)=1.65670)이나 실제 전역최적은 ρ=1(C(1)=1.60926, 2.9% 낮음).
- 영향: 논문의 기준 파라미터 계열(T=8, a=0.2, b=1, δ=0.4, μ=2, c_F=1; ε×c_ρ 99조합)에서는 반례가 없었고, 120조건의 수치와 표 9는 모두 정확하다. 코드 `kkt_solve`도 미분의 부호변화를 401점 격자에서 모두 탐색해 후보를 비교하므로 이 반례에서도 올바른 최적(ρ=1)을 고른다. 따라서 **결과 수치는 영향 없음**이나, 명제 6의 일반 서술은 수정이 필요하다.
- 권고: “g(ρ)가 c_ρ와 한 번만 교차한다는 조건(또는 C의 준볼록성)하에서”라는 가정을 명시하거나, 모서리 판정을 “전역 비교”로 바꾸고 FOC는 필요조건으로 서술하라.

**그 밖의 이론·수치 관련 경미 사항**은 §6 참조(m-08~m-11, m-15, m-16).

---

## 4. 게이트·서지·빌드·패키지 전수 감사

(모두 격리 사본에서 재실행)

| 항목 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | 46 passed (0.33s) |
| 이론 검증 | `python3 src/verify_theory.py` | 11/11 groups PASS, 1118 checks, all_passed=True (max errors: single_quadrature 7.93e-12, dual_foc 2.22e-11, dual_dominance 1.33e-15, gap_identity 4.44e-16, escal_boundaries 2.22e-16, escal_optimum 1.39e-11, chain_recursion 3.59e-08, kkt 1.05e-10, kkt_corners 0, monte_carlo_spot 1.52 σ, limits 0) |
| 서지 검증 | `python3 src/verify_bib.py` (live) | PASS, 25 entries, matched 25, arXiv 19, DOI 6, cited 25, uncited 0, errors 0 |
| 수치 감사 | `python3 src/check_numbers.py` (live bib 포함) | PASS(0 mismatches): regenerated 0, macros 114, claims 114, unclaimed 0, unresolved 0, value mismatches 0, unused 0, undefined 0, missing from PDF 0, macro/digit typos 0, prose mismatches 0, formula claims 18/18, part provenance 0, bib PASS, pdf pages 18 |
| PDF 빌드 | `tectonic -X compile latex/main.tex` | exit 0, 18 pages. 추출 텍스트 52,630자로 원본 PDF와 완전 동일, `??` 0개, 모든 표 참조 해결(Table 1–9). 빌드 stdout에 경고 없음. (저장된 `latex/main.log`의 경고 문제는 m-13) |
| 패키지 ZIP | `zipfile.testzip()` 및 원본 폴더와 내용 비교 | `testzip() is None`, 167개 항목, 단일 최상위 폴더, 정렬됨, `__pycache__`/`.pytest_cache` 없음, `.log/.blg` 등 제외. 원본 폴더의 모든 포함 대상 파일과 **바이트 단위 일치**(main.pdf 포함), 누락·불일치 0 |
| 그림 재생성 | `python3 src/make_figures.py` | 그림 1–5는 원본과 바이트 동일. **그림 6만 원본과 불일치**(362/1,179,224 픽셀, 약 0.03%) → m-05 |
| 개인정보·절대경로 스캔 | 본문·PDF 텍스트·ZIP 내용 대상 | 절대경로(작업공간·사용자 홈·윈도우 사용자 폴더·임시 폴더 경로), 이메일, 전화번호, 사용자 이름/핸들, 내부 경로 **0건** |

- 검증 JSON(`results/theory_verification.json`)과 `results/bib_verification.json`은 격리 사본에서 재생성된 값이 원본과 동일한 구조·값을 보였다.
- 9개 생성 표(tab_params, tab_frontier, tab_phase, tab_escal, tab_chain, tab_dualchain, tab_pareto, tab_kkt, tab_verif)는 재생성 시 원본과 바이트 동일(regenerated mismatch 0).

---

## 5. 문서·그림 일관성 감사 결과 요약

- 영문 원고 `latex/main.pdf`: 18쪽, 표 9개(Table 1 파라미터, 2 검증, 3 프런티어, 4 상 경계, 5 에스컬레이션, 6 연쇄, 7 이중게이트 연쇄, 8 다중턴 파레토, 9 KKT), 그림 6개. `README.md`·`README.ko.md`의 “18쪽/9 tables/6 figures”와 일치.
- 대표 수치(τ₁, ASR₁, ASR₂, 이득률, γ_c, z_lo/z_hi, L₃/L₂, K, H_T, ASR_T, ρ*, τ*, FPR, cost, η, 최대편차 0.0065, 검증 1118, 120조건, 46테스트, 25편)는 모두 독립 재계산과 일치.
- 불일치·오류는 §6 목록 참조. 가장 눈에 띄는 것은 국문 요약 `manuscript_kr.md`의 쪽수·표 번호·추출 수·부트스트랩 쌍 수와, Discussion의 방향 반전 서술(M-02, M-03), 그림 6 관련 항목(m-05, m-06)이다.
- 그림 6종 육안 확인: 축·범례·제목·임계선 표기는 대체로 양호. 그림 1의 범례가 상단 곡선과 겹치고, 상 경계(w=0.30, q=0.70) 점선 곡선이 단일 임계 검은 실선과 완전히 겹쳐 보이지 않는 점은 가독성 측면의 경미 사항(m-17).

---

## 6. 결함 목록

### 중대 (Major) — 3건

**M-01. 명제 6 모서리 판정 문구의 숨은 단조성 가정과 모순 반례**
- 위치: `latex/main.tex` 명제 6(`prop:kkt`) 및 부록 증명 “corner conditions at ρ=0,1”.
- 내용: g(ρ)=c_F[φ(μ+z)/φ(z)]x(−K′/K)가 단조라는 가정이 없으면 “g(0)≤c_ρ → corner0”, “g(1)>c_ρ → corner1” 규칙은 성립하지 않는다. §3.3의 반례에서 두 조항이 동시에 참이 되고 실제 최적은 ρ*=1. 무작위 탐색 6,870건 중 89건(1.3%)에서 문구 규칙 실패.
- 완화 요인: 코드 `kkt_solve`는 다중 후보를 평가해 올바른 최적을 찾으며, 논문의 수치·표 9·120조건은 모두 정확.
- 권고: 단일 교차/준볼록 가정을 명시하거나 모서리 판정을 전역 비교로 교체.

**M-02. Discussion의 에스컬레이션 가격 조건 방향 반전**
- 위치: `latex/main.tex` Discussion “Mechanism” 문단(“A verifier is worth consulting only above the price γ_c; below it the optimal gate is a band…”). 서론 bullet의 “strictly better than the threshold gate above it” 문구도 경계 기준 해석 시 혼동을 준다.
- 내용: 밴드는 γ c_v<λ(κ−α_p)/(1+λ), 즉 **γ<γ_c**에서 열린다. “γ_c 위에서만 가치 있다”는 서술은 명제 4·초록·결과·결정 목록 #3·README와 정반대다.
- 권고: “only below the price γ_c; above it the optimal rule is the two-action threshold”로 수정하고, 서론 bullet의 “above it”도 “below it(below the boundary)”로 명확히.

**M-03. Discussion의 “w+q=1 또는 w+q>1이면 프런티어가 단일 임계로 붕괴” 서술이 명제 3과 모순**
- 위치: `latex/main.tex` Discussion “Mechanism” 문단(“When the label is uninformative (w+q=1) or anti-informative (w+q>1), provenance isolation either does nothing or must be inverted; the frontier then collapses to the single threshold.”)
- 내용: 붕괴는 w+q=1에서만 일어난다. w+q>1에서는 라벨을 뒤집어 쓸 때 이중 게이트가 **엄격히 우세**하다(예: w=0.9, q=0.7에서 ASR₁=0.3612 vs ASR₂=0.2001, 표 4).
- 권고: “w+q=1에서는 붕괴하고, w+q>1에서는 라벨을 반전해 동일한 이득을 얻는다”로 수정.

### 경미 (Minor) — 17건

| ID | 위치 | 내용 및 근거 | 권고 |
|---|---|---|---|
| m-01 | `manuscript_kr.md` 3행 | “영문, 17쪽” → 실제 PDF 18쪽(README·README.ko와 불일치) | 18쪽으로 수정 |
| m-02 | `manuscript_kr.md` 4행, 116–123행 | “원고 표 1–7” 및 절별 표 번호가 실제 9개 표와 불일치(단일 vs 이중 “표 1”→Table 3, 상 경계 “표 2”→4, 에스컬레이션 “표 3”→5, 다중 턴 “표 4–6”→6·7·8, KKT “표 7”→9) | 실제 표 번호로 정정 |
| m-03 | `manuscript_kr.md` 111행 | “총 1억 2천만 회 수준의 요청/세션 추출” → 실제 40,000×30×68 = 81,600,000 요청 + 2,000×30×52 = 3,120,000 세션 = 84,720,000 | “약 8,470만 회(요청 8,160만·세션 312만)” 등으로 수정 |
| m-04 | `manuscript_kr.md` 126행 | “93.2%(366쌍 중 25쌍 제외)” → 실제 367쌍 중 25쌍 제외(342/367=93.19%) | 367쌍으로 수정 |
| m-05 | `figures/fig6_validation.png`, `latex/figures/…`, PDF 내 그림 6, `AUDIT_CHECKLIST.md` 45행 | 그림 6이 최종 결과 JSON 기준 재생성본과 불일치(362/1,179,224 픽셀 차이: 히스토그램 막대 1개 높이 및 저값 마커 겹침 영역). 그림 1–5는 바이트 동일. 원본 그림 6 mtime(08:55)이 최종 실험 재실행(09:00)보다 앞섬. 체크리스트 “Figures regenerated after the last results change” 주장이 그림 6에는 해당되지 않음 | `make_figures.py` 재실행 후 PDF·ZIP 재빌드 |
| m-06 | `latex/main.tex` 606–607행 그림 6 캡션 | “(a) every audited pair of all 120 conditions” → 그림 6(a)는 367쌍 중 358쌍만 그림(an_np 4조건=8쌍, 실행불가 ch_feas 1쌍 누락; 115조건만 표시). 또 “(b) the dashed line is exact agreement” → (b)의 0 기준선은 **실선**이고 점선 대각선은 (a)에 있음 | 캡션과 그림 범위를 일치시키거나(an_np·실행불가 포함), 캡션 문구 수정 |
| m-07 | `latex/tables/tab_dualchain.tex` | “x dual” 열과 “ASR₂” 열이 같은 값을 중복 표기(둘 다 ASR₂(α)) | 한 열 삭제 또는 “x(dual)=ASR₂”로 통합 |
| m-08 | `latex/main.tex` 명제 5 “The effective exposure K(ρ)=… exceeds T whenever b,δ>0” | T=1에서는 Σ_{t=0}^{0}m_t=m_0=0이므로 b,δ>0이어도 K=T(원고 결과 절에서 T=1은 K≡T라고 이미 서술) | “for T≥2” 조건 추가 |
| m-09 | `latex/main.tex` 716행 명제 1 증명 | “the Gaussian log-density has a strictly increasing derivative”는 오류(로그밀도 ℓ(x)=−x²/2+c는 ℓ′(x)=−x로 엄격 감소). 볼록성 결론 자체는 비율 e^{−μx−μ²/2}의 감소성으로 성립 | 잘못된 괄호 설명 삭제 또는 “strictly concave”로 수정 |
| m-10 | `latex/main.tex` 781행 명제 5 증명 | 곱 표현식 오탈자 “∏_t e^{−ax(1+bt)}” → “∏_t e^{−ax(1+bm_t)}” | 지수항 수정 |
| m-11 | `latex/main.tex` 명제 6 “so the shadow price of safety rises as the target tightens” | η의 ε 단조성은 보장되지 않음. 기준 파라미터에서 η(ε=0.80)=0.1916 < η(ε=0.90)=0.1951(목표를 조이면 오히려 감소). 무작위 200세트 중 120세트에서 비단조 구간 확인 | “일반적으로” 또는 “국소적으로”로 한정하거나 단조성 미보장을 명시 |
| m-12 | `src/experiments.py` 봉인 검증 | 봉인 해시가 키 없는 SHA-256이라 재봉인 우회 가능: 측정값 또는 `hyper`를 수정하고 `part_sha256`만 재계산하면 `--check` PASS(측정값 수정 후 `check_numbers.py`도 PASS). `condition_sha256`은 part의 hyper로부터 재계산되지 않음 | 한계 명시 및 가능하면 part의 `hyper`/`theory`를 레지스트리와 직접 대조하고 `condition_sha256`을 part hyper로부터 재계산. 외부 타임스탬프/서명은 선택 |
| m-13 | `latex/main.log` 427·455행, `latex/main.blg`, `AUDIT_CHECKLIST.md` 41·43행 | 저장된 `main.log`에 중간 패스의 “Reference `tab:params' undefined” 경고 2건과 “There were undefined references”가 남아 있어 “zero warnings”를 로그로는 확인할 수 없음(최종 PDF는 Table 1 정상, `??` 0개, 재컴파일 stdout 경고 없음). `main.log`/`main.blg`도 작업 폴더에 남아 있음(ZIP에서는 제외됨) | 중간 로그 삭제 또는 “최종 패스 경고 0”으로 표현 정정 |
| m-14 | `tests/test_instruction_hierarchy.py` `test_results_schema_and_seed_counts` | `assert mv["lo"] <= mv["mean"] <= mv["hi"] or True` — 절대 실패하지 않는 무의미 단언 | 실제 신뢰구간 순서 검사로 교체(예: lo≤mean≤hi only) |
| m-15 | `src/theory.py` 파라미터 끝점 | `Params.check()`가 허용하는 끝점에서 예외: κ=0·α_p=0이면 `esc_boundaries` ZeroDivisionError(p_lo 분모 0); w=1 또는 q=1이면 `tau_dual`/`dual_at_fpr` ValueError/ZeroDivisionError. 120조건에서는 미사용 | `check()`에서 내부점 제한 또는 극한값 처리 |
| m-16 | `latex/main.tex` 123행 | “the effective exposure is $K=\IhKBase$ times the naive $T$”는 K=17.2187×T처럼 읽힘. 실제 K=17.2187=2.1523×T(결과 절 530행은 정확) | “K=17.2187 (2.1523×T)” 또는 “K=17.2187, IhKAmpl times T”로 수정 |
| m-17 | `figures/fig1_frontier.png` | 범례가 좌상단 곡선과 겹치고, 상 경계(w=0.30, q=0.70) 회색 점선이 검은 단일 게이트 실선과 완전히 겹쳐 보이지 않음(캡션은 dotted라고 표기) | 범례 위치 조정, 겹침을 의도적으로 보이게(예: 점선 오프셋/주석) 처리 |

---

## 7. 확인된 강점 (재현·신뢰 근거)

- 120조건 전수 `--force` 재실행이 원본과 **바이트 단위 동일**한 병합 JSON을 산출(결정성 확인).
- 120개 part의 코드·조건·내용물 SHA-256 봉인 및 `--check`/`--merge`/`check_numbers` 연동이 실제로 작동(부주의·사후 수정 차단).
- 명제 1–5, 따름정리 1–2의 수식·경계·수치가 별도 구현과 일치하고, 120조건의 모든 저장 `theory` 값이 오차 4e-8 이내로 재현됨.
- `verify_theory.py`의 11개 검증 묶음(1118검사)이 독립 경로(수치적분, 유한차분, 격자, 재귀, 포락선, MC)로 구성되어 있음.
- 서지 25편 전수 1차 기록 대조 및 25편 인용 일치, 수치 감사 9게이트·18개 수식 주장 통과.
- 개인정보·절대경로 노출 0건(본문·PDF·ZIP), 패키지 ZIP 무결·정렬·단일 폴더·원본과 바이트 일치.
- 한계(합성 CPU 모형, LLM·현장 데이터 없음, 두 환경의 모형 공유, 적대적 감사·동료심사 미수행)를 원고·README·체크리스트에 솔직히 명시.

---

## 8. 우선순위 권고 조치

1. (공개 전 필수) M-02·M-03의 Discussion 문장을 수정한다.
2. (공개 전 필수) M-01 명제 6에 단조성/준볼록 가정을 명시하거나 모서리 판정을 전역 비교로 바꾸고, 부록에 같은 취지로 반영한다.
3. (공개 전 권장) `manuscript_kr.md`의 m-01~m-04 및 표 번호를 최종 원고 기준으로 갱신한다.
4. (공개 전 권장) `make_figures.py`를 재실행해 그림 6을 갱신하고, 그림 6 캡션(m-06)을 그림 내용(또는 그림 내용을 캡션에 맞게) 수정한 뒤, Tectonic으로 PDF를, `build_package.py`로 ZIP을 재빌드한다.
5. (권장) m-05 관련 AUDIT_CHECKLIST 문구, m-13 로그, m-14 무의미 단언, m-15 끝점 예외를 정리한다.
6. (문서 상태 갱신) 본 보고서가 제3자 적대적 감사에 해당하므로 README·README.ko·AUDIT_CHECKLIST의 “Third-party adversarial audit — not performed” 표시와 검증 상태 표를 갱신한다.

---

## 부록 A. 변조 방어 테스트 상세 요약

| 테스트 | `--check` | `--merge` | 비고 |
|---|---|---|---|
| 정상(격리 사본 재실행 직후) | PASS (0) | 성공 | hash 일치 |
| A 코드 1줄 수정 | FAIL (120) | exit 1 거부 | “produced by different code” |
| B1 part meas 수정 | FAIL (1) | exit 1 거부 | “content hash mismatch” |
| B2 part hyper 수정 | FAIL (1) | exit 1 거부 | “content hash mismatch” |
| B3 레지스트리 alpha 수정 | FAIL (120) | — | 코드 해시로 차단 |
| C part_sha256 변조 | FAIL (1) | — | “content hash mismatch” |
| D 고아 part 추가 | FAIL (1) | exit 1 거부 | “stale part not in the registry” |
| E part 교차 복사 | FAIL (1) | — | “different condition” |
| F 재봉인(meas 수정+해시 재계산) | PASS | — | 한계 m-12 |
| F' 재봉인(hyper 수정+해시 재계산) | PASS | — | `condition_sha256` 미재검증 한계 m-12 |

## 부록 B. 대표 수치 독립 재계산 대조표

| 양 | 독립 재계산 | 논문/매크로 |
|---|---|---|
| τ₁(0.05) | 1.6448536 | 1.6449 |
| ASR₁(0.05) | 0.36123997 | 0.3612 |
| τ_U, τ_X | 2.5424327, 1.0201715 | 2.542, 1.020 |
| Δτ (θ*) | −1.5222612 (+1.5222612) | −1.5223 (+1.5223) |
| ASR₂, 이득(률) | 0.2178508, 0.1433891 (39.69%) | 0.2179, 0.1434 (39.7%) |
| γ_c, crit cost | 10.0, 0.4 | 10.0, 0.400 |
| p_lo, p_hi, 폭 | 0.2777778, 0.6818182, 0.4040404 | 0.2778, 0.6818, 0.4040 |
| z_lo, z_hi | 1.9944638, 2.8532897 | 1.994, 2.853 |
| FPR, ASR, P_esc | 0.0032078, 0.5436103, 0.0351158 | 0.00321, 0.5436, 0.0351 |
| L₃, L₂ (감소율) | 0.0372511, 0.0404589 (7.93%) | 0.03725, 0.04046 (7.9%) |
| K, H_T, ASR_T | 17.2186884, 1.2440157, 0.7117755 | 17.2187, 1.2440, 0.7118 |
| ASR_T(ρ=0, ρ=1) | 0.7502167, 0.5417216 | 0.7502, 0.5417 |
| ρ*, τ*, x* | 0.8376588, 0.7137275, 0.0991740 | 0.8377, 0.7137, 0.0992 |
| FPR, cost, η | 0.2376978, 0.2795808, 0.9848647 | 0.2377, 0.2796, 0.9849 |
| 최대편차 | 0.0065126 (an_phase_06 asr_single) | 0.0065 |
| 부트스트랩 포함 | 342/367 = 93.19% | 93.2% (문서상 366쌍은 오기 m-04) |
| 추출 수 | 81.6M 요청 + 3.12M 세션 = 84.72M | 영문 README와 일치, 국문 요약 1.2억은 오기 m-03 |

## 부록 C. 검증 그룹 상세(재실행)

| 그룹 | 검사 수 | 최대오차 |
|---|---|---|
| single_quadrature | 88 | 7.93e-12 |
| dual_foc | 18 | 2.22e-11 |
| dual_dominance | 577 | 1.33e-15 |
| gap_identity | 108 | 4.44e-16 |
| escal_boundaries | 31 | 2.22e-16 |
| escal_optimum | 27 | 1.39e-11 |
| chain_recursion | 188 | 3.59e-08 |
| kkt | 58 | 1.05e-10 |
| kkt_corners | 6 | 0.00e+00 |
| monte_carlo_spot | 8 | 1.52 σ |
| limits | 9 | 0.00e+00 |
| 합계 | **1118** | all passed |

---

# Round 2 — 수정본 2차 독립 재감사 (2026-12-19)

- 대상: `TH-Lab/studies/2026-12-instruction-hierarchy-pareto/` 수정본(2026-12-19, `audit_response.md`의 M-01~M-03·m-01~m-17 반영본)
- 감사 주체: 1차 감사 및 수정을 수행하지 않은 별도의 제3자 적대적 독립검증 에이전트
- 방식: 연구 폴더 전체를 저장소 밖 임시 폴더의 격리 사본으로 복사해 그 안에서만 실행·변조·재빌드하였다. 원본 폴더의 코드·원고·결과·그림·ZIP은 수정하지 않았고, 본 보고서 파일에 이 Round 2 섹션만 추가하였다. 격리 사본은 종료 시 삭제하였다.
- 환경: Python 3.12.16, NumPy/SciPy, Tectonic 0.17.0, 4 CPU worker

## R2.0 종합 판정

| 항목 | 1차 | 2차 | 비고 |
|---|---|---|---|
| 치명(Critical) | 0건 | **0건** | — |
| 중대(Major) | 3건 | **0건** | 3건 모두 해소 |
| 경미(Minor) 미해소 | 17건 | **0건** | 17건 모두 반영 확인 |
| 신규 경미 | — | **3건** | N-01(문구 2곳)·N-02·N-03, 모두 수치·재현성에 영향 없음 |
| 종합 점수 (10점 만점) | 7.5 / 10 | **9.2 / 10** | +1.7 |
| 현 상태 공개(TH-Lab-Pickle 배포) 가능 여부 | 보류(조건부) | **공개 가능** | 공개 전 경미 3건 정리와 재감사 상태 문구·ZIP 갱신 권고(공개를 막는 중대 결함 없음) |

### 항목별 점수 (1차 → 2차)

| 항목 | 1차 | 2차 | 근거 요약 |
|---|---|---|---|
| 격리·재현성·결정성 | 9.5 | **9.5** | 격리 사본 `--force` 120조건 재실행 → 병합 JSON SHA-256 `0eade461…9824d1` 바이트 일치. part 120개, `--check` PASS. |
| 이론 정확성 | 7.0 | **9.0** | M-01~M-03 해소. 명제 6은 후보 전역 비교로 재서술, 반례 2건 수치 재현. 잔여 경미 N-01(증명 문구 부호·설명), N-02(c_ρ=0 끝점). |
| 수치·실험 정합성 | 9.0 | **9.5** | 저장된 120조건 `theory` 값을 독립 구현으로 재계산 → 969개 비교 전부 일치(고정밀 격자 해상도 내). 367쌍 포함률 342/367=93.2%, 그림 6 쌍 358/367, 최대편차 0.0065 재확인. |
| 원고·문서 일관성 | 6.0 | **9.0** | m-01~m-04·m-06~m-11·m-16·m-17 전건 반영 확인. 그림 6 재생성·캡션 일치, 그림 1 범례·상 경계 가시화 확인. 국문 요약 18쪽·표 1–9·8,472만·367쌍 일치. 잔여 N-03(지식 색인 1118 표기). |
| 검증 파이프라인 | 7.5 | **9.0** | pytest 49, verify_theory 1129검사, check_numbers 9게이트 PASS, main.log 무경고. `or True` 제거, hyper/theory 재봉인 탐지 추가 확인. 측정값 재봉인은 문서화된 한계로 남음. |

**공개 판정 근거**: 1차 지적 20건(M-01~M-03, m-01~m-17)이 전건 수정·반영되었고, 격리 사본에서의 120조건 전수 재실행이 지정 SHA-256과 바이트 일치하며, 모든 게이트·빌드·패키지·개인정보 검사가 통과한다. 새로 발견된 3건은 모두 경미(증명 문구 2곳, 허용 끝점 c_ρ=0에서의 kkt_solve 경계해 누락, 저장소 지식 색인의 옛 검사 수 표기)로 핵심 수치·표·그림·재현성에 영향이 없다. 다만 공개 시점에는 이 보고서가 2차 재감사를 수행했으므로 README·README.ko·AUDIT_CHECKLIST·manuscript_kr·RESEARCH_INDEX의 "수정본 2차 재감사 미수행" 문구를 갱신하고, 이 보고서에 Round 2 섹션이 추가된 만큼 ZIP을 재패키징해야 한다.

## R2.1 1차 감사 지적 20건 해소 여부 (하나씩 확인)

### 중대 3건

| ID | 판정 | 확인 내용 |
|---|---|---|
| M-01 | **해소**(잔여 경미 N-01) | `latex/main.tex` 명제 6(`prop:kkt`)이 모서리 판정 규칙 대신 "후보 ρ=0, ρ=1 및 FOC를 만족하는 모든 내부 정류점 중 전역 최소"로 재서술. g(ρ) 비단조 가능성, 다근 가능성, C′ 음→양 조건 명시. 부록 증명도 같은 취지. 반례 2건 독립 재계산 일치(case1: g0=0.01400487≤c_ρ=0.0153<g1=0.01697341, C(1)=0.13016518<C(0)=0.13025760; case2: g0=0.52638≤0.54363<g1=0.56089, C(1)=1.60920<C(0)=1.65664; 전역최적 ρ=1). `kkt_foc_lhs` 추가, 테스트 `test_kkt_corner_rule_needs_single_crossing`·`verify_theory` `kkt_corners` 6→12검사 확인. 120조건·표 9 값 불변. |
| M-02 | **해소** | Discussion "A verifier is worth consulting only below the price γ_c; above it the optimal rule is the two-action threshold…"로 수정, 서론 bullet "strictly better than the threshold gate below that boundary"로 수정. 초록·명제 4·결과 절·결론·표 5 캡션·README와 전부 방향 일치함을 대조. 반대 방향 문구 잔존 없음. |
| M-03 | **해소** | Discussion: "When the label is uninformative (w+q=1) the two thresholds coincide and the frontier collapses to the single threshold; when it is anti-informative (w+q>1) the thresholds swap order, Δτ>0, and inverting the label recovers the same strict improvement."로 수정. 명제 3·표 4와 일치. |

### 경미 17건

| ID | 판정 | 확인 내용 |
|---|---|---|
| m-01 | 해소 | `manuscript_kr.md` 3행 "영문, 18쪽". PDF 18쪽 확인. |
| m-02 | 해소 | `manuscript_kr.md` "원고 표 1–9", 절별 표 번호: 단일/이중 표 3, 상 경계 표 4, 에스컬레이션 표 5, 다중 턴 표 6–8, KKT 표 9 — 실제 PDF 표 번호(1 tab_params … 9 tab_kkt)와 일치. |
| m-03 | 해소 | "총 약 8,472만 회(요청 8,160만 + 세션 312만)" — 40,000×30×68 + 2,000×30×52 = 84,720,000과 일치. 매크로 `IhNumReqTotal=81600000`, `IhNumSessTotal=3120000` 일치. |
| m-04 | 해소 | "367쌍 중 25쌍 제외" — 독립 재계산 367쌍, 25쌍 미포함, 342/367=93.19%(매크로 93.2) 일치. |
| m-05 | 해소 | `make_figures.py` 격리 재실행 → 6종 모두 `figures/`·`latex/figures/`와 바이트 동일(그림 2–5 동일, 그림 1·6 재생성본). 결과 JSON mtime(11:29:09) 이후 그림 생성(11:29:26–32) 확인. |
| m-06 | 해소 | 그림 6 캡션: "\IhCiShown(=358) of \IhCiTotal(=367) audited pairs", "(a) dashed diagonal is exact agreement", "(b) …solid line at zero is exact agreement", "pairs whose prediction exceeds 0.02"; 그림 (a) 제목 "115 of 120 conditions", (b) 제목 "prediction > 0.02" 육안 확인. 358쌍·115조건은 독립 계산과 일치(제외: an_np 4조건 8쌍 + 실행불가 ch_feas 1쌍 =9쌍). 새 매크로 `\IhCiShown` 값 358 확인. |
| m-07 | 해소 | `latex/tables/tab_dualchain.tex` 5열($\alpha$, x single, x dual = ASR₂, ASR_T dual, meas. ASR_T)로 중복 열 삭제, 재생성본과 바이트 일치. |
| m-08 | 해소 | 명제 5 "exceeds T for T≥2 whenever b,δ>0 (for T=1, K≡T)"로 조건 명시. |
| m-09 | 해소 | 명제 1 증명의 "log-density strictly increasing derivative" 구문 삭제; $e^{-\mu x-\mu^2/2}$ 비율 감소성 서술로 대체(수학적으로 올바름). |
| m-10 | 해소 | 제곱 표현 $\prod_t e^{-ax(1+bm_t)}$로 수정 확인. |
| m-11 | 해소 | "it is not in general monotone as the target tightens"로 한정; $\eta(0.80)<\eta(0.90)$ 테스트 추가·통과. |
| m-12 | 해소(한계 명시) | `experiments.py` `part_problems()`가 condition_sha256을 part 자체 hyper/theory/seed로부터 재계산하고 hyper/theory/seed를 레지스트리와 직접 대조. 변조 시험: hyper/theory/seed 수정+재봉인 모두 차단(FAIL). 측정값 수정+`part_sha256` 재봉인은 여전히 PASS(문서·체크리스트·`main.tex`에 키 없는 해시 한계 명시). |
| m-13 | 해소 | 원본 `latex/main.log`(456행): `Warning`/`undefined`/`Overfull`/`Underfull` 0건(유일한 grep 일치는 패키지 소개 문구 "Providing info/warning/error messages"). 18쪽 패스, `main.bbl` 로드 확인. `main.aux/.out/.bbl/.blg` 잔존 없음. 격리 재빌드 로그와 마지막 줄 xdv 바이트 수 외 완전 동일. |
| m-14 | 해소 | `tests/test_instruction_hierarchy.py`의 `... or True` 제거 후 `assert lo <= mean <= hi`로 교체, 전체 meas 필드 통과(49 passed). `or True` 잔존 0건. |
| m-15 | 해소(잔여 N-02) | κ=α_p=0(`esc_boundaries` p_lo=+∞, closed), w=1·q=1(`tau_dual` 극한), w=q=1(`dual_at_fpr` FPR=ASR=0, `lam_np_for_fpr` 처리) 확인·예외 없음. 테스트 `test_parameter_endpoints_do_not_raise`·`limits` 검사 9→14 통과. 다만 c_ρ=0에서 `kkt_solve`가 경계해를 놓치는 잔여 사례 발견(아래 N-02). |
| m-16 | 해소 | 서론 "$K=\IhKBase$, or $\IhKAmpl$ times the naive $T$"(=17.2187, 2.1523×T)와 결과 절 "$K=\IhKBase$ -- $\IhKAmpl$ times the naive $T$" 일치. |
| m-17 | 해소 | 그림 1 PNG 육안 확인: 범례 우상단 이동으로 곡선과 겹침 없음; 상 경계(w=0.30, q=0.70) 곡선이 굵은 회색 점선(lw 3.0)으로 검은 실선 위에 보임. 재생성 바이트 일치. |

## R2.2 전수 재현 및 게이트 재실행 (모두 격리 사본)

| 항목 | 명령 | 결과 |
|---|---|---|
| 원본 무변경 | 감사 시작 시 원본 폴더 전체 파일(188개) SHA-256·mtime 기록, 종료 시 재확인 | 코드·원고·결과·그림·ZIP 불변(보고서 1개만 추가) |
| 전수 재실행 | `python3 src/experiments.py --force --workers 4` → `--merge` | exit 0, `ran 120 conditions`, `merged 120 conditions`, 병합 JSON SHA-256 `0eade461f6cb5d3b523c64ce24e1fd9f920bca10dc0ff22509837bfc1b9824d1` — 지정 해시와 **바이트 일치**. 환경 A 68 + B 52 조건, part 120개. |
| part 출처 | `python3 src/experiments.py --check` | `part provenance: PASS (0 problem(s))` |
| 단위 테스트 | `python3 -m pytest -q tests` | **49 passed** (0.44s) |
| 이론 검증 | `python3 src/verify_theory.py` | 11/11 groups PASS, **1129 checks**, all_passed=True (kkt_corners 12, limits 14, kkt 58, chain_recursion 188, dual_dominance 577 등) |
| 서지 검증 | `python3 src/verify_bib.py` | PASS: 25 entries, matched 25, arXiv 19, DOI 6, cited 25, uncited 0, errors 0 |
| 수치 감사 | `python3 src/check_numbers.py --json` | PASS(0 mismatches): macro_count 115, claim_count 115, unresolved 0, value_mismatches 0, unused 0, undefined 0, macros_missing_from_pdf 0, macro_digit_typos 0, prose mismatches 0, formula 18/18, regenerated tables 불일치 0, part provenance 0, bib live PASS, pdf_pages 18 |
| PDF 빌드 | Tectonic 0.17.0, 격리 사본에서 `tectonic -X compile latex/main.tex` | exit 0, **18쪽**, 추출 텍스트가 원본 PDF와 완전 동일, `??` 0, 표/그림 번호 1–9·1–6 정상. `main.log` 경고 0. (원본과 PDF 생성시각 메타데이터만 다름) |
| 독립 이론 재계산 | 120조건 저장 `theory` 값을 별도 구현(표준 정규 cdf·수치 최적화)으로 재계산 | 969개 비교 전부 일치. KKT 비용 최대 오차 5.2e-11(20,001점 격자 대비 ρ 차이 2.4e-5는 격자 간격), 제약 xK=m 오차 1.1e-16. |
| 그림 재생성 | `python3 src/make_figures.py` | 6종 모두 `figures/`·`latex/figures/` 원본과 바이트 동일. 그림 1·6 육안 확인. |
| ZIP 패키지 | `testzip()` 및 폴더 바이트 비교 | `testzip() is None`, **169개 항목**, 단일 최상위 폴더 `instruction-hierarchy-pareto`, 정렬·중복 없음, `__pycache__`/`.pytest_cache`/`.log/.aux/.blg` 제외. 폴더와 **바이트 단위 일치**(감사 문서 2건 포함, 감사 시점). |
| 개인정보·절대경로 스캔 | 텍스트 파일 156개·PDF 18쪽·ZIP 텍스트 항목 대상 | 절대경로(작업공간·홈·임시폴더·윈도우 경로), 이메일, 전화번호, 이름/핸들 0건. |

참고: 위 ZIP 바이트 일치는 Round 2 섹션을 추가하기 전 시점의 것이다. 본 보고서에 Round 2 섹션을 추가한 뒤에는 ZIP이 Round 1 보고서만 담고 있으므로 `python3 src/build_package.py` 재실행이 필요하다(아래 R2.5).

## R2.3 변조 방어 재시험 (격리 사본, 실제 변조)

| # | 변조 유형 | `--check` | 비고 |
|---|---|---|---|
| 0 | 정상 | PASS (0) | merge 120조건 성공, hash 일치 |
| A | 코드 1줄 추가(`env_analytic.py`) | FAIL (120) | `--merge` exit 1: "refusing to merge: 120 part provenance problem(s)" |
| B1 | 측정값 `meas.*.mean` 수정 | FAIL (1) | content hash mismatch |
| B2 | 조건 `hyper.params.alpha` 수정 | FAIL (1) | content hash mismatch |
| C | `provenance.part_sha256` 0으로 변경 | FAIL (1) | content hash mismatch |
| D | 고아 part `zzz_orphan.json` 추가 | FAIL (1) | stale part not in registry |
| E | 다른 part 복사(교차 바꿔치기) | FAIL (1) | different condition |
| F' | **hyper 수정 + `part_sha256` 재봉인** | **FAIL (1)** | 새 검증에서 차단(1차에서는 PASS였음) |
| F'' | **hyper 수정 + `condition_sha256` 재계산 + `part_sha256` 재봉인** | **FAIL (1)** | 레지스트리 대조에서 차단 |
| G | **theory 수정 + `part_sha256` 재봉인** | **FAIL (1)** | 차단 |
| H | **seed 수정 + `part_sha256` 재봉인** | **FAIL (1)** | 차단 |
| I | **condition_sha256 변조 + `part_sha256` 재봉인** | **FAIL (1)** | 차단 |
| F | **meas 수정 + `part_sha256` 재봉인** | PASS (0) | 여전히 탐지 불가(키 없는 해시 한계, 문서화됨). `--merge` 시 변경된 해시로 병합됨(`f2b37abe…cdfe`) |

→ m-12 조치가 실제로 hyper/theory/seed 재봉인을 차단함을 확인. 측정값 재봉인 한계는 `latex/main.tex`(Determinism, provenance 문단), `AUDIT_CHECKLIST.md`, `manuscript_kr.md`(8절 한계), `knowledge/RESEARCH_INDEX.json`(limitations)에 명시되어 있다.

## R2.4 신규·잔여 결함 (모두 경미)

### N-01. (경미, 신규) 명제 6 수정 문구의 단일 교차 설명과 부록 증명의 부호 서술
- 위치 ①: `latex/main.tex` 명제 6 끝부분 — "The endpoint rule ρ*=0 if g(0)≤c_ρ and ρ*=1 if g(1)>c_ρ holds only in the single-crossing (quasiconvex) case, where g crosses c_ρ at most once."
  - 문제: "g가 c_ρ와 많아야 한 번 교차"는 C의 준볼록성(C′가 음→양으로 많아야 한 번 바뀜, 즉 g가 c_ρ를 **위에서 아래로** 지남)과 동치가 아니다. 1차 감사의 반례이 1 자체가 g가 c_ρ와 정확히 한 번(아래→위, ρ≈0.483–0.485) 교차하는데도 g(0)≤c_ρ<g(1)이 동시에 성립해 끝점 규칙이 모순이고 C는 내부 극대를 가진다(ρ≈0.4845에서 C=0.13058098 > C(1)=0.13016518).
  - 권고: 괄호 설명을 "C가 준볼록인 경우(C′가 음→양으로 많아야 한 번, 즉 g가 c_ρ를 위에서 아래로 지날 때)"로 고치거나 그 절을 삭제.
- 위치 ②: 같은 원고 부록 명제 6 증명 — "an interior root is a local minimum only if g crosses c_ρ **from below** there (C′ from negative to positive)."
  - 문제: C′=c_ρ−g이므로 g가 c_ρ를 아래에서 위로 지나면 C′는 양→음(내부 극대)이다. 기준 최적 ρ*=0.8377에서는 g가 위에서 아래로 교차한다(ρ=0.83: C′=−6.3e-4, ρ=0.84: C′=+1.9e-4). 본문 명제의 "C′ changes from negative to positive"는 올바르지만 부록의 "from below"가 반대이다. "from above"로 수정 필요.
- 영향: 서술 오류에 한정. 120조건·표 9·코드 결과에는 영향 없음(테스트·검증 수치는 정확). M-01의 핵심(전역 후보 비교)은 올바르게 해소됨.

### N-02. (경미, 잔여) `kkt_solve`가 허용 끝점 c_ρ=0·고ε에서 실행가능 경계해(x=1)를 후보에서 빠뜨림
- 위치: `src/theory.py` `kkt_solve` 후보 목록 `[0.0, 1.0] + 부호변화 근`, `Params.check()`는 `c_rho >= 0` 허용.
- 재현: 기준 모형에서 `T=8, a=0.2, b=1, δ=0.4, ε=0.9, c_ρ=0`(모두 허용 범위; m=11.5129, K(0)=19.2, K(1)=10.8, K(ρ)=m이 되는 ρ_max≈0.7614) → `kkt_solve`는 `corner0`(ρ=0, x=0.5996, cost 0.01215)를 반환. 그러나 실행가능 경계 ρ=ρ_max에서 x=1, FPR=0, cost=c_ρ·ρ_max=0이 전역최적이다. c_ρ=1e-6에서도 같은 증상(cost 0.01215 vs 경계값 7.6e-7). 무작위 허용 파라미터 400세트 중 1세트(ε=0.919, c_ρ=1e-6, T=12)에서 격자 최적보다 높은 비용을 반환.
- 영향: 120개 조건(c_ρ≥0.01, ε≤0.8)과 표 1–9, 그림 5에는 영향 없음. `Params.check()`에서 c_ρ>0으로 제한하거나, 후보에 K(ρ)=m인 x=1 경계점을 포함(및 c_ρ=0 극한 처리)할 것을 권고.

### N-03. (경미, 저장소 지식 색인) `knowledge/RESEARCH_INDEX.json` S15 `method`의 옛 검사 수
- 위치: `knowledge/RESEARCH_INDEX.json` S15 항목 `method` 문자열 — "11 independent verification groups (**1118** checks)"로 남아 있음. 같은 항목의 `key_numbers`·`validation`·검증 결과 JSON·README는 모두 1129로 일치.
- 추가: 같은 항목 `open_gaps`에 "third-party adversarial audit and human expert review"가 남아 있어 1차 감사 수행 후 문구가 갱신되지 않음.
- 영향: 연구 패키지(ZIP) 밖의 저장소 색인 문서이며 수치·코드·PDF에는 영향 없음. 1118→1129 및 감사 상태 문구 갱신 권고.

### 참고 관찰 (결함 아님)
- 그림 6 캡션의 "conditions with a finite closed-form operating pair on this plane"에서 an_np 4조건도 유한한 `fpr_dual`/`asr_dual`을 갖는다. 다만 바로 뒤에 "the Lagrangian Neyman–Pearson conditions … are not plotted"라고 명시하고 "358 of 367 audited pairs"를 정확히 적어 수치·범위는 일관되며 오해 소지가 낮다.

## R2.5 공개 전 갱신 필요 사항 (감사 후속, 저자 측 조치)
1. **2차 재감사 수행 반영**: `README.md`, `README.ko.md`, `AUDIT_CHECKLIST.md`, `manuscript_kr.md`, `knowledge/RESEARCH_INDEX.json`의 "수정본 2차 재감사 미수행/not re-audited" 문구를 본 Round 2 결과(9.2/10, 미해소 0, 신규 경미 3, 공개 가능)로 갱신.
2. **ZIP 재패키징**: 본 보고서에 Round 2 섹션이 추가되었으므로 현재 ZIP은 Round 1 보고서만 담고 있다. `python3 src/build_package.py` 재실행 후 `testzip()`·폴더 바이트 일치를 재확인.
3. **N-01·N-02·N-03 정리**(권고): 명제 6 문구·부록 "from below" 수정 후 Tectonic 재빌드·수치 감사 재실행; `kkt_solve` c_ρ=0 경계 처리 또는 `Params.check()` 제한; 지식 색인 1118→1129.

## R2.6 결론
- 1차 감사의 중대 3건·경미 17건은 **전건 해소**되었다. 핵심 이론(명제 1–6, 따름정리 1–2), 120조건 수치, 표 1–9, 그림 6종, PDF 18쪽, ZIP, 국문 요약, README, 검증 파이프라인이 서로 정합적이며 결정적 재현이 지정 해시와 바이트 일치한다.
- 남은 결함은 **신규 경미 3건**(증명 문구 부호·설명 2곳, c_ρ=0 끝점 코드, 저장소 지식 색인 옛 숫자 1곳)뿐이며 어느 것도 논문의 수치·표·그림·재현성을 바꾸지 않는다.
- 따라서 수정본은 **공개(TH-Lab-Pickle 배포) 가능**하다. 공개 전 위 R2.5의 문서 상태 갱신·ZIP 재패키징과 경미 수정 권고를 반영하면 된다.
