[English](README.md) | 한국어

# 2026-12 — LLM 지시 계층의 과잉거부–탈선 파레토 경계 (Study 15)

**연구 질문(한 문장)**: 시스템·개발자·사용자·비신뢰 데이터 계층이 충돌할 때, 과잉거부(가짜 거부)를
키우지 않고 프롬프트 인젝션(탈선)을 막는 최적 경계(과잉거부율 FPR 대 탈선율 ASR의 파레토 프런티어)는
어디이며, 출처 분리·동적 에스컬레이션·다중 턴 정화는 언제 단일 임계 게이트를 엄격히 개선하는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 원고: `latex/main.pdf` (18쪽) · 국문 요약: `manuscript_kr.md`
- 패키지: `instruction_hierarchy_pareto_package.zip`
- 상태 (2026-12-19): 로컬 완결. 제1판은 제3자 적대적 감사(7.5/10, 치명 0·중대 3·경미 17)를 받아
  전건 수정·재검증했고(`audit_response.md`), 별도의 독립검증 에이전트가 수정본을 2차 재감사했다
  (Round 2: 9.2/10, 치명 0·중대 0·미해소 경미 0, 신규 경미 3, 공개 가능). 신규 경미 3건
  (N-01~N-03)은 2차 재감사 보고서 이후 수정했고, 추가 재감사는 없으며 인간 동료심사는 수행하지
  않았다(아래 검증 상태 표).

## 1. 연구 내용

지시 계층을 enforcing하는 가드레일은 요청마다 '충돌 점수'가 비신뢰 데이터가 상위 지시를 덮어쓰려는
증거인지 판정한다. 너무 잘 거부하면 과잉거부, 너무 잘 받으면 탈선이다. 이 연구는 충돌 점수를 정상
$N(0,1)$, 공격 $N(\mu,1)$로 두고, 정상·공격에서 분포가 다른 출처 라벨(정상 콘텐츠가 비신뢰 라벨일
확률 $w$, 공격이 사용자 라벨을 위조할 확률 $q$)을 붙여 세 가지 게이트(단일 임계, 출처 분리 이중
임계, 3행동 에스컬레이션)와 오염이 경계를 침식하는 $T$턴 도구 호출 연쇄의 닫힌 해를 유도한다. 모든
공식은 독립 수치 검증기와 두 CPU 시뮬레이션으로 확인했다.

## 2. 주요 결과

| 결과 | 식 | 기준값 |
|---|---|---|
| 단일 게이트 프런티어(명제 1) | $\mathrm{ASR}_1(\alpha)=\Phi(-\mu-\Phi^{-1}(\alpha))$ | $\alpha=0.05$: $\tau=1.6449$, $\mathrm{ASR}_1=0.3612$ |
| 출처 분리 이중 게이트(명제 2) | $\tau_g=\mu/2+\ln(\ell/\Lambda_g)/\mu$, 간극 $\Delta\tau=\frac{1}{\mu}\ln\frac{wq}{(1-w)(1-q)}$ | $\mathrm{ASR}_2=0.2179$ (이득 0.1434 = 39.7%) |
| 계층 할인(따름정리 1) | $z+\theta^\star\mathbf{1}\{g=X\}>\tau_U$로 거부, $\theta^\star=-\Delta\tau$ | $\theta^\star=1.5223$ ($w+q<1$이면 양수) |
| 상 경계(명제 3) | 모든 FPR 목표에서 이중 게이트가 엄격 우세 iff $w+q\ne1$ | $w+q=1$에서 동일, $q=0.70$ |
| 에스컬레이션(명제 4) | 구간 $[z_{\rm lo},z_{\rm hi}]$, 열림 iff $\gamma c_v<\lambda(\kappa-\alpha_p)/(1+\lambda)$ | $\gamma_c=10.0$; $\gamma=5$에서 손실 7.9% 감소 |
| 다중 턴 연쇄(명제 5) | $H_T=ax[T+(b\delta/\rho)(T-(1-(1-\rho)^T)/\rho)]$, $\mathrm{ASR}_T=1-e^{-H_T}$ | $K=17.2187$, $\mathrm{ASR}_T=0.7118$ |
| KKT 최적(명제 6) | 제약 등식 $xK(\rho)=m$, 내부 FOC와 모서리 조건 | $\varepsilon=0.20$: $\rho^\star=0.8377$, 비용 0.2796 |
| 검증 | 독립 검증 11묶음 1135검사, 120조건 × 30시드 | 전체 최대 절대편차 0.0065 |

## 3. 이 결정이 바꾸는 것 (규칙 11)

- **메커니즘.** 지시 계층은 두 가설의 검정이다. 출처 라벨의 가치는 라벨의 로그 오즈비 하나
  ($\theta^\star=-\Delta\tau$)로 요약되며, 비신뢰 콘텐츠의 임계값을 그만큼 옮기는 것으로 작동하고
  운용점과 무관하다. 검증기는 임계 가격 $\gamma_c$ 아래에서만 값을 하며, 그 아래에서 에스컬레이션
  구간이 두 행동 임계점에서부터 연속적으로 열린다. 여러 턴에 걸쳐 오염은 위험도를 곱으로 침식한다.
- **수혜자.** 메일·문서·웹을 대신 읽는 도구형 비서의 사용자, 에이전트 무리의 거부 임계와 메모리
  정화 정책을 정하는 운영자, 가드레일 주장을 단일 정확도 대신 프런티어로 평가하려는 검토자.
- **바뀌는 설계 결정.** (1) 출처 분리를 사기 전에 $(w,q)$를 측정하라 — $w+q=1$에서 이득이 0이고
  $w+q>1$이면 할인의 부호가 뒤집힌다. (2) 계층 할인을 $\theta^\star$로 고정하라(운용점별 재조정
  불필요). (3) $\gamma c_v<\lambda(\kappa-\alpha_p)/(1+\lambda)$일 때만 에스컬레이션하라. (4) 임계값은
  요청 단위가 아니라 세션 목표에서 $xK(\rho)=-\ln(1-\varepsilon)/a$로 정하라. (5) 정화 비용은 KKT
  조건으로 배분하라. (6) 이중 게이트의 세션 이득은 요청 단위 이득보다 크다(지수에 곱으로 들어감).
- **주장의 한계.** 합성 가우시안 점수 모형과 예시 매개변수이며, 언어모형·현장 데이터·인간 동료심사가 없다.
  제3자 적대적 감사(제1판)와 2차 독립 재감사(수정본: 9.2/10, 치명 0·중대 0, 공개 가능)가 수행되었고
  새 경미 3건(N-01~N-03)까지 수정했으나, 추가 재감사와 인간 동료심사는 없다.
  두 환경은 같은 수학적 모형을 구현하므로 일치는 코드 점검이지 가정에 대한 독립 증거가 아니다.

## 4. 산출물

| 경로 | 역할 |
|---|---|
| `latex/main.pdf`, `latex/main.tex`, `latex/macros.tex`, `latex/tables/` | 원고(18쪽, 표 9개, 그림 6개). 모든 수치는 생성된 매크로·표 |
| `latex/refs.bib` | 참고문헌 25개(arXiv 19, DOI 6), 전수 1차 기록 대조 및 인용 |
| `src/theory.py` | 닫힌 해 이론, 매개변수, 임계값, 에스컬레이션 구간, 연쇄, KKT |
| `src/env_analytic.py` | 환경 A: 요청 단위 몬테카를로 게이트 엔진 |
| `src/env_chain.py` | 환경 B: 이산사건 에이전트 턴 연쇄 시뮬레이터 |
| `src/experiments.py` | 120조건 목록, 실행, `--check`/`--merge`/`--force`, 봉인(코드·조건·part 해시) |
| `src/verify_theory.py` | 독립 검증 11묶음(1135검사) |
| `src/formula_claims.py` | 인쇄된 표시 수식 18개 항목별 수치 검사 |
| `src/build_tables.py`, `src/check_numbers.py` | 매크로·표 생성과 9게이트 수치 감사 |
| `src/verify_bib.py` | arXiv·Crossref 대조 참고문헌 검증기 |
| `src/make_figures.py`, `figures/`, `latex/figures/` | 그림 6종(PNG) |
| `results/ih_results.json`, `results/parts/` | 병합 결과(120개 part, 코드·조건·내용물 SHA-256 봉인) |
| `tests/` | 단위 테스트 50개 |
| `independent_verification_report.md` | 제3자 적대적 감사 보고서: Round 1(제1판, 7.5/10)과 Round 2 재감사(수정본, 9.2/10), 2026-12-19 |
| `audit_response.md` | 감사 지적별 수정·재검증 대응표(Round 1·Round 2) |
| `AUDIT_CHECKLIST.md` | 릴리스 체크리스트(미수행 항목 명시) |

## 5. 검증 상태 (2026-12-19 기준)

| 항목 | 상태 | 증거 |
|---|---|---|
| 핵심 실험 | **measured** (CPU) | 120조건 × 30시드 (`results/ih_results.json`) |
| 이론 검증 | **measured** | `python3 src/verify_theory.py` → 11/11 묶음, 1135검사 |
| 단위 테스트 | **measured** | `python3 -m pytest -q tests` → 50 passed |
| 수치 감사 | **measured** | `python3 src/check_numbers.py --json` → PASS, 불일치 0 (9게이트, 매크로 115, 수식 주장 18) |
| 결정성 재현 | **measured** | Round 2 수정 후 `--force` 두 번 실행(120조건 수치 불변), 병합 JSON 바이트 동일, SHA-256 `189d122d3e12cca9da00317d372a6a740f79bf3b8acd6e87e0e142a3b52af82e` |
| part 출처 게이트 | **measured** | 모든 part에 코드·조건·내용물 SHA-256, `--check` PASS |
| 참고문헌 | **measured** | 25개(arXiv 19, DOI 6), 25개 대조, 25개 인용 |
| 제3자 적대적 감사(제1판) | **measured** | 독립 격리 사본 감사(2026-12-19): 7.5/10, 치명 0·중대 3·경미 17, 전건 수정·재검증(`audit_response.md`) |
| 수정본 2차 재감사 | **measured** | 별도 독립검증 에이전트, 격리 사본(2026-12-19): 9.2/10, 치명 0·중대 0·미해소 경미 0, 신규 경미 3(N-01~N-03), 공개 가능. N-01~N-03은 보고서 이후 수정(추가 재감사 없음) |
| 인간 동료심사 | **not run** | — |
| 실제 LLM·현장 데이터 | **not run** | 매개변수는 예시값 |
| 비용 계수 | **estimate** | 정화 비용 선형 가정 |

## 6. 재현 (이 폴더에서)

```bash
python3 -m pytest -q tests
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/experiments.py --check
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json
python3 src/build_package.py
```

전체 조건 재실행(4 CPU 워커로 약 1분):

```bash
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
```

## 7. 알려진 한계

- 합성 CPU 모형: 충돌 점수는 추상적 가우시안 신호이며 언어모형·프롬프트·인간 평가자·현장 데이터가 없다.
- 두 환경은 같은 수학적 모형을 구현한다(코드 경로·난수 스트림은 독립, 가정은 공유).
- 위조율 $q$는 외생적이며 학습된 출처 채널은 범위 밖이다.
- 오염 부하는 결정적이고 위험도는 그에 선형이다.
- 검증기의 ROC는 공격자 문장과 무관하게 일정하다고 가정한다.
- KKT 분석은 정화율에 선형 가격을 매긴다.
- 제3자 적대적 감사(제1판)와 2차 독립 재감사(수정본: 9.2/10, 치명 0·중대 0, 공개 가능)가 수행되었고
  새 경미 3건(N-01~N-03)까지 수정했으나, 추가 재감사와 인간 동료심사는 수행하지 않았다.

## 8. AI 활용 고지

이 연구는 저자의 지시 아래 AI 에이전트의 도움(모형 정식화, 구현, 실험, 분석, 그림, 표, 초안 작성,
수치 검증)으로 수행되었다. 저자는 결과와 한계를 검토했으며 내용에 대한 책임을 진다.
