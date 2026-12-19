# Study 18 제3자 적대적 독립검증 보고서

**대상**: `TH-Lab/studies/2026-12-multi-agent-cascading-failure-circuit-breakers/` (Study 18 — 에이전트 무리의 서킷브레이커)
**검증 일시**: 2026-12-19
**검증자**: Study 18 작성 에이전트와 분리된 제3자 적대적 독립검증 에이전트
**검증 원칙**: 연구 코드·원고·`docs/`·`knowledge/RESEARCH_INDEX.json`·`knowledge/LESSONS_LEARNED.md`는 일절 수정하지 않았고 커밋·푸시도 하지 않았다. 저장소 밖 격리 사본(`<workspace>/.verify_s18_tmp`, 저장소 루트 `TH-Lab/` 밖; 샌드박스에서 `/tmp`가 명령 호출마다 초기화되어 저장소 밖 작업공간 경로를 사용)에서 재실행·검증했으며 검증 종료 후 삭제했다. 본 보고서 파일만 새로 생성했다.

---

## 1. 종합 결론

| 항목 | 결과 |
|---|---|
| **종합 점수** | **7.5 / 10** |
| **공개 가능 여부 판정** | **보류 — 중대 결함 5건(M-1~M-5) 수정·재빌드·재감사 후 공개 권장** (치명 결함 없음) |
| 핵심 이론·수치 재현 | **전수 일치** (명제 1–6 기준값을 50자리 정밀도로 독립 재유도, 모두 인쇄 4자리 일치) |
| 결정론적 재실행 | **일치** (`--force --workers 4` 16초, `--workers 1` 41초 모두 병합 JSON SHA-256 `afc44614…2389fa` 바이트 동일) |
| 테스트·수치 감사·PDF·ZIP | 통과 (`pytest` 40 passed, `verify_theory` 13묶음 1522검사, `verify_bib` 라이브 25/25, `check_numbers --json` PASS 0 mismatches, Tectonic 경고 0, ZIP `testzip` clean·원본과 바이트 동일) |
| 치명 결함 | **0건** |
| 중대 결함 | **5건** (증명 도함수 항등식 오류 1, 본문·표 캡션 수치 오귀속 2, 표 수식 오류 1, 명제 정의역 누락 1) |
| 경미 결함 | **15건** (LaTeX 오타 2, 근사·서술 부정확 4, 그림 1 미갱신, RESEARCH_INDEX 불일치 2, 공허 테스트 단언, 검증 스크립트 조용한 건너뜀, 증명 서술 2, 표기·표 중복 등) |

**판정 요지**: 데이터·코드·수치 재현은 믿을 수 있고(ZIP 재구축 바이트 일치 포함), 모든 핵심 공식과 기준값은 독립 재유도로 확인되었다. 그러나 원고에 **인쇄된 증명의 거짓 대수 항등식**, **ρ=0.80 스위프에 기준 ρ=0.60의 r_c(1.646)를 잘못 붙인 본문/표 캡션**, **임계 오차 비 자리에 피크 비(0.6347)를 붙인 문장**, **Table 2의 잘못된 신선 지터 공식(√k 누락)과 N 대 비율 혼동**, **u_c(ρ)의 숨은 정의역(반례 존재)**이 있다. 어느 것도 기준 모수에서의 헤드라인 수치를 바꾸지는 않지만, 그대로 공개하면 독자가 증명·표·본문에서 즉시 모순을 발견한다. 수정은 모두 국소적(1줄~수줄)이며, 수정 후 재빌드·재감사가 필요하다.

---

## 2. 감사 방법·범위

- 격리 사본에서 `python3 -m pytest -q tests`, `python3 src/verify_theory.py`, `python3 src/verify_bib.py`(라이브 arXiv/Crossref), `python3 src/check_numbers.py --json`(라이브 참고문헌 재검증 포함), `python3 src/experiments.py --check`, `--force --workers 4`, `--force --workers 1`, `--merge`, `python3 src/make_figures.py`, `tectonic -X compile latex/main.tex`, `python3 src/build_package.py`를 실행했다.
- 명제 1–6은 연구의 `src/theory.py`를 호출하지 않는 별도 스크립트로 `mpmath`(50자리)·`scipy`를 사용해 재유도했고, 경계·모서리 조건과 숨은 가정은 무작위 20만 회 및 격자 탐색으로 반례를 찾았다.
- 결과 JSON(`results/cascade_results.json`)에서 편차·사건 일치·신뢰구간·시드 평균을 연구 코드 없이 다시 계산했다.
- ZIP은 `zipfile.testzip()`, 폴더와 바이트 대조, 원본 폴더로부터의 재구축, 절대경로·개인정보·이메일·전화번호 스캔을 했다.
- **검증하지 않은 것**: 실제 다중 에이전트 배포 실증, 생산 트레이스, LLM 에이전트, 사람 평가자, 동료심사. 모형의 현실 적용 가능성 자체는 이 감사의 범위 밖이며, 논문도 이를 명시하고 있다.

---

## 3. 이론 독립 재유도 및 반례 탐색

### 3.1 명제 1–6 기준값 독립 재계산 (인쇄값과 대조)

기준 모수 α=2, q0=0.25, r=0.80, ρ=0.60, N=2000, C=1000, s=0.30, k=3, J=9, κ=6, p=0.50, θ=0.40, ν=0.05, γ=4.0, W=20, F=5, H=10, b=0.05, v=2.0, c_p=1.0, q=0.40, q_c=0.05, c_B=1, H_b=100.

| 명제 | 양 | 독립 계산값 | 인쇄/매크로 값 | 일치 |
|---|---|---|---|---|
| 1 | u, x⋆, ρ_c, A(x⋆) | 0.2, 1.290994, 0.860663, 1.5 | 0.200, 1.2910, 0.8607, 1.50 | ✔ |
| 1 | ρ_ceil, u_tc, u_min | 0.8, 0.333333, 0.148148 | 0.80, 0.3333, 0.1481 | ✔ |
| 1 | u_c(0.6), r_c(0.6) | 0.411523, 1.646091 | 0.4115, 1.646 | ✔ |
| 1 | x_-(0.60), x_q, ρ_sat | 0.656620, 2.0, 0.40 | 0.6566, 2.00, 0.40 | ✔ |
| 1 | 포화 부하 ρ=0.88/0.93/1.00 | 4.4 / 4.65 / 5.0 | 4.4000 / 4.6500 / 5.0000 | ✔ |
| 2 | erf 고정/신선 (k=3, s=0.3) | 0.421485 / 0.664076 | 0.4215 / 0.6641 | ✔ |
| 2 | 피크 인원 | 842.97 / 1328.15 | 843.0 / 1328.2 | ✔ |
| 2 | s_c 고정/신선 | 0.247100 / 0.427990 (비 0.57735) | 0.2471 / 0.4280 (비 0.6347 ← M-3) | 수치 ✔, 비 서술 ✘ |
| 2 | p_3(9), 국소 CLT, p_1 | 0.075000, 0.080190, 0.1 | 0.0750, 0.0802, 0.1000 | ✔ |
| 2 | J_c (N/C=2), J_c_c(CLT) | 1, 1 | 1, 1 | ✔ |
| 3 | λ, θ_c, S(θ=0.4), 레버리지 | 1.8, 0.666667, 0.732430, 1.134179 (유한차분 일치) | 1.80, 0.6667, 0.7324, 1.1342 | ✔ |
| 3 | k0⋆=7 분기 0.8552·커버리지 0.3937; k0=8 분기 1.3370 | 일치(직접 합 Σk(k−1)p_k/κ와도 일치) | 0.8552, 0.3937, 1.3370 | ✔ |
| 4 | μ0, μ1, k⋆ | 1.0, 4.0, 2 | 1.00, 4.00, 2 | ✔ |
| 4 | α(k⋆), β(k⋆), R(k⋆), Λ(k⋆) | 0.2642, 0.0916, 2.2370, 0.7966 | 0.2642, 0.0916, 2.2370, 0.7966 | ✔ |
| 4 | R(k=1)=3.3438, R(k=3)=2.7825; α(1)=0.6321, β(3)=0.2381 | 일치 | 일치 | ✔ |
| 4 | c⋆, T⋆, L(c⋆), L(0.5), L(1) | 0.316228, 3.162278, 10.6491, 12.0, 20.0 | 0.3162, 3.1623, 10.6491, 12.0, 20.0 | ✔ |
| 5 | 임계 부하 R=2/3/4/8/무제한 | 1.1111 / 0.9080 / 0.8733 / 0.8608 / 0.8607 | 일치 | ✔ |
| 5 | R=2 비포화 접힘, 배수 | 1.118034; 1.290994, 1.054966 | 1.1180; 1.2910, 1.0550 | ✔ |
| 5 | R_c(ρ=0.85/0.9/0.95/1.0, v=0.2) | 1/1/1/1; ρA_1≤1<ρA_2 | 코드·검증 일치 | ✔ |
| 6 | B⋆, 정수 B, L(5), L(1), P_fail(5), P_fail(1) | 4.874496, 5, 10.9728, 44.0, 0.0597, 0.4300 | 일치 | ✔ |
| 6 | q_c=0일 때 B⋆ | 4.930475 | 4.9305 | ✔ |

기준값 외에 정규화 상수 1/k(k+1)·1/u 등은 모두 해석적으로 확인했고, **인쇄된 154개 매크로 중 위 표의 핵심 수치에서 불일치를 찾지 못했다**.

### 3.2 반례 탐색·경계 조건 결과

1. **안정성 동치 `|G′|<1 ⇔ x<x⋆`** — 참. 무작위 20만 표본에서 위반 0. 단, 인쇄된 도함수 항등식은 거짓(M-1).
2. **포화 가지 존재 조건 `ρ_c/(1−r) ≥ x_q`** (명제 1(v): 임계 위에서 포화 평형으로 점프) — 전제 r>1/(α+1) 아래 무작위 20만 표본에서 최솟값 1.000000000001, 위반 0. 참.
3. **`p_n(J) ≤ p_1(J)` 및 모드 `⌊nJ/2⌋`** — J∈{1,…,100}, n<60에서 위반 0. 실제로는 `P(S_n=s)=Σ_u P(S_{n−1}=s−u)/(J+1) ≤ p_{n−1}`의 자명한 논증으로 모든 n에 성립. 참.
4. **국소 CLT 근사** — 상대오차: (n,J)=(1,1) +59.6%, (2,1) +12.8%, (3,1) +22.8%, (1,9) +38.9%, (3,9) +6.9%, (6,4) +2.8%, (30,9) +0.5%, (60,9) +0.3%. **n이 작을 때는 나쁨** → 명제 2(iii)의 "J≥1이면 성립"은 유효 범위 명시 필요(m-3).
5. **`θ_tgt ≤ θ_c`** (명제 3(iii)) — κ∈[1.05,20]×p∈(1/κ,1] 40×40 격자에서 위반 0. 참.
6. **`J_c=⌈N/C⌉−1` 경계** — N/C=1.000, 0.999, 2.000, 2.001, 2.500, 3.000 모두 성립.
7. **명제 3(iii) 표적 분기식의 타당성** — 보호 노드(차수 ≥k0)를 제거한 유도 부분그래프의 분기 인자는 정확히 `pκP(Pois(κ)≤k0−3)`이다(스텁 희석확률 a=P(K≤k0−2)가 분자·분모에서 상쇄). 환경 B 실측(1.720 vs 1.7103)도 이를 뒷받침. 증명 문장은 이 상쇄를 생략(m-10).
8. **명제 1(iv) `u_c(ρ)` 반례** — **찾음(M-5)**: q0=1, α=2, ρ=0.90, r=0.5(전제 r>1/(α+1) 충족, x⋆=0.8165<x_q=1): 식은 u_c=0.1829, r_c=0.1829를 주지만 실제 임계는 r=0.10이다(그 r에서 x⋆=1.35>x_q=1이 되어 임계는 경계값 `max_{x≤x_q}F(x)=1−r`, ρ=0.9는 r=0.1에서야 만족). 올바른 정의역 조건은 `ρ(α+1)/α < q0^{-1/α}`. 기준 q0=0.25에서는 1.5<2로 성립하므로 기준 수치(1.646)에는 영향 없음.
9. **명제 1(iv) `u_min`·(iii)은 전제 r>1/(α+1) 아래 참** — 확인.
10. **명제 4 Bayes 임계** — 무작위 37개 모수 조합에서 탐색 최소값과 k⋆ 일치(연구 검증 스크립트 518검사), 이산 도함수 항등식·기울기 항등식도 독립 확인.
11. **명제 5 경계** — R=2에서 α=1이면 점근선 1/u, α<1이면 접힘 없음(발산), R=1은 접힘 없음; R=2 비포화 접힘 해석식과 수치 최댓값 일치. R이 커질수록 임계 부하는 비증가하고 무제한 값으로 수렴.
12. **명제 6** — L(B) 볼록(L″>0), B⋆ 공식, 정수 최적 5, 로그 인수 ≤1이면 B=1(예: H_b=1, c_B=10), 공통원인 증가 시 B⋆ 감소.

---

## 4. 시뮬레이션·재현성 감사

| 항목 | 결과 | 근거 |
|---|---|---|
| 격리 사본 `--check` | PASS (0 problems) | 167 parts 모두 코드·조건·페이로드 SHA-256 일치 |
| `--force --workers 4` 재실행 | 167 conditions, 16초 | 병합 JSON SHA-256 `afc446148db58b5608e2e4eb2a0fbab5dbf3bf09e8e29701c080d6a27c2389fa` — 원본과 `cmp` 바이트 동일 |
| `--force --workers 1` 재실행 | 167 conditions, 41초 | 동일 해시(바이트 동일) — 워커 수 무관 |
| 변조 탐지 | 작동 | `a_fold_00`의 `meas.main.mean`을 +0.01 수정 → `--check` FAIL("content hash mismatch"), `--merge` "refusing to merge" 후 종료; 복원 후 PASS |
| 조건·코드 해시 | 일치 | `results/cascade_results.json` meta `code_sha256` = 현행 코드 해시 |
| 환경 A | PCG64 (`np.random.default_rng`) | `env_agg.py` 전 태스크 |
| 환경 B | MT19937 (`np.random.RandomState`) | `env_graph.py` 전 태스크 |
| 시드 | 167개 조건 모두 고유 (2026121918…2026122084) | 조건마다 다른 정수, 두 환경 간 공유 스트림 없음 |
| 두 환경 독립성 (경험적) | 잔차 상관 −0.18 (쌍 62개, SE≈0.13), `a_fold_00`–`b_fold_00` 시드 배열 상관 −0.12 | 공유 난수 흔적 없음 |
| 편차 재계산 | README·원고 주장과 일치 | fold 0.0247(a_cap_03: 2.6026 vs 2.6273), res 0.0034(b_res_unif_02), break 0.0044(a_breaker_k_03), cool_b 0.1583(b_cooldown_00), cool_p 0.2368(a_cooldown_05), bulk 0.0044(b_bulk_01), perc 0.0521(b_perc_theta_04: 0.2616 vs 0.3137), target 0.0194(b_perc_target_02: 0.3524 vs 0.3718) |
| 사건 일치 | 177/177 재확인 | 구성: fold storm 56 + fold over 55 + resonance over 43 + percolation giant-flag 16 + targeted giant-flag 7 (임계 0.08) — 저자가 정한 이분 판정이며 대부분 경계에서 멀어 약한 지표(관찰 사항) |
| 데이터 무결성 | mean = 시드 평균(오차 <1e-9), CI 순서 lo≤mean≤hi, 시드 30개 | 167 conditions 전수 |
| 단위 테스트 | 40 passed (12.5초) | `pytest -q tests` |

---

## 5. 테스트·수치·원고·문서 교차 감사

| 항목 | 결과 |
|---|---|
| `verify_theory.py` | 13/13 groups PASS, 1522 checks, 최대 잔차 2.04e-07(quadrature; 매크로 2.0e-07), MC 0.0139×100 SE. 재실행 결과 `results/theory_verification.json`이 원본과 바이트 동일 |
| `verify_bib.py`(라이브) | PASS, 25 entries (arXiv 13, DOI 12), 25 matched(제목·저자 전원·연도), 25 cited, 미인용 0. 재실행 결과 원본과 바이트 동일 |
| `check_numbers.py --json` | PASS (0 mismatches): 매크로 154, 표 18, 수식 주장 26/26, PDF 21쪽, 미사용 매크로 0, 미정의 매크로 0, PDF 누락 0, control-word+digit 0, prose number 불일치 0, 표/매크로 재생성 불일치 0, part provenance 0 문제 |
| 테스트 공허 단언 | **1건 발견(m-8)**: `tests/test_circuit.py:275` `assert th.fold_load_capped(2, P) == pytest.approx(th.fold_load_capped(2, P))` — 자기 자신과의 비교(항상 참). 그 밖 39개 테스트 함수는 실질 단언. `or True` 류의 눈속임은 없음. 같은 파일 95행의 `hasattr(Qr,"rho_sat")` 분기는 죽은 코드 |
| `src/verify_theory.py` | 실질적 독립 경로(고정점 반복, 미분 이분법, 브루트포스 합성곱, 구적법, 전수 탐색, 직접 포아송 합, 유한차분, 몬테카를로). 단, tricritical 검사는 r≤1 클램프 때문에 a=3만 실행되고 a=0.5,1,2는 조용히 건너뜀; u_min 검사도 a=0.5 누락(m-9). `if False` 데드 코드 2곳 |
| `formula_claims.py` | 본문 수식 26개 스니펫을 main.tex에서 찾고 3개 모수점에서 수치 대조. 단, 문구 스니펫 일치만 보므로 "Table caption/문장에 다른 의미의 매크로를 붙인" 오류(M-2, M-3)나 Table 2의 식 오류(M-4)는 잡지 못함(감사 설계의 한계) |
| Tectonic PDF 재빌드 | exit 0, **warning 0건**(Fontconfig 안내 1줄 제외), 21쪽, 저장 PDF와 21쪽 전부 텍스트 동일. 해시 차이는 PDF 생성 시각 메타데이터뿐(20261219101507 → 20261219103150) |
| 그림 재생성 | fig2, fig3, fig4는 `figures/`·`latex/figures/` 모두 바이트 동일. **fig1만 424/1,169,754 픽셀 차이(m-6)** — 저장본 (b) 패널의 5번째 파랑 마커가 r≈0.80(y≈1.001)인데, 현행 결과·등록부는 r=0.78(y=0.9881)이다(저장본은 구 r=0.80 스위프 시점의 그림). 시각적으로는 약 2px 이동으로 거의 보이지 않지만 `AUDIT_CHECKLIST.md`의 "[x] Figures regenerated after the last results change"는 사실과 다르다 |
| ZIP 무결성 | `testzip()` None, 219 entries, 정렬됨, 단일 접두폴더, 캐시·로그 0, 폴더와 전 바이트 일치, 원본 폴더에서 재구축한 ZIP과 바이트 동일(`567d1b4a…d84a4`). 결과 parts 167개 포함 |
| ZIP 개인정보/절대경로 | 실제 유출 0건(스캔: `<workspace>`, `/home`, `/Users`, `C:\`, 이메일, 전화번호, `<REDACTED_NAME>` 등). `@NewtechforLife`(저자 공개 핸들)만 의도대로 3개 파일에 존재. 정규식 오탐(JSON 부동소수→전화번호 패턴, PDF 이진열)은 허위 |
| 원고↔README↔국문요약↔INDEX 대조 | README/README.ko/manuscript_kr은 핵심 수치·쪽수(21)·표(18)·그림(4)·매크로(154)·검사(1522)·조건(167; 80/87)·시드(30)·SHA-256·참고문헌(25; 13/12)·테스트(40)에서 모두 일치. **불일치**: RESEARCH_INDEX S18 2곳(m-7), "subcritical 1–2%" 서술(m-5), fig1 미갱신(m-6) |

---

## 6. 결함 목록

### 6.1 치명 (Critical) — 0건

핵심 결과를 무효화하거나 조작·날조로 볼 만한 결함은 없다. 167개 조건의 모든 수치가 결정론적으로 재현되고, 편차·신뢰구간·시드 평균·조건 해시가 서로 정합하며, 이론의 기준값은 독립 재유도와 일치한다.

### 6.2 중대 (Major) — 5건 (공개 전 수정 필수)

| ID | 위치 | 근거 | 수정 권고 |
|---|---|---|---|
| **M-1** | `latex/main.tex:316`(명제 1 증명), `latex/main.tex:857–864`(Lemma 1 및 증명) | `G′(x)=αux^α/(1−ux^α)=(α+1)ux^α−1`은 **거짓**. 고정점에서 `G′(x)=αux^α/(1−ux^α) > 0`. 기준 x_-=0.656620에서 참값 0.188735 vs 인쇄식 −0.741310; 접힘 x⋆에서 인쇄식은 0, 참값은 1. 인쇄식을 쓰면 `|G′|<1 ⇔ (α+1)ux^α<2 ⇔ x<2^{1/α}x⋆`가 되어 "x<x⋆"라는 결론 자체가 따라오지 않는다(예 x=1.1x⋆: 인쇄식 |0.21|<1이나 참 G′=1.352>1). 결론 `|G′|<1 ⇔ x<x⋆`은 참(독립 확인: 위반 0/2e5). | Lemma 1과 명제 1 증명에서 `=(α+1)ux^α−1`을 삭제하고 `G′(x)=αux^α/(1−ux^α)`, `G′<1 ⇔ ux^α<1/(α+1) ⇔ x<x⋆`(그리고 G′>0)로 다시 쓸 것. |
| **M-2** | `latex/main.tex:684`, `latex/tables/tab_fold_r.tex:17`(캡션, `src/build_tables.py` 생성문) | ρ=0.80 재시도확률 스위프에서 "임계가 기준 부하를 가로지르는 곳은 `r_c=\CasRCRho`=**1.646**"이라고 인쇄. 1.646은 **기준 ρ=0.60의 값**(u_c(0.6)=0.41152/q0)이다. ρ=0.80의 실제 교차점은 `u_c(0.80)=0.23148`, **r_c(0.80)=0.925926**. 표 자체(r=0.90: 임계 0.8114, storm 0/0; r=1.00: 임계 0.7698, storm 1/1)와 fig1(b)의 `r_c=0.926` 표시가 0.926을 가리킨다. 캡션의 "drops through the base load at r_c(ρ)=1.646 … jumps to saturation at r=1"도 이 오값에서 나온 잘못된 서술. | 새 매크로 `\CasRCRhoEight`(=0.926, `th.r_critical(P.with_(rho=0.80))`)를 만들어 본문 684행과 `tab_fold_r` 캡션에 사용하고, 캡션은 "임계가 ρ=0.80을 r_c(0.80)=0.926에서 가로지르므로 r=0.90까지는 과부하 저부하 가지(x=1.0972)이고 격자점 r=1.00에서 폭주한다"로 고칠 것. |
| **M-3** | `latex/main.tex:400–403` | "the critical drift is \CasDriftCritFix against \CasDriftCritFresh, a ratio of \CasDriftRatio"로 0.6347을 인쇄. 실제 임계오차 비는 0.2471/0.4280=**0.57735**(=1/√3). 0.6347은 기준 피크 **비율** 0.4215/0.6641이다(`build_tables.py`의 `drift_ratio = pv["dephase_fixed"]/pv["dephase_fresh"]`). RESEARCH_INDEX에도 "fixed-drift fraction … vs fresh …, ratio 0.6347"로 올바르게 적혀 있어, 매크로를 잘못된 문맥에 붙인 사례. | 문장을 "the critical drifts are 0.2471 and 0.4280 (ratio 0.577, =1/√k for k=3)"로 바꾸거나, `drift_crit_ratio=0.5774` 새 매크로를 정의해 붙이고 `\CasDriftRatio`는 "ratio of peak fractions" 문맥에서만 사용. |
| **M-4** | `latex/tables/tab_thresholds.tex` 2행(생성원 `src/build_tables.py:461–462`) | (a) "resonance peak, fresh jitter" 행의 공식이 고정 오차와 같은 `N·erf(1/(2√2 k s))`로 인쇄 — **√k 누락**(올바른 식 `N·erf(1/(2√(2k) s))`; 값 0.6641은 √k 식으로 계산됨). (b) 두 행 모두 공식에 `N·`을 붙였는데(피크 인원 843.0·1328.2) 값 열에는 **비율** `\CasDephFix`=0.4215, `\CasDephFresh`=0.6641을 인쇄 — 공식과 값의 차원 불일치. | fresh 행 공식을 `\mathrm{erf}(\frac{1}{2\sqrt{2k}\,s})`로 고치고, 두 행의 공식에서 `N`을 빼거나 값 열을 `\CasPeakFix/\CasPeakFresh`로 바꿀 것(본문은 "fraction 0.4215 (peak 843.0)"로 이미 올바름). |
| **M-5** | `latex/main.tex:295–299` 명제 1(iv)(식 `eq:ucrit`) | `u_c(ρ)=α^α/((α+1)^{α+1}ρ^α)` 및 `r_c=u_c/q0`가 전제(`r>1/(α+1)`)만으로 서술됨. **반례**: q0=1, α=2, ρ=0.90, r=0.5(전제 충족) → 식은 r_c=0.1829를 주지만, 그 r에서 접힘 x⋆=1.35>x_q=1(포화)이라 실제 임계는 경계값 `max_{x≤x_q}F(x)=1−r`에서 r_c=0.10. 숨은 조건: **`ρ(α+1)/α < q0^{-1/α}`**(임계점에서 접힘이 포화 전). 이 조건이 깨지면 임계는 포화 경계에서 나오며 `r_c = 1 − ρ/x_q`(위 반례: 1−0.9/1=0.10). 기준 q0=0.25에서는 모든 ρ≤1에 대해 1.5<2로 성립하므로 기준값 1.646은 영향 없음. | 명제 1(iv)에 "provided the fold at u_c is unsaturated, ρ(α+1)/α < q0^{-1/α}; otherwise the critical retry probability is set by the saturation boundary, r_c = 1 − ρ/x_q"를 명시하고, 검증 스크립트에 q0가 큰 경우(예 q0≥0.5)를 추가할 것. |

### 6.3 경미 (Minor) — 15건

| ID | 위치 | 내용·근거 | 수정 권고 |
|---|---|---|---|
| m-1 | `latex/main.tex:185` | `(\\emph{random placement})`가 이중 백슬래시여서 PDF 3쪽에 줄바꿈 뒤 `emphrandom placement`로 인쇄됨(pymupdf 텍스트에서 확인) | `(\emph{random placement})`로 수정 |
| m-2 | `latex/main.tex:145` | "Two-envidence CPU verification" 오타 | "Two-environment CPU verification" |
| m-3 | `latex/main.tex:380–384`, 706행 | 명제 2(iii) "for J≥1 obeys the local central-limit form"에 n 범위 없음. 상대오차 (n,J)=(1,1)+59.6%, (3,1)+22.8%, (1,9)+38.9%, (3,9)+6.9%, (n≥6,J=4)2.8% 이하. 본문 "slightly biased at n=3"도 J=1에서 +22.8%라 과소 | "for large n (within 3% for n≥6 and J≥4; poor for n≤2)"로 범위 명시. 표 10의 CLT 열에 J=1에서 큰 편차 주석 |
| m-4 | `latex/main.tex:369` | "a distinct permanent period is twice as good at cycle k" — 임계오차 비는 1/√k(0.577 at k=3; 2배가 되는 것은 k=4) | "√k times more tolerant"로 수정 |
| m-5 | `latex/main.tex:725`, `README.md:178`, `README.ko.md:129`, `RESEARCH_INDEX.json:3105` | "subcritical graphs still show a largest component of order 1–2%" — 실측은 0.8%, 1.4%, 2.5%, **5.3%**(b_perc_kappa_03, κ=1.8·λ=0.9, CI [0.044,0.064]) | "about 1–2% away from the threshold, up to about 5% near it (λ=0.9)"로 수정 |
| m-6 | `figures/fig1_fold.png`, `latex/figures/fig1_fold.png`, `latex/main.pdf`(그림 1), `AUDIT_CHECKLIST.md` | 미갱신 그림: 저장본 (b) 패널의 env-A 측정 마커가 r≈0.80(y≈1.001) 시점의 것(구 스위프)이고 현행 등록부는 r=0.78(y=0.9881). `make_figures.py` 재생성 시 fig2–4는 바이트 동일, fig1만 424/1,169,754 px 차이(마커 중심 1554.1→1570.1 px, 약 2 px). 시각 영향은 무시 가능하나 체크리스트 "[x] Figures regenerated after the last results change"가 부정확 | `python3 src/make_figures.py` 재실행 → `tectonic -X compile latex/main.tex` → `backend` 재패키징, 체크리스트 문구 유지 |
| m-7 | `knowledge/RESEARCH_INDEX.json:3115, 3073` | S18 validation "155 macros"(실제 154; 같은 항목 method에는 154로 적힘 — 내부 모순), key_numbers "cap 2 at rho=0.89 stable load **1.0800**"(실제 `\CasXsatRtwo`=1.1089, Table 7 closed form 1.1089·measured 1.1089) | 154, 1.1089로 수정 |
| m-8 | `tests/test_circuit.py:275, 95` | 공허 단언 `assert th.fold_load_capped(2, P) == pytest.approx(th.fold_load_capped(2, P))`(자기 비교, 항상 참). 95행 `th.rho_sat(Qr) if hasattr(Qr,"rho_sat") else …`는 `Params`에 `rho_sat`가 없어 항상 else(죽은 코드) | 275행을 실제 기대식(`(α−1)/α [1/(u(α−1))]^{1/α}`)과 비교하도록 교체; 95행의 hasattr 분기 제거 |
| m-9 | `src/verify_theory.py:141–147` | tricritical 검사 4개 중 a=0.5,1,2는 `rr=min(1, u_tc/q0)` 클램프로 u≠u_tc가 되어 조용히 건너뜀(a=3만 실행); u_min 검사도 a=0.5 누락. `if False` 데드 표현(verify_theory.py:141, build_tables.py:300). 1522 검사 수에는 미포함이므로 수치는 정직하나 커버리지가 과대 인식될 수 있음 | q0를 낮춘 보조 모수(r≤1이 되도록)로 모든 α에서 실행하게 하고, `if False` 제거 |
| m-10 | `latex/main.tex:450–452`(명제 3(iii) 증명) | 보호 노드(차수 ≥k0) 제거 후에도 `⟨k⟩=κ`로 나눈다고만 서술 — 정당화에는 스텁 희석확률 a=P(K≤k0−2)가 분자·분모에서 상쇄된다는 논증이 필요. 식은 옳음(독립 유도·환경 B 실측 1.720 vs 1.7103) | 한 문장으로 희석 논증 추가 |
| m-11 | `latex/main.tex:873–876`(Lemma 2 증명) | "multiply … by u and set y=ux²: u−y−3y²=0 after multiplying by u gives 1−y−3y²=0" 서술이 엉킴. 올바른 단계는 y=ux² 대입 즉시 1+y+y²−2y−4y²=1−y−3y²=0. 결과 y⋆=(√13−1)/6은 옳음 | 문장을 위 대입 한 줄로 교체 |
| m-12 | 원고 전반 | 표기 충돌: α=혼잡 지수(명제 1·3) vs α(k)=오작동률(명제 4) | 오작동률을 α_F(k) 또는 p_F(k) 등으로 개명 |
| m-13 | `latex/main.tex:460–461` | "one degree lower, at k0⋆+1, the branching factor is already 1.3370>1" — k0⋆+1=8은 더 높은 컷오프(보호 대상이 줄어 커버리지 0.2560으로 **감소**)라 "one degree lower"가 모호·오해 소지 | "one step further (k0⋆+1, protecting fewer nodes, coverage 0.2560)"로 수정 |
| m-14 | Table 2(`tab_thresholds.tex`, `build_tables.py:450`) | "fold load, unsaturated" 행이 바로 위 "fold load ρ_c" 행과 같은 식·같은 매크로 `\CasRhoC`(0.8607)의 중복. 기준에서는 두 값이 같음 | 행 삭제 또는 비포화/포화(경계) 두 양을 구분해 표기 |
| m-15 | `AUDIT_CHECKLIST.md:38` | "killer threshold k⋆=0 corner" — "trip threshold"의 오타로 보임 | 문구 수정 |

### 6.4 관찰 사항(결함 아님)

- **이벤트 일치 177/177**은 "storm" 56 + "over capacity" 55 + "resonance over" 43 + "giant flag(컷 0.08)" 16 + "targeted giant flag" 7의 합이며, 컷 0.08은 저자가 임의로 정한 값이고 대부분 사건이 경계에서 멀다. 결함은 아니지만 정량 증거로는 표의 잔차(대부분 0.005 이하, 최대 0.0521)가 주된 근거다.
- 명제 1(v)는 ρ_sat<ρ<ρ_c 구간에서 포화 평형이 이미 안정적으로 존재하는 **쌍안정(이력)**을 명시하지 않는다. "임계 위에서 점프"는 저부하 가지에 머무는 경로를 전제한다(유한 크기 잡음이 조기 전이를 일으킬 수 있음은 Remark에서 언급). 모형 설명을 한 줄 보강할 가치가 있다.
- 논문은 저자 측 검증만 수행했고 제3자 검증·동료심사·실배포 실험이 없음을 본문·README·초록에 일관되게 명시하고 있으며, 자체 점수나 공개 판정을 내리지 않았다(적절).
- `env_agg`/`env_graph` 구현, 확률분포(포아송 윈도, 기하 냉각·사고 지속, 균등 지터 합성곱, ER 본드 퍼콜레이션, 표적 제거)는 이론과 일치하며 결함을 찾지 못했다. 환경 A의 포화 폭주 처리(gen≥80 또는 x>40C), 환경 B의 원-슬롯 파이프라인도 의도대로 작동한다.

---

## 7. 점수 산정 근거와 권고

- **재현성·데이터 무결성 (만점)**: 격리 재실행 2회(워커 4·1) 바이트 동일, `--check` 변조 탐지 작동, 40 테스트 통과, `check_numbers` 0 불일치, PDF 텍스트 동일, ZIP 재구축 바이트 동일 — 감점 없음.
- **이론 정확성 (감점)**: 명제 1–6 결론과 기준값은 모두 옳다. 그러나 증명·보조정리의 거짓 항등식(M-1), 명제 1(iv)의 정의역 누락 및 반례(M-5), 증명 서술 2건(m-10, m-11)이 있다.
- **원고·표·문서 정합성 (감점)**: 본문·캡션의 수치 오귀속 2건(M-2, M-3), Table 2의 잘못된 수식·차원 혼동(M-4), LaTeX 오타 2건(m-1, m-2), 근사·서술 부정확 2건(m-3, m-4), 미갱신 그림 1건(m-6), 메타데이터 불일치 2건(m-7), 공허 테스트 단언 1건(m-8), 검증 스크립트 건너뜀 1건(m-9), 표기·표 중복 등.
- **종합 7.5/10, 판정 "보류(수정 후 공개)"**: 치명 결함 없음. M-1~M-5를 고치고(m-1~m-4, m-6, m-7 포함 권장) `build_tables.py → make_figures.py → Tectonic → check_numbers.py --json → build_package.py`를 재실행해 재감사하면 8.5~9점 수준의 공개 가능한 원고가 된다.

**공개 전 필수 체크리스트(권고)**
1. M-1: `main.tex` 316행, 858–864행의 도함수 항등식 교정.
2. M-2: `r_c(0.80)=0.926` 매크로 신설·본문 684행·`tab_fold_r` 캡션 교정.
3. M-3: 402–403행의 "ratio 0.6347" 문맥 교정(0.5774 또는 피크비 문맥으로).
4. M-4: `build_tables.py` 461–462행의 Table 2 두 행 공식 교정.
5. M-5: 명제 1(iv)에 비포화 조건 추가, 검증 스크립트에 q0 큰 경우 추가.
6. m-1, m-2, m-13, m-14 등 원문 수정 후 전체 재빌드·`check_numbers --json`·PDF 경고 0 확인·`build_package.py` 재실행.
7. m-6(그림 1 재생성), m-7(RESEARCH_INDEX 154·1.1089), m-8(공허 단언 제거), m-9(건너뛴 검사 복구).

---

## 8. 부록 — 검증 재현 명령과 관찰 기록

```bash
# 저장소 밖 격리 사본에서
cp -a TH-Lab/studies/2026-12-multi-agent-cascading-failure-circuit-breakers <workspace>/.verify_s18_tmp
cd <workspace>/.verify_s18_tmp && rm -rf .pytest_cache src/__pycache__ tests/__pycache__
python3 -m pytest -q tests                      # 40 passed (12.5 s)
python3 src/verify_theory.py                    # 13 groups, 1522 checks, max 2.04e-07
python3 src/experiments.py --check              # PASS, 0 problems
python3 src/experiments.py --force --workers 4  # 167 conditions, 16 s
python3 src/experiments.py --merge              # sha256=afc44614…2389fa (원본과 cmp 동일)
python3 src/experiments.py --force --workers 1  # 41 s, 동일 해시
python3 src/make_figures.py                     # fig2–4 동일, fig1 424 px 차이(m-6)
<workspace>/.tools/tectonic -X compile latex/main.tex   # exit 0, warning 0, 21 pages, 텍스트 동일
python3 src/check_numbers.py --json             # PASS, 0 mismatches (라이브 bib 포함)
python3 src/build_package.py                    # 219 files; 원본 폴더 재구축 ZIP과 바이트 동일
# 변조 시험: part의 meas.main.mean +0.01 → --check FAIL, --merge "refusing to merge"
```

- 변조 시험 후 원본 part로 복원하여 `--check` PASS 재확인.
- 격리 사본 `<workspace>/.verify_s18_tmp`는 검증 종료 후 삭제했다.
- 연구 저장소 파일은 읽기만 했으며(보고서 파일 본 건 제외), `git status`상 연구 폴더는 감사 전과 동일한 미추적 상태다.

---

## Round 2 (2차 재감사) — 2026-12-19

**대상**: `TH-Lab/studies/2026-12-multi-agent-cascading-failure-circuit-breakers/` (1차 감사 지적 수정본)
**재감사 일시**: 2026-12-19
**재감사자**: Study 18 작성·수정 에이전트 및 1차 감사와 분리된 제3자 적대적 독립검증 에이전트(2차)
**경계**: 격리 사본 `<workspace>/.verify_s18_r2_tmp`에서 전수 재실행·재감사한 뒤 삭제했다. 연구 코드·원고·`docs/`·`RESEARCH_INDEX.json`·`LESSONS_LEARNED.md`는 일절 수정하지 않았고 커밋·푸시도 하지 않았다. 이 보고서 끝에 이 Round 2 섹션만 추가했으며, 본문에 절대경로는 쓰지 않았다.

### R2.1 종합 결론

| 항목 | 결과 |
|---|---|
| **2차 종합 점수** | **9.0 / 10** (1차 7.5/10 → +1.5) |
| **최종 공개 가능 여부** | **공개 가능** — 치명 0·중대 0·미해소 0. 신규 경미 5건은 모두 문구·메타·개인정보 정리 사항으로 학술적 결론·수치·재현성에 영향 없음. 단, 아래 R2-n5(보고서 파일 내 성명 문자열 1건)는 사이트 공개 전 중립화 권고 |
| 치명 결함 | **0건** |
| 중대 결함 | **0건** (M-1~M-5 전건 해소 확인) |
| 미해소 결함 | **0건** (m-1~m-15 전건 해소 확인) |
| 신규 경미 결함 | **5건** (R2-n1~R2-n5; 모두 1줄~문구/메타 수준) |
| 결정론적 재실행 | **일치** — `--force --workers 4` 167조건, 병합 JSON SHA-256 `388c08f22d5bb225592c37dfbdc957f727d121f920873ca3ae3228166ca29975` 원본과 바이트 동일; `--check` PASS(0 problems); 원본 대비 재실행 후 전체 트리에서 달라진 파일은 `latex/main.pdf`(생성 시각 메타데이터)뿐 |
| 품질 게이트 | `pytest` 40 passed / `verify_theory` 13/13 groups·1572 checks PASS / `verify_bib` 라이브 25/25 / `check_numbers --json` PASS·0 mismatches(158 macros, 18 tables, 28 formula claims, 21 pages) / 표 18종·그림 8파일 바이트 동일 / Tectonic exit 0·경고 0·21쪽·텍스트 동일 / ZIP `testzip()` None·220파일 원본 폴더와 전 바이트 일치 |

**판정 요지**: 1차의 중대 5건(M-1~M-5)과 경미 15건(m-1~m-15)은 모두 실제로, 올바르게 수정되었다. 수정된 이론식·매크로·표 수식·캡션·그림·문서를 연구 코드를 쓰지 않은 별도 스크립트(50자리 mpmath, scipy, 수치미분, 브루트포스 탐색, 2×10^6 몬테카를로)로 재유도해 인쇄값과 대조했고 불일치를 찾지 못했다. 결정론적 재실행, 이론·수치·문헌·LaTeX·패키지 게이트 모두 통과했다. 남은 것은 R2-n1~R2-n5의 경미 사항뿐이며, 그중 R2-n5(1차 보고서 섹션에 검증 토큰으로 적힌 성명 문자열 1건)는 공개 패키지 ZIP에는 없으나 `RESEARCH_INDEX.json`의 산출물 목록에 보고서가 포함되어 있으므로 사이트 공개 전 중립화가 필요하다.

### R2.2 1차 중대 결함 M-1~M-5 해소 확인 (독립 수식·수치 검증)

| ID | 수정 위치(현행) | 독립 재확인 | 판정 |
|---|---|---|---|
| **M-1** | `latex/main.tex:324–325`(명제 1 증명), `886–892`(Lemma 1 및 증명) | 인쇄식 `G′(x)=αux^α/(1−ux^α)>0`(고정점 조건 `1−ux^α=ρ/x`). 기준 `x_-=0.656620`에서 중심차분 `G′`=0.1887347702 vs 해석식 0.1887347702(차 4.4e−11), 접힘 고정점 `x⋆=1.290994`(ρ_c=0.860663)에서 차분 1.00000000 vs 해석식 1.0. 400점 격자에서 `|G′|<1 ⇔ x<x⋆` 위반 0. 거짓 등호 `=(α+1)ux^α−1`은 삭제됨. `verify_theory.py` `fold_fixed_point`에 유한차분 대조(+37 checks)와 `formula_claims.py` `lem:deriv` 추가 확인 | **해소** |
| **M-2** | `latex/main.tex:708`, `latex/tables/tab_fold_r.tex:17`(생성원 `src/build_tables.py:539`) | 독립 계산 `u_c(0.80)=4/(27·0.64)=0.231481`, `r_c(0.80)=0.925926` = 인쇄 `\CasRCRhoEight=0.9259`. `r=0.925926`에서 접힘 `x⋆=1.20`, 접힘 부하 0.8000으로 정확히 ρ=0.80을 통과. `r=0.90`의 저부하 근 `x_-=1.09717`(표 1.0972), 임계 0.81144>0.80(폭주 0), `r=1.00` 폭주. 캡션의 "crosses the base load at r_c(0.80)=0.9259 … grid points up to r=0.90 remain on the overloaded low branch"가 표·계산과 일치. 기준 ρ=0.60의 `\CasRCRho=1.646`은 기준 문단(352행)에만 남음 | **해소** |
| **M-3** | `latex/main.tex:418–421` | 독립 계산: 피크 비율 0.421485/0.664076=0.634694(`\CasDriftRatio`), 임계오차 비 0.247100/0.427990=0.577350=1/√3(`\CasDriftCritRatio`, k=3). 두 비가 서로 다른 문맥(피크 비율 vs 임계 드리프트 비)에 분리 사용됨을 PDF 본문에서 확인 | **해소** |
| **M-4** | `latex/tables/tab_thresholds.tex` 2행(생성원 `src/build_tables.py:461–462`) | 인쇄식 fixed `erf(1/(2√2 k s))`, fresh `erf(1/(2√(2k) s))`(√k 복원, 두 행에서 N 제거, 값 열은 비율 0.4215·0.6641로 차원 일치). `k=3, s=0.30`에서 fresh 2×10^6 몬테카를로 `P(|Σ_{j≤3}ε_j|≤1/2)=0.664045` vs 공식 0.664076, fixed 0.421485. 모델 정의(ξ_i~N(0,s²), 고정 드리프트 kξ_i)와도 일치 | **해소** |
| **M-5** | `latex/main.tex:302–309`(명제 1(iv)), `330–333`(증명); `src/theory.py:240–255` | 명제에 비포화 조건 `ρ(α+1)/α<q0^{-1/α}`, 포화 경계 분기 `r_c=1−ρ/x_q` 명시. 반례 `q0=1, α=2, ρ=0.90`: 조건 1.35<1 불성립, 독립 브루트포스 이분법 `r_c=0.100000`(=1−0.9/1), 이때 `x⋆=1.34>x_q=1`, `r_c`에서 `max_{(0,x_q]}F=0.90`. 무작위 962개 모수 조합에서 조각별 공식 vs 브루트포스 위반 0. `r_critical` 코드도 전 정의역 조각별로 동일. `verify_theory.py`에 포화 경계 3개 모수 검증, `tests/test_circuit.py`에 반례 단언 추가. 기준 모수는 ρ≤1에서 `ρ·3/2≤3/2<2=q0^{-1/2}` 성립하므로 헤드라인 1.646 불변 | **해소** |

관찰(결함 아님): 명제 1의 도입 전제("the failure probability is not saturated at the fold, x⋆<x_q (equivalently r>1/(α+1))")는 전제로 두었지만 (iv)의 "otherwise" 분기는 `r_c<1/(α+1)`일 수 있어(반례 0.10<1/3) 문장 구조상 다소 어색하다. 수식 자체는 옳고 "otherwise" 문장이 예외를 명시하므로 논리적 오류는 아니다. 또한 `ρ>x_q`이면 인쇄식 `1−ρ/x_q`가 음수가 되는데 코드는 0으로 절단한다(정의역 ρ≤x_q에서만 의미).

### R2.3 1차 경미 결함 m-1~m-15 해소 확인

| ID | 현행 확인 내용 | 판정 |
|---|---|---|
| m-1 | `main.tex:189` `(\emph{random placement})` 단일 백슬래시; PDF 텍스트에 `emphrandom` 0건 | 해소 |
| m-2 | `main.tex:147` "Two-environment CPU verification" | 해소 |
| m-3 | `main.tex:395–397` "for large n (within 3% for n≥6 and J≥4, but poor for n≤2)"; `tab_res_unif` 캡션 주석. 독립 DP 검증: n≥6·J≥4에서 최대 상대오차 2.91%(n=7,J=5)로 3% 이내; n=3에서 J=1 +22.8%, J=2 +8.8%, J=4 +7.1%, J=9 +6.9% | 해소(문구 정밀도는 R2-n4 참조) |
| m-4 | `main.tex:384–385` "√k times more tolerant … (twice as tolerant at k=4)", `manuscript_kr.md:44` 동일 취지; √3=1.732, √4=2, 임계오차 비 0.57735 확인 | 해소 |
| m-5 | `main.tex:749–750`, `README.md:180–181`, `README.ko.md:132`, INDEX limitations; 새 매크로 `\CasSubcritMax=5.3`. 결과 JSON 실측 `b_perc_kappa_03`(κ=1.8, λ=0.9) 5.34%, 나머지 아임계 0.78/1.42/2.55%로 "멀면 1–2%, 가까우면 최대 5.3%"와 부합 | 해소 |
| m-6 | `make_figures.py` 재생성: `figures/`·`latex/figures/` 8개 PNG 전부 저장본과 바이트 동일(fig1의 r=0.78 점 포함). `check_numbers.py`가 그림 4종 재생성 대조를 수행(불일치 0). `AUDIT_CHECKLIST.md` 갱신 | 해소 |
| m-7 | `RESEARCH_INDEX.json` S18: 매크로 158, 검사 1572, 수식 주장 28, `r_c(0.80)=0.9259`, 임계오차비 0.5774, cap 2 at ρ=0.89 안정 부하 1.1089(=결과·매크로 `\CasXsatRtwo`), 155 macros·1.0800 제거 | 해소(INDEX 잔여 문구 2건은 R2-n2·R2-n3) |
| m-8 | `tests/test_circuit.py:299–305` 공허 단언이 실제 기대식 `(α−1)/α[1/(u(α−1))]^{1/α}`(α=2에서 1.1180, 독립 확인)과의 비교로 교체됨; `hasattr(Qr,"rho_sat")` 죽은 분기 삭제 | 해소 |
| m-9 | `verify_theory.py:152–166` tricritical·u_min을 `q0=u_tc/0.8, r=0.8` 재모수화로 α∈{0.5,1,2,3} 전부 실행(assert로 실행 확인); `if False` 데드 표현 2곳 삭제(grep 0건) | 해소 |
| m-10 | `main.tex:470–476` 명제 3(iii) 증명에 스텁 희석확률 `a=P(K≤k0−2)` 분자·분모 상쇄 논증 추가; 항등식 `Σ_{k<k0}k(k−1)p_k=κ²P(K≤k0−3)` 독립 확인 | 해소 |
| m-11 | `main.tex:902–905` Lemma 2 증명 `y=ux²` 대입 즉시 `1+y+y²−2y−4y²=1−y−3y²=0`(정확); 근 `(√13−1)/6` 확인 | 해소 |
| m-12 | `α_F` 개명: `main.tex`(9곳), `tab_breaker.tex`, `fig4` 축·캡션, `README.md:67` 반영. 단 `manuscript_kr.md:63`과 INDEX에 잔여(→ R2-n2) | 해소(잔여 경미 R2-n2) |
| m-13 | `main.tex:484–485` "one step further, at k0⋆+1 (protecting fewer nodes, coverage 0.2560), branching factor 1.3370>1", 756행 동일. 독립 계산 `pκP(Pois(6)≤5)=3×0.445681=1.33704`, 커버리지 `P(K≥8)=0.2560` | 해소 |
| m-14 | `tab_thresholds.tex`에서 "fold load, unsaturated" 중복 행 삭제(재생성 대조 확인) | 해소 |
| m-15 | `AUDIT_CHECKLIST.md:38` "trip threshold k⋆=0 corner"로 수정; 상태·체크박스 실측에 맞게 갱신 | 해소 |

### R2.4 결정론적 재실행·품질 게이트 실측

| 게이트 | 실측 결과 |
|---|---|
| 격리 사본 | 원본 222파일 → `<workspace>/.verify_s18_r2_tmp`에 복사(캐시 제거) |
| `experiments.py --check` | PASS (0 problems), 167 parts |
| `experiments.py --force --workers 4` | 167 conditions, 15초. 병합 JSON SHA-256 `388c08f22d5bb225592c37dfbdc957f727d121f920873ca3ae3228166ca29975` = 원본과 바이트 동일. `--merge` 재실행도 동일 해시, `--check` PASS |
| 결과 무결성 독립 재계산 | 조건 167·측정항목 313(폭주 조건 `a_fold_r_06`은 평균 None이 정상)·시드 30개, `mean=평균(seed)`, `lo≤mean≤hi` 위반 0. meta `code_sha256`=`a93687b3…f5109c9`=현행 코드 해시 |
| `pytest -q tests` | 40 passed (16.5초) |
| `verify_theory.py` | 13/13 groups PASS, **1572 checks**, 최대 잔차 2.04e−07(quadrature), MC 0.0139×100 SE. `results/theory_verification.json` 원본과 바이트 동일 |
| `verify_bib.py`(라이브) | PASS, 25 entries(arXiv 13, DOI 12), 25 matched, 25 cited, 미인용 0. `results/bib_verification.json` 바이트 동일 |
| `check_numbers.py --json` | **PASS (0 mismatches)**: 매크로 158, 수식 주장 28(n_fail 0), 표 재생성 0 불일치, PDF 21쪽, 미사용/미정의/PDF 누락/control-word+digit/prose 불일치/출처 문제 모두 0, 라이브 문헌 게이트 PASS |
| `build_tables.py` | 158 macros, 18 tables 생성 → `macros.tex`+표 18종 전부 원본과 바이트 동일 |
| `make_figures.py` | 그림 4종 재생성 → `figures/`·`latex/figures/` 8파일 전부 바이트 동일 |
| `tectonic -X compile latex/main.tex` | exit 0, **경고 0**(환경 Fontconfig 안내 1줄 제외), 21쪽. 저장 PDF와 21쪽 전부 텍스트 동일; 바이트 차이는 생성 시각 메타데이터(`D:20261219113533` vs `D:20261219112202`)뿐 |
| ZIP | `testzip()` None, 220파일, 정렬됨, 단일 접두폴더, 캐시·로그 0. ZIP의 220파일 전부 원본 폴더와 바이트 일치. 폴더에서 빠진 파일은 `independent_verification_report.md` 1개뿐(현재 1차 보고서; `build_package.py` `INCLUDE_TOP`에 없어 설계상 제외) |
| 전체 트리 재대조 | 재실행·재빌드 후에도 222파일 중 달라진 것은 `latex/main.pdf` 1개(생성 시각 메타데이터)뿐 |
| 누출 스캔 | 작업공간 절대경로·홈·사용자 디렉터리 표기 0건, `C:\` 드라이브 표기 0건, 이메일 0건. 전화번호 정규식 50건은 JSON 부동소수 부분문자열(예: `0.01041666666`) 오탐. **성명 문자열 1건**이 `independent_verification_report.md` 119행(1차 섹션)에 검증 토큰으로 존재(→ R2-n5); ZIP 내 0건. 공개 핸들 `@NewtechforLife`만 의도대로 존재 |

### R2.5 2차에서 새로 찾은 경미 결함 (5건)

| ID | 위치 | 내용·근거 | 수정 권고 |
|---|---|---|---|
| **R2-n1** | `latex/main.tex:409`(명제 2 증명) | "for fresh jitter the offsets `k^{-1}Σ_j ε_j` have variance `k s^2`" 문장이 정규화와 분산이 서로 맞지 않음. ε_j~N(0,s²) iid이면 `k^{-1}Σ ε_j`의 분산은 `s²/k`이고, 인쇄 공식 `erf(1/(2√(2k) s))`에 맞는 것은 `Σ_{j≤k} ε_j`(분산 `k s²`)임. 결론·수식은 옳고 증명 문구만의 오류 | "the offsets `Σ_{j≤k} ε_j` have variance `k s^2`"로 수정 |
| **R2-n2** | `manuscript_kr.md:63`; `knowledge/RESEARCH_INDEX.json` 3048행 method("d beta/d alpha")·3068행 key_numbers("alpha = 0.2642") | m-12의 `α_F` 개명이 국문 요약과 INDEX에 덜 반영되어 혼잡 지수 α와 오작동률 α가 같은 기호로 남음 | `dβ/dα_F`, `alpha_F = 0.2642`로 통일 |
| **R2-n3** | `knowledge/RESEARCH_INDEX.json` 3048행 method 끝부분 | "Author-side verification only: no third-party independent verification, no human peer review …" 문구가 같은 항목의 limitations·validation에 기록된 "1차 제3자 독립검증 완료·전건 수정"과 모순(2차 재감사 미수행만 사실) | "author-side plus a completed first-round third-party verification whose defects were fixed; independent re-verification, peer review and deployment tests not performed" 취지로 교체 |
| **R2-n4** | `latex/main.tex:729–730`, `latex/tables/tab_res_unif.tex:17`(캡션) | "local-CLT column overstates it by about 7–9% at n=3, J≥2"가 표의 J=8/15/30에서 각각 +6.6/+6.6/+6.4%(J=2 +8.8, J=4 +7.1)로 조금 과대 | "about 6–9%" 또는 "up to about 9%"로 완화 |
| **R2-n5** | `independent_verification_report.md:119`(1차 섹션) | 개인정보 스캔 목록에 사용자 실명 문자열이 검증 토큰으로 1회 인쇄됨. ZIP 공개 패키지에는 포함되지 않으나 `RESEARCH_INDEX.json` S18 `artefacts`에 이 보고서가 있어 사이트에 공개될 경우 노출됨 | 1차 섹션 해당 단어를 "성명 토큰" 등 중립 표기로 치환 |

그 밖의 관찰(결함 아님): ① ZIP이 `independent_verification_report.md`를 담지 않아 public package 안에서 `audit_response.md`가 그 파일을 가리키지만, ZIP 문서 어디에도 "패키지에 보고서 포함" 주장은 없다. ② Prop. 1(iv) 도입 전제와 "otherwise" 분기의 문장 어색함 및 `ρ>x_q`에서 인쇄식 음수/코드 0 절단은 위 R2.2 관찰 참조. ③ "√k times more tolerant of drift" 표현은 방향이 모호하나(R2-n: 정량 비 √k·k=4에서 2배는 정확) 첫 감사 m-4 권고 문구를 따른 것.

### R2.6 점수 산정과 최종 권고

- **재현성·데이터 무결성 (만점)**: 격리 `--force` 재실행 병합 해시 바이트 일치, `--check` PASS, 40 테스트, 1572 이론 검사, 25/25 문헌, 수치 감사 0 불일치, 표·그림·이론 JSON 바이트 일치, Tectonic 경고 0·21쪽, ZIP 전 파일 바이트 일치 — 감점 없음.
- **이론 정확성 (만점)**: M-1·M-5 수정이 옳고 독립 재유도·반례로 확인됨. 단, 명제 2 증명의 신선 지터 정규화 문구 1건(R2-n1)이 문구 수준 결함.
- **원고·문서 정합성 (소감점)**: m-1~m-15 전건 해소. 잔여는 표기·메타 문구 3건(R2-n2~n4)과 보고서 내 성명 토큰 1건(R2-n5).
- **2차 종합 9.0/10, 판정 "공개 가능"**(1차 7.5 → +1.5): 치명·중대·미해소 0건. 발행 전 R2-n1~R2-n5(특히 R2-n5 성명 토큰 중립화)를 정리하면 감점 요소가 사실상 소거된다. R2-n1~R2-n4는 문구 수정이라 재빌드·재실행 없이도 논문 수치·표·그림이 변하지 않으며, `main.tex` 수정 시에는 통상 절차(`build_tables`→`make_figures`→Tectonic→`check_numbers --json`→`build_package`)로 재확인하면 된다.

### R2.7 부록 — 2차 재감사 재현 명령

```bash
# 저장소 밖 격리 사본에서(<workspace>는 작업공간 루트를 뜻함)
cp -a TH-Lab/studies/2026-12-multi-agent-cascading-failure-circuit-breakers <workspace>/.verify_s18_r2_tmp
cd <workspace>/.verify_s18_r2_tmp && rm -rf .pytest_cache src/__pycache__ tests/__pycache__
python3 -m pytest -q tests                  # 40 passed (16.5 s)
python3 src/verify_theory.py                # 13/13 groups, 1572 checks, max 2.04e-07
python3 src/experiments.py --check          # PASS, 0 problems
python3 src/experiments.py --force --workers 4   # 167 conditions, 15 s
python3 src/experiments.py --merge          # sha256=388c08f2…ca29975, 원본과 바이트 동일
python3 src/build_tables.py                 # 158 macros, 18 tables (원본과 바이트 동일)
python3 src/make_figures.py                 # 그림 4종×2 경로, 원본과 바이트 동일
<workspace>/.tools/tectonic -X compile latex/main.tex  # exit 0, warning 0, 21 pages, 텍스트 동일
python3 src/check_numbers.py --json         # PASS, 0 mismatches (158 macros, 28 claims, 21 pages)
python3 src/verify_bib.py                   # PASS 25/25 (live arXiv/Crossref)
```

- 격리 사본 `<workspace>/.verify_s18_r2_tmp`는 재감사 종료 후 삭제했다.
- 연구 저장소에서 수정한 파일은 이 보고서 파일 하나뿐이며(끝에 이 Round 2 섹션 추가), 커밋·푸시는 하지 않았다.
