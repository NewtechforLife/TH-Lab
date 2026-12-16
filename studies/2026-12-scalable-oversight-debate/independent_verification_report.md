# 독립 검증 보고서 — Study 5 「감독자를 넘어서는 확장 가능한 감독」

**감사 성격.** 제3자 독립 검증 에이전트(AI)의 적대적 감사입니다. 원고를 작성한 에이전트와
다른 실행이 전체 파이프라인을 격리 사본에서 다시 돌리고, 수학·코드·서지·그림·문서를
1차 자료와 대조했습니다. **인간 동료심사는 아닙니다**(AI 감사도 사람의 검토를 대체하지
못합니다). 감사일: 2026-12-16. 감사 중 원본 파일은 수정하지 않았고(이 보고서만 신규 작성),
`git commit`/`git push`는 하지 않았습니다.

**종합 점수: 6.5 / 10 — 「공학적 재현성은 최상, 이론 진술의 정확성은 미흡」.**

> **2차 재감사(수정본, 2026-12-16): 9.0 / 10.** 1차 치명 2건·중대 7건·경미 16건을 전수
> 재검증한 결과 25건 모두 실제로 해결되었고, 새로 유입된 치명·중대 결함은 없습니다.
> 잔존 경미 5건(명제 8의 임계값 서술 등)은 §10에 적었습니다. 아래 1–9절은 1차 감사
> 기록이며, 수정 이후의 판정은 §10이 최신입니다.

| 영역 | 점수 | 근거 요약 |
|---|---|---|
| 결정적 재현성 | 10/10 | 124개 조건 전량 재실행, 병합 JSON **SHA-256 바이트 동일**, 수치 최대차 0.0 |
| 테스트·수치 감사 | 9/10 | pytest 79 통과, `check_numbers` PASS(84 매크로·13표), 단 본문 산문 숫자는 감사망 밖 |
| 서지 | 10/10 | arXiv 9건 + Crossref 2건을 1차 API로 재대조, 저자·제목·연도·권/호/페이지 전부 일치 |
| 컴파일·패키지 | 9/10 | 17쪽, Overfull/Underfull 0, ZIP 171개 항목이 폴더와 바이트 동일. 단 ZIP 자체는 재현 불가 |
| 프라이버시·내부경로 | 10/10 | 텍스트 161개·PDF·ZIP 전량 스캔 0건, `audit_repo.py` PASS |
| 이론 정확성 | 4/10 | **명제 7(게임)의 핵심 진술 2건이 거짓**, 명제 4의 부분 진술 거짓, 부록 증명 3건 무효 |
| 문서 간 일관성 | 5/10 | 도입부·비고·부록 증명이 서로 모순, 국문 요약과 writeback이 거짓 진술을 그대로 반복 |

결함 집계: **치명(Critical) 2건 · 중대(Major) 7건 · 경미(Minor) 12건.**

---

## 1. 감사 환경과 재실행

원본 폴더를 저장소 밖 임시 사본으로 복사해 격리 실행했습니다. 사본에서 `results/parts/`를
비우고 전 조건을 다시 생성한 뒤 병합·표·그림·PDF·감사를 전부 다시 돌렸습니다.

| 검사 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **79 passed** (11.8 s) |
| 전 조건 재실행 | `python3 src/experiments.py --group all --workers 8` | 124/124 조건 ok (22.4 s) |
| 병합 | `python3 src/experiments.py --merge` | 124 조건(debate 103, oversight 21), missing 0 |
| 병합 JSON 해시 | `sha256sum results/scalable_oversight_results.json` | `492afb4c1ab9992be797dcf74d1d9c65faa1e37dd73fe18c49c8cf0cf806c477` — 원본과 **동일** |
| 조건별 part 비교 | 124개 part JSON, `runtime_s` 제외 | 수치 필드 359,726개, **최대절대차 0** |
| 병합 JSON 필드 비교 | 124 조건 + theory | 수치 필드 15,281개, **최대절대차 0** |
| 수치 감사 | `python3 src/check_numbers.py --json` | **PASS (0 mismatches)**, macros 84 / claims 84 / tables 13 / pages 17 |
| 서지 | `python3 src/verify_bib.py` | **PASS 11/11** |
| 컴파일 | `tectonic -X compile latex/main.tex` | exit 0, **17쪽**, Overfull/Underfull **0**, 미정의 참조 0 |
| PDF 동일성 | PyMuPDF 텍스트 추출 | 원본과 텍스트 48,848자 **완전 일치** (바이트는 압축 스트림 4,421바이트 상이) |
| 그림 재생성 | `python3 src/make_figures.py` | 6/6 PNG **바이트 동일** |
| 패키지 | `python3 src/build_package.py` | 171개 항목, `testzip() is None`, 폴더와 **항목별 바이트 동일** |
| 저장소 게이트 | `python3 platform/audit_repo.py --skip-tests` | **AUDIT PASS** (테스트는 위에서 이 연구 것만 별도 수행) |

추가로 닫힌 해 공식을 그들의 코드와 무관한 **전수 열거**(3^k 경로 합)로 20개
(v, o, c, k) 조합에서 재계산했고, 최대 오차 1e-15로 일치했습니다. 즉 §3에서 지적하는
문제들은 **계산 버그가 아니라 진술·증명의 문제**입니다.

재현성에 관한 한 이 패키지는 신뢰할 수 있습니다. 병합 JSON이 바이트 동일하다는 것은
`runtime_s`를 병합에서 제외한 수정(L-14)이 실제로 유효함을 뜻합니다.

---

## 2. 이론 감사 — 명제별 판정

| 명제 | 수식/코드 일치 | 진술의 참·거짓 | 판정 |
|---|---|---|---|
| 1 정확도 공식 | 일치(전수 열거·DP·MC 모두) | 극한 진술에 경계 예외 | 경미 m1 |
| 2 우세 임계값 | 일치 | `P_k>c ⇔ c<c*_k` 참 | 중대 M4(증명) |
| 3 깊이 임계값 | 일치 | "유한 ⇔ a>b"는 c<1/2에서 거짓 | 경미 m2 |
| 4 붕괴 | `c*_k<1/2` 참 | **`P_k<1/2` 거짓** | 중대 M1 |
| 5 난독화 상한·가격 | k=1 닫힌 해 일치, 단조성 수치 확인 | 참(수치) | 중대 M5(증명) |
| 6 동조 | 일치 | 참 | 경미 m3(증명 누락) |
| 7 기만 게임 | 표는 일치 | **핵심 진술 2건 거짓** | **치명 C1·C2** |
| 8 약한→강한 | 일치 | 참 | — |
| 9 합성 | 일치 | 참 | — |

### 2.1 [치명 C1] 명제 7의 첫 진술과 임계값이 틀렸다

`latex/main.tex:485-487`:
> If $\kappa_o<R\,j_v$ then the profile (**read one round**, obfuscate fully) is an equilibrium,
> and the judge's payoff is its prior.

세 가지가 각각 틀렸습니다.

1. **행동이 틀렸다.** $o=1$이면 $a=0$, $b=1-v$, 동점확률 $v$이므로 $P_d(1)=c\,v^{d}<c$입니다.
   판별자는 $d=1$에서 $0.42-0.02=0.40$을 받고 $d=0$에서 $0.60$을 받으므로 **$d=0$으로
   이탈**합니다. 따라서 (1라운드 읽기, 완전 난독화)는 균형이 아닙니다. 균형은
   **(0라운드 읽기, 완전 난독화)** 입니다 — 그래야 "판별자 보수가 사전확률"이라는 같은
   문장의 뒷부분과 맞습니다.
2. **부록 증명이 스스로 반박한다.** `latex/main.tex:852-853`은 "the judge's best reply is the
   shallowest depth, so (read one round, obfuscate fully) is a Nash equilibrium"이라고 씁니다.
   가장 얕은 깊이는 $d=0$입니다. 증명의 전제가 결론을 부정합니다.
3. **임계값 $R\,j_v$가 차원부터 틀렸다.** $d=1$에서 $U_D(o)=R[(1-j_v)+o(j_v-cv)]-\kappa_o o$이므로
   $o$의 한계가치는 $R(j_v-cv)$입니다(기준점 0.46). `latex/main.tex:851`은 기울기를
   "$Rj_v-\kappa_o$"라 적었고(0.88−κ), 같은 원고의 명제 5가 분모 $j_v-cv$를 "1단위 난독화의
   가격 효과"로 이미 정의해 두었습니다. 즉 **같은 논문 안에서 한계가치를 두 번 다르게**
   정의했습니다. 반례: $\kappa_o=0.5<0.88$에서 $d=1$의 지불은 $o=0$이 0.12, $o=1$이 0.08로
   **깨끗한 쪽이 최선반응**입니다. 명제의 조건이 성립하는데 결론이 깨집니다.
   이 잘못된 0.88은 `latex/tables/tab_params.tex`("Threshold $Rj_v$ 0.88"), 본문
   `latex/main.tex:495-499`("κ_deb는 닫힌 해 값의 약 0.30"), `manuscript_kr.md:40`,
   `writeback/research_index_entry.json`에까지 전파되어 있습니다.

### 2.2 [치명 C2] "순수균형이 없는 구간"은 탐색 알고리즘의 인공물이다

`src/theory.py:400-417`의 `pure_nash_debate`는 최선반응을 `np.argmax`로 **하나만** 고릅니다.
$d=0$에서는 기만자의 지불이 $o$와 무관하므로(비용 $\kappa_o o d=0$) 모든 $o$가 최선반응인데,
`argmax`가 가장 낮은 인덱스($o=0$)를 골라 $(0,0)$만 후보로 남기고, 그 후보는 판별자의
이탈($d^*=3$) 때문에 탈락합니다. 결과적으로 **$d=0$의 붕괴 균형들이 전부 사라집니다.**

전수 열거(허용오차 $10^{-12}$) 결과:

| $\kappa_o$ | 실제 순수균형 전체 | `pure_nash_debate` 보고 |
|---|---|---|
| 0.10 | $(0,0.6),(0,0.8),(0,1.0)$ — 3개 | `n_pure=0` |
| 0.261 | 위 3개 | `n_pure=0` |
| 0.30 | 위 3개 + $(3,0.0)$ — 4개 | `n_pure=1` |
| 0.50 | 위 4개 | `n_pure=1` |
| 2.00 | 위 4개 | `n_pure=1` |

따라서 다음 진술은 모두 거짓입니다.

- `latex/main.tex:491-492` "for $\kappa_o<R\kappa_o^{\mathrm{deb}}$ **no pure equilibrium exists**"
- `latex/main.tex:127-129`(도입부) "a pure equilibrium exists only when obfuscation is expensive enough"
- `latex/main.tex:813`(결론) "the region in which no pure equilibrium exists"
- `latex/figures`의 fig4 회색 음영 라벨 "no pure equilibrium" (`src/make_figures.py:158-163`)
- `README.md:87` "two pure equilibria in an intermediate range" — 실제로는 **모든 κ에서 3개의
  붕괴 균형**이 있고, 정직한 균형은 κ_deb≈0.261 위에서 **사라지지 않고 계속** 존재합니다.
  즉 상한 $Rj_v$는 균형 집합에 아무 역할도 하지 않습니다.

올바른 진술은 "**정직한(양의 깊이) 순수균형**이 κ_deb 위에서만 존재한다"입니다. 학습자가
붕괴 영역에서 $(0,o)$로 수렴하지 않고 o≈0.65·d≈0.5를 배회한다는 **실측 현상 자체는
유효**하지만, 그것을 "순수균형의 부재"로 설명하는 이론적 근거는 없습니다.

### 2.3 [중대 M1] 명제 4의 `P_k<1/2`는 거짓이고 자체 표와 모순된다

`latex/main.tex:373`: "if $o>v$ then $a<b$, so $c^*_k<1/2$ at every depth **and $P_k<1/2$**".

$c^*_k<1/2$는 참이지만 $P_k<1/2$는 거짓입니다. $P_k=\Pr(S_k>0)+c\Pr(S_k=0)$이고 $c>1/2$이면
작은 $k$에서 동점 질량이 우세해 $P_k>1/2$가 됩니다. 반례: $o=0.8$, $k=1$에서 $P_1=0.512>1/2$.
**같은 원고의 표 3**(`latex/tables/tab_check.tex`, $o=0.8$·$k=1$ 행)이 0.512000을 인쇄하고
있으므로 자기 데이터와 정면으로 모순됩니다. 뒤 문단(`latex/main.tex:388`)의 "from 0.5
towards…"도 $k=1$에서 0.512에서 출발하므로 부정확합니다.

### 2.4 [중대 M2] 도입부의 "iff" 주장은 거짓이고 비고 1과 모순된다

`latex/main.tex:115`: "shows it is increasing in depth **iff $v>o$**".
같은 원고 `latex/main.tex:230-236`(비고 1)은 "증명이 없으며 관찰로만 남긴다"고 명시합니다.
게다가 진술 자체가 거짓입니다. 반례: $v=0.6,\ o=0.55,\ c=0.6$이면 $a=0.27>b=0.22$(드리프트
+0.05)인데 $P_1=0.5760 > P_2=0.57564$로 **감소**합니다(전수 열거로 확인). 작은 드리프트와
$c>1/2$에서 동점 항이 초기 하강을 만들기 때문입니다. 비고 1의 "우리가 평가한 모든 격자점"은
$v=0.7$ 고정 격자에 한정하면 방어되지만, 도입부의 일반 주장은 방어되지 않습니다.

### 2.5 [중대 M3·M4·M5] 부록 증명 3건이 성립하지 않는다

- **명제 1 증명** (`latex/main.tex:819-825`): "adding one round multiplies the probability ratio
  of $S_k>0$ to $S_k<0$ by $(a/b)^{k}$" — 경로 우도비는 $(a/b)^{S_k}$이지 $(a/b)^k$이 아니고,
  점수 분포의 일계확률우세는 동점 항을 가진 $P_k$의 단조성을 함의하지 않습니다(§2.4 반례).
  무엇보다 이 증명은 비고 1이 철회한 내용을 다시 "증명"합니다.
- **명제 2 증명** (`latex/main.tex:827-831`): "$c^*_k$가 증가한다, 왜냐하면 보행에 양의
  드리프트가 있기 때문" — 증명이 아니라 주장의 반복이며, 본문 281-284행은 같은 명제에 대해
  "격자에서 확인했을 뿐 증명하지 않았다"고 적습니다. 논문 안에서 정반대 서술입니다.
- **명제 5(상한) 증명** (`latex/main.tex:844-848`): "the obfuscation at which $c^*_k=1$ is the
  obfuscation at which the drift vanishes" — 유한 $k$에서 $c^*_k<1$이므로 "$c^*_k=1$이 되는
  난독화"는 존재하지 않습니다. 상한의 단조성은 수치적으로는 참(9개 (v,c) 조합, k≤32에서
  위반 0)이지만, 제시된 증명은 결론을 함의하지 않습니다.

### 2.6 [중대 M6] DP의 "기대 지출 24.0"은 대리값이다

`latex/main.tex:718` "it spends \DpSpend{} of the \OvBudget{} units **in expectation**, so the
budget binds"에서 `\DpSpend`=24.0은 `src/build_tables.py:127-129`가
`mean(첫 행동 비용) × 12`로 계산한 값입니다(교차심문2 4단위 × 절반 × 12 = 24.0). 이는 기대
총지출이 아니라 **첫 문항 행동의 평균 비용을 12배 한 대리값**입니다. DP 정책을 20,000회
전방 시뮬레이션한 실제 기대 지출은 **23.34단위**(최소 12, 최대 24)이고, 기대 정확도는
0.87675로 DP 값 0.87682와 일치합니다. "24.0/24를 전부 쓴다"는 문장은 0.66단위 과대 진술이며,
"예산이 구속한다"는 정성적 결론은 유지됩니다(97%).

### 2.7 [중대 M7] 2×2 단계게임의 판별자 지불이 명제 1과 모순된다

`latex/main.tex:515-518`의 정규형은 $u_J(C,V)=u_J(C,I)=c$("no evidence to add")로 둡니다.
그러나 "Clean"은 난독화하지 않는다는 뜻이고, 명제 1에 따르면 깨끗한 1라운드의 정확도는
$P_1(0)=j_v=0.88$입니다. **같은 표**(`latex/tables/tab_stage.tex`)가 $o=0$ 행에 0.8800을
인쇄합니다. 올바른 값은 $u_J(C,V)=j_v$입니다. 이 오류는 보고된 균형을 바꾸지는 않지만
(모든 열에서 $j_v>c$), 행렬과 모형이 서로 다른 게임을 말하고 있으며 "best-response gap 0"은
잘못된 행렬 안에서의 일관성만 보여 줍니다. `src/theory.py:452`의 주석도 같은 오류입니다.

### 2.8 경미한 이론 결함

- **m1**: 명제 1의 극한 "$a=b$이면 $1/2$"는 $a=b=0$($v=o=0$)에서 거짓입니다. 이때 모든
  라운드가 무정보라 $P_k=c$입니다(코드도 $c$를 반환). `latex/main.tex:226-227`.
- **m2**: 명제 3의 "$k^*(c)$는 $a>b$일 때만 유한"은 $c<1/2$에서 거짓입니다.
  `depth_threshold(0.05, 0.1, 0.2)=1`, `depth_threshold(0.4, 0.2, 0.2)=1`.
  `latex/main.tex:312`, 같은 과장이 `src/theory.py:214` 주석에도 있습니다.
- **m3**: 명제 6(동조)은 9개 명제 중 유일하게 부록 증명이 없습니다(증명 8개).
  `latex/main.tex:817-862`.
- **m4**: `src/theory.py`의 `pure_nash_debate` 주석 "the number of pure equilibria"는
  실제로는 "타이브레이킹 규칙과 일치하는 균형의 수"입니다(§2.2).

---

## 3. 코드 감사 (라인 단위)

전반적으로 깨끗합니다. 확인한 정상 항목:

- **지불 규약 단일화**: `theory.judge_utility`(P_d−b_c d), `theory.deceiver_payoff`,
  `env_debate`의 `payJ = correct − b_cost*d`, `payD = R*(~correct) − κ o d`가
  논문 식 (3)-(4)와 일치. 두 시뮬레이터가 같은 식을 씁니다.
- **루프 범위**: 깊이 $0..k$(`n_act=k+1`), 난독화 격자, `blk = T//n_blocks`(모든 T가
  20으로 나누어떨어짐: 6000/20000/12000), 최종 창 `W = T − round(0.8T)`가 정확히 누적·계수됨
  (`window_rounds` 반환, 테스트 있음). Polyak 평균은 쓰지 않으며, 창 평균이 루프 안에서
  누적되는지 테스트가 확인합니다.
- **보상 정규화**: EXP3는 `rD = (payD + κ k max o)/(R + κ k max o)`로 [0,1] 아핀 변환,
  선택확률 하한 1e-12, `zD` 최대값 정규화. Q러너도 같은 정규화 보상을 쓰며 아핀 변환이
  argmax를 보존합니다. 폭주 없음.
- **시드**: 조건마다 명시적 시드 1개, 30개 궤적은 한 스트림의 (S,T) 배열에서 독립 열로
  생성(문서에 "병렬 궤적"으로 정직하게 표기). 같은 시드를 모든 조건에 쓰는 **공통난수**
  설계이므로 조건 간 표본은 독립이 아닙니다 — 분산 감소에는 유리하지만 논문에 명시되지
  않았습니다(m14).
- **치팅·하드코딩**: 결과 JSON을 읽어 실험을 만드는 코드는 없고, 실험 → 병합 → 표·그림
  방향이 단방향입니다. `make_figures`는 결과 JSON만 읽고 난수를 쓰지 않아 6개 PNG가
  바이트 재현됩니다.
- **`check_numbers`**: 매크로 84개 전부 주장 spec으로 역추적·재평가, 표 13개 재생성 비교,
  PDF 텍스트 대조, 제어어+숫자 오타 스캔. 실제로 PASS.

지적 사항:

- **[중대 M6]** `dp_spend` 대리 계산(§2.6).
- **m11** `src/experiments.py`의 병합부에서 oversight의 "학습된 프로토콜/θ"는 **시드 0의
  argmax**를 씁니다. $\pi_w=0.70$에서 30개 시드의 최선 팔은 debate3(15), cross1(7),
  debate3(θ=0.775, 6), cross1(θ=0.725, 1)로 갈립니다. `tab_w2sgrid`의 "learnt protocol"
  열과 "학습자는 교차심문→debate→직접라벨로 전환한다"는 서술은 이 분산을 감추므로
  다수결 또는 평균 정확도 기준으로 바꾸는 것이 정직합니다.
- **m12** 테스트 이름이 내용보다 과장: `test_accuracy_increases_in_depth_iff_positive_drift`
  는 두 격자점만 검사하고, `test_no_pure_equilibrium_when_obfuscation_cheap`은 §2.2의
  인공물을 **고정**하고 있습니다(수정 시 함께 고쳐야 함).
- **m15** `build_tables` 첫 줄 "Every number in the manuscript is a macro"는 과장입니다.
  "twenty-eight point", "six points", "two orders of magnitude", "2{,}000 episodes",
  "two units per item" 같은 산문 숫자는 매크로가 아니어서 `check_numbers`가 잡지 못합니다.
  실제로 "two orders of magnitude"(40배 격자)는 부정확합니다(m4).

---

## 4. 서지 감사 — 11/11 1차 원문 일치

arXiv API와 Crossref를 **감사자가 직접** 조회해 저자 순서·제목·연도·권/호/페이지를 대조했습니다.

| 키 | 1차 자료 | 확인 결과 |
|---|---|---|
| irving2018 | arXiv:1805.00899 | Irving, Christiano, Amodei / "AI safety via debate" / 2018 ✓ |
| christiano2018 | arXiv:1810.08575 | Christiano, Shlegeris, Amodei / "Supervising strong learners by amplifying weak experts" / 2018 ✓ |
| leike2018 | arXiv:1811.07871 | Leike, Krueger, Everitt, Martic, Maini, Legg / 2018 ✓ |
| burns2023 | arXiv:2312.09390 | Burns 외 11인(12인) / 2023 ✓ |
| khan2024 | arXiv:2402.06782 | Khan 외 9인 / 2024 ✓ |
| kenton2024 | arXiv:2407.04622 | Kenton 외 10인 / 2024 ✓ |
| browncohen2023 | arXiv:2311.14125 | Brown-Cohen, Irving, Piliouras / 2023 ✓ |
| michael2023 | arXiv:2311.08702 | Michael 외 6인 / 2023 ✓ |
| browncohen2025 | arXiv:2506.13609 | Brown-Cohen, Irving, Piliouras, Chen, Li, Xun / 2025 ✓ |
| auer2002 | DOI 10.1137/S0097539701398375 | SIAM J. Comput. 32(1):48–77, 2002 ✓ |
| williams1992 | DOI 10.1007/BF00992696 | Machine Learning 8(3–4):229–256, 1992 ✓ |

모두 arXiv 프리프린트로 인용되어 있고(`@misc`), 학회/저널 게재 정보는 넣지 않았습니다.
정직한 처리입니다. 부분 저자 목록이나 `@misc` 누락은 없습니다.

---

## 5. 그림·표 감사 (6개 중 6개 직접 확인)

| 그림 | 확인 | 문제 |
|---|---|---|
| fig1_depth | (a) o<v 상승·o=v 하강 곡선이 이론과 일치, (b) 항등선 위 점들 | (b) 색상이 무슨 조건인지 범례 없음(m7) |
| fig2_threshold | $c^*_k$ 곡선, $o=v$가 1/2, $o>v$가 하강 | **y축이 0.28에서 잘려 $o=0.8$ 곡선이 사라짐**(m5) |
| fig3_kstar | 로그축, 근사가 항상 위(보수적) | 없음 |
| fig4_kappa | 학습 곡선과 전이, 축 라벨 정확 | **"no pure equilibrium" 음영 라벨이 거짓**(C2) |
| fig5_w2s | (a) $A(\pi)$와 $\pi$, 음영 이득, (b) 프로토콜 프런티어·DP·게이트·UCB | 없음 |
| fig6_cap_syc | (a) 상한이 v로 접근, (b) 동조 직선과 측정점 | (a) 우점 임계값 $c^*_k$를 **난독화 축**에 겹쳐 그려 단위가 섞임(m6) |

표는 13개 모두 결과 JSON에서 생성되고, `tab_check`·`tab_kvc`·`tab_cost`·`tab_learner`의
값을 원자료와 대조해 일치를 확인했습니다. 다만 `tab_check`의 $o=0.8$·$k=1$=0.512는
명제 4의 `P_k<1/2`와 모순되므로, 표가 옳고 명제가 틀립니다.

---

## 6. 문서 간 일관성·프라이버시

- **수치 일관성**: README·README.ko·manuscript_kr·main.tex의 핵심 수치($c^*_k$=0.6619,
  2/4.47, 0.6087/0.6522, σ*=0.3438, 0.7600, 0.8768/0.8686/0.8567, 0.9542)는 결과 JSON과
  모두 일치합니다.
- **결론 일관성**: 한계(합성 게임, S=30 병렬 궤적, LLM 없음, 동료심사 없음)가 README,
  README.ko, main.tex §7에 일관되게 명시되어 있습니다. `S=30`의 의미를 오해하지 않도록
  "독립 환경 30개도 LLM 30개도 아님"을 명시한 점은 우수합니다.
- **모순**: 명제 7의 거짓 진술이 `manuscript_kr.md:40`("(1라운드 읽기, 완전 난독화)가
  균형")과 `writeback/research_index_entry.json`("closed-form obfuscation-profitability
  threshold R j_v = 0.88", "32.9 million debate episodes")에 그대로 복제되었습니다.
  실제 debate 에피소드는 **29.7M**(총 44.82M 중 oversight 15.12M)입니다(m10).
- **프라이버시·내부경로**: 텍스트 161개, PDF 17쪽, ZIP 171개 항목을 절대경로(작업 영역·사용자
  홈·윈도 프로필), 개인 이메일, 휴대전화, 실명 패턴으로 스캔 → **0건**. PDF 메타데이터도
  저자 표기와 제목뿐입니다. `platform/audit_repo.py`(텍스트 1075·PDF 37·ZIP 1843) PASS.

---

## 7. 결함 목록 (파일:라인)

### 치명 (Critical)

| # | 위치 | 내용 | 수정 |
|---|---|---|---|
| C1 | `latex/main.tex:485-487`, `:851-853`, `:495-499`, `latex/tables/tab_params.tex`, `manuscript_kr.md:40`, `writeback/research_index_entry.json` | 명제 7: 균형 프로필이 (1라운드 읽기)가 아니라 **(0라운드 읽기)**, 한계가치 임계값이 $Rj_v$=0.88이 아니라 **$R(j_v-cv)$=0.46**, 따라서 "κ<0.88이면 완전 난독화"는 κ=0.5에서 반례 | 프로필·임계값·증명·표·국문요약·writeback을 한 번에 수정하고, $Rj_v$가 쓰인 "닫힌 해 대비 0.30" 비교도 재계산 |
| C2 | `src/theory.py:400-417`, `latex/main.tex:127-129`, `:491-492`, `:626`, `:637`, `:813`, `src/make_figures.py:158-163`, `README.md:87`, `README.ko.md:86`, `tests/test_scalable_oversight.py:211` | "순수균형이 존재하지 않는 구간"은 `argmax` 타이브레이킹 인공물. 실제로는 모든 κ에서 3개(이상)의 붕괴 균형이 존재 | `pure_nash_debate`가 허용오차 내 **모든** 최선반응을 열거하도록 수정, "정직한(양의 깊이) 균형이 없다"로 재서술, fig4 음영·테스트·결론 수정 |

### 중대 (Major)

| # | 위치 | 내용 |
|---|---|---|
| M1 | `latex/main.tex:373`, `:388`; `latex/tables/tab_check.tex` | $o>v$에서 "$P_k<1/2$"는 거짓(반례 $P_1(0.8)=0.512$). 자체 표 3과 모순 |
| M2 | `latex/main.tex:115` vs `:230-236` | 도입부 "increasing iff v>o"는 거짓(반례 v=0.6,o=0.55,c=0.6에서 P1>P2)이고 비고 1과 모순 |
| M3 | `latex/main.tex:819-825` | 명제 1 증명의 우도비 $(a/b)^k$·일계확률우세 논법은 무효 |
| M4 | `latex/main.tex:827-831` vs `:281-284` | 명제 2 증명이 "증명 불가"로 선언한 $c^*_k$ 단조성을 증명이라 주장 |
| M5 | `latex/main.tex:844-848` | 명제 5 단조성 증명이 비약(유한 k에서 $c^*_k=1$은 존재하지 않음). 수치적으로는 참 |
| M6 | `latex/main.tex:718`, `src/build_tables.py:127-129` | DP 기대 지출 24.0은 대리값. 실제 기대 23.34/24 |
| M7 | `latex/main.tex:515-518`, `src/theory.py:452` | 2×2 게임 $u_J(C,V)=c$가 명제 1의 $j_v=0.88$과 모순(표는 0.8800 인쇄) |

### 경미 (Minor)

| # | 위치 | 내용 |
|---|---|---|
| m1 | `latex/main.tex:226-227` | $a=b=0$에서 극한 1/2 거짓(실제 $P_k=c$) |
| m2 | `latex/main.tex:312`, `src/theory.py:214` | "유한 ⇔ a>b"는 $c<1/2$에서 거짓 |
| m3 | `latex/main.tex:817-862` | 명제 6(동조) 증명 누락(9개 중 8개만) |
| m4 | `latex/main.tex:619` | "two orders of magnitude": 0.05→2.0은 40배(1.6 order) |
| m5 | `figures/fig2_threshold.png` | y축 절단으로 $o=0.8$ 곡선 소실 |
| m6 | `figures/fig6_cap_syc.png` | $c^*_k$(확률)를 난독화 축에 혼합 표시 |
| m7 | `figures/fig1_depth.png` | (b) 패널 색상 범례 없음 |
| m8 | `README.md:58`, `build_package.py:20` | README가 근거로 인용하는 이 보고서가 ZIP에 포함되지 않음 |
| m9 | `src/build_package.py:1-6` | ZIP "reproducible bytes"는 부분 파일의 `runtime_s` 때문에 성립하지 않음(병합 JSON만 재현) |
| m10 | `writeback/research_index_entry.json` | "32.9 million debate episodes" → 실제 29.7M |
| m11 | `src/experiments.py:340`, `latex/tables/tab_w2sgrid.tex` | "학습된 프로토콜"이 시드 0의 argmax(π=0.70에서 15/7/6 분산) |
| m12 | `tests/test_scalable_oversight.py:67,211` | 테스트 이름이 검사 범위보다 과장, C2 인공물을 고정 |
| m13 | `latex/main.tex:621-623` | "sits at the prior"(0.586 vs 0.600) 표현 과장 |
| m14 | `src/experiments.py:40` | 조건 간 공통난수 설계 미공개 |
| m15 | `src/build_tables.py:1-6` | "Every number is a macro" 과장(산문 숫자 다수) |
| m16 | `README.md:51`, `README.ko.md:51` | 명제 1–9 "proved where stated" 표기가 실제(증명 8개, 그중 3건 무효)보다 강함 |

---

## 8. 수정 우선순위 (권고)

1. **C1·C2**를 먼저 고치지 않으면 이 원고는 "거짓 명제를 포함한 논문"입니다. 두 건 모두
   수식·표·그림·국문요약·writeback·테스트를 동시에 건드립니다.
2. **M1·M2·M7**은 문장 수준 수정으로 끝나며, 자체 표와의 모순을 없앱니다.
3. **M3·M4·M5**는 "증명"을 철회하고 비고/수치 관찰로 내리거나, 올바른 증명으로 교체해야
   합니다. 현재 상태로는 "명제 9개 증명"이라는 서지 표기가 성립하지 않습니다.
4. **M6**은 DP 정책 전방 시뮬레이션으로 기대 지출을 계산해 매크로로 내보내면 됩니다
   (23.34). 그러면 산문과 수치 감사가 다시 맞습니다.
5. 경미 항목은 한 번의 편집 라운드로 묶어 처리하고, 수정 후 `pytest`·`check_numbers`·
   `tectonic`·`verify_bib`·`build_package`·`audit_repo.py`를 다시 통과시켜야 합니다.
   수정 시 `manuscript_kr.md`, `README*`, `writeback/research_index_entry.json`도 같은
   커밋에서 갱신해야 재발을 막습니다.

---

## 9. 이 검증이 확립하지 않는 것

- **인간 동료심사가 아닙니다.** AI 감사는 계산·진술 일관성을 잡지만, 모형 선택의 타당성이나
  문헌적 기여의 독창성은 판단하지 않습니다.
- 언어모델·인간 판별자 실험은 없습니다(원고가 범위 밖으로 명시). (v,o) 매개변수화가 실제
  debate 전사와 대응하는지는 미검증입니다.
- 저는 학습 하이퍼파라미터(τ, 학습률, UCB c)에 대한 민감도 분석을 새로 수행하지 않았습니다.
  재현성은 확인했지만 **견고성**은 확인하지 않았습니다.
- 부록 증명의 오류는 반례·비약을 지적한 것이며, 해당 명제들을 올바르게 증명했는지 또는
  반증했는지는 별도 작업입니다(단, C1·C2·M1·M2는 반례로 반증되었습니다).

---

## 10. 2차 재감사 — 수정본 적대적 재검증 (2026-12-16)

### 10.1 방식

수정본 전체를 저장소 밖 격리 사본으로 복사해 `results/parts/`를 비우고 124개 조건을
다시 생성한 뒤 병합·표·그림·PDF·패키지·저장소 감사를 전부 다시 돌렸습니다. 원본
폴더에서는 **이 보고서의 이 절만** 추가했고(코드·논문·표·그림·데이터·ZIP 불변,
`git commit`/`git push` 없음), 감사 중 만든 격리 사본은 마지막에 삭제했습니다.

1차 보고의 "C1–C2, M1–M7, m1–m16 모두 수정" 서술은 신뢰하지 않고, ① 수학적 주장은
`src/`를 import하지 않는 감사자 독립 스크립트로 정확 유리수(`fractions.Fraction`) 산술로
재계산하고, ② 수치는 결과 JSON·매크로·컴파일된 PDF와 대조하고, ③ 그림은 4종을 직접
육안 확인하는 방식으로 검증했습니다.

### 10.2 게이트 재실행 (격리 사본, 수정본)

| 검사 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **85 passed** (19.2 s; 1차 79 → 85) |
| 전 조건 재실행 | `python3 src/experiments.py --group all --workers 8` | 124/124 ok (23.1 s) |
| 병합 | `python3 src/experiments.py --merge` | 124 조건(debate 103, oversight 21), missing 0 |
| 병합 JSON 해시 | 격리 사본 재생성 후 비교 | `eddfed6f227ef921b42eb1ec098542ed079a496985c2786fad1f269ea5de6c8f`, 원본과 **바이트 동일** |
| 수치 감사 | `python3 src/check_numbers.py --json` | **PASS (0 mismatches)**, macros 88 / claims 88 / tables 13 / pages 18 |
| 서지 | `python3 src/verify_bib.py` | **PASS 11/11** |
| 컴파일 | `tectonic -X compile latex/main.tex` | exit 0, **18쪽**, Overfull **0** / Underfull **0** / Missing character **0**, 경고 0 |
| 표·그림 재생성 | `build_tables.py` · `make_figures.py` 후 md5 비교 | 매크로·표 13개·PNG 6개 **20/20 바이트 동일** |
| 패키지 | `python3 src/build_package.py` | 172항목, `testzip() is None`, 폴더와 항목별 바이트 동일, `__pycache__`·로그 0 |
| 저장소 게이트 | `python3 platform/audit_repo.py --skip-tests` | **AUDIT PASS** (text 1075 / pdf 37 / zip entries 1844) |

### 10.3 1차 결함 해결 판정 — 전수 대조

**치명**

| # | 수정 위치 | 감사자 확인 | 판정 |
|---|---|---|---|
| C1 | `latex/main.tex:500-521`(명제 7·한계가치), `latex/tables/tab_params.tex`, `manuscript_kr.md`, `writeback/research_index_entry.json`, `src/theory.py:398-457`, `tests/…:292` | 정확 유리수 재계산: $o=1$이면 $a=0,b=1-v$이므로 $P_d(1)=c\,v^d\le c$, $b_c>0$에서 $d=0$이 **유일** 최선반응 → (0라운드, 완전 난독화)가 모든 $\kappa_o\ge0$에서 균형. $d=1$에서 $U_D$의 $o$ 기울기는 $R(j_v-cv)=0.46$(=0.88−0.42)이며 $Rj_v=0.88$이 아님. $\kappa_o=0.5$에서 $o=0$ 지불 0.12 > $o=1$ 지불 0.08로 1차 반례도 성립하지 않음 | **해결** |
| C2 | `src/theory.py:398-439`(전 최선반응 열거), `latex/main.tex:129-135,503-511,819`, `src/make_figures.py:162-167`, `README.md`·`README.ko.md`, `tests/…:245` | 0.2 격자 전수 열거(독립): $\kappa_o=0.10$·$0.261$에서 $(0,0.6),(0,0.8),(0,1.0)$ 3개·양의 깊이 0개, $\kappa_o=0.27/0.30/0.50/2.0$에서 $(3,0)$ 추가로 4개. 양의 깊이 균형의 출현 임계값을 이분법으로 좁히면 $0.2611333=[P_3(0)-P_3(1)]/3$으로 부록·본문 값과 일치. fig4 음영 라벨도 "no positive-depth pure equilibrium"으로 수정됨 | **해결** |

**중대**

| # | 확인 | 판정 |
|---|---|---|
| M1 | `latex/main.tex:383-389`: $o>v$에서 $P_k<1/2$ 주장을 철회하고 유한 깊이 반례를 명시. 독립 계산 $P_1(0.8)=0.512$, $P_2(0.8)=0.46416$; `tab_check` 0.512000과 일치 | **해결**(표 인용에 경미 N2) |
| M2 | `latex/main.tex:113-118`·`228-245`: 도입부의 "iff $v>o$"를 철회하고 비고 1에 반례($v{=}0.6,o{=}0.55,c{=}0.6$에서 $P_1=0.5760>P_2=0.57564$)를 명시. 테스트도 `test_positive_drift_does_not_imply_monotone_accuracy`로 교체 | **해결** |
| M3 | 부록 `main.tex:864-876`: 무효였던 우도비 $(a/b)^k$·일계확률우세 논법을 삭제하고 SLLN/CLT 증명으로 교체, 단조성은 "증명하지 않음"으로 명시 | **해결** |
| M4 | 명제 2(`main.tex:280-300`)가 $c^*_k$ 단조성을 격자 관찰로 내리고, 부록(`877-886`)은 극한·1/2·$<1/2$만 증명 — 본문과 부록의 모순 소멸 | **해결** |
| M5 | 부록(`909-918`): "$c^*_k=1$이 되는 난독화" 논법을 $o\to v$ 극한 논법으로 교체, 단조성은 수치 관찰로 표기. 감사자 계산으로 $o^{\rm cap}_k$가 $k=1..32$에서 단조(0.6087→0.6522→…→0.70 접근)임을 확인 | **해결** |
| M6 | `latex/main.tex:754-756`, `src/env_oversight.py:78-120`, `tests/…:454`: 대리값 대신 DP 정책의 전방 기대지출. 독립 DP 재구현 결과 기대 정확도 **0.876817**, 전방 기대지출 **23.3401**/24, 정책은 $p<0.75$ 구간 cross2·그 위 direct(본문 서술과 일치), 10만 회 전방 MC 23.334·0.87691 | **해결** |
| M7 | `latex/main.tex:538-548`·`src/theory.py:460-480`: $u_J(C,V)=j_v=P_1(0)=0.88$로 수정하고 "clean은 $o=0$"임을 명시. `tab_stage` 0.8800과 일치, 최선반응 격차 0 | **해결** |

**경미** — 16건 전부 확인했습니다.

| # | 확인 | 판정 |
|---|---|---|
| m1 | 명제 1·2에 $a=b=0\Rightarrow P_k=c$ 명시(`main.tex:224-230,286-289`), 테스트 추가 | 해결(국문 요약은 N3) |
| m2 | 명제 3을 $c\in(1/2,1)$로 제한하고 $a{=}0.1,b{=}0.2,c{=}0.05$ 예시 추가, `theory.py:214-221` 주석 수정 | 해결 |
| m3 | 부록에 동조(명제 6) 증명 추가 — 증명 9개 | 해결 |
| m4 | "two orders of magnitude" → "a factor of forty"(`main.tex:649`) | 해결 |
| m5 | fig2 y축 0–1.02, $o=0.8>v$ 곡선 표시(육안 확인) | 해결 |
| m6 | fig6(a)는 상한만, $v$ 점선(육안 확인) | 해결 |
| m7 | fig1(b)에 $o$별 범례 6색 추가(육안 확인) | 해결 |
| m8 | `src/build_package.py:28`이 이 보고서를 포함, ZIP 172항목에 존재 | 해결 |
| m9 | `build_package.py` 서두에 "part 파일 `runtime_s` 때문에 ZIP 바이트는 재현 불가" 명시 | 해결 |
| m10 | writeback·README "29.7 million debate episodes"(총 44.82M 중) | 해결 |
| m11 | `src/experiments.py:343-355`가 모달 팔과 시드 수를 기록, `tab_w2sgrid`에 "cross2 (21/30)" 등 표기 | 해결 |
| m12 | 과장된 테스트명 교체(`…:67,77,106,114,245,292`) | 해결 |
| m13 | "stays near the prior"(`main.tex:655`)로 수정 | 해결 |
| m14 | 공통난수 설계를 §5.1(`main.tex:630-636`)과 README 한계에 공개 | 해결 |
| m15 | `build_tables.py` 서두에 산문 숫자가 감사망 밖임을 명시 | 해결 |
| m16 | README·README.ko 검증표를 "대수적 주장은 부록 증명, 단조성·보수성은 수치 관찰"로 수정 | 해결 |

### 10.4 신규 결함 — 치명 0 · 중대 0 · 경미 5

수정 과정에서 **새로 유입된 치명·중대 결함은 없습니다.** 다만 재감사에서 다음 5건을
새로 적출했습니다(1–4번은 1차 감사가 놓친 잔존 항목, 5번은 수정본 서술).

| # | 등급 | 위치 | 내용·근거 | 권고 |
|---|---|---|---|---|
| N1 | 경미(명제 진술) | `latex/main.tex:579-582`, `src/theory.py:556-558`, `tests/…:335-336` | 명제 8의 "the confidence above which the student keeps its own answer is $1-\pi$"는 **$\pi$**여야 합니다. 같은 명제의 식 (14)가 $\max(p,\pi)$를 적분하며 전환점이 $p=\pi$이고, $\pi=0.6$이면 $1-\pi=0.4$로 신뢰도 정의역 $[1/2,1]$ 밖입니다. 코드 `w2s_threshold`와 그 테스트가 같은 값을 고정하고 있습니다. 매크로·표·그림에는 쓰이지 않아 수치 영향은 0입니다(grep으로 확인) | $1-\pi\to\pi$, 함수·테스트·PDF 재컴파일 |
| N2 | 경미(인용) | `latex/main.tex:386-387` | $P_2(0.8)=0.464$를 "(Table 3)"로 인용했으나 `latex/tables/tab_check.tex`에는 $k=1,4,8$ 행만 있습니다. 값 자체는 정확(감사자 계산 0.46416) | 표에 $k=2$ 행 추가 또는 인용 삭제 |
| N3 | 경미(문서) | `manuscript_kr.md` 핵심결과 1 | "극한은 $a>b$이면 1, $a=b$이면 1/2, $a<b$이면 0"이 $a=b=0\Rightarrow P_k=c$ 예외를 빠뜨렸습니다(원고 명제 1은 수정됨) | 예외 한 구절 추가 |
| N4 | 경미(서술 긴장) | `latex/main.tex:519-521` vs `:938-941` | 본문은 $\kappa_o^{\rm deb}$를 "닫힌 해가 아니다"라고 하고, 부록은 $[P_3(0)-P_3(1)]/3$이라는 정확식을 제시합니다. 감사자 계산으로 두 값이 0.2611333으로 동일하므로 **둘 다 옳지만** 서로 긴장합니다 | "$d^*(0)=3$을 조건으로 준 닫힌 식"으로 정리 |
| N5 | 경미(서술) | `latex/main.tex:760-767` | "모달 팔이 cross-examination→debate→direct로 이동"은 `tab_w2sgrid`와 어긋납니다(0.70 debate3, 0.75–0.90 cross1). 표가 정본이고 본문도 분열을 인정하므로 결론에는 영향 없음 | "구간에 따라 갈린다"로 완화 |

### 10.5 점수와 게이트 판정

| 영역 | 1차 | 2차 | 근거 |
|---|---|---|---|
| 결정적 재현성 | 10 | **10** | 124 조건 전량 재실행, 병합 JSON 바이트 동일, 표·그림 20/20 바이트 동일 |
| 테스트·수치 감사 | 9 | **9.5** | 85 통과, `check_numbers` 88매크로·0불일치. 산문 숫자는 여전히 감사망 밖(m15로 문서화) |
| 서지 | 10 | **10** | 11/11 1차 API 일치 유지 |
| 컴파일·패키지 | 9 | **9.5** | 18쪽, Overfull/Underfull/Missing 0, ZIP 172항목 바이트 동일. ZIP 바이트 재현 불가는 문서화된 한계로 남음 |
| 프라이버시·내부경로 | 10 | **10** | `audit_repo.py` PASS, 텍스트·PDF·ZIP 0건 |
| 이론 정확성 | 4 | **8.5** | C1·C2·M1–M5·M7을 독립 계산으로 **참**임을 확인. 잔존 N1(명제 8 임계값) |
| 문서 간 일관성 | 5 | **8** | 도입부·비고·부록·국문·writeback 모순 해소. 잔존 N2–N5 |

가중 평균(재현성 15·테스트 10·서지 10·컴파일 10·프라이버시 10·이론 25·문서 20)은 9.1이며,
수정되지 않은 명제 오류 1건과 검증되지 않은 견고성(하이퍼파라미터 민감도)을 반영해
**종합 9.0 / 10**으로 보수적으로 적습니다.

**게이트: 전부 통과.** 테스트·수치 감사·서지·컴파일·패키지·저장소 감사 6종 모두 PASS이고,
산출물(JSON·표·그림·PDF)은 격리 사본에서 바이트 수준으로 재현됩니다. 다만 투고 전
N1–N5(특히 N1)를 고치고 다시 컴파일·감사하기를 권합니다.

### 10.6 이 재감사가 확립하지 않는 것

- 여전히 **인간 동료심사가 아닙니다.** 수정본의 명제를 참·거짓으로 판정한 범위는 위에
  적은 항목이며, 모형 선택의 타당성과 문헌 기여의 독창성은 판정하지 않았습니다.
- 학습 하이퍼파라미터($\tau$, 학습률, UCB $c$)에 대한 **민감도 분석은 새로 하지
  않았습니다.** 재현성은 확인했지만 견고성은 여전히 미확인입니다.
- N1–N5는 문장 수준 수정으로 끝나지만, 수정 후 PDF·매크로·감사를 다시 돌려야 합니다.
- 이 보고서는 수정 이후 ZIP(`scalable_oversight_package.zip`)보다 최신입니다. ZIP에는
  2차 재감사 절이 없는 보고서가 들어 있으므로, 배포 전 `python3 src/build_package.py`로
  다시 묶어야 항목별 바이트 일치가 유지됩니다.

---

## 부록 A. 재현성 재실행 상세 (이전 재실행 기록을 흡수)

- 격리 사본에서 `results/parts/`를 비우고 124개 조건을 재생성: **전 조건 성공**.
- 병합 JSON: 원본과 **SHA-256 동일**(`492afb4c…c477`), 수치 필드 15,281개 최대차 **0.0**.
- 조건별 part 124개: `runtime_s` 제외 수치 필드 359,726개 최대차 **0.0**.
- 표·매크로 재생성: 변경 0, 84개 매크로 전부 주장 spec으로 재해석 일치, PDF 텍스트 누락 0.
- PDF: 17쪽, Overfull/Underfull 0, 미정의 참조 0, 텍스트가 원본과 동일.
- 그림 6종 재생성: 바이트 동일. 패키지 171항목: 폴더와 바이트 동일, `testzip()` 정상,
  `__pycache__`·로그·절대경로 0.
- 결론: **계산 파이프라인의 결정성과 패키지 무결성은 이전 보고와 동일하게 확립**되었습니다.
  이번 감사의 새로운 발견은 모두 **이론 진술과 문서 서술**에 있습니다.

---

## 부록 B. N1–N5 후속 수정 기록 (2026-12-16, 저자 측)

2차 재감사의 잔존 경미 5건(N1–N5)을 모두 수정하고 재검증했습니다.

| # | 수정 내용 | 확인 |
|---|---|---|
| N1 | 명제 8의 학생 신뢰도 임계값을 $1-\pi$에서 $\pi$로 정정 (`latex/main.tex`), `src/theory.py`의 `w2s_threshold`와 `tests/`를 같은 값으로 수정 | $\pi=0.6$이면 전환점 $p=0.6$으로 정의역 $[1/2,1]$ 안; `pytest` 85 통과 |
| N2 | `tab_check`에 $k=2$ 행을 추가해 $P_2(0.8)=0.464160$을 표에 실어 Table 3 인용을 정확히 함 (`src/build_tables.py`) | `check_numbers.py` 재생성·PDF 텍스트 0불일치 |
| N3 | `manuscript_kr.md` 핵심결과 1에 $0<a=b$에서 $1/2$, $a=b=0$에서 $P_k=c$ 예외를 명시 | 원고 명제 1과 일치 |
| N4 | 본문의 $\kappa_o^{\mathrm{deb}}$ 서술을 조건부 닫힌 식 $\kappa_o^{\mathrm{deb}}=R[P_3(0)-P_3(1)]/3=0.261$($d^*(0)=3$은 전수 열거로 확인)으로 정리하고 부록에도 같은 $R$ 인자를 명시 | 부록 정확식과 정합, 이분법 값 0.2611333과 동일 |
| N5 | 모달 팔 서술을 `tab_w2sgrid` 실측 순서에 맞게 수정: $\pi_w\le0.65$ cross2, $\pi_w=0.70$ debate3, $0.75\le\pi_w\le0.90$ cross1, $\pi_w=0.95$ direct | 표와 일치, 중간 구간의 시드 분열은 유지 |

수정 후 `pytest -q tests` 85 통과, `python3 src/check_numbers.py --json` PASS(0 불일치, 88 매크로·13표·18쪽 PDF), Tectonic 재컴파일 Overfull/Underfull 0, `python3 src/build_package.py`로 ZIP 재생성(항목별 바이트 일치)을 확인했습니다.
