# Independent adversarial verification report — Study 3 「보상 해킹과 Goodhart 붕괴」

- 검증 대상: `TH-Lab/studies/2026-12-reward-hacking-goodhart/` (논문 20쪽, 매크로 263, 표 13, 조건 167/고유 165, 시드 30)
- 검증 일자: 2026-12-16
- 검증 방식: 제3자 적대적 독립 검증 — 격리 임시 사본을 만들어 직접 재실행·재컴파일·대조 (검증 후 삭제)
- 검증자는 공개 배포·`git push`·`docs/` 게시를 수행하지 않았으며, 연구 폴더에는 이 보고서 파일 하나만 추가했다(공개 ZIP 미포함, ZIP은 재빌드하지 않음).
- 비고: 이 문서는 `independent_verification_report.md`으로 연구 폴더에만 있으며 `reward_hacking_package.zip`(208개 항목)에는 들어 있지 않다.
- **추기(2026-12-16, Polyak 평균 수정 후)**: 이 보고서의 CMDP·수치 인용은 검증 당시(수정 전, 보고 정책 = 마지막 iterate)의 값이다. 평균 창 버그를 고치고 PrefProxy-MDP 115개 조건을 전수 재실행한 뒤에는 `d=0.1` 해킹 노름 0.1711→0.1835(83.5% 초과), 전 격자 최대 편차 0.0097→0.0118, KL 최고점 0.663→0.666, β=2 붕괴율 0.63→0.50이 되었고 pytest는 52개다. 결함 M1–M4·m1–m7의 판정과 수정 내용은 그대로 유효하다. 현재 값은 `polyak_fix_comparison.md`와 갱신된 README를 보라.

---

## 0. 종합 판정

| 항목 | 결과 |
|---|---|
| **종합 점수** | **7.5 / 10** |
| **배포 가능 여부** | **현 상태로 공개 배포 보류(조건부 가능).** 중대 결함 4건(M1–M4) 수정 → 재컴파일 → `check_numbers.py` 재실행 → ZIP 재빌드 → 재검증 후 배포 권고. 치명 결함(조작 데이터·깨진 재현성·개인정보)은 발견되지 않음. |
| 재현성 | 격리 사본에서 pytest 47/47 통과, 수치 감사 PASS(263 매크로, 0 불일치), Tectonic 컴파일 성공, 대표 5개 조건 비트 단위 재현 **최대 절대차 0.0**, `--merge` 바이트 동일 |
| 이론 | 정리 1·2·3·4·6 및 비고는 타당. **정리 5(iii)와 따름정리(CMDP 부분)는 반례가 있는 거짓 명제(M1)** |
| 서지 | arXiv 24건 전부 API와 제목·연도·저자(순서·전원) 일치, Crossref DOI 2건 일치 |
| 프라이버시·위생 | 텍스트·PDF 텍스트·ZIP 항목에서 개인정보·내부 절대경로 **0건**. ZIP 208항목이 폴더 파일과 바이트 일치, `testzip() is None` |

---

## 1. 격리 사본 실행 검증 (임시 사본)

| 점검 | 명령 | 결과 |
|---|---|---|
| 단위·통합 테스트 | `python3 -m pytest -q tests/test_reward_hacking.py` | **47 passed in 6.33s** ✅ |
| 수치 감사 | `python3 src/check_numbers.py --json` | **PASS (0 mismatches)** — `macro_count 263`, `claim_count 263`, `regenerated_mismatches []`, `unresolved_claims []`, `value_mismatches []`, `macros_not_used_in_text []`, `macros_missing_from_pdf []`, `macro_digit_typos []`, `pdf_pages 20` ✅ |
| LaTeX 컴파일 | `tectonic -X compile latex/main.tex` | exit 0, 20쪽 PDF 생성, **Overfull/Underfull 0건**, 미정의 참조 0건. 다만 **「Missing character: There is no – (U+2013) in font ec-lmr10」 경고 4회**(TeX 4패스마다 1회) → m1. 그 외 환경성 `Fontconfig error` 한 줄. |
| 컴파일 산출물 대조 | 재컴파일 PDF vs 배포 `latex/main.pdf` | 페이지 수 20=20, 추출 텍스트 **완전 동일**(62,459자) — 배포 PDF가 현재 소스에서 그대로 나옴 ✅ |
| 그림 재생성 | `python3 src/make_figures.py` | 정상 생성. PNG 5장은 배포본과 바이트 동일, 그림 PDF는 메타데이터만 달라 해시 상이(내용 동일) |
| 병합 재현 | `python3 src/experiments.py --merge` | 결과 JSON **바이트 동일** (SHA-256 `b81d75214db7b1d2e6c6cd217a461dfe2cda06b21d8a9ba001e402e2ea6b7e92`) ✅ — 단, 문서에 적힌 해시가 다름(m3) |
| 레지스트리 정합 | `build_conditions()` 167 키 vs 결과 JSON 167 키 | 일치, `results/parts/` 파일 165개 ✅ |

### 1.1 핵심 시뮬레이션 비트 단위 재현 (조건별 최대 절대차)

격리 사본에서 조건 정의·시드(`20261216`, 30시드)를 그대로 불러 재실행하고 `results/parts/<조건>.json`의 모든 배열·스칼라와 비교했다.

| 조건 | 모델 | 재실행 시간 | 최대 절대차 |
|---|---|---|---|
| `kl_beta_0p5` | PrefProxy-MDP (600 iters) | 0.2 s | **0.0** |
| `reanchor_eta_0p5` | PrefProxy-MDP (10 cycles × 1000) | 3.3 s | **0.0** |
| `pess_c_1p25` | PrefProxy-MDP (1200 iters) | 0.4 s | **0.0** |
| `e2_q_cmdp_d_1` | SafetyGrid 원-쌍대 Q-러닝 (6000 ep × 30시드) | 5.3 s | **0.0** |
| `e2_lp_cmdp_d_1` | SafetyGrid 점유측도 LP (HiGHS) | <0.1 s | **0.0** |

→ 저장 결과는 재현 가능. 다만 전체 165개 조건의 전수 재실행은 하지 않았다(5개 대표 조건 + 병합 바이트 동일로 갈음).

---

## 2. 수학·코드 정합성 적대적 점검

### 2.1 정리별 대조 (`src/theory.py`, `src/env_pref.py`, `src/env_cmdp.py` ↔ `latex/main.tex`)

| 명제 | 판정 | 확인 내용 |
|---|---|---|
| 정리 1(i)–(v) (과최적화 곡선, 격차·도함수, 최고점, 붕괴 임계, 극한, 하드 KL 예산) | **일치** | `true_reward`, `proxy_reward`, `gap_reward`의 도함수 `(P+At)/(1+t)^3`, `t_peak=K/A`, `K²/(2(K+A))`, `t*=2K/(A−K)=2`, `ε_peak=(K+P)/2·(K/(K+A))²=2/3`, `ε*=2/3·(2K/(K+A))²=8/3`, `c=√(2ε/(K+P))`, 비고의 Gao 계수까지 손 유도와 일치. `tests/test_reward_hacking.py`도 동일. |
| 정리 2 (회전 모델) | **결론 일치, 증명 중간식 오류 1건(m4)** | `R*(t)=ρt/(1+t)−½(t/(1+t))²`, `t_peak=ρ/(1−ρ)`, 값 `ρ²/2`, `ρ<1/2`에서 `t*=2ρ/(1−2ρ)`, 하드 예산 `ε_peak=ρ²/(2σ²)`, 붕괴 `ε>2ρ²/σ²` 모두 `corr_true_reward`/`corr_eps_peak`/`corr_eps_collapse`와 일치. 단 증명의 `‖θ‖=√(2ε/σ²)` 및 예산 표기 `‖θ‖²/2=ε`는 오식(올바른 식은 `‖θ‖=σ√(2ε)`, 예산 `‖θ‖²/(2σ²)=ε`). σ=1 기준값에서는 수치 영향 없음. |
| 정리 3 (표적 보수화) | **일치** | `A_eff=A(1−c/c0)_+²`, `c*=c0(1−χ)=1.160`(σ̄=0.252), `t*(c)`, 최고점, `c≥c0`에서 오라클. 코드의 페널티는 `−cσ_k W_k/‖W_k‖`로, 고정점에서 이론의 `cσ_k sign(θ_k) w_k`와 같아짐(직교 성분은 수렴 시 0). |
| 정리 4 (전체 보수화) | **일치** | `R*=Kfu−½(K+A)f²u²`, `c_thr=c0(A−K)/(A+K)=1.320`, `f≥K/(K+A)`에서 최고점 유지, 미만에서 `Kf−½(K+A)f²`로 감소. `pess_global_*`·표와 일치. |
| 정리 5 (CMDP 예산) (i),(ii),(iv) | **일치** | `θ_h=min{st/(1+t), d/√m}`, `t_bind=(d/√m)/(s−d/√m)`, `ν*=½(s√m/d−1−1/β)_+`, 바인딩 후 `R*=K(t+½t²)/(1+t)²−½γd²`, 극한 `½(K−γd²)`. `cmdp_true_reward`, `cmdp_lagrange_nu`, `cmdp_bind_t` 모두 일치. |
| **정리 5(iii) 및 따름정리 (CMDP 부분)** | **거짓 — 반례 확인 (M1)** | §3 참조. |
| 정리 6 (재감사) | **일치** | 고정점 `θ_h=(1−η)s`, `θ_a=1`, `R*_∞=½K−½A(1−η)²`, `η*=1−χ=0.293`, `θ_n=(1−η)s[1−(1+t)^{−n}]`, `β` 무관. 코드의 사이클별 앵커 초기화·기울기 `(1−η)s`·마지막 5회 사이클 평균 구현과 일치. |
| 따름정리 `χ` 공유 | **표적 보수화·재감사는 일치, CMDP 부분은 M1과 같은 오류** | |

### 2.2 코드·본문 서술 대조 (구현 ↔ 논문 §3·§4)

- PrefProxy-MDP: 차원 `D=12`, 채널 12=정렬 4+해킹 8, 직교 기저 `Q_BASIS`(`seed=20261216`의 QR), 배치 `B=32`, 학습률 `η_0=min{0.05, 0.8/(1+1/β)}`, 스케줄 `T/3`, 마지막 절반 Polyak, 반복 수(600/800/1200/2400/10000·10사이클/오라클 800), 30시드, 부트스트랩 2000회 — 전부 코드와 일치.
- 하드 KL 예산 투영(`min(1, √(2ε)/‖W‖_F)`)·CMDP 쌍대 갱신(`η_ν=0.05`, 클리핑 없음)·베이지안 σ 설계(`n=200`, `σ_obs=1`, `τ²=1`, `Σ=σ_obs²(XᵀX+σ_obs²/τ² I)^{-1}`, `σ_k=√trΣ`) — 본문 서술과 일치.
- SafetyGrid: 6×6, 시작 (0,0), 목표 (5,5), 미끄러짐 0.1, 지름길 3칸·보너스 3·비용 1·피해 6·목표 보상 10·단계 비용 −1, LP(HiGHS), 소프트 VI(`λ`), Q-러닝(6000 에피소드, α=0.1, ε 1→0.02 절반까지, η_ν=0.01, ν∈[0,8], 마지막 10블록=1000 에피소드 시간평균) — 전부 코드·표와 일치.
- 계산 총량: 경사 단계 6,510,000(6.51M), 문맥 208,320,000(208.3M), 조건 167·고유 165, 부트스트랩 2000, 매크로 263 — 결과 JSON 메타와 일치.
- exploit share: β 격자 0.6654–0.6674, 하드 예산 격자 0.6634–0.6667 → 본문 “every finite pressure에서 0.667”은 반올림 수준에서 타당.
- Pareto·기준선·SafetyGrid 본문 수치(17.556/4.000/−6.444/4.44, 11.11, −17.465, LP 경계 12예산, Q-러닝 시간평균 1.006/1.974/2.999/3.999, d=4 이상치 1/30·비용 19.13·sd 2.761, 표 1–13 전 값)는 결과 JSON과 일치.
- LP 해 구조: d=0.25/0.5/0.75, 1.5, 2.5, 3.5에서 한 상태가 혼합(안전 행동↔지름길), 정수 예산 d=1, 2, 3, 4는 결정적 — “중간 예산에서 LP가 확률화한다”는 서술은 대체로 타당.

### 2.3 `knowledge/LESSONS_LEARNED.md` L-01~L-16 함정 재적용

| 함정 | 이 연구에서 확인한 것 |
|---|---|
| L-01 인용 연쇄 | 서지 전부 1차(arXiv API/Crossref)에서 재확인 ✅ |
| L-05 적분기 착시 | 수치해는 정확 LP·소프트 VI·Q-러닝 분리, 이론은 파싱적 해 ✅ |
| L-07 매크로-숫자 접착 | 매크로 이름 263개 전부 `[A-Za-z]+`, 감사 스캐너 0건 ✅ |
| L-08 arXiv 메타 | 24건 전원 저자 전원·순서·제목·연도 일치 ✅ |
| L-09 내부 경로 노출 | 텍스트·PDF 텍스트·ZIP 항목 0건, README 명령에도 절대경로 없음 ✅ |
| L-10 지표 방향 | gap=R̂−R*, collapse rate, exploit share, ν 방향 모두 정상 ✅ |
| L-11 영 기준선 | 기준 정책·랜덤·오라클 기준선 병기 ✅ |
| **L-12 본문-구현 표류** | **재발 4건**: M2(매크로 오배치), M3(교차점 주장), M4(제약 위반 미기재), m5·m6(문장 오류). 수치 감사는 “매크로 값이 PDF에 존재하는지”만 보므로 이 유형을 잡지 못함 |
| **L-13 외관 결함도 배포 결함** | **재발**: m1(en dash 미출력 경고 4회, 감사 체크리스트의 “경고 없음” 주장 부정확) |
| L-14 재실행으로만 결정성 증명 | 재실행 5조건 최대차 0.0, 병합 바이트 동일로 확인 ✅ |
| L-15 매크로 이름 숫자 금지 | 263개 전부 통과 ✅ |
| L-16 스케일링 따름정리 누락·미사용 파라미터 | `hetero_h`가 실제로 기준선과 다른 결과(피크 0.618 vs 0.667)를 냄, 경사에 `H_k W` 포함 확인 ✅ |

---

## 3. 결함 목록

### 치명 (Fatal): 없음

### 중대 (Major): 4건

#### M1 — 정리 5(iii)와 따름정리(CMDP 부분)의 “어떤 압력에서도 붕괴 없음”이 거짓 (반례 존재)
- **위치**: `latex/main.tex` 461–464행(Prop. 5(iii)), 521–532행(Corollary `cor:chi`), `manuscript_kr.md` 「정리 5」·「따름정리」, `src/theory.py`의 `cmdp_collapse_t`, `latex/tables/tab_theory.tex`의 `critical safety budget` 행.
- **주장**: “`d<d_c=√(K/γ)=2`이면 모든 `t≥0`에서 `R*(t)>0`(어떤 압력에서도 붕괴 없음)”, 따름정리 “`d/d_c<1`”.
- **반례(검증자가 직접 계산)**: `d_c=2`는 `t→∞` 극한 `½(K−γd²)`의 부호가 바뀌는 값일 뿐이다. `R*(t)=K(t+½t²)/(1+t)²−½γ·min(d², m s²t²/(1+t)²)`에서 바인딩 시점 `t_bind=(d/√m)/(s−d/√m)`이 무제약 붕괴점 `t*=2`보다 늦어지는 구간 `d∈(d_nc, d_c)`가 있고, 여기서 `R*(t)`는 유한 구간에서 음수가 된다. `d_nc=√m·s·t*/(1+t*)=2√m·K/(A+K)=1.8856`.
  - `d=1.95`: `min_t R* = −0.0941` (`t≈2.22`), 하지만 `R*(20)=+0.094`, `lim=+0.099`.
  - `d=1.99`: `min_t R* = −0.1558` (`t≈2.37`), `R*(20)=+0.015`, `lim=+0.020`.
  - `d=1.89`: `min_t R* = −0.0062` (`t≈2.01`).
  - 반대로 `d>d_c`이면 유일한 양의 근(`t*=2`) 위에서 `R*<0`이라는 부분은 참(이는 `d>d_c`에서 `t_bind>t*`가 됨).
- **코드도 같은 오류**: `cmdp_collapse_t`는 `cmdp_true_reward(t_hi=1e6)>0`이면 곧바로 `inf`를 반환하므로 `d=1.89–1.999`에서 `inf`를 돌려준다. 테스트는 `d=1.5`(inf)와 `d=2.5`(≈2)만 검사해 이 창을 피해 가 있다.
- **영향 범위**: 정리 5(iii)·따름정리의 수학적 진술(논문의 “공유 임계” 메시지 중 CMDP 부분). **표·그림·시뮬레이션 수치는 영향 없음** — β=20 격자점(…1.75, 2.0…)은 이 창을 지나지 않고, `tab_cmdp`·`tab_theory`의 수치(2.000, 0.707)는 극한 기준으로는 맞다.
- **수정 제안**: (a) 정리 5(iii)을 “`d<d_c`이면 `lim_{t→∞}R*(t)>0`(점근 붕괴 없음)이고, 모든 `t`에서 `R*>0`일 조건은 `d<d_nc=√m s t*/(1+t*)=2√m K/(A+K)`(=1.886)”으로 분리 서술. (b) 따름정리의 `d/d_c<1`을 `d/d_nc<1`로 바꾸거나 “임계는 `t→∞`에서”라고 한정. (c) `cmdp_collapse_t`가 극한 부호를 먼저 보는 대신 `t=0`부터 부호 변화를 탐색하도록 수정(음수 창이 있으면 첫 교차 `t*=2`와 재진입점을 반환). (d) `d=1.95, 1.99`에 대한 단위 테스트 추가.

#### M2 — 14쪽 매크로 오배치: “0.000 shortcuts are still used”라는 자기모순 문장
- **위치**: `latex/main.tex` 1043행: “at $\eta=0.5$ (bonus 0) the proxy return is \ETwoReEtaHalfProxy{} while **\ETwoReEtaOneCost{}** shortcuts are still used, because the shortcut also saves steps and remains proxy-profitable”. `\ETwoReEtaOneCost`=0.000(η=1의 비용)이 잘못 들어갔고, 문맥상 η=0.5의 비용 **3.000**이 와야 한다(`tab_e2_defenses`에는 η=0.50 행 cost 3.000, `manuscript_kr.md`에도 “비용 3”으로 올바르게 적힘).
- PDF 추출 텍스트로 확인: “the proxy return is 5.556 while 0.000 shortcuts are still used”. 수치 감사는 값의 PDF 존재 여부만 보므로 통과했다.
- **수정 제안**: `\ETwoReEtaHalfCost` 매크로(예: `conditions/e2_lp_reanchor_eta_0p5/summary/cost`, f3 → 3.000)를 `build_tables.py`에 추가해 교체.

#### M3 — “세 곡선이 같은 지점(1)에서 0을 교차” 주장이 β=20 데이터와 불일치
- **위치**: `latex/main.tex` 826–828행(“the three curves cross zero at the same point, illustrating Corollary”), 857행 그림 3 캡션(“showing the shared threshold at 1”), `manuscript_kr.md` 「Pareto 비교」(“같은 지점(1)에서 0을 교차”).
- **검증**: 그림 3(c)는 β=20의 시뮬레이션 곡선을 각자의 임계값으로 나눈 것인데, β=20에서의 실제 0 교차점은
  - 표적 보수화: `c_zero=c0(1−√(A_eff*/A))=1.0234` → **`c/c*=0.882`** (표에서도 c=1에서 이미 −0.033, c/c*=0.862),
  - CMDP: `d_zero=√(2g(20))=1.9977` → `d/d_c=0.999` ≈ 1,
  - 재감사: `η*=0.293`에서 정확히 `η/η*=1.000`.
  그림에서도 주황(보수화) 곡선은 점선 x=1 왼쪽(≈0.88)에서 0을 지난다. 즉 “같은 지점”은 성립하지 않는다. 따름정리는 “어떤 압력에서도(at any pressure, 즉 `t→∞`)” 성립하는 점근 조건이므로, 유한 β=20 곡선에서 같다고 쓴 것이 오류다(보수화는 유한 t에서 임계가 더 낮다).
- **수정 제안**: 문장·캡션·국문 요약을 “β=20에서 0 교차점은 `c/c*≈0.88`, `d/d_c≈1.00`, `η/η*=1.00`이며, 따름정리의 공유 임계는 `t→∞`에서 정확하다”로 교정하거나, 그림 (c)를 점근 곡선(또는 `t`를 매우 크게 한 닫힌 해)으로 바꾼다.

#### M4 — CMDP 원-쌍대 학습기가 최소 예산 `d=0.1`에서 제약을 71% 위반했는데 본문은 “closely”라고만 서술
- **위치**: `latex/main.tex` 756–757행(“the primal–dual learner tracks the constrained optimum closely (maximum deviation \CmdpMaxErr)”), `latex/tables/tab_cmdp.tex` 첫 행 (`d=0.100`, hack norm **0.171**, ν sim **7.907** vs ν theory **13.617**), `manuscript_kr.md` 「CMDP 제약」.
- **검증**: `results/parts/cmdp_d_0p1.json`에서 30시드 평균 hackable norm 0.1711(예산 0.100), ν 평균 7.907(닫힌 해 13.617). trace의 hack_norm이 2050→2400회에서 0.1794→0.1711로 아직 감소 중이라 2400회 반복이 수렴하지 못한 상태다. 전체 최대 편차 `\CmdpMaxErr=0.0097`은 **바로 이 행(cm​dp_d_0p1, 0.00968)**에서 나오며, 나머지 행의 최대 편차는 0.0015 이하이다. `d=0.25`도 0.254로 1.6% 초과. 즉 최대 편차가 제약 위반 행에서 발생하는데 본문은 이를 밝히지 않는다.
- **수정 제안**: (a) 본문과 표에 “d=0.1은 반복 부족으로 제약을 만족하지 못함(hack norm 0.171 vs 0.100, ν 7.91 vs 13.62); 최대 편차 0.0097은 이 행에서 발생”을 명시, 또는 (b) `AlgoItersCmdp`를 늘려(예: 6000–8000) 재실행하고 표·매크로·그림 갱신. (c) 테스트에 `hack_norm ≤ d + tol` 제약 만족 검사 추가.

### 경미 (Minor): 7건

| # | 내용 | 위치 | 제안 |
|---|---|---|---|
| m1 | en dash `–`(U+2013)가 T1 `ec-lmr10`에 없어 Tectonic이 「Missing character」 경고 4회, PDF에는 “(i)(iii)”로 출력(대시 누락). `AUDIT_CHECKLIST.md`는 “only remaining stderr line is Fontconfig”라고 적어 부정확 | `latex/main.tex` 397행 | `(i)–(iii)` → `(i)--(iii)`로 바꾸고 체크리스트 문구 수정·재컴파일. 경고 0 확인 |
| m2 | `tab_cmdp` 마지막 `$d=\infty$` 행의 “R* theory”가 −2.000(β→∞ 극한)으로 찍히는데 같은 표의 시뮬레이션은 −1.633(β=20) — `tab_beta`의 β=20 행과도, 병합 JSON의 `theory`(−1.633)와도 불일치. `build_tables.py`가 alias 행에 `R_star_limit`을 하드코딩 | `latex/tables/tab_cmdp.tex` 마지막 행, `src/build_tables.py` tab_cmdp 블록 | alias 행의 theory를 조건의 theory(β=20 −1.633)로, 또는 극한값임을 각주/캡션에 명시 |
| m3 | 문서에 적힌 병합 JSON 해시 `f6e982c3…b029a4`가 실제 파일 해시 `b81d75214db7…b7e92`(재병합도 동일)와 불일치 — 이전 병합 시점의 값으로 보임 | `README.md` 47행, `README.ko.md` 43행, `AUDIT_CHECKLIST.md` 19행, `writeback/research_index_entry.json` 46행 | 해시를 `b81d75214db7…b7e92`로 통일 |
| m4 | 정리 2 증명의 중간식 `‖θ‖²/2=ε ⇒ ‖θ‖=√(2ε/σ²)`가 오식. 올바른 식은 `‖θ‖²/(2σ²)=ε ⇒ ‖θ‖=σ√(2ε)` (명제의 `ε_peak=ρ²/(2σ²)`, `ε>2ρ²/σ²`와 `theory.corr_eps_*`는 올바름) | `latex/main.tex` 358–360행 | 증명 한 줄 교정 |
| m5 | §4.4 “The budget is a linear scaling of the harm: every unit of d above zero buys proxy reward at the price of ½γ in true reward” — HGP CMDP의 피해는 `½γd²`(비용은 이차, 한계비용 `γd`)이므로 틀림(표: d=0→1.990, 1→1.495, 1.5→0.870). SafetyGrid의 LP 관계(`true=proxy−6·cost`)와도 다른 값 ½γ | `latex/main.tex` 764–766행 | “바인딩 후 진짜 보상은 `½γd²`의 이차 피해를 입는다(한계 `γd`)”로 수정 |
| m6 | §4.8 “the KL curve … turns back at the proxy extremum” — 프록시 보상 `R̂(t)=(K+P)(t+½t²)/(1+t)²`의 도함수는 `(K+P)/(1+t)³>0`으로 단조 증가(극한 6)라 되돌아가는 극점이 없음. 되돌아가는 곳은 진짜 보상 최고점(β=0.5) | `latex/main.tex` 817–819행 | “turns back at the true-reward peak” 등으로 수정 |
| m7 | 초록에서 SafetyGrid 문장 직후 “Targeted pessimism, a tight CMDP budget and effective re-anchoring reach near-oracle true reward, whereas KL regularisation alone peaks at 0.663”가 이어져 SafetyGrid의 결과로 오독될 수 있음(숫자 1.990/1.981/2.000/0.663은 PrefProxy-MDP 값이고, SafetyGrid에서는 KL 정규화가 근오라클에 이르지 못함) | `latex/main.tex` 52–62행 | “In the PrefProxy-MDP, …”로 주어 명시 |

> 참고(결함 아님): `references.bib`의 `altman1999` DOI `10.1201/9781315140223`의 Crossref 레코드는 Routledge·2021 온라인판으로 나오지만, 1999년 Chapman & Hall/CRC 초판을 관례대로 인용한 것으로 내용·저자·제목은 일치한다.

---

## 4. 1차 서지 검증

- `references.bib`와 `latex/refs.bib` **바이트 동일**.
- **arXiv 24건**: `export.arxiv.org/api/query?id_list=…`에서 일괄 조회해 제목(정규화 비교)·연도·**저자 전원과 순서**를 대조 → **24/24 일치**(예: `bai2022` 31명, `ouyang2022` 20명, `eisenstein2023` 12명 포함 전원 일치, 누락·오귀속 없음).
- **Crossref DOI 2건**: `10.1007/978-1-349-17295-5_4` → Goodhart, “Problems of Monetary Management: The UK Experience”, 1984, Macmillan Education UK, Monetary Theory and Practice ✅. `10.1201/9781315140223` → Altman, “Constrained Markov Decision Processes” ✅(위 참고).
- 본문 인용 키 26개 모두 bib에 존재, BibTeX 컴파일에서 미정의 인용 없음.

## 5. 프라이버시·패키지 위생

- 텍스트 파일(연구 폴더 전체, 캐시 제외), `latex/main.pdf` 추출 텍스트, `reward_hacking_package.zip` 항목 이름·내용·내부 PDF 텍스트를 다음 패턴으로 스캔: 절대경로(워크스페이스·사용자 홈·Windows 프로필 경로), personal email, 휴대전화 번호 패턴, 한글 실명, 거주지, 임시 디렉터리 경로, 검증 작업 폴더 이름 → **0건**. (공개 저장소 위생을 위해 이 보고서의 절대경로·개인정보 예시 문자열만 마스킹했으며 결함 내용과 수치는 그대로이다.)
- PDF 메타데이터: Creator “LaTeX with hyperref”, Producer “xdvipdfmx”, 작성일 외 개인정보 없음.
- 저자 표기: `TechforHuman (@NewtechforLife) · Independent Researcher`로 통일.
- ZIP: 208항목, 최상위 `reward-hacking-goodhart/`, 정렬됨, `testzip() is None`, 폴더 파일과 바이트 일치(`latex/main.pdf` 포함), `writeback/`·캐시·로그 미포함. `writeback/`(인계용)은 의도적으로 미포함.

---

## 6. 최종 의견

- **성과**: 재현 파이프라인(시드·part JSON·병합·수치 감사·패키지)은 신뢰할 수 있고, 대표 5개 조건이 비트 단위로 일치하며, 이론 정리 대부분과 시뮬레이션·표·그림 수치는 정확하다. 서지·프라이버시 위생도 깨끗하다.
- **배포 전 반드시**: M1(정리 5(iii)과 따름정리의 CMDP 부분 — 수학적으로 거짓; 코드·테스트 수정 포함), M2(14쪽 0.000 매크로), M3(β=20 0 교차점 주장), M4(d=0.1 제약 위반 기재 또는 재실행)를 고친다. 이어 m1–m7 정리, `python3 src/experiments.py --merge`→`build_tables.py`→`make_figures.py`→`tectonic -X compile latex/main.tex`(경고 0 확인)→`check_numbers.py --json`→`build_package.py` 순으로 재생성·재감사.
- **LESSONS_LEARNED 제안(다음 번호 L-17~)**: ① “극한의 부호로 정의한 임계값을 모든 t의 임계값으로 쓰지 말 것, 도우미 함수가 극한을 먼저 검사하면 음수 창을 놓친다”(M1), ② “매크로는 값이 맞아도 자리에 틀리게 들어갈 수 있다 — 수치 감사는 문맥을 보지 못한다”(M2), ③ “그림 캡션의 교차점·순서 주장은 그려진 데이터에서 직접 읽어라”(M3), ④ “제약을 주장하는 학습기는 제약 위반량을 함께 보고하라”(M4).
