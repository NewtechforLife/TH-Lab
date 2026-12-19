# Study 16 독립검증(제3자 적대적 감사) 보고서

- 대상: `TH-Lab/studies/2026-12-human-ai-coevolution-polarization/` (Study 16, *Echoes That Learn*)
- 감사일: 2026-12-19
- 감사 방식: Study 16 작성·수정에 관여하지 않은 제3자 적대적 독립검증 에이전트 (원본 폴더 무수정, 저장소 밖 격리 사본에서만 실행·변조 시험)
- 환경: Python 3 (NumPy 2.5.4, SciPy 1.18.1, Matplotlib 3.11.2, PyMuPDF 2.1, pytest 9.2.0), Tectonic(로컬 바이너리, `tectonic -X compile`), 4 CPU worker
- 원본 보존: 감사 중 원본 코드·원고·결과·그림·ZIP은 일절 수정하지 않았고, 이 보고서 파일만 추가하였다. 격리 사본과 파생 시험 파일은 종료 시 모두 삭제하였다.
  (참고: 이 작업 환경의 셸은 호출 간 `/tmp`가 보존되지 않는 128 MB 임시 파일시스템이어서, 저장소 바깥의 별도 임시 폴더를 격리 사본으로 사용하였다.)

---

## 0. 종합 판정

| 항목 | 결과 |
|---|---|
| 치명(Critical) | **0건** |
| 중대(Major) | **1건** (M-01, 국문 요약 상태 줄의 직전 수치·해시 잔존) |
| 경미(Minor) | **16건** (증명 문구·경계 조건·그림 캡션·검증 코드 취약점·지식 색인) |
| 종합 점수 (10점 만점) | **8.5 / 10** |
| 현 상태 공개 가능 여부 | **조건부 공개 가능**: 과학적 결함·재현 실패는 없고 핵심 수치·이론·게이트가 전부 독립 확인된다. 공개 전 M-01(국문 요약 상태 줄)과 m-01(국문 요약 매크로 누출)·m-02(README·색인 잔존 수치)의 문구 수정만 하면 된다(코드·실험 재실행 불필요). |

### 항목별 점수

| 항목 | 점수 | 근거 요약 |
|---|---|---|
| 격리·재현성·결정성 | 10.0 / 10 | 격리 사본에서 210조건 `--force --workers 4` 전수 재실행(19초) → 병합 JSON SHA-256 `6c43767d…076c946`이 지정 해시와 **바이트 단위 일치**, part 210개 해시 전부 원본과 동일. `--check` PASS. |
| 이론 정확성 | 8.5 / 10 | 명제 1–6의 모든 닫힌 해와 대표 수치(접힘 0.8861, $x_{\\rm hi}$ 0.8346, $x_{\\rm lo}$ 0.4157, $\\Delta_{\\rm esc}$ 0.4189, $h_{\\rm tip}$ 0.00923, $d^\\star,e^\\star,c^\\star,b^\\star$, 발단 임계, KKT $\\theta^\\star$)를 `src/theory.py`를 호출하지 않는 고정밀(50자리) 구현으로 재유도해 전부 일치. 경계·증명 문구 오류 m-03~m-09. |
| 수치·실험 정합성 | 9.5 / 10 | 210조건의 저장 `theory` 값 전부를 독립 구현으로 재계산 → 최대 오차 $1.2\\times10^{-13}$(`m_pred`), 1.1e-15 이하(나머지). 대표 편차·부트스트랩 72/108·0/89·부호 편차 −2.4e-4(73%)·−6.5e-4(100%)·잡음 바닥 0.0030/0.0004/0.0157·미분류 0건 모두 재계산 일치. |
| 원고·문서 일관성 | 6.5 / 10 | 21쪽 PDF·표 10·그림 6·매크로 106·수식 주장 18은 원고와 일치. 그러나 국문 요약 상태 줄에 직전 수치·직전 SHA(M-01)와 누출 매크로(m-01), README·색인 분기 잔차 7.8e-16(m-02), 그림 4의 축·캡션 불일치(m-10, m-11), 그림 2 범례 가림(m-12). |
| 검증 파이프라인 | 8.5 / 10 | pytest 45, verify_theory 2412검사, verify_bib 25편 실시간 1차 기록 대조, check_numbers 9게이트, Tectonic 무경고, ZIP 무결, audit_repo PASS. 다만 히스테리시스 상향 스윕 검사가 사실상 공허(m-13), 키 없는 봉인 해시의 재봉인 우회는 문서화된 한계(부록 A). |

**공개 판정 근거**: 210조건 전수 재실행이 지정 SHA-256과 바이트 일치하고, 명제 1–6의 수식·수치가 독립 재유도와 일치하며, 이론 검증·서지·수치 감사·PDF 빌드·ZIP·개인정보 검사가 모두 통과한다. 발견된 결함 중 과학적 타당성이나 수치·재현성을 훼손하는 것은 없다. 유일한 중대 항목 M-01은 국문 요약 상단 상태 줄이 갱신 전 수치(2369검사·44개·SHA `ac3734a5…3e8558`)를 그대로 담고 있어 산출물의 실제 해시와 모순되는 문서 오류로, 문장 수정만으로 해소된다. 공개 전 M-01·m-01·m-02를 고치고, 감사 수행 사실을 README·README.ko·AUDIT_CHECKLIST·RESEARCH_INDEX에 반영한 뒤 ZIP을 재패키징할 것을 권고한다.

---

## 1. 격리 환경 및 원본 보존

- 연구 폴더 전체(7.2 MB, `results/parts` 210개 포함)를 `cp -a`로 저장소 바깥 격리 사본에 복사해 모든 실행·빌드·변조 시험을 그 안에서만 수행하였다. `platform/audit_repo.py`는 저장소 전체가 필요하므로 `.git`·캐시를 뺀 저장소 사본(167 MB)을 별도로 만들어 그 안에서 실행하였다.
- 격리 사본의 초기 `results/hac_results.json` SHA-256 = `6c43767dd0cf31664e4f16957bc187e8542ef420d8d5490d3641eb7df076c946` (원본과 동일). part 210개 SHA-256 목록도 감사 전 기록하였다.
- 원본 폴더는 감사 중 무변경임을 확인하였다(감사 후 `git status` 동일, 결과 JSON 해시 동일, 사본 시점 이후 mtime 변경 파일 없음). 새로 추가된 저장소 파일은 본 보고서 1개뿐이다.

---

## 2. 전수 재현 및 변조 방어 테스트

### 2.1 전수 재현 (210조건 × 30시드)

격리 사본에서 실행:

```
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

- 결과: `ran 210 conditions` (약 19초, 4 worker), `merged 210 conditions`.
- 병합 JSON SHA-256: `6c43767dd0cf31664e4f16957bc187e8542ef420d8d5490d3641eb7df076c946` — 지정 해시와 **바이트 단위 일치**.
- 재생성된 part 210개 전부 SHA-256이 원본 part와 동일(차이 0줄). `--check` → `part provenance: PASS (0 problem(s))`.
- 조건 구성: 210개(평균장 161, 에이전트 49), 시드 210개 고유·연속(`2026121916`–`2026122125`), 시드별 배열 426개 전부 길이 30.
- 병합 JSON의 `code_sha256` = `a474cb33…474e`가 현재 코드 해시와 일치, `meta`의 조건 수·시드 수·상수(N_SESS 20000, N_AG 800, SIGMA 0.002/0.02 등)가 문서와 일치.
- 병합 JSON의 210개 조건 내용이 `results/parts/*.json`과 완전 동일(불일치 0).

### 2.2 변조 방어 테스트 결과 (실제 시험, 격리 사본)

| # | 변조 유형 | 시도 방법 | 차단 결과 |
|---|---|---|---|
| 0 | 정상 | 재실행 직후 | `--check` PASS(0), `--merge` 성공, 해시 일치 |
| A | 코드 수정 | 격리 사본 `src/theory.py` 끝에 주석 1줄 추가 | `--check` FAIL(210건 “produced by different code”), `--merge` exit 1 거부, `check_numbers.py` FAIL(211 problems) |
| B | 측정값 변조 | `a_shock_00.json`의 `meas.escaped.mean`을 0.99로 변경 | `--check` FAIL(“content hash mismatch (meas/hyper modified after the run)”), `--merge` exit 1 거부 |
| C | 조건(hyper) 변조 | 같은 part의 `hyper.shock`을 0.99로 변경 | `--check` FAIL(“condition hash does not match its own hyper/theory/seed”) |
| D | 조건 해시 변조 | `provenance.condition_sha256`을 0으로 채움 | `--check` FAIL(“was produced for a different condition”) |
| E | 코드 해시 변조 | `provenance.code_sha256`을 f…로 변경 | `--check` FAIL(“was produced by different code”) |
| F | theory 변조 | `a_pitch_05.json`의 `theory.m_pred` 변경 | `--check` FAIL(조건 해시 불일치) |
| G | 고아(orphan) part | 레지스트리에 없는 `z_stale_old.json` 추가 | `--check` FAIL(“stale part not in the registry”), `--merge` exit 1 거부. 전체 `--force` 실행 시 자동 삭제 확인. `--force --only`에서는 삭제되지 않으나 `--check`가 계속 차단 |
| H | part 누락 | `a_pitch_00.json` 삭제 | `--check` FAIL(“missing part: a_pitch_00”) |
| I | part 교차 바꿔치기 | `a_shock_03.json`을 `a_shock_00.json`으로 복사 | `--check` FAIL(“was produced for a different condition”) |
| J | hyper 수정 + `part_sha256` 재봉인 | `hyper.shock` 변경 후 `part_sha256`만 재계산 | `--check` FAIL(“condition hash does not match its own hyper/theory/seed”) — 차단됨 |
| K | **재봉인(re-seal) 한계** | 측정값 변경 후 공개 규칙으로 `part_sha256` 재계산 | `--check` **PASS** — 키 없는 SHA-256의 문서화된 한계(`experiments.py` `part_problems` docstring, `AUDIT_CHECKLIST.md`에 명시) |

- 결론: 코드 수정, 측정값·조건·해시 변조, 고아 part, 누락, 교차 바꿔치기, hyper 재봉인은 모두 차단된다. 측정값 재봉인만 통과하며, 이는 저자 측이 이미 “부주의·사후 수정 탐지용, 악의적 재봉인 탐지는 아님”으로 문서화한 한계와 정확히 일치한다.
- 모든 변조 시험 뒤 `--force --only a_shock`으로 원상복구하고 `--merge` 재실행 → 병합 SHA-256이 지정 해시와 다시 일치함을 확인하였다.

---

## 3. 독립 수학·이론 재유도 및 반례 탐색

`src/theory.py`를 호출하지 않고 `mpmath`(50자리 정밀도)과 `scipy.optimize.brentq`로 처음부터 재유도·수치 대조하였다. 기준 모수는 $\\beta=0.50,\\alpha=0.30,\\delta=0.60,\\nu_0=0.90,\\nu_2=1.20,\\eta=0.10,\\chi=0.40$, $c_0=0.94$, $c_2=0.72$.

### 3.1 명제별 재유도 결과

| 명제 | 독립 재유도 | 대조값(원고/매크로) | 판정 |
|---|---|---|---|
| 명제 1(i) 고정점·피치포크 선 | $F'(0)=1-\\alpha+\\alpha c_0$, $|F'(0)|<1 \\iff c_0<1$ (사용 모수 범위 $c_0\\ge-0.5$에서) | $R_c=1$; 기준 $c_0=0.94<1$ | 일치(경계 예외 m-06) |
| 명제 1(ii) 초임계 분기 | $H(x)=\\operatorname{artanh}x/x-c_0-c_2x^2=0$; $x^2=\\frac{c_0-1}{c_0^3/3-c_2}+O((c_0-1)^2)$; $c_0>1,c_2\\ge0$에서 양의 근 유일·안정 | 4.2e-15(검증 잔차); 점프 $x^2=5(c_2-1/3)$ 확인(비 0.998~0.9998) | 일치(증명 생략 m-07) |
| 명제 1(iii) 아임계 쌍·삼중임계 | $(c_0,c_2)=(1,1/3)$; $c_2>1/3$에서 $x_{\\rm lo}$ 불안정·$x_{\\rm hi}$ 안정; $H$ 교차 방향 $H'(x_{\\rm lo})=-0.251$, $H'(x_{\\rm hi})=+1.019$ | $x_{\\rm lo}=0.4157$, $x_{\\rm hi}=0.8346$ | 일치(증명 문구 m-03) |
| 명제 1(iv) 감수율·임계장 | $dm/dh=1/(1-c_0)$; $c_0=1$에서 $m=(h/(1/3-c_2))^{1/3}$ | 5.0(0.80), 10.0(0.90), 16.7(기준); 실측 4.99·9.69 | 일치 |
| 명제 2 접힘 곡선 | $c_0^{\\rm sn}(x)=\\frac32\\frac{\\operatorname{artanh}x}{x}-\\frac1{2(1-x^2)}$, $c_2^{\\rm sn}(x)=\\frac{1}{2x^2}(\\frac1{1-x^2}-\\frac{\\operatorname{artanh}x}{x})$; $x\\to0$ 극한 $(1,1/3)$; $c_0^{\\rm sn}$ 엄격 감소·$c_2^{\\rm sn}$ 엄격 증가; $c_0>c_0^{\\rm sn}(c_2)$ 필요충분(28점 경계 시험 불일치 0) | $c_0^{\\rm sn}(0.72)=0.886118$, 창 0.113882, $x_{\\rm sn}=0.692746$, $c_2^{\\rm sn}(0.94)=0.596652$ | 일치 |
| 명제 3 탈출 | $\\Delta_{\\rm esc}=x_{\\rm hi}-x_{\\rm lo}=0.418857$; $h_{\\rm tip}=h(m_a)=0.00923185$, $h''(m_a)=-0.486<0$, $0<m_a=0.23329<x_{\\rm lo}$; 이중안정역 240점 탐색 이상 0 | 0.4189, 0.00923, 도약 $x_{\\rm hi}/h_{\\rm tip}=90.40$ | 일치(상한 조건 m-08) |
| 명제 4 단일 개입 | $e_{\\rm on}=(c_0-1)/\\chi$, $c_{\\rm on}=(c_0-1)/\\beta$, $d_{\\rm on}=1-(1-\\beta+\\eta)/(\\delta\\nu_0)$; $e^\\star,c^\\star=(c_0-c_0^{\\rm sn})/(\\chi,\\beta)$, $b^\\star=1-c_2^{\\rm sn}(c_0)/c_2$, $d^\\star$는 $c_0(d)=c_0^{\\rm sn}(c_2(d))$의 유일 근; 무작위 모수 40세트 이상 0 | 0.0616/0.1078/0.1347/0.1713; 발단 0.0741/0.1000/0.0667 ($c_0=1.04$) | 일치(경계 m-09) |
| 명제 5 조합 | $c_0(\\theta)\\le c_0^{\\rm sn}(c_2(\\theta))$; 선형 레버 직선 $\\chi e+\\beta c\\ge c_0-c_0^{\\rm sn}(c_2)=0.053882$; 무작위 2만회 단조성 위반 0 | 필요 0.0539, 18쌍(36혼합) 전부 분류 일치 | 일치(증명 문구 m-05, 경계 m-09) |
| 명제 6 KKT | $\\theta_i=1-(\\lambda c_i/m_i)^{1/(m_i-1)}$, $\\lambda c_i\\ge m_i$이면 0; $dD^\\star/dB=\\lambda$; 무작위 20만점 탐색·유한차분 모두 KKT 열위 없음 | $B=0.5$: $\\theta=(0.3227,0.4930,0.7523,0.1921)$, $\\lambda=2.7528$, $D^\\star=3.3164$, 균등 3.1499, 이득 0.1665(5.3%); $B=0.05$: $\\theta_E=0.2963$, $\\theta_C=0.0803$, $D^\\star=0.9815$, $\\lambda=10.219$; $B=1$: $D^\\star=3.9636$, $\\theta_D=0.7692$, $\\lambda=0.3197$ | 일치 |
| 비고: 지연 AI 2차원 야코비안 | $\\det(I-J)=\\alpha\\gamma(1-c_0)$로 $c_0=1$에서 고유값 1; 다른 고유값은 $(1-\\gamma)(1-\\alpha\\delta(1-d)\\nu_0)$ | 원고 부록은 곱을 $1-\\gamma-\\alpha\\delta(1-d)\\nu_0$로 표기 | 부록 문구 오류 m-04 |
| 저장 결과 210조건 theory 전수 재계산 | `c0,c2` 오차 0; `m_pred` 최대 1.2e-13; `x_hi` 1.1e-15; `x_lo` 1.3e-15; 충격 임계 1.1e-16; KKT $D$, 비용 0, FOC 8.9e-16; `amp_lin/amp_exact` 0 | — | 전부 일치 |

### 3.2 경계·모서리 반례 탐색

- **명제 1(i)의 “iff” 예외 (m-06)**: $\\alpha=1$, $c_0=-1.2$이면 $F'(0)=-1.2$로 중도 고정점이 불안정한데 $c_0<1$이다($\\alpha=0.5$, $c_0=-3$도 경계). 정확한 조건은 $1-2/\\alpha<c_0<1$이며, 본 연구의 사용 범위($c_0\\ge-\\eta-\\chi=-0.5$)에서는 문제없다.
- **명제 1(ii) 단일 근**: $c_0>1,c_2\\ge0$의 격자 탐색에서 근은 항상 1개(초대형 $c_2=20$은 근이 $1-x\\sim e^{-2c_2}$로 배정밀도 밖이지만 수학적으로 존재). 근거가 되는 $A(x)/x$의 증가는 수치적으로 전 구간 확인했다(최소 미분 5e-9).
- **명제 1(iii) 문구 (m-03)**: $c_2\\in(c_0^3/3,1/3)$이고 $c_0<1$이면 근이 없다(예: $c_0=0.8,c_2=0.252$ → 근 0). 원고는 “when they exist”라고 유보해 거짓은 아니나, 존재 조건은 $c_2>1/3$과 $c_0>c_0^{\\rm sn}(c_2)$임을 함께 적으면 더 정확하다.
- **명제 3(i) 상한 (m-08)**: 기준점에서 $\\Delta=1.26>x_{\\rm hi}+x_{\\rm lo}=1.2503$이면 시작점 $-0.4254<-x_{\\rm lo}$가 되어 반대 진영의 고착 상태 $-x_{\\rm hi}$로 간다(중도 아님). 실험의 충격은 모두 $\\Delta\\le0.60$이라 영향은 없다. “$\\Delta_{\\rm esc}<\\Delta<x_{\\rm hi}+x_{\\rm lo}$”가 정확한 진술이다.
- **명제 4(b) $c_0=1$ 경계 (m-09)**: 정확히 $c_0=1$이고 $c_2>1/3$일 때 $b\\ge1-(1/3)/c_2$로 $c_2\\le1/3$이 되면 비영 고착 근이 사라진다(중도 $m=0$만 남음, 한계적으로 안정). “$c_0\\ge1$이면 반향실 차단으로 고착 제거 불가”는 $c_0>1$에서만 엄밀하다. $c_0=1.04$의 발단 실험과 기준점에는 영향 없다.
- **명제 5(iii) 유일 근 (m-09)**: “어느 한 강도의 유일 근”은 다른 레버를 고정한 상태에서 경계가 $[0,1]$ 밖이거나 $b$에 대해 $c_0\\ge1$이면 근이 없을 수 있다(코드 `mix_boundary`는 이 경우 `None`을 반환해 정확히 처리).
- **KKT 모서리**: $B=0.05$에서 $\\lambda c_D=5.11\\ge m_D=3$, $\\lambda c_B=7.66\\ge6$으로 $d,b$ 비활성, $e,c$ 활성 조건이 정확히 성립. $B=0$·$B\\ge\\sum c_i$ 모서리와 $dD^\\star/dB=\\lambda$ 일치.

### 3.3 반례·숨은 가정

- 치명적 반례 없음. 위 경계 예외는 모두 사용 모수 범위 밖이거나 측정 조건에 포함되지 않는다.
- 증명 문구 오류 4건(m-03, m-04, m-05, m-07)은 결론을 바꾸지 않는다.

---

## 4. 게이트·서지·빌드·패키지 전수 감사 (모두 격리 사본에서 재실행)

| 항목 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q -p no:cacheprovider tests` | **45 passed** (33.9초) — 테스트 함수 45개(`def test_` 45)와 일치 |
| 이론 검증 | `python3 src/verify_theory.py` | **11/11 groups PASS, 2412 checks** (`results/theory_verification.json` 해시는 재생성 전후 동일: `c0b9d716…71a`) |
| 서지 검증 | `python3 src/verify_bib.py` (live arXiv/Crossref) | **PASS**: 25 entries, matched 25, arXiv 2, DOI 23, cited 25, uncited 0, errors 0. 재생성 후 JSON 해시 동일(`0a647430…c32`), `refs.bib`·`main.tex` SHA를 입력으로 고정 |
| 수치 감사 | `python3 src/check_numbers.py --json` (live bib 포함) | **PASS (0 mismatches)**: macro 106/claim 106, unclaimed 0, unresolved 0, value mismatch 0, unused 0, undefined 0, missing-from-PDF 0, macro/digit typos 0, prose mismatch 0, regenerated tables/macros 변경 0, formula claims **18/18**, part provenance 0, bib PASS, **pdf 21 pages** |
| PDF 빌드 | `tectonic -X compile latex/main.tex` (스터디 루트·latex 폴더 양쪽에서 시험, `--keep-logs`) | exit 0, **21 pages**, 추출 텍스트 64,732자(원본 PDF와 동일), `??` 0, `[?]` 0. `main.log` 451행에 Overfull/Underfull/Warning/Undefined 0건(유일한 grep 일치는 패키지 소개 문구 “Providing info/warning/error messages”). `main.blg` 경고 없음 |
| 패키지 ZIP | `zipfile.testzip()` 및 폴더 바이트 비교 | 원본 ZIP: `testzip() is None`, **258개 항목**, 정렬, 단일 최상위 폴더 `human-ai-coevolution-polarization`, 캐시·로그·aux 없음, 폴더와 **바이트 단위 일치**(불일치 0, 누락 0; ZIP 파일 자체만 제외). `build_package.py` 재실행(258 files, 2.68 MB) 성공, 재빌드 ZIP은 원본과 `latex/main.pdf` 1개 항목만 다름(재컴파일 PDF의 바이트 차이) |
| 그림 재생성 | `python3 src/make_figures.py` | 6종 모두 `figures/`·`latex/figures/` 원본과 **바이트 동일** |
| 저장소 감사 | `python3 platform/audit_repo.py` (전체 사본) | **AUDIT PASS**: 16개 스터디+루트 테스트 전부 PASS(Study 16 45 passed), RESEARCH_INDEX schema OK, platform docs OK, `docs/validate_site.py --strict` OK, privacy/path scan **0 hits**(text 3212, pdf 74, zip entries 6308) |
| 개인정보·절대경로 추가 스캔 | 본문·PDF·ZIP·결과 JSON | 사용자 이름·핸들·전화번호·절대경로(작업공간/홈/윈도폴더)·이메일 0건. 유일한 이름 노출은 규칙 6이 요구하는 저자 표기 `TechforHuman (@NewtechforLife)`뿐이며, “8211” 검색 일치는 결과 JSON의 소수 난수 문자열뿐 |
| `--force` 전체 재실행 | `python3 src/experiments.py --force --workers 4` → `--merge` | 19초, 210조건, 병합 SHA 지정값과 일치(§2.1) |

검증 그룹 상세(재실행 출력):

| 그룹 | 검사 수 | 최대 잔차 |
|---|---|---|
| fixed_point_branches | 65 | 4.16e-15 |
| pitchfork_scaling | 22 | 1.78e-03 |
| fold_curve | 39 | 4.00e-07 |
| linear_stability | 31 | 6.66e-16 |
| hysteresis_loop | 6 | 2.00e-03 |
| escape_shock | 21 | 1.44e-15 |
| tipping_field | 16 | 1.33e-06 |
| intervention_thresholds | 40 | 2.82e-08 |
| combined_thresholds | 2013 | 0.00e+00 |
| kkt_diversity | 154 | 2.02e-10 |
| monte_carlo_spot | 5 | 1.25 (SE) |
| **합계** | **2412** | 전부 PASS |

---

## 5. 문서·그림 일관성 감사 결과 요약

- **원고(`latex/main.tex`, `main.pdf`)**: 21쪽, 생성 표 10개(Table 1–10), 그림 6개, 매크로 106개, 수식 주장 18개. 초록·본문·표·캡션의 모든 수치는 생성 매크로이며, PDF 텍스트에서 106개 전부 검출됨. 개인정보·절대경로·과장 주장(“실제 LLM 검증” 등) 0건. LLM·현장 데이터·인간 피험자·동료심사·제3자 감사 미수행을 초록·한계절·README·체크리스트에 솔직히 명시.
- **국문 요약(`manuscript_kr.md`)**: 절 구성(연구주제/연구목적/결론 일상어/주요 수치/검증과 한계)과 표의 대표 수치는 원고·매크로와 일치. 그러나 **상단 상태 줄과 서두에 직전 수치 잔존(M-01)** 및 **매크로 누출(m-01)**. 결론의 일상어 서술은 원고 결과와 부합.
- **README.md / README.ko.md**: 21쪽·표 10·그림 6·45 테스트·2412검사·25편·SHA-256·대표 수치 모두 일치. 다만 §2 검증 행의 “branch 7.8e-16”이 실제 4.2e-15와 불일치(m-02, RESEARCH_INDEX도 동일).
- **AUDIT_CHECKLIST.md**: 제3자 감사·동료심사 미수행을 명시했고, ZIP·로그·수치 감사 주장은 재확인 결과 사실이다. “$--force$ 재실행 병합 SHA” 일치. 본 보고서 추가 후에는 “미수행” 문구 갱신이 필요(감사 후속).
- **RESEARCH_INDEX.json S16**: 스키마·경로 33개 전부 존재(audit_repo 통과), 핵심 수치 대부분 일치(4.99/9.69, 72/108, 0/89, 0.0030/0.0004, 0.6927, 0.5967, 18쌍/36혼합, 210/161/49, 4.8M 세션, 0.2963/0.0803 등). “branch 7.8e-16”만 m-02.
- **그림 6종 육안·픽셀 확인**: fig1(피치포크·고착 분기, 범례·임계선 양호), fig2(접힘 곡선+히스테리시스, 상향 점프 1.0·하향 0.886 일치; 범례 경미 겹침 m-12), fig3(단일·조합 경계; 라벨·마커 양호), fig4(탈출·전도; 축·캡션 불일치 m-10·m-11), fig5(KKT 가치함수·배분; 양호), fig6(검증 산점·잔차 히스토그램; 양호, 제목 “202 stationary conditions”에 충격 14조건 포함 m-14).

---

## 6. 결함 목록

### 중대 (Major) — 1건

**M-01. `manuscript_kr.md` 상단 상태 줄·서두에 직전 수치와 직전 해시가 남아 있음**
- 위치: `manuscript_kr.md` 4행(“11묶음, 2369검사”), 9–12행(“2369검사 통과”, “테스트 함수 44개 통과”, “SHA-256 `ac3734a5…3e8558`”).
- 실제값: 이론 검증 **2412검사**(11묶음), 테스트 함수 **45개**, `--force` 병합 JSON SHA-256 **`6c43767dd0cf31664e4f16957bc187e8542ef420d8d5490d3641eb7df076c946`**(`…076c946`). README.md·README.ko.md·AUDIT_CHECKLIST·RESEARCH_INDEX·`main.pdf` 및 이 감사의 재실행 결과와 모두 모순이다.
- 영향: 국문 요약이 산출물과 다른 해시를 “재현 해시”로 제시하므로 심사·열람자가 혼란을 겪고, 검사 수·테스트 수가 실제 검증 이력과 어긋난다. 연구 수치·코드 자체에는 영향 없음.
- 권고: 2412검사, 45개, `6c43767d…076c946`로 갱신.

### 경미 (Minor) — 16건

| ID | 위치 | 내용 및 근거 | 권고 |
|---|---|---|---|
| m-01 | `manuscript_kr.md` 51행 | 결론 절에 원시 LaTeX 매크로 “$c_0^{\\rm sn}=\\HacCzeroFold$”가 남아 Markdown에서 정의되지 않은 매크로로 그대로 보인다(값 0.8861이어야 함) | `0.8861`로 교체 |
| m-02 | `README.md` 43행, `README.ko.md` 39행, `knowledge/RESEARCH_INDEX.json` S16 `key_numbers` | “branch 7.8e-16”은 직전 값. 실제 `fixed_point_branches` 최대 잔차 4.16e-15(매크로 `HacErrBranch`=4.2e-15, PDF 표 10 “4.16e-15”) | 세 곳 모두 4.2e-15(4.16e-15)로 수정 |
| m-03 | `latex/main.tex` 부록 명제 1(iii) 증명 | “larger root has H crossing downwards and is stable, the smaller crossing upwards is unstable” — 교차 방향이 반대. 수치 확인: $x_{\\rm hi}$는 $H'>0$(상향 교차)로 안정, $x_{\\rm lo}$는 $H'<0$(하향 교차)로 불안정. 명제 본문의 안정/불안정 결론은 올바름 | 교차 방향 문구만 반대로 수정 |
| m-04 | `latex/main.tex` 부록 Remark(지연 AI) 증명 | $c_0=1$에서 고유값 곱을 “$1-\\gamma-\\alpha\\delta(1-d)\\nu_0$”로 표기. 실제 $\\det J=(1-\\gamma)(1-\\alpha\\delta(1-d)\\nu_0)$(수치: $\\gamma=0.2$에서 0.656 vs 표기 0.620). “$(-1,1)$” 결론은 양쪽 모두 성립 | 괄호를 넣어 $(1-\\gamma)(1-\\alpha\\delta(1-d)\\nu_0)$로 수정 |
| m-05 | `latex/main.tex` 부록 명제 5 증명 | “increasing a lever can only lower c0 and c0^sn(c2) weakly” — 레버를 키우면 $c_2$가 내려가 $c_0^{\\rm sn}(c_2)$는 **올라간다**. 하향 폐포 결론은 올바름(오타·방향 서술 오류) | “lower $c_0$ and raise $c_0^{\\rm sn}(c_2)$ weakly”로 수정 |
| m-06 | `latex/main.tex` 명제 1(i) | “stable iff $c_0<1$”은 $\\alpha=1,c_0\\le-1$ 또는 $\\alpha<1,c_0\\le1-2/\\alpha$에서 성립하지 않음(반례 $\\alpha=1,c_0=-1.2$: $F'(0)=-1.2$). 사용 모수 범위($c_0\\ge-0.5$)에서는 참 | 조건을 $|1-\\alpha+\\alpha c_0|<1$(또는 $c_0>1-2/\\alpha$ 전제)로 명시하거나 “for $c_0>-1$”을 덧붙임 |
| m-07 | `latex/main.tex` 부록 명제 1(ii) 증명 | “$A$가 엄격 증가하므로 $H'$는 많아야 하나의 영점”은 논리적 단계가 빠짐. 필요한 것은 $A(x)/x$가 엄격 증가한다는 사실(수치 전 구간 확인, $\\lim_{x\\to0^+}A/x=2/3$). $A(x)/x$ 증가를 적어 주면 엄밀해짐 | 한 문장 보강 |
| m-08 | `latex/main.tex` 명제 3(i) | “$\\Delta>\\Delta_{\\rm esc}$이면 중도로 간다”는 상한이 빠짐. $\\Delta>x_{\\rm hi}+x_{\\rm lo}=1.2503$이면 반대 진영 고착($-x_{\\rm hi}$)으로 간다(예: $\\Delta=1.26$). 실험 최대 $\\Delta=0.60$이라 영향 없음 | “$\\Delta_{\\rm esc}<\\Delta<x_{\\rm hi}+x_{\\rm lo}$”로 수정(또는 $\\Delta\\in[0,x_{\\rm hi}]$ 가정 명시) |
| m-09 | `latex/main.tex` 명제 4(b)·증명, 명제 5(iii) | ① 정확히 $c_0=1$이면 $b\\ge1-(1/3)/c_2$로 $c_2\\le1/3$이 되어 비영 고착 근이 사라진다. “$c_0\\ge1$이면 $b$로 제거 불가”는 $c_0>1$에서만 엄밀(코드도 $c_0\\ge1$을 None 처리). ② “어느 한 강도의 유일 근”은 경계가 $[0,1]$ 안에 있을 때만 존재(코드 `mix_boundary`는 None 반환) | “$c_0>1$” 및 “경계가 단위구간 안에 있을 때” 명시 |
| m-10 | `figures/fig4_escape.png`(a), `latex/figures/…`, `src/make_figures.py` fig4, `latex/main.tex` 그림 4 캡션 | (a) 패널 세로축은 “fraction of seeds in the neutral state”인데 파란 결정론 곡선은 최종 $|m|$(0.8346→0)을 그리고, 빨간 마커는 탈출 비율(0/1)을 그린다. 한 축에 두 양이 섞여 0.83 높이가 마치 “비율”로 읽힌다. 캡션은 “Left: final alignment … (markers: measured means of Table 5)”라 했으나 표 5의 측정 열은 탈출 **비율**이다 | 축 이중화(왼쪽 $|m|$, 오른쪽 비율) 또는 결정론 곡선을 탈출 지표(0/1)로 그리기, 캡션 정정 |
| m-11 | 그림 4(b) 캡션·범례·`make_figures.py` | 캡션은 고체선이 기준점의 선형 증폭 $\\HacSuscept=16.7$배에 가깝다고 하는데, 점선 기준선은 $c_0=0.80$의 $1/(1-c_0)=5$를 곱한 $5h$로 그려져 있다($h=10^{-4}$에서 5e-4 vs 실제 1.67e-3). 범례에는 “$c_0=0.80$”이라 적혀 캡션과 어긋남 | 기준점 $1/(1-0.94)=16.7$ 곡선으로 바꾸거나 캡션·범례를 일치시킴 |
| m-12 | 그림 2(b) 범례 | 우하단 범례 글자 “downward sweep from $x_{\\rm hi}$ (same noise)”가 $c_0\\approx1.00$의 초록 상향 점프선에 가로질러 가독성이 약간 떨어짐(프레임 없음) | 범례 위치·프레임 조정 |
| m-13 | `src/verify_theory.py` `g_hysteresis` 상향 스윕 | $m=0$에서 정확히 반복하면 $m$이 항상 0이어서 `lit`은 늘 None이고 단언이 절대 걸리지 않는다(공허한 검사). 그림 2(b)의 잡음 스윕이 실제로 $c_0=1$ 점프를 보여 주지만 검증 그룹 잔차 2.0e-3은 하향 스윕에서만 나온다 | 미세 변위·잡음을 넣어 상향 발화 임계를 실제로 검사하거나, “상향은 수치적으로 발화하지 않음(0 고정점)”을 명시 |
| m-14 | `figures/fig6_validation.png` 제목, `make_figures.py` fig6 | “202 stationary conditions”는 210−8(KKT)을 센 것으로 충격 14조건(사후 정지 상태)을 포함한다. “stationary” 용어상 충격 조건이 섞인 점을 캡션에 밝히면 오해 소지가 줄어든다 | 캡션에 “202 conditions with a closed-form endpoint prediction (including 14 shock conditions)” 등으로 명시 |
| m-15 | `results/theory_verification.json` `hysteresis_loop`·`pitchfork_scaling` | `hysteresis_loop` 최대 잔차 2.0e-3은 스윕 간격 0.001의 두 칸으로, 게이트 허용치 3e-3에 거의 닿아 “두 스윕 칸 이내”가 검사 한계치와 같다. `pitchfork_scaling` 1.78e-3도 허용치 2e-3에 근접 | 간격을 더 촘촘히(예: 1e-4) 하거나 허용치를 명시적으로 문서화 |
| m-16 | `latex/main.tex` 초록·서론 | “every threshold in the paper is a closed form in these two gains” — KKT 물 채우기의 모수는 비용·슬롯($c_i,m_i$)이라 두 이득만의 닫힌 해가 아니다. 수식 수준 오류는 아니고 수사적 표현 | “every bifurcation threshold … in these two gains”로 한정 |

### 참고 관찰 (결함 아님)
- `part_sha256` 재봉인(측정값 수정)은 `--check`를 통과한다. 저자 측이 docstring·체크리스트에 “키 없는 해시는 사후 수정 탐지용”이라 명시한 한계와 일치하며, hyper/theory/seed 재봉인은 차단됨을 확인했다.
- 연구 폴더는 아직 git 미추적(`?? studies/2026-12-…`), `knowledge/RESEARCH_INDEX.json`·`LESSONS_LEARNED.md`는 수정·미커밋 상태이며 `docs/`는 변경되지 않았다(체크리스트의 “docs not changed”와 일치).
- 본 보고서는 ZIP에 포함되지 않았다(감사 후 추가). 필요하면 `build_package.py` 재실행으로 갱신하면 된다.

---

## 7. 확인된 강점 (재현·신뢰 근거)

- 210조건 전수 `--force` 재실행이 지정 SHA-256과 **바이트 단위 일치**하고, part 210개 해시도 전부 동일(결정성 확인).
- part 코드·조건·payload SHA-256 봉인이 실제로 작동하고, 코드·측정·조건·theory·해시 변조, 고아·누락·교차 part를 모두 거부(부록 A).
- 명제 1–6의 닫힌 해와 기준점 대표 수치가 독립 고정밀 구현과 전부 일치하고, 210조건의 저장 `theory` 값이 $1.2\\times10^{-13}$ 이내로 재현됨.
- `verify_theory.py` 11묶음 2412검사, `check_numbers.py` 9게이트(106 매크로, 10 표, 18 수식 주장, 서지·출처 게이트), pytest 45개, Tectonic 무경고, ZIP 무결·정렬·단일 폴더·폴더와 바이트 일치, `audit_repo.py` PASS.
- 개인정보·절대경로·과장 주장 0건. LLM·현장 데이터·동료심사·제3자 감사 미수행을 원고·README·체크리스트에 솔직히 명시.
- 두 CPU 환경의 한계(같은 수학 모형, 코드 경로만 독립)와 잡음 편차의 부호 일관성·부트스트랩 미포함을 원고가 정확히 설명.

---

## 8. 우선순위 권고 조치

1. **(공개 전 필수) M-01**: `manuscript_kr.md` 상단 상태 줄의 2369→2412, 44개→45개, SHA `ac3734a5…3e8558`→`6c43767d…076c946` 수정.
2. **(공개 전 권장) m-01·m-02**: 국문 요약 51행 `\\HacCzeroFold`→0.8861; README.md·README.ko.md·RESEARCH_INDEX의 분기 잔차 7.8e-16→4.2e-15.
3. **(공개 전 권장) 그림 4 정합(m-10·m-11)**: `make_figures.py` fig4 수정 후 그림 재생성·Tectonic 재빌드·수치 감사 재실행(수치 변경 없음).
4. **(권장) 이론 문구 정정(m-03~m-09)**: 부록 증명 3곳, 명제 1(i)·3(i)·4(b)·5(iii) 경계 문구. 수치·실험 재실행은 불필요, PDF 재빌드만.
5. **(권장) 검증 코드·문구(m-12~m-16)**: 그림 2 범례, `g_hysteresis` 상향 검사, 그림 6 제목, 초록 문구.
6. **(문서 상태 갱신)** 본 보고서로 제3자 적대적 감사가 수행되었으므로 `README.md`·`README.ko.md`·`AUDIT_CHECKLIST.md`·`manuscript_kr.md`·`RESEARCH_INDEX.json` S16의 “제3자 감사 미수행” 문구와 검증 상태 표를 갱신하고, 필요 시 `build_package.py`로 ZIP 재패키징.

---

## 부록 A. 변조 방어 테스트 상세

| 테스트 | `--check` | `--merge` | 비고 |
|---|---|---|---|
| 정상(재실행 직후) | PASS (0) | 성공 | SHA 일치 |
| A 코드 1줄 수정 | FAIL (210) | exit 1 거부 | “produced by different code”; check_numbers 211 problems |
| B 측정값 수정 | FAIL (1) | exit 1 거부 | “content hash mismatch” |
| C hyper 수정 | FAIL (1) | — | “condition hash does not match its own hyper/theory/seed” |
| D condition_sha256 변조 | FAIL (1) | — | “produced for a different condition” |
| E code_sha256 변조 | FAIL (1) | — | “produced by different code” |
| F theory 수정 | FAIL (1) | — | 조건 해시 불일치 |
| G 고아 part 추가 | FAIL (1) | exit 1 거부 | “stale part not in the registry”; 전체 `--force` 시 자동 삭제 |
| H part 누락 | FAIL (1) | — | “missing part” |
| I part 교차 복사 | FAIL (1) | — | “produced for a different condition” |
| J hyper 수정+재봉인 | FAIL (1) | — | 조건 해시 자체 재계산 대조로 차단 |
| K meas 수정+재봉인 | **PASS (0)** | — | 키 없는 해시 한계(문서화됨) |

## 부록 B. 대표 수치 독립 재계산 대조표

| 양 | 독립 재계산(50자리) | 논문/매크로 |
|---|---|---|
| $c_0,c_2$ (기준) | 0.94, 0.72 | 0.94, 0.72 |
| $c_0^{\\rm sn}(0.72)$ | 0.88611790374 | 0.8861 |
| 히스테리시스 폭 | 0.1138820963 | 0.1139 |
| $x_{\\rm sn}$ (기준) | 0.6927456763 | 0.6927 |
| $c_2^{\\rm sn}(0.94)$ | 0.5966522362 | 0.5967 |
| $x_{\\rm hi},x_{\\rm lo}$ | 0.8345836288, 0.4157263048 | 0.8346, 0.4157 |
| $\\Delta_{\\rm esc}$ | 0.418857324 | 0.4189 |
| $h_{\\rm tip}$, 도약 | 0.0092318488, 90.4027 | 0.00923, 90.4 |
| $d^\\star,e^\\star,c^\\star,b^\\star$ | 0.0615676, 0.1347052, 0.1077642, 0.1713163 | 0.0616, 0.1347, 0.1078, 0.1713 |
| 발단 $d,e,c$ ($c_0=1.04$) | 0.0740741, 0.1000000, 0.0666667 | 0.0741, 0.1000, 0.0667 |
| 선형 경계 필요 감소량 | 0.0538820963 | 0.0539 |
| KKT $B=0.5$: $\\lambda,\\theta,D^\\star$, 균등, 이득 | 2.75277; (0.32266, 0.49302, 0.75225, 0.19214); 3.31638; 3.14986; 0.16652(5.29%) | 2.7528; (0.3227, 0.4930, 0.7523, 0.1921); 3.3164; 3.1499; 0.1665(5.3%) |
| KKT $B=0.05$: $\\lambda,\\theta_E,\\theta_C,D^\\star$ | 10.21926; 0.29627; 0.08027; 0.98149 | 10.219; 0.2963; 0.0803; 0.9815 |
| KKT $B=1.0$: $\\lambda,\\theta_D,D^\\star$ | 0.31967; 0.76918; 3.96362 | 0.3197; 0.7692; 3.9636 |
| 실측 감도 (h=0.01) | 4.9933, 9.6876 | 4.99, 9.69 |
| 고착 분기 최대 편차 | 0.00228 (A 0.00159, B 0.00228) | 0.0023 (A 0.0016, B 0.0023) |
| 중도 잡음 바닥 최대 | 0.01571 | 0.0157 |
| 부호 편차 (A, B) | −2.372e-4 (73%), −6.465e-4 (100%) | −2.4e-4 (73%), −6.5e-4 (100%) |
| 부트스트랩 포함 | 72/108 (66.7%), 0/89 | 72/108 (66.7%), 0/89 |
| 충격 미분류 | 0/14 | 0 of 14 |
| 저장 theory 210조건 재계산 | 최대 1.2e-13 | — |

## 부록 C. 검증 그룹별 결과(재실행)

§4의 표와 동일: 11개 그룹, 2412검사, 전부 PASS, `verdict: PASS`. `results/theory_verification.json`은 재실행 전후 SHA-256 동일(`c0b9d7166ba308c8378501ba5e8fdd78f635a215b73823f82df76de5a15dc71a`), `results/bib_verification.json`도 동일(`0a647430ca90691c2fae74835b0ad70f61795e66d44a77ced659b66ecfe93c32`).
