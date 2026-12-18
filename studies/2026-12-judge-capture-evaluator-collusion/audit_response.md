# 감사 응답 — 독립검증 결함 일괄 수정 (Study 12)

대상: `studies/2026-12-judge-capture-evaluator-collusion/`
감사 문서: `independent_verification_report.md` (제3자 적대적 독립검증 2026-12-18: 1차 6.5/10, 수정본 Round 2 재감사 8.6/10)
수정일: 2026-12-18 · 수정 범위: 1차 결함 수정 + Round 2 권고 수정, 사이트 `TH-Lab/docs/` 게재·커밋·푸시

## 0. 요약

| 등급 | 건수 | 상태 |
|---|---|---|
| 치명 (C) | 1 | **해소** — 146개 조건 전수 재실행 2회, 병합 JSON 바이트 동일, part별 코드·조건 해시로 낡은 part 차단 |
| 중대 (M) | 6 | **전건 해소** — 동일 수준 비교, 조건부 명제·반례 셀, 수렴 실패로 정정, 그림 기준선 통일, 감사 재귀 순서 일치 |
| 경미 (m) | 11 | **전건 해소** — 캡션·라벨·문장·오류 1건·검증 항등식·독립성 범위 |

수정 후 재검증: `pytest -q tests` 41 passed · `verify_theory.py` 17/17 PASS · `verify_bib.py` PASS
(20/20) · `check_numbers.py --json` PASS(0 mismatches, 9 게이트) · `tectonic` PDF 21쪽, Overfull·
Underfull·미정의 참조·BibTeX 오류 0 · `build_package.py` · `platform/audit_repo.py` PASS.

병합 결과 SHA-256(두 번의 전수 재실행에서 동일):
`091d4f80a82bf2ef3367373e33bd6d4d103568f80065c99ffeeef990a44cd0df`
(이전 공표값 `4857284f…`는 구버전 코드로 만든 12개 part가 섞인 값이었다.)

---

## 1. 치명 결함

### C-1 · 저장된 결과가 현재 코드로 재현되지 않았다 (해소)

- **적출 내용**: 139개 part 중 12개(고정정책 스트림: `stream_eta_*`, `stream_nu_*`, `stream_can_*`)가
  200라운드 시절 산출물이었다. `env_stream.py`의 `T_ROUNDS`를 200→400으로 바꾼 뒤 그 12개를 다시
  돌리지 않았고, 병합 SHA-256이 공표값과 달랐다. "전수 재실행이 바이트 동일"이라는 검증표·부록의
  주장이 사실이 아니었다.
- **수정**
  1. `src/experiments.py --force`로 **146개 조건 전부**를 현재 코드(400라운드)로 재실행하고
     `--merge`. 이 작업을 **두 번** 반복해 병합 JSON이 바이트 동일함을 확인했다
     (`cmp` 일치, SHA-256 `091d4f80…`).
  2. **구조적 재발 방지(게이트 코드화)**: 모든 part 파일에 provenance를 기록한다 —
     `code_sha256`(theory·env_static·env_stream·experiments 4개 파일), `code_files`(파일별 해시),
     `condition_sha256`(조건 정의·시드·실행 상수), `constants`(T_ROUNDS·ITEMS_PER_ROUND·LATE·
     N_SEEDS·B_BOOT·N_ITEMS·SEED_BASE). `--merge`는 해시가 다른 part가 하나라도 있으면
     병합을 거부하고, `python3 src/experiments.py --check`가 같은 검사를 단독으로 수행한다.
     `check_numbers.py`의 **9번째 게이트**가 저장된 part 전체와 병합 JSON의 `meta.code_sha256`을
     현재 코드와 대조한다. 단위 테스트
     `test_every_part_records_its_provenance_and_the_merge_matches`가 같은 것을 고정한다.
  3. `--force` 실행 시 레지스트리에 없는 고아 part를 삭제해, 격자점 이름이 바뀌어도 옛 part가
     남지 않게 했다.
  4. 재실행 데이터로 `build_tables` → `make_figures` → `tectonic` → `check_numbers` →
     `build_package` 전 구간을 새로 빌드했다. README·README.ko·AUDIT_CHECKLIST·부록·RESEARCH_INDEX의
     재현성 문장과 SHA-256을 새 값으로 통일했다.
- **영향**: 결론 수치는 3자리에서 거의 같다(최대 이동 0.005 수준: 스트림 패널 편차 0.0058→0.0021,
  관용 편차 0.0030→0.0001). 과학적 결론은 바뀌지 않았고, **재현성 주장 자체가 이제 사실**이다.
- **교훈**: `L-81`(분할 결과의 출처 해시)로 게이트화했다.

---

## 2. 중대 결함

### M-1 · 포획 통과율 편차 0.0787은 서로 다른 두 양의 비교 (실제 0.0041) — 해소

- **적출 내용**: `src/build_tables.py`의 `dev_capture_pass`가 **심판 수준** `p_star_panel`(0.723 등)에서
  **패널 수준** 실측 수락률(0.800)을 빼서 0.0787을 만들었다. 같은 수준끼리 비교하면 0.0041이다.
  같은 수치가 원고 0.0787 / README·국문요약·INDEX 0.0079로 세 값으로 적혀 있었고, §4.9는 그 편차를
  "발견"이라며 정당화했다.
- **수정**: 비교를 `panel_pass(J, p_star_panel, ρ)` 대 실측 패널 수락률로 바꿨다. 새 값 **0.0041**
  (최대 셀 `cap_k_03`: 0.6540 대 0.6581). `main.tex` 초록·§4.1·§4.9, `tab_verif`, README 두 종,
  `manuscript_kr.md`, `RESEARCH_INDEX.json`을 모두 0.0041로 통일했고, §4.9의 정당화 문장은
  "모든 행이 같은 수준을 비교한다"는 설명으로 교체했다. `tab_verif` 캡션에도 명시했다.

### M-2 · 명제 5의 "어느 계열도 단독 과반 금지"가 포획 구간에서 역전 — 해소

- **적출 내용**: p = 0.606에서 (3,2) 패널이 0.646으로 가장 안전하고, 계열을 쪼갤수록 나빠진다.
  규칙은 p < 1/2에서만 성립한다. 표 6이 p ≤ 0.45만 담아 역전을 보여주지 않았고, 논문 자신의
  표 8(혼합 패널 0.664 > 무방어 0.654)과 모순되었다.
- **수정**
  1. 조건 등록기에 **p = 0.606 행 4개**를 추가했다(조건 146개). 표 6에 `‡` 표시로 반영:
     (5) 0.6540, (3,2) 0.6462, (2,2,1) 0.6640, (2,1,1,1) 0.6717.
  2. 명제 5를 "**절반 선 아래에서만** 어느 계열도 과반을 차지하면 안 된다. 위에서는 순서가
     뒤집혀 계열을 퍼뜨릴수록 나빠지고, 가장 안전한 혼합 패널은 오히려 과반 계열을 유지한 것이다"로
     고쳤다.
  3. §4.4 서술·논의 (v)·README 두 종·국문요약 §4.4의 규칙을 조건부로 바꿨다.
  4. `verify_theory.g_block`에 `rule_p030`(아래: 분산이 도움) / `rule_p606`(위: 역전)을 기록하고
     두 부등식을 단언했다. 단위 테스트 `test_mixed_panel_design_rule_reverses_above_one_half` 추가.

### M-3 · "패널 최적 노력이 항상 심판 최적보다 크다"는 무조건 주장 — 해소

- **적출 내용**: 명제 3은 Λ(p(a*)) > 1이라는 조건부인데, 서론·결론·요약은 무조건 서술했다.
  k ∈ (1.5546, 1.65)에서 a*_J = 0 < a*이고, 패널 목적함수는 국소최대가 2개이며, 패널의 포획 방지
  가격 1.4395가 단일 심판의 1.65보다 낮다(Λ(p0) = 0.872 < 1). 실험 격자가 1.00과 1.65 사이를
  비껴 이 구간을 한 번도 밟지 않았다.
- **수정**
  1. 실험 격자에 **k = 1.56 셀**을 추가하고 이론 기록에 `n_local_maxima`, `local_maxima`,
     `corner_gap`, `lambda_at_pstar`를 저장했다. 표 2에 이 셀과 `†` 표시, 마지막 열을
     Λ(p(a*))로 바꿔 조건이 깨지는 것이 표에서 바로 보이게 했다(1.56 행: 0.968).
  2. 서론 불릿·§4.3·결론·README 두 종·국문요약을 조건부로 고쳤다: 조건이 성립할 때 0.337 → 0.447,
     깨질 때 a*_J = 0 < a* = 0.019, 두 국소최대(0과 약 0.109)의 보수 차 0.0006.
  3. 패널 포획 방지 가격 VΔκΛ(p0) = **1.4395**를 표 1·본문·README에 명시하고, 깨끗한 쪽에서는
     패널이 포획을 **덜** 이익으로 만든다는 방향을 밝혔다(초기 서술은 방향이 반대였다).
  4. `verify_theory.g_a_star_panel`이 k_flip = 1.5545848을 이분법으로 찾고, k = 1.56에서
     a*_J = 0 < a*, 국소최대 2개를 단언한다. 단위 테스트
     `test_panel_optimum_reverses_where_lambda_is_below_one` 추가.

### M-4 · Q-학습자(§4.8) 해석이 데이터로 반증됨 — 해소

- **적출 내용**: "근시안 학습자가 자기가 만든 관용에 반응해 다른 고정점에 도달한다"는 기제 주장은
  데이터로 지지되지 않는다. 실제로는 수렴 실패(과잉 투자·시드 분산)다. 또 "작은 래칫에서는 장기
  최적에 가깝다(0.400 대 0.375)"도 η = 0.05 한 셀에서만 성립한다.
- **수정**
  1. 기제 문장을 삭제하고 **수렴 실패**로 보고했다. 비교 기준을 "학습자가 실제로 만든 관용 b에서의
     최적 반응"으로 바꿔 같은 상태에서 채점했다.
     - η = 0(수렴 기준선): 늦은 노력 0.529 대 최적 반응 0.447, 30시드 중 14개가 +0.1 초과,
       보수 손실 0.0064(1.7%).
     - η = 0.20: 관용 1.141(노력 없이도 심판 통과율 0.732), 최적 반응 0, 학습자 0.570,
       보수 0.485 대 0.812 → 손실 0.327(40.2%), 30/30 과잉 투자.
  2. **민감도 실험 2개를 신설**했다(α = 0.10, ε = 0.10, 21팔, 2000라운드). η = 0.20에서 0.276
     (구간 0.245–0.308)로 장기 최적 0.254에 접근하고 손실이 0.092(13.0%)로 줄며 관용도 0.552로
     내려온다. 즉 첫 결과는 수렴 실패다.
  3. 한계 절·README 두 종·국문요약·INDEX limitations를 "근시안"에서 "기준 학습률에서 미수렴"으로
     바꿨다. 표 10에 민감도 행을 추가하고, 단위 테스트
     `test_learner_did_not_converge_and_the_sensitivity_run_does`가 방향을 고정한다.
  4. 새 매크로: `JcLearnBase*`, `JcLearnHi*`, `JcLearnSens*`(값은 표 10·본문).

### M-5 · 그림 5(a) 기준선이 다른 양 (궤적은 심판 수준, 점선은 패널 수준) — 해소

- **적출 내용**: 궤적 `traj_mean`은 심판 수준 p(a,b)인데 점선은 패널 수준 `p_ss_panel`에 그려져,
  모형이 3–8pp 과대예측하는 것처럼 보였다.
- **수정**: `src/make_figures.py` fig5(a)의 기준선을 `p_ss`(심판 수준)로 바꾸고, 축 이름을
  "judge-level pass rate"로, 제목·범례(`p_∞ (closed form)`)·캡션을 "심판 수준 궤적과 심판 수준
  정상상태, 패널 수준 P_A는 다른 양"으로 명시했다. 재생성 후 육안 확인: 네 궤적이 각자의 점선에
  소수 넷째자리까지 붙는다(0.5575/0.6361/0.6826/0.7264).

### M-6 · 명제 8 후반부(감사 하 정상상태) 공식이 시뮬레이터와 다름 (8.6%) — 해소

- **적출 내용**: 코드는 적발 시 `b ← (1−νc)b`를 **먼저** 적용하고 그다음 `b ← (1−ν)b + ηa`를
  적용한다. 구현 고정점은 `ηa/(ν + νc(1−ν)Φ)`인데 원고 식은 `ηa/(ν + νcΦ)`여서 a = 0.35에서
  0.03857 대 0.03552(8.6%)였다. 실측 0.03854는 구현값과 일치했으므로 표 12의 0.0030 편차는
  잡음이 아니라 이 구조 차이였다.
- **수정**: 구현(코드)을 기준으로 삼아 **식 (3)과 정상상태 식을 구현 순서로 고쳤다**
  (`b_{t+1} = (1−ν)(1−ν_c·1{flag})b_t + ηa_t`, `b = ηa/(ν+ν_c(1−ν)Φ(b))`). `theory.ratchet_fixed_point`도
  같은 식으로 수정했고, `verify_theory.g_ratchet`이 (i) 구현 재귀를 반복해 같은 고정점에 도달,
  (ii) 교차점 1개, (iii) (1−ν)를 뺀 식의 값 0.0355를 함께 기록한다. 표 9·표 12·본문·국문요약의
  수치를 재생성했고, 스트림 관용 편차는 **0.0030 → 0.0001**로 줄었다. `formula_claims`에
  식 (3)·감사 고정점 항등식을 추가했다(9개 수식 × 3개 파라미터 점).

---

## 3. 경미 결함 (11건 전건 수정)

| ID | 위치 | 수정 내용 | 확인 |
|---|---|---|---|
| m-1 | 그림 6 캡션 | "p=0.45는 임계값 아래라 사실상 안 보인다" → "임계값 τ_d=0.40을 겨우 넘으며 90% 검정력에 배치 152개가 필요하고, p=0.70은 10개" | 캡션·매크로(JcNReqFourFive/JcNReqSevenZero) |
| m-2 | 그림 4 범례 | 교차 감사 비율 0.719를 p=0.30 막대에 재사용 → 막대마다 실제 비율을 표시(π=0.719 / π=0.506, 회전 s=0.25/0.50/1.00) | 재생성 그림 육안 확인 |
| m-3 | `tab_ratchet` 캡션 | 하드코딩 "400-round" → 각 조건의 `T`에서 읽어 캡처(현재 400). 스트림 조건 hyper에 T·items를 명시해 지평 변경 시 캡션·해시가 함께 바뀐다 | 표 9 캡션 |
| m-4 | §4.5 | "τd의 1/3로 낮추면 최소 배치가 몇 배" → τ=1/3에서 21개(2.1배), τ<p0이면 어떤 배치도 5% 예산을 못 지킴 | JcNMinThird=21, JcNMinRatio=2.1 |
| m-5 | §4.6 | "회전 전량이 둘 중 어느 것보다 싸다"(0.130 > 0.110) → "메뉴에서 가장 낮은 통과율을 약 5분의 1 더 비싼 0.130으로 산다" | JcDefRotOneCost/JcDefBlindCost |
| m-6 | `latex/refs.bib` 2행 | 주석 안의 `@misc`가 항목으로 읽혀 BibTeX 오류 1건 → 주석에서 항목형 토큰 제거 | BLG 오류 0 |
| m-7 | 초록·서론·국문·README | "1.79명 값어치"가 분산 등가임을 명시하고, 오류 등가로는 p=0.45에서 약 3명임을 병기(§4.4, 표 캡션, README 표) | JcEffErrFive=3, `err_equivalent_judges` |
| m-8 | `tab_verif` | 방어 비교 "20 cells" → 40셀(20조건 × 2 항목 종류)로 수정, 캡션에 설명 | 표 12 |
| m-9 | `tab_canary` | n=5 행 오탐 0.0579(5% 예산 위반)에 `§` 표시와 캡션 설명을 추가(선언 배치가 이보다 작지 않은 이유) | 표 7 |
| m-10 | `verify_theory.g_panel_forms` | 첫 비교가 정의상 항등식 → **2^J 결합 분포를 유리수로 전수 열거**하는 독립 경로로 교체하고 카탈란 형태와 비교. "17개 독립 검증" 표현은 "17개 검증 그룹"으로 정정 | 그룹 PASS, 라벨 수정 |
| m-11 | `env_static`/`env_stream` | "두 독립 시뮬레이터"의 독립성 범위를 한계 절·README·부록에 명시: 코드 경로·시드·난수 스트림은 독립이나 패널 샘플러는 같은 중첩 충격 구성이고 정적 환경의 최적화·방어 MC가 `theory`의 확률 함수를 호출한다 | 문서 |

추가로 감사 §10의 권고에 따라 초록의 "The concrete decisions the paper changes are"를
"would change, if the parameters were estimated for a deployed judge"로 낮췄다.

---

## 4. 저장소 밖 재검증 절차(재현용)

```bash
cd studies/2026-12-judge-capture-evaluator-collusion
python3 src/experiments.py --force && python3 src/experiments.py --merge   # 2회 반복 → 바이트 동일
python3 src/experiments.py --check          # part provenance
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/build_tables.py && python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json         # 9 gates
python3 -m pytest -q tests
python3 src/build_package.py
python3 ../../platform/audit_repo.py        # AUDIT PASS
```

## 5. 하지 않은 것 (남은 한계)

- **인간 동료심사·전문가 검토 없음.** 모형 선택(중첩 충격 혼합, 지수형 포획 채널, 선형 비용)의
  적절성은 이 수정과 두 차례 감사로 검증되지 않는다.
- **실제 LLM 심판·현장 실측 없음.** (p0, pmax, κ, ρ)를 배포 시스템에서 추정하지 않았으므로
  "어떤 실무 결정이 바뀌는가"는 여전히 조건부 가설이다.
- **두 감사는 같은 종류의 도구를 썼다.** Round 2는 수정본을 격리 사본에서 재감사해 8.6/10(치명 0·
  중대 0·경미 6건)을 주었고(§6), 그 경미 6건과 m-11은 이 판본에서 수정했다. 다만 1차와 2차
  감사 모두 독립 코드·정확 열거·전수 재실행을 쓰는 자동 검증이므로 같은 맹점을 공유할 수 있다.

---

## 6. Round 2 (2차 독립 재감사) 권고 수정 내역

Round 2는 수정본을 격리 사본에서 재감사해 **8.6/10**(치명 0·중대 0, 경미 6건 R2-4~R2-9)을 주고,
1차 경미 11건 중 m-11이 미해소임을 확인했다. 이 판본은 그 권고를 다음과 같이 모두 반영했다.

| ID | 지적 내용 | 수정 | 확인 |
|---|---|---|---|
| R2-4 | `manuscript_kr.md` §3 "관용 5.5%(0.0386 대 0.700)"가 서로 다른 조건 비교 | 같은 조건 비교 "22%(0.0386 대 0.175)"로 정정(영문 §4.7·README 두 종·INDEX와 일치) | `stream_can_00` theory: b_star=0.038565, b_free=0.175, ratio=0.220 |
| R2-5 | 영문 초록의 "최대 편차 3개"가 실제 최대와 불일치 | 초록을 §4.9·`tab_verif`와 일치시켜 "0.0048(혼합 패널), 0.0041(포획 통과율), 0.0035(카나리아 검정력), 패널 0.0024, 스트림 관용 0.0001"로 정정 | `check_numbers` PASS, PDF 텍스트 확인 |
| R2-6 | `tab_step` 캡션 "positive below one half, negative above it"가 표·명제 2와 반대 | 생성기 `build_tables.py`에서 "negative below one half, positive above it (an added pair of judges lowers the pass rate of bad items below one half and raises it above)"로 수정·재생성 | 표 값 p=0.05 행 −0.0428, p=0.55 행 +0.0248과 일치 |
| R2-7 | §4.7의 "306.7회 적발"과 "b=0.0386 대 0.175"가 서로 다른 실행의 수치 | 같은 조건으로 분리: 고정 노력 조건(`stream_can_00`)은 393.6회(새 매크로 `JcStreamFlagsCan`), 학습 정책 조건(`stream_def_03`)은 306.7회로 서술 | `check_numbers` PASS (새 매크로 포함 148개) |
| R2-8 | §4.6 "회전 전량이 메뉴에서 가장 낮은 통과율" 단정이 바로 앞 교차 감사 0.121과 모순 | "메뉴에서 가장 낮은 축에 속하며(최적 교차 감사 `JcDefLowAudit`=0.121과 함께), 블라인드·카나리아보다 약 5분의 1 비쌈"으로 완화 | 문장 수정, 수치 불변 |
| R2-9 | 영문 README "8-gate number audit"가 낡음 | "9-gate number audit"로 수정 | `README.md` §4 |
| m-11 | 두 시뮬레이터 독립성 범위가 문서에 명시되지 않음 | `main.tex` 초록·한계 절(item 7)·부록 C·§4.9, `README.md`, `README.ko.md`, `manuscript_kr.md`에 "코드 경로·시드·난수 스트림은 독립이나 패널 샘플러는 같은 중첩 충격 구성이고, 정적 환경의 최적화·방어 MC는 `theory`의 확률 함수를 호출한다"고 명시 | 문서·PDF 텍스트 검색 |
| — | 미사용 매크로 `JcPKRes`(0.230) | `build_tables.py`의 매크로 목록에서 제거(148개 매크로, 미사용 0·미청구 0) | `check_numbers --json` `unused_macros` [] |

Round 2 반영·재검증: `build_tables.py` → `tectonic` PDF 21쪽 → `pytest -q tests` 41 passed →
`verify_theory.py` 17/17 → `verify_bib.py` 20/20 → `check_numbers.py --json` PASS(0 mismatches,
9 gates) → `build_package.py` ZIP 재빌드(Round 2 보고서·이 응답 포함) → `docs/validate_site.py
--strict` 0오류/0경고 → `platform/audit_repo.py` AUDIT PASS.
