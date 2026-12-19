# Study 16 — 제3자 독립검증 대응 및 수정 내역

- 대상: `studies/2026-12-human-ai-coevolution-polarization/` (Study 16, *Echoes That Learn*)
- 감사 보고서: `independent_verification_report.md` (2026-12-19, 격리 사본에서 별도 독립검증 에이전트 수행)
- 감사 판정: 종합 **8.5 / 10**, 치명 0건 · 중대 1건 · 경미 16건, **조건부 공개 가능**
- 수정·재검증일: 2026-12-19
- 원칙: 감사 중 원본 폴더는 수정되지 않았다(보고서 파일 1개만 추가). 이 문서는 감사 뒤 작성한 응답이며, **수정본에 대한 추가 재감사와 인간 동료심사는 수행하지 않았다.**

## 0. 요약

- **중대 1건(M-01)과 경미 16건(m-01~m-16)을 전건 수정**하고 로컬 전 게이트를 다시 통과시켰다.
- 논문의 핵심 과학 수치(명제 1–6, 210조건의 `theory`·`meas`, 표 1–10의 값)는 **변하지 않았다**. 실험 코드(`src/theory.py`, `src/env_meanfield.py`, `src/env_abm.py`, `src/experiments.py`)는 수정하지 않았으므로 210개 part의 코드 해시·조건 해시·payload 해시는 그대로이며 `--check` PASS, 병합 JSON SHA-256도 `6c43767dd0cf31664e4f16957bc187e8542ef420d8d5490d3641eb7df076c946` 그대로다(전수 재실행 불필요).
- 수정에 따라 갱신된 수치 두 개(검증 잔차만):
  - `hysteresis_loop` 최대 잔차 2.00e-03 → **4.04e-04** (`\HacErrHyst` 2.0e-03 → 4.0e-04): 하향 스윕 간격을 0.001에서 1e-4로 촘촘히 하고(m-15), 상향 스윕을 실제로 발화시키는 잡음 검사로 보완(m-13).
  - `pitchfork_scaling` 최대 잔차 1.78e-03 → **1.91e-04** (`\HacErrPscale` 1.8e-03 → 1.9e-04): 삼중임계 법칙을 더 작은 장(h ≤ 1e-6, 수렴까지 반복)에서, 아임계 점프 법칙을 eps = 1e-4·1e-5에서 검사(m-15).
  - 검사 수는 11묶음 **2412검사** 그대로다(그룹·검사 개수 불변).
- 갱신 문서: `README.md`, `README.ko.md`, `AUDIT_CHECKLIST.md`, `manuscript_kr.md`, `latex/main.tex`(명제·증명·캡션·모델 절), `src/make_figures.py`·그림 6종, `src/verify_theory.py`, `src/build_package.py`(ZIP에 감사 보고서·응답서 포함), `knowledge/RESEARCH_INDEX.json`(S16), `knowledge/LESSONS_LEARNED.md`(L-50·L-67에 재발 사례 보강; 일회성 오타는 추가하지 않음).

---

## 1. 중대(Major) 결함 1건

### M-01. `manuscript_kr.md` 상단 상태 줄·서두에 직전 수치와 직전 해시가 남아 있음
- **위치**: `manuscript_kr.md` 4행, 9–12행.
- **수정**:
  - 4행: “독립 경로 수치 검증(11묶음, 2369검사)” → “(11묶음, 2412검사)”.
  - 상태 줄: “이론 검증 11묶음·2369검사 통과” → “2412검사”, “테스트 함수 44개 통과” → “45개”, 재현 해시 “SHA-256 `ac3734a5…3e8558`” → “`6c43767d…076c946`”.
  - 제3자 감사 사실을 반영하여 “제3자 적대적 독립검증(2026-12-19, 8.5/10: 치명 0·중대 1·경미 16)을 받았고 지적된 결함 17건은 모두 수정했다. 수정본에 대한 추가 재감사와 인간 동료심사는 하지 않았고…”로 교체하고, 5절 끝의 “제3자 감사와 인간 동료심사는 수행하지 않았다”도 같은 내용으로 갱신했다.
- **검증**: `results/hac_results.json` SHA-256 재계산, `src/verify_theory.py` 2412검사, `pytest` 45 passed와 대조.

---

## 2. 경미(Minor) 결함 16건

| ID | 지적 내용 | 수정 내용 | 확인 |
|---|---|---|---|
| m-01 | `manuscript_kr.md` 51행에 원시 매크로 `$c_0^{\rm sn}=\HacCzeroFold$` 누출 | “접힘점(0.8861)까지 내려야”로 교체 | `manuscript_kr.md`에 `\Hac` 문자열 0건 |
| m-02 | `README.md` 43행, `README.ko.md` 39행, `RESEARCH_INDEX.json` S16에 “branch 7.8e-16” 잔존 | 세 곳 모두 “branch 4.2e-15”로 수정(`\HacErrBranch`·검증 JSON의 4.16e-15와 일치) | grep 0건, 매크로·JSON 대조 |
| m-03 | 부록 명제 1(iii) 증명의 H 교차 방향 반대 | “larger root has $H$ crossing upwards ($H'>0$) and is stable, the smaller crossing downwards ($H'<0$) is unstable”로 정정(수치 확인: $H'(x_{\rm lo})=-0.251$, $H'(x_{\rm hi})=+1.019$) | 수치 재계산, PDF 재빌드 |
| m-04 | 부록 지연 AI Remark의 고유값 곱 표기 오류 | 곱을 $(1-\gamma)(1-\alpha\delta(1-d)\nu_0)$로 수정. 같은 식에서 앞서 인쇄된 야코비안 (1,1) 성분에 빠져 있던 $+\alpha\gamma\delta(1-d)\nu_0$ 항도 넣어 $\det(I-J)=\alpha\gamma(1-c_0)$ 유도가 성립하도록 정합 수정 | $c_0=1$에서 고유값 $1$, $(1-\gamma)(1-\alpha\delta(1-d)\nu_0)$, $\det(I-J)=\alpha\gamma(1-c_0)$ 대수·수치 확인 |
| m-05 | 부록 명제 5 증명의 방향 서술 오류 | “increasing a lever can only lower $c_0$ and **raise** $c_0^{\rm sn}(c_2)$ weakly”로 수정(레버를 키우면 $c_2$가 내려가 $c_0^{\rm sn}$가 오른다) | 하향 폐포 결론과 정합 |
| m-06 | 명제 1(i) “stable iff $c_0<1$”의 경계 예외 | 조건을 $\|F'(0)\|=\|1-\alpha+\alpha c_0\|<1$, 즉 $1-2/\alpha<c_0<1$로 명시하고, 본 연구의 사용 범위($c_0\ge-\eta-\chi=-0.5$, $0<\alpha\le1$에서 $1-2/\alpha\le-1$)에서 $c_0<1$로 줄어든다고 서술. 부록 증명도 동일하게 수정 | 반례($\alpha=1,c_0=-1.2$) 배제 확인 |
| m-07 | 부록 명제 1(ii) 증명에 $A$의 증가만 적고 $A/x$ 증가가 빠짐 | “$A(x)/x=\sum_{k\ge1}\frac{2k}{2k+1}x^{2k-2}$는 양의 계수 급수이므로 $2/3$에서 $+\infty$까지 엄격 증가, 따라서 $H'(x)=x[A(x)/x-2c_2]$는 $(0,1)$에서 많아야 한 번 영”으로 보강 | 급수 전개·전 구간 수치 확인 |
| m-08 | 명제 3(i)에 상한 누락 | “$\Delta_{\rm esc}<\Delta<x_{\rm hi}+x_{\rm lo}$이면 중도, 그보다 크면 반대 진영 고착 $-x_{\rm hi}$”로 수정하고 부록 증명도 같은 조건으로 수정 | $\Delta=1.26$ 반례에서 $-x_{\rm hi}$ 도달 확인, 실험 최대 충격 0.60 영향 없음 |
| m-09 | 명제 4(b)·명제 5(iii) 경계 조건 | ① “$c_0>1$일 때 반향실 차단 단독으로 제거 불가”로 수정하고 $c_0=1$에서는 $b^\star=1-(1/3)/c_2\in(0,1)$로 제거 가능함을 명시(부록 증명·논의 절·요약의 $c_0\ge1$ 문구도 함께 정정). ② 명제 5(iii)에 “근이 단위구간 $[0,1]$ 안에 있을 때” 조건 추가, 부록 증명도 같은 단서 | `mix_boundary`의 `None` 처리와 정합 |
| m-10 | 그림 4(a) 축·캡션 불일치(결정론 $\|m\|$ 곡선과 탈출 비율 마커가 한 축에 혼재) | `make_figures.py` fig4(a)를 이중 축으로 변경: 왼쪽 축 “final alignment $\|m\|$ (deterministic)”, 오른쪽 축 “fraction of seeds in the neutral state”. 캡션을 좌우 축을 밝혀 다시 씀 | 그림 재생성·육안 확인, Tectonic 재빌드 |
| m-11 | 그림 4(b) 기준선이 $c_0=0.80$의 $5h$로 그려져 캡션($\HacSuscept=16.7$배)과 불일치 | 기준선을 기준점 선형 응답 $h/(1-c_0)$, $c_0=0.94$($16.7h$)로 바꾸고 범례를 “linear response $h/(1-c_0)$, $c_0=0.94$”로 수정. 캡션에도 기준점 $c_0=\HacCzero$를 명시 | 그림 재생성·육안 확인 |
| m-12 | 그림 2(b) 범례가 초록 상향 점프선을 가로질러 가림 | 범례를 빈 영역인 오른쪽 중앙(`center right`)으로 옮기고 흰 배경·테두리 추가 | 그림 재생성·육안 확인 |
| m-13 | `verify_theory.py` `g_hysteresis` 상향 스윕이 공허($m=0$에서 정확 반복하면 영원히 0, 단언이 절대 걸리지 않음) | 잡음 $10^{-3}$(스텝당 1200회 반복, 그림 2b와 같은 방식)의 상향 스윕으로 바꿔 $c_0=1$ 부근(허용 $0.01$)에서 발화함을 실제로 검사하고, 정확히 $m=0$에서 시작하는 결정론 스윕은 0에 머묾을 별도로 검사 | `verify_theory` 2412검사 PASS |
| m-14 | 그림 6 제목 “202 stationary conditions”에 충격 14조건 포함 | 그림 제목을 “202 conditions with a closed-form endpoint”로 바꾸고, 캡션에 “충격 14조건은 충격 후 종점으로 포함”을 명시 | 그림 재생성, `\HacCiAllTotal` 202·`\HacShockTotal` 14와 대조 |
| m-15 | `hysteresis_loop` 잔차 2.0e-3·`pitchfork_scaling` 1.78e-3이 허용치에 근접 | 하향 스윕 간격을 1e-4로 촘촘히(허용 5e-4 = 다섯 스텝 명시), 삼중임계 법칙은 h ≤ 1e-6에서 수렴까지 반복(허용 5e-4 명시), 아임계 점프 확장은 eps = 1e-4·1e-5에서 검사. 새 잔차는 각각 4.04e-4·1.91e-4 | `verify_theory` PASS, 표 10·매크로 재생성 |
| m-16 | 서론·모델 절 “every threshold … in these two gains” 과장 | `README.md`·`README.ko.md`를 “모든 **분기** 임계값”으로 한정하고 KKT 비용–다양성 최적은 비용·슬롯 수를 추가로 쓴다고 명시. `latex/main.tex` 모델 절도 “bifurcation thresholds … depend on (the cost–diversity optimum of Proposition 6 additionally uses the costs and slot counts $c_i,m_i$)”. 초록의 “closed-form thresholds for four interventions … checked” 서술은 수식 수준에서 정확하여 유지 | 문서 대조 |

---

## 3. 수정 후 게이트 재검증 결과

(수정 후 실행 결과는 아래에 기록; 모든 명령은 `studies/2026-12-human-ai-coevolution-polarization/`에서 실행)

| 항목 | 명령 | 결과 |
|---|---|---|
| 그림 재생성 | `python3 src/make_figures.py` | 6종 생성, 변경은 fig2·fig4·fig6(지적 반영), fig1·fig3·fig5는 바이트 동일 |
| PDF 빌드 | `tectonic -X compile latex/main.tex` | exit 0, 22쪽, 경고 0 |
| 단위 테스트 | `python3 -m pytest -q tests` | 45 passed |
| 이론 검증 | `python3 src/verify_theory.py` | 11/11 groups PASS, 2412 checks |
| 서지 검증 | `python3 src/verify_bib.py` | PASS, 25 entries / 25 matched / 25 cited |
| 수치 감사 | `python3 src/check_numbers.py --json` | PASS, 0 mismatches |
| 패키지 재빌드 | `python3 src/build_package.py` | ZIP 260개 파일(2.74 MB) 재생성(감사 보고서·응답서 포함), `testzip()` clean |
| 저장소 감사 | `python3 platform/audit_repo.py` | AUDIT PASS |

---

## 4. 남은 한계

- 수정본에 대한 **추가(2차) 재감사는 수행하지 않았다.**
- **인간 동료심사는 수행하지 않았다.**
- 키 없는 SHA-256 봉인의 재봉인(re-seal) 한계(측정값을 고치고 다이제스트를 모두 다시 계산하면 `--check`는 통과)는 감사 보고서 §2.2·부록 A와 `AUDIT_CHECKLIST.md`에 문서화된 한계 그대로다.
