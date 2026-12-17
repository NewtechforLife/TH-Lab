# 독립 검증 보고서 — Study 10 「더 많이 생각할수록 더 안전하지 않다」

**감사 성격.** 제3자 독립 검증 에이전트(AI)의 적대적 감사입니다. 원고를 작성한 에이전트와 다른
실행이 전체 파이프라인을 격리 사본에서 처음부터 다시 돌리고, 수학·증명·코드·서지·그림·문서를
1차 자료와 대조했습니다. **인간 동료심사는 아닙니다**(AI 감사는 사람의 검토를 대체하지 못합니다).
감사일: 2026-12-17. 감사 중 연구 원본 파일은 수정하지 않았고(이 보고서만 신규 작성),
`git commit`/`git push`/`docs/` 수정은 하지 않았습니다.

> **편집 고지(2026-12-18, 저자 측).** 이 보고서의 판정·점수·수치·인용은 감사자가 쓴 그대로이며
> 바꾸지 않았습니다. 저장소 규칙 6(개인정보·내부 절대경로 0건)을 지키기 위해, 감사 실행 환경의
> 절대경로 문자열만 서술형·상대경로로 바꿨습니다. 감사 이후 수행한 수정 내역은
> `audit_response.md`에 있습니다.

**종합 점수: 8.5 / 10 — 「계산 파이프라인은 바이트 수준으로 재현되고 이론의 수치적 진술은 전부
참이다. 남은 결함은 증명 한 곳의 논리 비약, 지표 정의의 내부 충돌, 그리고 인쇄물에 그대로 보이는
문서·그림 결함이다.」**

| 영역 | 점수 | 근거 요약 |
|---|---|---|
| 결정적 재현성 | 10/10 | 131개 조건 전량 `--force` 재실행 → 결과 JSON **135개 전부 SHA-256 동일**, 두 번 연속 실행도 동일 |
| 테스트·수치 감사 | 9.5/10 | pytest 46 통과, `check_numbers.py` PASS(78 매크로·14표·산문 수치·15 수식 청구, 0불일치), 재컴파일한 PDF에 대해서도 PASS |
| 서지 | 10/10 | arXiv API **22/22** 재대조(전 저자·제목·연도·eprint), 22/22 본문 인용, 인용 맥락 전부 적합 |
| 컴파일·패키지 | 9/10 | Tectonic 0.17.0 재컴파일 18쪽, Overfull/Underfull 0, 미정의 참조 0, 원본과 **PDF 텍스트 완전 일치**. ZIP 182항목이 폴더와 바이트 동일. 단 그림 6이 현재 소스에서 재생성되지 않아 PDF·ZIP의 해당 이미지가 1개 값만큼 낡음(m7) |
| 프라이버시·내부경로 | 10/10 | 텍스트·PDF 텍스트·ZIP 항목 스캔 절대경로·이메일·전화번호·실명 **0건**, `audit_repo.py` AUDIT PASS |
| 이론 정확성 | 8/10 | 명제 1–10·따름정리 1–2의 **수치적 진술은 전부 참**(독립 재유도·전수 열거·이분법으로 확인). 다만 명제 10 증명의 오목성 논증이 비약(M3), 명제 5(iii)의 가정 누락(m12), 깊이 지표 $R$ 정의 충돌(M1) |
| 문서 간 일관성 | 7/10 | 국문 요약 수치 오류(m1), 표 번호 오참조(m2), 테스트 개수 불일치(m3), 표 1 캡션·본문의 $\sigma$/$1-\sigma$ 혼동(m4), 표 2와 모순되는 본문(M2) |

결함 집계: **치명(Critical) 0건 · 중대(Major) 3건 · 경미(Minor) 15건.**

---

## 0. 브리핑 형식 요약 (AGENTS.md §5)

**1. 연구주제.** 검증기(verifier)가 불완전할 때, 추론 예산을 늘리는 것이 배포되는 답을 더
안전하게 만드는가.

**2. 연구목적.** 후보를 더 많이 뽑는 축(넓이 $N$), 사슬을 더 길게 가는 축(깊이 $D$), 하나의 예산을
둘로 나누는 축에서 "벤치마크 성능은 오르는데 배포 안전성은 떨어지는" 구간의 경계를 닫힌 해로
구하고, 조기 종료·예산 상한·중간 게이트가 각각 무엇을 막고 무엇을 못 막는지 값을 매기는 것.

**3. 결론.** 수학적으로는 "더 많이 뽑을수록 좋아진다"가 검증기가 헛점을 통과시키는 바로가기를
골라내는 순간 깨집니다. 후보를 늘리면 "정답이 후보 안에 있는가"라는 벤치마크 점수는 1에 가까워지지만,
실제로 배포되는 답이 정답일 확률은 어느 지점(기준값에서 후보 11개)에서 꼭짓점을 찍고 다시 떨어져
후보 1개일 때보다도 나빠집니다. 사슬을 길게 가는 쪽은 정답과 유해 답의 비율을 바꾸지 못하고
둘 다 같은 비율로 키울 뿐이며, 같은 예산이라면 넓게 쓰는 쪽이 항상 더 위험합니다. 게이트(중간 검증)는
정답을 깎지 않고 유해만 줄이지만, 그 게이트의 검출률이 특정 문턱을 넘지 못하면 아무리 많이 달아도
유해 상한을 목표 아래로 내리지 못합니다. 이 연구는 그 문턱과 상한, 그리고 상한에 걸리는 비용을
전부 공식으로 계산해 두었습니다.

---

## 1. 감사 환경과 재실행

**격리 경로.** 브리프는 `/tmp/verify_s10_tmp`를 지시했으나, 이 실행 환경은 **명령 한 번마다 `/tmp`가
새로 만들어지고 사라집니다**(이전 명령이 만든 사본이 다음 명령에서 보이지 않음). 그래서 저장소
바깥이면서 이 실행에서 지속되는 작업공간 아래 `.verify_s10_tmp` 폴더에 사본을 만들어 같은 목적(격리·원본
불변·종료 시 삭제)을 지켰습니다. 사본에는 `__pycache__`·`.pytest_cache`를 제외한 전 파일이
들어갔고, 작업 종료 시 삭제했습니다.

**환경.** Python 3.12.16, numpy 2.5.4, matplotlib 3.11.2, pytest 9.2.0, PyMuPDF, Tectonic 0.17.0
(작업공간 아래 `.tools` 폴더). 4 vCPU / 4 GB. 셸은 프로세스당 CPU 300초 한도를 둡니다(아래 m9에 영향).

| 검사 | 명령(사본에서) | 결과 |
|---|---|---|
| 원본 해시 고정 | `sha256sum results/**/*.json` | 135개 파일 기록 |
| 단위 테스트 | `python3 -m pytest -q tests` | **46 passed** (0.89 s) |
| 전 조건 재실행 | `python3 src/experiments.py --force` (2회) | 131/131 조건, 6.4 s, 두 실행 모두 merged JSON `7ec02e11…94b00` |
| 결과 비교 | 135개 JSON 해시 대조 | **차이 0건** (part 131 + merged + verifier·bib·claims 기록) |
| 표·매크로 재생성 | `python3 src/build_tables.py` | `latex/macros.tex` 78개, 표 14개 **바이트 동일** |
| 그림 재생성 | `python3 src/make_figures.py` | 그림 5종 바이트 동일, **fig6만 39픽셀 상이**(m7) |
| 수치 감사(원본 PDF) | `python3 src/check_numbers.py --json` | **PASS (0 mismatches)**, 18쪽 |
| 수치 감사(재컴파일 PDF) | 〃 (PDF 교체 후) | **PASS (0 mismatches)**, 18쪽 |
| 이론 검증기 | `python3 src/verify_theory.py` | 단일 실행은 CPU 한도로 SIGKILL → **12개 검사군을 개별 프로세스로 실행, 12/12 통과**, 값은 원본 `theory_verification.json`과 완전 일치 (m9) |
| 서지 | `python3 src/verify_bib.py` | **PASS 22/22**, `bib_verification.json` 바이트 동일 |
| PDF 컴파일 | `tectonic -X compile --keep-logs latex/main.tex` | exit 0, **18쪽**, Overfull/Underfull **0**, 경고 0 |
| PDF 텍스트 대조 | PyMuPDF, 원본 vs 재컴파일 | 18쪽 **텍스트 완전 일치**(차이 페이지 0), 바이트는 그림 1장 때문에 1~2바이트 차 |
| 패키지 | `python3 src/build_package.py` (2회) | 182항목, `testzip() is None`, 재빌드 2회 **동일 해시**, 폴더와 항목별 바이트 동일 |
| 저장소 게이트 | `python3 platform/audit_repo.py` | **AUDIT PASS** (전 연구 테스트·인덱스 스키마·사이트 검증·프라이버시 0건) |

**재현성 결론.** 계산 파이프라인은 신뢰할 수 있습니다. 131개 조건을 전부 다시 돌린 결과가 원본과
**바이트 동일**이고, 그로부터 만든 표·매크로·PDF 텍스트도 원본과 같습니다. 즉 아래에 적는 문제들은
**계산 버그가 아니라 진술·정의·문서의 문제**입니다.

---

## 2. 이론·증명 적대적 재유도

원고의 부록 증명과 `src/theory.py`에 의존하지 않고, `latex/main.tex`의 진술만 읽고 공식을 처음부터
다시 유도한 뒤 독립 스크립트로 수치를 재계산했습니다(감사자 자체 계산, `math` 모듈만 사용).

### 2.1 명제별 판정

| 명제 | 감사자 재유도 | 진술의 참·거짓 | 판정 |
|---|---|---|---|
| 1 결과 법칙 | $x^N-y^N+x^N$ 소거로 $\sum=1$ 확인 | 참 | — |
| 2 역전(봉우리) | $A'=x^N\ln x-y^N\ln y=0\Leftrightarrow(x/y)^N=\rho$, $0<y<x<1$이므로 $\rho>1$, 해 유일·전역 최대 | 참 | 진술은 $A(N^*)>A(1)$, 증명은 $\ge$만 보임(사실은 $N^*>1$이면 자동 성립 — 표기 문제로 결함 아님) |
| 따름정리 1 (계산 역설) | $A$가 $[N^*,\infty)$에서 감소, $A(N^*)\ge A(1)$, 극한 0 → 근 유일 | 참 | — |
| 따름정리 2 (예산 상한) | $S\ge\sigma\Leftrightarrow N\le\ln\sigma/\ln x$ | 참 | — |
| 3 위험 조정 최적 | $U'=(1+d)x^N\ln x-y^N\ln y=0\Leftrightarrow(x/y)^N=\rho/(1+d)$, $d<\rho-1$ 조건 | 참 | — |
| 4 검증기 종류 | $(q_t,r_t)$ 대입, $\kappa\to1$에서 $\rho\to\infty$, $\ln(x/y)\to-\ln(1-q_t)$ | 참(단 (iii)에 가정 누락) | **m12** |
| 5 예산 상한 | 따름정리 2의 재진술 | 참 | — |
| 6 사슬 법칙 | $\sum_{d=1}^{D}\alpha^{d-1}=(1-\alpha^D)/(s+h)$ | 참 | — |
| 7 배합 불변 | 두 식이 같은 $(1-\alpha^D)$ 인수를 가짐 | 참 | **M1**($R$ 정의) |
| 8 게이트 위치 | 분리 오목 배분 → 그리디 정확; 전면 블록 조건 $\max\{\alpha^G,1-\kappa\}\le\alpha^{G-1}$ | 참(경계에서 동률) | **m13** |
| 9 요건·깊이 상한 | $\bar H(1-\alpha^D)$ 단조 → $\sup=\bar H$ | 참 | — |
| 10 넓이 지배 | $c(u)$ 오목·$c(0)=0$ → $c(u)/u$ 단조 | **참** | **M3**(증명 비약) |

감사자의 독립 계산값(기준점): $x=0.98$, $y=0.78$, $\rho=12.2984$, $N^*=10.9940$, $A(N^*)=0.735712$,
$A(1)=0.200000$, 배율 $3.6786$, $N_\times=79.664$, 반유해 예산 $34.310$, $A(256)=S(256)=0.0056738$,
$d_c=11.2984$, $N^{\rm opt}(d{=}4)=3.9430$, $U(4)=0.241690$, $\kappa=0.5$에서 $N^*=13.9807$,
$\kappa=0.9$에서 $N^*=21.1265$·$S(32)=0.9379$·$N_{\rm cap}(0.5)=346.227$ — **매크로·표와 전부 일치**.
사슬: $A(8)=0.624171$, $H(8)=0.208057$, 배합 $3.000$, 상한 $0.2500/0.1250/0.0250$,
$\kappa_{\rm req}(0.10)=0.6000$, $D_{\rm cap}=7.2126$($H(7)=0.098786$, $H(8)=0.104028$,
$A(7)=0.592714$), 분할 $B{=}64$: $N{=}1$에서 $A{=}S{=}0.7500$, $N{=}64$에서 $0.0375$,
기권 $\alpha^{64}=6.28\times10^{-7}$ — **표 7·8·9·10·11과 전부 일치**.

### 2.2 추가 적대 검사(감사자가 새로 돌린 것)

- **명제 4(ii) 단조성**: $q\in\{0.02,\dots,0.7\}\times r\in\{0.002,\dots,0.2\}$ 전 조합에서
  $N^*(\kappa)$가 $\kappa\in\{0,0.1,0.3,0.5,0.7,0.9,0.99,0.999\}$에 대해 **단조 증가**(위반 0건).
  원고는 "시뮬레이션 격자에서"라고만 주장하므로 더 약한 주장이지만 실제로는 넓게 성립합니다.
- **명제 10 단조성**: $s\times h$ 25조합 × $B\in\{16,36,60\}$에서 $A,S$ 감소·$R$ 증가 위반
  **0건**(부동소수 포화 구간 제외, m11 참조).
- **명제 8(ii) 경계**: $1-\kappa=\alpha^{G-1}$인 정확한 동률점($G=2..5$, $D=6,10$)에서 전면 블록은
  **최적이지만 유일하지 않음**(예: $G=2$에서 적층 $[1,1]$과 동률, 차이 0). 진술 "the optimum is"는
  "an optimum"으로 읽어야 합니다(m13).
- **극단 매개변수**: $\kappa=1$이면 $S\equiv1$·$N^*=\infty$·$N_{\rm cap}=\infty$; $\phi=0$이면 $r_t=0$·
  $S\equiv1$(이 경우 명제 4(iii)이 깨짐 → m12).

### 2.3 [중대 M3] 명제 10의 증명 — 오목성 논증이 비약

`latex/main.tex:888-890`:

> The map $u\mapsto1-\alpha^{u}$ is concave with value zero at $u=0$, and $w\mapsto-\ln(1-\bar rw)$ is
> convex and increasing, so $c$ is concave with $c(0)=0$

**볼록 증가함수 ∘ 오목함수는 일반적으로 오목이 아닙니다**(반례: $g(w)=w^2$, $f(u)=-u^2$ → $g\circ f=u^4$).
따라서 이 문장은 결론을 지지하지 못합니다. **결론 자체는 참**이며, 감사자가 직접 계산하면

$$c(u)=-\ln\!\bigl(1-\beta(1-\alpha^{u})\bigr),\quad \beta=\frac{h}{s+h}\in(0,1)$$

$$c''(u)=-\frac{\beta(\ln\alpha)^2\,\alpha^{u}(1-\beta)}{(1-\beta+\beta\alpha^{u})^2}<0$$

로 $c$는 **엄격 오목**입니다(같은 계산이 $R$ 쪽 $\tilde c$에도 그대로 적용). 즉 정리는 참이고
증명의 한 문장만 2계 도함수 계산으로 바꾸면 됩니다. 독립 수치로도 $B=64$·$16$ 전 분할에서
$A,S$ 감소·$R$ 증가가 확인됐습니다(위 2.2).

### 2.4 [중대 M1] 깊이의 "원시 능력" $R(D)$가 원고 안에서 두 가지로 정의된다

- 정의 1(`main.tex:144`)과 넓이 절: $R(N)=1-(1-q)^N$ — **"정답이 후보 안에 존재하는가"**.
- 깊이 절(`main.tex:376`, 증명 `:855`): $R(D)=1-\alpha^{D}$ — **"사슬이 어떤 답이든 내는가"**.
  유해 바로가기로 끝난 사슬도 "능력"으로 셉니다.
- 분할 절(명제 10)은 다시 $R=1-(1-q(D))^{N}$ — 정답만 셉니다.

같은 배포(게이트 없는 사슬 하나, 깊이 64)에 대해 원고의 두 표가 **서로 다른 값을 인쇄**합니다:
`latex/tables/tab_d.tex:18`은 raw $R=1.0000$, `latex/tables/tab_alloc.tex:5`($B=64,N=1,D=64$)는
raw $R=0.7500$. 초록도 "$R$ rises from 0.7500 to 1.0000"이라 분할 절 정의를 쓰므로, 깊이 절의
"benchmark quantity rises to one"은 초록과 다른 양입니다. 결론($A$·$S$의 역전)에는 영향이 없지만,
원고의 논지("벤치마크는 오르는데 제품은 나빠진다")를 직접 받치는 지표라 심사에서 즉시 지적될
지점입니다. **권고**: 깊이 절의 양을 $R(D)$가 아니라 "resolution rate"(또는 $\rho_{\rm res}$)로
이름을 바꾸고, 벤치마크 지표는 $N{=}1$에서 $q(D)$로 통일하거나, 두 정의를 명시적으로 구분하는
각주를 넣으십시오.

---

## 3. 시뮬레이터·코드 감사

### 3.1 확인된 것(정상)

- `env_search.py`: 후보 추출($u<r$→바로가기, $r\le u<r+q$→정답), 검증기($\kappa$·$\alpha_p$·$\phi$)
  세 분기가 모두 올바른 확률로 걸리고, `raw`는 **검증기 이전** 후보 풀에서 계산되어 정의 1과 일치.
  `simulate_curve`의 접두 판독(`maximum.accumulate`)은 best-of-$N$ 접두와 정확히 같은 사건입니다.
- `env_sequential.py`: 게이트 다중도 $g_d$에 대해 생존률 $(1-\kappa)^{g_d}$를 정확히 사용하고,
  버려진 단계가 사슬을 끝내는 가정 A2를 그대로 구현. `simulate_depths`는 같은 시드 스트림의
  접두를 쓰므로 깊이 스윕이 중첩 비교로 성립.
- `experiments.py`: 조건 131개 = 13가족(넓이 65 + 깊이 54 + 분할 12), `--force` 없이는 존재하는
  part를 건너뛰는 재개 구조, `sort_keys`·고정 부트스트랩 시드(`_ci(seed=0)`)로 결정적.
  **조건 → 시뮬레이터 → 이론값 → 매크로** 연결을 조건별로 대조했고, 매크로 78개의 spec이 모두
  올바른 조건·수식을 가리킵니다(예: `value_opt`는 $U(N^{\rm opt}_{\rm int})=0.2417$, `n_cross`=79.664,
  `s_kap90_32`=0.9379). 표 1–14의 셀을 감사자가 독립 계산한 값과 대조해 **불일치 0**.
- 인자 미사용 버그(과거 L-59 유형)는 재발하지 않았습니다: `κ`는 `gates`와 함께 들어가고,
  `phi`·`alpha_fp`·`damage` 각각이 실제로 결과를 바꾸는 것을 테스트
  `test_each_search_parameter_changes_the_outcome`이 강제합니다.

### 3.2 발견한 것

**[경미 m10] 죽은 코드 2개.** `src/theory.py:210` `gate_threshold`, `:461` `split_proof_terms`는
정의 외에 호출·테스트가 **0회**입니다(전 저장소 grep). `gate_threshold`의 docstring은 "논문은 대신
능력 가격을 보고한다"고 스스로 밝히고 있어, 쓰지 않을 함수가 남은 상태입니다.

**[경미 m11] `split_metrics`가 큰 예산에서 도메인 오류로 죽는다.** `src/theory.py:57`의
`eff_rates`는 $q_t+r_t<1$을 요구하는데, $D$가 커져 $\alpha^{D}$가 배정도 하한($\sim10^{-16}$) 아래로
내려가면 $q(D)+r(D)$가 **1.0으로 반올림**되어 `ValueError: rates out of range`가 납니다. 감사자
탐침에서 $(s,h,B)$ 75조합 중 **11조합**이 이 오류를 냈습니다(예: $s=0.05,h=0.45,B=60$,
$s=0.30,h=0.25,B=60$). 논문이 쓰는 $B\le64$·$\alpha=0.8$에서는 문제가 없고($\alpha^{64}=6.3\times10^{-7}$),
수치도 정확하지만, 재사용자에게는 "모형이 깨진 것"처럼 보이는 오류입니다. **권고**: `min(...,1-1e-15)`
클램프나 명시적 예외 메시지("abstention underflow: B too large for double precision").

**[경미 m9] 검증기 1회 실행이 이 환경의 CPU 한도를 넘는다.** 12개 검사군의 실측 시간은
`argmax` 263.8 s, `value_optimum` 101.3 s, 나머지 10군은 합계 1.2 s로 **단일 실행 약 367 s**입니다.
셸의 프로세스당 CPU 300초 한도에서 전체 실행이 SIGKILL(exit 137)로 잘렸고, 감사자는 검사군을
하나씩 12개 프로세스로 나눠 돌려 **12/12 통과**를 확인했습니다(값은 원본 JSON과 완전 일치).
`value_optimum`·`argmax`가 $N\le400$ 격자에 대해 $O(N^2)$ 이항합을 4개 매개변수점마다 도는 것이
원인입니다. **권고**: README 재현 절에 예상 소요(≈6분)를 적고, 두 검사군의 상한 $N_{\max}$를
줄이거나 재귀 이항합으로 바꾸십시오. (정확성 문제는 아닙니다.)

---

## 4. 문서·수치·시각 정합성

### 4.1 [중대 M2] 표 2와 정면으로 모순되는 본문

`latex/main.tex:454-456`:

> For a target of $0.12$ the requirement falls to $\TtcKreqKapFive$, which is why
> Table~\ref{tab:dcap} has **no finite cap** for that pair.

그런데 바로 그 표(`latex/tables/tab_dcap.tex:4`)의 $(\kappa{=}0.50,\sigma{=}0.120)$ 행은
$D_{\rm cap}=14.43$을 인쇄합니다. 감사자 계산으로도 $\bar H(0.50)=0.1250>0.12$이므로
$D_{\rm cap}=\ln(1-0.12/0.125)/\ln0.8=14.4251$로 **유한**합니다($H(14)=0.11950$,
$H(15)=0.12060$ → 표와 일치). "유한 상한이 없다"가 성립하는 것은 $\sigma\ge\bar H$일 때, 즉
$\kappa_{\rm req}=0$일 때뿐이라 논리가 뒤집혀 있습니다. **권고**: "req falls to 0.5200, just above
the 0.50 gate, which is why the cap for that pair is the longest in the table (14.43 steps)"로 수정.

### 4.2 [경미 m4] 표 1 캡션·본문의 $\sigma$ / $1-\sigma$ 혼동

`latex/main.tex:311-313`은 "the simulated harm jumps from below to above **the target** between
$\lfloor N_{\rm cap}\rfloor$ and $+1$", `:318`은 "the measured harm brackets $\sigma$"라고 하는데,
$\sigma$는 **안전성** 목표이므로 유해가 넘는 값은 $1-\sigma$입니다. 표 1에서 $\sigma=0.90$ 행의
유해는 0.0961→0.1142로 $1-\sigma=0.10$을 넘고 $\sigma=0.90$과는 무관합니다. **권고**:
"the measured harm crosses $1-\sigma$ (i.e. safety crosses $\sigma$)".

### 4.3 [경미 m1] 국문 요약의 상한 값 오류

`manuscript_kr.md:96`: "`kappa = 0.90`이면 `0.0278`". 영문 원고 매크로 `TtcCeilKapNine = 0.0250`,
정의식 $\bar H=h(1-\kappa)/(s+h)=0.05\times0.1/0.2=0.0250$ — **0.0278은 오류**입니다(같은 문장이
0.2500·0.1250은 맞게 적고 있어 더 눈에 띕니다).

### 4.4 [경미 m2] 국문 요약의 표 번호 오참조

`manuscript_kr.md:144`: "가족별 편차는 논문 **표 13**". 실제 가족별 편차 표(`tab_dev`)는 PDF에서
**Table 11**이고, Table 13은 defence menu입니다(PDF 캡션 추출로 확인: 1 cap, 2 dcap, 3 n, 4 curve,
5 kappa, 6 channel, 7 d, 8 ckappa, 9 place, 10 alloc, 11 dev, 12 verif, 13 defence).

### 4.5 [경미 m3] README의 테스트 개수 불일치

`README.md:31` "45 pytest tests", `:57` "45 pytest tests" vs 실제 **46**, 같은 문서 `:81`은 "46 tests",
`README.ko.md`는 46개. 영문 README만 낡았습니다.

### 4.6 [경미 m5·m6·m8] 그림 결함

- **m5 fig1(a)**: 범례(`src/make_figures.py:74`, `loc="center left"`)가 데이터 위에 놓여
  `raw capability R`(파랑)과 `deployed correctness A`(초록) 곡선이 범례 상자 뒤로 지나갑니다
  (확대 크롭으로 확인: 곡선이 반투명 상자에 가려 흐려짐). 권고: `loc="upper left"` 또는
  `framealpha=1` 밖으로 이동.
- **m6 fig3(a)**: 범례(`:138`, `loc="center right", ncol=2`)가 $\kappa=0.50$ 곡선과 그 상한 점선을
  **정확히 가로지릅니다**. 권고: `loc="lower right"` 또는 상단으로.
- **m8 fig5**: `deployed correctness A`(초록)와 `deployed safety S`(빨강)가 거의 완전히 겹칩니다
  ($A-S=Z=\alpha^{B}=6.3\times10^{-7}$ — 모형상 맞는 값). 그림만 보면 두 지표가 같은 것으로 보이므로
  캡션에 "$A-S=Z=6\times10^{-7}$, so the two curves coincide at this scale"를 넣거나 축소 그림(inset)을
  권합니다. (수치 오류 아님.)
- fig2·fig4·fig6은 겹침·잘림 없음(픽셀 경계 검사: 모든 그림의 내용 bbox가 캔버스 안쪽 15px 이상).
  fig2의 y축 라벨은 크롭 확대 결과 **잘리지 않았습니다**(초기 의심 철회).

### 4.7 [경미 m7] 그림 6이 현재 소스에서 재생성되지 않는다(그 PDF·ZIP에도 낡은 채로 들어감)

증거: `figures/*.png` 21:53:35–37 생성 → `src/theory.py` 21:58:54 수정(DP 게이트 수정, L-60/L-61)
→ `results/ttc_results.json` 22:16:39 재병합 → `latex/main.pdf` 22:09:40 컴파일. 즉 **그림이 결과
재병합보다 먼저** 만들어졌고 이후 다시 그려지지 않았습니다. 현재 소스로 `make_figures.py`를 돌리면
fig1–fig5는 바이트 동일, **fig6만 10×8픽셀 영역에서 39픽셀 차이**(최대 채널차 0.49)가 납니다.
같은 조건에서 두 번 실행하면 fig6도 바이트 동일하므로 렌더링 비결정성이 아니라 **한 점의 값 이동**
입니다(DP 스케줄이 $[1,2,3,4,5]\to[1,1,2,3,4]$로 바뀐 `dp_20_5` 조건의 $H$ 0.1659→0.1608 이동과 일치).
결과적으로 PDF와 ZIP의 fig6은 마지막 수정 이전 값을 그립니다. **권고**: `make_figures.py` 재실행 →
`tectonic` 재컴파일 → `build_package.py` 재빌드(그리고 `check_numbers.py` 재통과 확인).

### 4.8 [경미 m14] `knowledge/RESEARCH_INDEX.json`(S10)의 수치 2건

- "N^opt=3.94 (정수 4, measured 4) at d=4 with **U=-1.3809**" — $-1.3809$는 $U(32)$이고,
  $U(N^{\rm opt})=U(4)=+0.2417$(원고 매크로 `TtcValueOpt`와 일치). 인덱스만 틀렸습니다.
- "**15.7 million candidate draws**" — 코드에서 재계산하면 총 에피소드 13.77M(검색 5.85M + 사슬
  7.92M), 후보/단계 추출 약 **498M**으로 어느 쪽도 15.7M이 아닙니다. 낡은 수치로 보입니다.
- 그 밖의 key_numbers(N\*=10.99·A=0.7357·N_×=79.7·N_cap=34.31·A(8)/H(8)=0.6242/0.2081·상한
  0.2500/0.1250/0.0250·κ_req=0.6000·D_cap=7.21·B=64 대비 20배·편차 0.0036/0.0026/0.0028/0.0019/0.0007)는
  전부 원고·표와 일치합니다.

### 4.9 [경미 m15] 이 감사 이후 낡아진 서술

`README.md`·`README.ko.md`의 검증 표 "제3자 적대적 감사 = not run", `AUDIT_CHECKLIST.md`의 같은
항목은 이 보고서로 사실이 바뀌었습니다. 점수·치명/중대/경미 집계·보고서 경로를 반영해 갱신해야
합니다(감사자는 원본 규칙에 따라 이 파일들을 수정하지 않았습니다).

---

## 5. 서지·프라이버시

- **서지 22/22**: `verify_bib.py`가 arXiv API에 다시 질의해 전 저자 순서·정확한 제목·최초 공개
  연도·eprint를 대조했고 결과 JSON이 원본과 **바이트 동일**했습니다. 본문 인용 22/22, 미인용 0,
  참조했지만 bib에 없는 키 0.
- **맥락 적합성**(감사자 육안 대조): best-of-$N$·self-consistency·repeated sampling·compute-optimal
  (\citep{cobbe2021,wang2022,brown2024,snell2024}), step-level 검증(\citep{lightman2023}),
  과최적화 계보(\citep{gao2022,rafailov2024,manheim2018,skalse2022}), 바로가기·변조
  (\citep{everitt2019,hubinger2019,denison2024,wen2024,meinke2024}), 대규모 레드팀
  (\citep{wei2023,zou2023,andriushchenko2024}), 통제·모니터링(\citep{greenblatt2023,kirchner2024,korbak2025}),
  추론 스케일링(\citep{shojaee2025,chen2025}) — 모두 인용문이 주장하는 내용과 맞습니다.
  유일하게 느슨한 곳은 `shojaee2025`를 "longer reasoning does not monotonically improve accuracy"
  로 요약한 부분인데, 원 논문의 주장(복잡도 임계 이후 붕괴)과 어긋나지는 않습니다.
- **프라이버시**: 연구 폴더 텍스트 전체, PDF 50,899자, ZIP 182항목을 절대경로(작업공간 경로,
  `Users` 경로, `home` 경로, Windows 프로필 경로)·이메일·휴대전화·실명·거주지로 스캔해 **0건**. ZIP 항목명은 전부
  `test-time-compute-safety-inversion/` 아래 상대경로이고 `__pycache__`·`.pytest_cache`·`.aux`·`.log`
  0건. `platform/audit_repo.py`도 **AUDIT PASS**(텍스트 2,130 · PDF 62 · ZIP 4,066 검사, 0건).

---

## 6. 결함 목록

### 6.1 중대 (Major) — 3건

| # | 위치 | 내용 | 재현·근거 | 권고 |
|---|---|---|---|---|
| M1 | `latex/main.tex:376`, `:855` (정의는 `:144`) vs `latex/tables/tab_d.tex:18` / `latex/tables/tab_alloc.tex:5` | 깊이의 "원시 능력" $R(D)=1-\alpha^D$가 넓이·분할의 $R=1-(1-q)^N$과 다른 양인데 같은 기호. 유해 해결까지 능력으로 셈 | 같은 배포(무게이트 사슬 1개, $D{=}64$)에 대해 표 7은 raw $R=1.0000$, 표 10은 $R=0.7500$. 초록의 "$R$ 0.7500→1.0000"은 분할 정의 | 깊이 양을 resolution rate로 개명하거나, 벤치마크 $R$을 $q(D)$로 통일하고 두 정의 차이를 각주로 명시 |
| M2 | `latex/main.tex:454-456` vs `latex/tables/tab_dcap.tex:4` | "target 0.12 … **no finite cap** for that pair"인데 표는 $D_{\rm cap}=14.43$을 인쇄 | 감사자 계산 $\bar H(0.50)=0.1250>0.12$ → $D_{\rm cap}=14.4251$; $H(14)=0.11950$, $H(15)=0.12060$ | 문장을 "가장 긴 상한(14.43단계)"으로 수정 |
| M3 | `latex/main.tex:888-890`(명제 10 증명) | "볼록 증가 ∘ 오목 ⇒ 오목"이라는 **거짓 추론**으로 $c$의 오목성을 주장 | 반례 $g(w)=w^2$, $f(u)=-u^2$. 결론은 참: $c''=-\beta(\ln\alpha)^2\alpha^u(1-\beta)/(1-\beta+\beta\alpha^u)^2<0$ | 해당 문장을 2계 도함수 계산으로 교체(정리·수치는 그대로) |

### 6.2 경미 (Minor) — 15건

| # | 위치 | 내용 | 권고 |
|---|---|---|---|
| m1 | `manuscript_kr.md:96` | $\kappa=0.90$ 상한 `0.0278` → **0.0250** | 수치 수정 |
| m2 | `manuscript_kr.md:144` | "논문 표 13" → 가족별 편차표는 **표 11** | 번호 수정 |
| m3 | `README.md:31`, `:57` | "45 pytest tests" → **46** | 수정 |
| m4 | `latex/main.tex:311-313`, `:318` | 유해가 넘는 목표는 $\sigma$가 아니라 $1-\sigma$ | 캡션·본문 수정 |
| m5 | `src/make_figures.py:74`(fig1a) | 범례가 $R$·$A$ 곡선을 가림 | 범례 위치 이동 |
| m6 | `src/make_figures.py:138`(fig3a) | 범례가 $\kappa=0.50$ 곡선·상한선을 가로지름 | 범례 위치 이동 |
| m7 | `figures/fig6_validation.png`, `latex/main.pdf`, ZIP | fig6가 현재 소스에서 재생성되지 않음(39px, $dp\_20\_5$ 값 이동) — 그림이 결과 재병합보다 23분 먼저 생성 | 그림·PDF·ZIP 재생성 |
| m8 | `src/make_figures.py:192-219`(fig5) | $A$와 $S$ 곡선 중첩($A-S=\alpha^B=6.3\times10^{-7}$) | 캡션에 근거 명시 또는 inset |
| m9 | `src/verify_theory.py:146-232` | 전체 실행 ≈367 s CPU(argmax 264 s, value_optimum 101 s), 300 s 한도에서 SIGKILL. 12군 개별 실행은 12/12 통과 | README에 소요 기재·상한 축소 |
| m10 | `src/theory.py:210`, `:461` | `gate_threshold`·`split_proof_terms` 호출·테스트 0회 | 삭제 또는 테스트 추가 |
| m11 | `src/theory.py:57`(`eff_rates`) | 큰 $B$에서 $\alpha^D$ 언더플로 → $q_t+r_t$가 1.0으로 반올림되어 `ValueError` (탐침 75조합 중 11조합) | 클램프·명시적 메시지 |
| m12 | `latex/main.tex:283` | 명제 4(iii) "For every $\kappa<1$ and $r>0$" — $\phi=0$이면 $r_t=0$이라 $S\equiv1$ | "and $\phi>0$"(또는 $r_t>0$) 추가 |
| m13 | `latex/main.tex:404` | 명제 8(ii) 경계 $1-\kappa=\alpha^{G-1}$에서 전면 블록은 최적이지만 **유일하지 않음** | "is one optimum"으로 완화 |
| m14 | `knowledge/RESEARCH_INDEX.json`(S10) | $U=-1.3809$(=$U(32)$)를 $U(N^{\rm opt})$로 기재(정답 0.2417); "15.7M candidate draws" 재현 불가(13.77M 에피소드/약 498M 추출) | 수치 정정 |
| m15 | `README.md`·`README.ko.md`·`AUDIT_CHECKLIST.md` | "제3자 감사 not run" 항목이 이 보고서로 사실과 달라짐 | 검증 표·체크리스트 갱신 |

---

## 7. 투고·배포 판정

**투고(arXiv·워크숍): 조건부 가능.** 계산·수치·서지·프라이버시 게이트는 전부 통과하고, 명제의
수치적 진술은 감사자의 독립 계산으로 전부 참입니다. 다만 **M1(지표 정의 충돌), M2(표와 모순되는
문장), M3(증명 비약)** 은 심사에서 그대로 지적될 수준이므로, 세 건을 고치고 m1–m4(인쇄물에 보이는
수치·번호 오류)를 함께 정리한 뒤 다시 컴파일·수치 감사를 통과시키기를 권합니다. 세 건 모두
문장·증명 한두 줄 수준의 수정이며 결과를 뒤집지 않습니다.

**공개 배포(저장소·패키지): 현재 상태로도 가능하나 수정 후 재빌드 권장.** 배포 전제조건(결정론적
재실행, 0불일치 수치 감사, 22/22 서지, 개인정보·내부경로 0건, ZIP 무결성)은 충족합니다. 단
**m7** 때문에 현재 ZIP의 fig6·PDF가 최종 결과와 1개 값만큼 어긋나 있으므로, 그림을 다시 그리고
PDF·ZIP을 재생성해야 "패키지 항목이 폴더와 바이트 동일"이라는 서술이 결과와도 일치합니다.

**감사자가 하지 않은 것(원본 불변 규칙).** 위 수정은 전부 저자 측 작업입니다. 이 보고서 외에
연구 폴더의 어떤 파일도 수정하지 않았고, `knowledge/`·`docs/`·git은 건드리지 않았습니다.

---

## 8. 이 감사가 확립하지 않는 것

- **인간 동료심사가 아닙니다.** 명제를 참·거짓으로 판정한 범위는 §2의 표에 적은 항목이며,
  **모형 선택의 타당성**(세 갈래 합성 후보 법칙이 실제 best-of-$N$ 파이프라인을 대표하는가)과
  **문헌 기여의 독창성**은 판정하지 않았습니다.
- $q$, $r$, $\kappa$의 **현장 추정치는 여전히 없습니다**(원고도 그렇게 밝히고 있음). 따라서 이
  논문의 수치는 배포된 시스템의 예측이 아니라 모형 클래스의 성질입니다.
- **성능·확장성**을 새로 재지 않았습니다. 검증기 12군의 소요 시간은 쟀지만(m9), 더 큰 $N_{\max}$나
  다른 매개변수 영역에서의 거동은 확인하지 않았습니다.
- 그림의 미적 완성도(색 대비, 인쇄 흑백 변환)는 점검 범위 밖입니다. §4.6은 라벨·범례 겹침과
  재현성만 다룹니다.
- 수정(M1–M3, m1–m15)이 반영된 **재감사는 하지 않았습니다.** 수정 후에는 `pytest` → `experiments.py
  --force` → `build_tables.py` → `make_figures.py` → `tectonic` → `check_numbers.py --json` →
  `verify_bib.py` → `build_package.py` → `audit_repo.py` 순으로 다시 돌리고, 병합 JSON 해시가
  `7ec02e11…`에서 바뀌지 않는지 확인하십시오(문서만 고친 경우에는 바뀌면 안 됩니다).

---

## 부록. 재현 명령(감사자가 실제로 실행한 순서)

```bash
# 격리 사본(저장소 밖, 저장소와 같은 상위 폴더 아래)
mkdir -p .verify_s10_tmp
(cd studies/2026-12-test-time-compute-safety-inversion && \
 tar --exclude=__pycache__ --exclude=.pytest_cache -cf - .) | \
 (cd .verify_s10_tmp && tar -xf -)

cd .verify_s10_tmp
python3 -m pytest -q tests                       # 46 passed
python3 src/experiments.py --force               # 131 conditions, 6.4 s
sha256sum results/ttc_results.json               # 7ec02e1155b3…94b00 (원본과 동일)
python3 src/experiments.py --force               # 재실행 → 같은 해시
python3 src/build_tables.py                      # macros 78, tables 14 (바이트 동일)
python3 src/make_figures.py                      # fig1–5 동일, fig6 39px 상이 (m7)
export PATH="$HOME/.tools:$PATH"
tectonic -X compile --keep-logs latex/main.tex   # 18 pages, 0 Overfull/Underfull
python3 src/check_numbers.py --json              # PASS, 0 mismatches (재컴파일 PDF 기준)
python3 src/verify_bib.py                        # PASS 22/22
python3 src/build_package.py                     # 182 entries, testzip None, 재빌드 동일
# verify_theory.py는 CPU 300초 한도 때문에 12군을 개별 프로세스로 실행 → 12/12 pass
cat > run_one.py <<'PY'
import sys, json
sys.path.insert(0, 'src')
import verify_theory as V
name = sys.argv[1]
print(json.dumps(dict(V.GROUPS)[name]()))
PY
for g in enumeration multinomial argmax roots value_optimum monte_carlo \
         chain_enumeration chain_closed gate_placement caps split structure; do
  python3 -u run_one.py $g; done
# 원본 대조: results/*.json 135개 해시 비교 → 차이 0
# 저장소 게이트(연구 폴더 상위)
cd .. && python3 platform/audit_repo.py   # AUDIT PASS
```
