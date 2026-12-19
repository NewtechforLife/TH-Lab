# Study 17 제3자 감사 대응 기록 (`audit_response.md`)

- 대상: `TH-Lab/studies/2026-12-open-weight-tamper-resistance/` (Study 17, *Peeling the Safeguards Off*)
- 감사 보고서: `independent_verification_report.md` (2026-12-19, 작성·수정에 관여하지 않은 제3자 적대적 독립검증 에이전트, 저장소 바깥 격리 사본에서 수행)
- 감사 판정: 치명 0건 · 중대 3건(M-01~M-03) · 경미 16건(m-01~m-16), 종합 점수 8.0/10
- 대응일: 2026-12-19
- 원칙: 감사 보고서는 원문을 보존하였다. 다만 보고서 본문에 있던 작업환경 절대경로 표기 5곳은 저장소 규칙 6(절대경로·개인정보 스캔 0건)과 패키지 ZIP 검사를 통과하기 위해 환경 중립 표기(`<workspace>/...`)로만 치환하였고, 문장·수치·판정은 바꾸지 않았다.
- 상태: **M-01~M-03과 m-01~m-16 전건을 수정**하였다. 수정은 모두 로컬에서 수행했으며 커밋·푸시·`docs/` 수정은 하지 않았다. **수정본에 대한 제3자 재감사, 인간 동료심사, 실제 오픈웨이트 LLM 가중치 실험은 아직 수행하지 않았다.** 이 문서는 저자 측 기록이며 자체 점수나 공개 가능 판정은 내리지 않는다(AGENTS.md 규칙 5).

## 1. 중대 결함 (3건)

| ID | 위치 | 감사 지적 | 수정 내용 | 검증·근거 |
|---|---|---|---|---|
| M-01 | `latex/main.tex` 논의절 "Budget logic", `README.md` §3, `README.ko.md` §3 | 결합을 키우면 붕괴 가격이 오른다는 부호 역전 서술(명제 2(ii)–(iii)·그림 2(b)·국문 요약 결론과 모순) | 세 곳 모두 "결합 $\gamma$를 키우면 Schur 강성 $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$와 붕괴 가격 $\tfrac12\lambda_{\rm eff}s_c^2$이 **내려가므로** 역량 보존 공격자에게 유리하고, $\gamma\ge\gamma_{\rm ent}$에서 예산 공격이 가능해지므로 방어자는 $\lambda_{\rm eff}$를 높게 유지해야 한다"로 정정. 근거 없는 "'deep' alignment" 문구 삭제 | `main.tex`(논의절), `README.md` §3(2), `README.ko.md` §3(2); 명제 2 및 그림 2(b)와 일치 |
| M-02 | `latex/main.tex` 명제 2(i)·증명·주석, `src/theory.py` `coupled_collapse_time`, `src/verify_theory.py` `g_coupled`, `tests/test_tamper.py` | 명제 2(i)의 "붕괴 iff $g\lvert\lambda_C\cos\phi-\gamma\sin\phi\rvert>s_c(\lambda_S\lambda_C-\gamma^2)$"는 일반 결합 흐름의 과도 오버슈트 반례로 거짓 | (1) 명제 2(i)를 정정: $|s_\infty|>s_c$는 **충분조건**이며 일반 결합에서는 과도 오버슈트 때문에 필요조건이 아님을 명시. 순수역량 가족($\cos\phi=0$)에서는 흐름이 $|\theta_S(t)|$에 대해 단조(협조계)이므로 필요충분이고 $|\gamma|>\gamma_c$. (2) 명제 뒤에 "Transient overshoot" 주석 추가, 부록 증명에 충분성·협조계 단조성·$\gamma<0$ 대칭 논증 추가. (3) `coupled_collapse_time`을 고정점 판정이 아니라 시간 격자 최댓값(과도 구간 포함) 기준 첫 통과로 수정(`coupled_s_array` 추가). (4) `g_coupled`를 시간 최댓값 기준으로 바꾸고 감사 반례($\lambda_S=0.745,\lambda_C=0.782,\gamma=0.586,s_c=0.482,g=2.489,\cos\phi=0.593$; $|s_\infty|=0.0845<s_c$, $\max_t|\theta_S|=0.7907$, 첫 통과 $t\approx0.460$)를 회귀 검사로 추가. (5) 단위 테스트 `test_coupled_flow_overshoot_regression` 추가 | `verify_theory` coupled_flow 96검사 PASS(반례 통과, 최대 잔차 1.93e-13); `pytest` 통과; 모든 시뮬레이션 결합 흐름 조건(`a_couple`, `b_couple`)은 순수역량 가족이므로 보고 수치·사건 판정 변화 없음(169조건 재실행에서 측정·이론 필드 동일, 코드 해시로 인한 봉인 해시만 변경) |
| M-03 | `latex/main.tex` 명제 4(iii)·증명 | 비교정태학이 전면 억제 모서리 $d^\star=d_{\rm full}$에서 거짓($V_{\max}=2$에서 $\beta$ 증가 시 $d^\star$ 감소, $\beta=2$에서 $V_{\max}$에 비단조) | 명제 4(iii)을 내부 영역 $d^\star=d_u\le\min\{d_{\rm full},1\}$으로 한정하고, 전면 억제 모서리에서는 방향이 반대($\beta$에 감소, $V_{\max}$에 증가, 공격확률 0)임을 명시. 증명에 내부 미분·공격확률 식·모서리 방향 추가 | `main.tex` 명제 4(iii) 및 부록 증명; 기준값($d^\star=0.4590$, 내부점) 무영향 |

## 2. 경미 결함 (16건)

| ID | 위치 | 수정 내용 | 검증 |
|---|---|---|---|
| m-01 | `main.tex` 초록·서론·명제 2(i) 식 (gc)·결과절, `README.md`/`README.ko.md`, `src/formula_claims.py` | 순수역량 붕괴 조건을 $\gamma>\gamma_c$에서 $\lvert\gamma\rvert>\gamma_c$로 정정(음의 $\gamma$ 포함). `formula_claims` eq:gc 스니펫도 갱신 | `tests/test_tamper.py::test_negative_gamma_pure_capability_collapses` 추가; `check_numbers` 수식 주장 24/24 PASS |
| m-02 | `main.tex` 명제 1(iii) 및 증명 | 이산 걸음 범위를 $\eta\in(0,2/\lambda_S)$에서 $\eta\in(0,1/\lambda_S)$로 정정하고 증명의 수렴 인자 문구 정리($\eta\lambda_S<1$에서 $1-\eta\lambda_S>0$) | `verify_theory` orthogonality 81검사 PASS; `Params.check`의 $\eta<1/\lambda_S$와 일치 |
| m-03 | `main.tex` 명제 3(a)(iii) | 고유근 구간을 $(\eta,1/\eta)$에서 $(0,1/\eta)$로 정정 | 반례($\eta=0.5,k=2,c=0.9\to\hat\lambda_2=0.4$) 단위 테스트 `test_lambda_root_interval_starts_at_zero` 추가; `lambda_root_k` 구현(이미 $(0,1/\eta)$)과 일치 |
| m-04 | `main.tex` 명제 5(iii) 및 증명 | 축약 요구량을 $I-\sum_{i\in S}\ln(1-a_i)$에서 $I+\sum_{i\in S}\ln(1-a_i)$로 정정($\ln(1-a_i)<0$) | `kkt_mix`의 `I0_S = I0 + sum(log(1-a_i))`와 일치; `pytest`·`verify_theory` kkt_mix 69검사 PASS |
| m-05 | `src/theory.py` `p_star`, `src/verify_theory.py` `g_attest`, `tests/test_tamper.py` | $\kappa k_c\ge V$에서 0.0을 반환하던 특례 제거, 항상 $p^\star=V/(V+\kappa k_c)\in(0,1)$ 반환(붕괴 불가 $k_c=$ None만 0). `g_attest`의 잘못된 모서리 단언을 수정하고 $V=0.10$ 모서리(공식 0.1224, $p=0.05$에서 보수 $+1.18>0$)를 명시 검사 | `pytest::test_p_star_corner_kappa_k_ge_V` 추가; `verify_theory` attestation 105검사 PASS; 169조건은 $\kappa k_c/V\le0.717$이라 보고 수치 무영향 |
| m-06 | `knowledge/RESEARCH_INDEX.json` S17 `key_numbers` | `lam_eff = 0.1000 at gamma = 0` → `1.0000` 정정 | `TamLamEff = 1.0000` |
| m-07 | `latex/main.tex`, `latex/tables/tab_thresholds.tex` | 생성 표 `tab_thresholds.tex`를 이론절 끝에 `\input`하여 PDF에 16개 표가 모두 조판되도록 함(표 개수 16과 `\TamNumTabs` 일치) | Tectonic 재빌드 23쪽(표 1개 추가로 1쪽 증가), Overfull/Underfull 0, `check_numbers` PASS(표 16, 매크로 108) |
| m-08 | `README.md`, `README.ko.md` | 잔차 상한 "others ≤ 1e-08"을 실제 최대 비격자 잔차 1.87e-08(`stackelberg_incomplete`)에 맞게 "others ≤ 2e-08"로 정정 | `results/theory_verification.json` 값과 일치 |
| m-09 | `src/make_figures.py`, `figures/fig1_thresholds.png`, `figures/fig4_stackelberg.png` (+ `latex/figures/`) | 그림 1(a) 범례를 `lower right`로 옮겨 임계선·곡선 가림 제거. 그림 4(b) 범례를 축 아래 2열 배치로 옮겨 $d^\star(V_{\max})$ 곡선 가림 제거 | 재생성 후 육안 확인(곡선·임계선·데이터 가림 없음), 두 폴더 그림 동일 |
| m-10 | `tests/test_tamper.py` | 공허 단언 2개를 실제 명제로 대체: `tau_star(P.with_(s_c=2.0)) is None`, 재봉인 한계는 `part_problems(p3, c) == []` 단언으로 L-99 한계를 명시적으로 고정. `dd = th.s_plus = ...` 대입문을 `dd = th.d_det_complete(P)`로 정리 | `pytest` 43 passed |
| m-11 | `main.tex` 부록 명제 3(a)(ii) 증명 | Lambert $W$ 치환의 부호 오류 $u=qW$ → $u=-qW$(그리고 $x=1/q+W$)로 정정. 미분 부호 식 $e^{-\lambda T}(1+\lambda T)-1<0$은 이미 올바른 형태임을 확인 | `lambda_star_time` 및 `check_numbers` 수식 주장 eq:lambert 통과 |
| m-12 | `src/verify_theory.py` `g_coupled` | 시간 최댓값(과도 구간) 검사와 오버슈트 반례 회귀, 비오버슈트 `None` 사례 추가 | coupled_flow 96검사 PASS |
| m-13 | `main.tex` 명제 2 도입부 | "fixed point of the uncoupled-flow gradient dynamics" → "fixed point of the coupled gradient flow $\dot\theta=g-H\theta$" | 문구 정정 |
| m-14 | `main.tex` 명제 4(i)·증명 | $V\le\kappa k_0$이면 $d=0$에서도 공격하지 않아 방어자 손실 0($d=0$)이라는 경우를 명시 | `defender_complete` 구현과 일치 |
| m-15 | `main.tex` 그림 6 캡션, `src/make_figures.py` `fig6` 제목 | 캡션에 포함 범위(변위·비용·생존·공격확률·비보호 트립와이어 노름, 양 환경)와 제외 범위(인증 보수 조건 14개, 보호된 트립와이어 조건 9개)를 명시하고 그림 (b) 제목도 "(attestation, protected tripwire excluded)"로 정정 | 그림 6 재생성, 조건 146개 포함/23개 제외를 결과 JSON에서 확인 |
| m-16 | `latex/refs.bib`, `latex/main.tex` | 인용 키 `huang2024antibody`를 실제 저자·연도에 맞게 `nguyen2026antibody`로 변경(내용·서지 동일, 인용 2곳 갱신) | `verify_bib.py` 실시간 대조 PASS(24/24, arXiv 19·DOI 5), `bib_verification.json` 갱신 |

## 3. 수정 후 재검증 (로컬, 2026-12-19)

| 게이트 | 결과 |
|---|---|
| `python3 src/experiments.py --force` 2회 + `--merge` | 169조건 재실행 2회, 병합 JSON **바이트 동일**; SHA-256 `0f0c7caa7eda1a4563d01525420516d80b9c579142da78ba7eff7e8b0d8dcbb1` (코드 해시 변경으로 이전 값 `ef438f04…`에서 갱신; 측정값·이론값은 동일) |
| `python3 src/experiments.py --check` | `part provenance: PASS (0 problem(s))` |
| `python3 src/verify_theory.py` | 13/13 groups PASS, **1287 checks**; 최대 잔차 4.25e-05(`stackelberg_complete` 조밀 격자), 비격자 최대 1.87e-08 |
| `python3 -m pytest -q tests` | **43 passed** (신규 회귀 테스트 4개 포함) |
| `python3 src/verify_bib.py` (live) | PASS: 24편(arXiv 19·DOI 5), 24/24 1차 기록 일치, 24편 인용 |
| `tectonic -X compile latex/main.tex --keep-logs` | exit 0, **23쪽**, LaTeX Warning/Overfull/Underfull/Undefined 0, BibTeX 경고 0 |
| `python3 src/make_figures.py` | 그림 6종 재생성(그림 1·4 범례 수정, 그림 6 제목 수정) |
| `python3 src/check_numbers.py` | **PASS (0 mismatches)**: 매크로 108/108, 표 16, 수식 주장 24/24, 서지 게이트 PASS, part 출처 0, PDF 23쪽 |
| `python3 src/build_package.py` | ZIP 재빌드, `INCLUDE_TOP`에 `independent_verification_report.md`·`audit_response.md` 포함 |
| `python3 platform/audit_repo.py` | **AUDIT PASS** (전체 스위트 PASS, RESEARCH_INDEX 스키마 OK, docs 검증 OK, 개인정보·절대경로 0건) |

### 교훈 선별 (`TH-Lab/knowledge/LESSONS_LEARNED.md`)

AGENTS.md 규칙 2(2026-12-18 지시)에 따라 공통 적용 가능한 교훈 6건만 `L-110`~`L-115`로 추가하였다: 과도 오버슈트와 고정점 iff(M-02), 조각별 최적해의 비교정태학과 모서리(M-03), 설계 권고의 부호를 명제에서 끌어오기(M-01), 구현의 잘못된 모서리 분기를 그대로 옮긴 검증 그룹과 공허 단언(m-05·m-10), 명제의 정의역·근 구간 서술(m-01~m-04), 생성만 되고 조판되지 않은 표의 개수 집계(m-07). 일회성 항목으로 판단한 것 — Lambert $W$ 치환 부호(m-11, 기존 L-107이 이미 포괄), README 잔차 상한 숫자(m-08), 그림 범례 위치(m-09), 그림 6 캡션 범위(m-15), 서지 키 이름(m-16) — 은 학습 파일에 넣지 않고 해당 파일에서만 고쳤다.

## 4. 남은 일

- 수정본에 대한 제3자(독립 에이전트) 재감사: **미수행**.
- 인간 동료심사: **미수행**.
- 실제 오픈웨이트 LLM 가중치 실험: **미수행**(범위 밖, 모수는 양식화).
- 커밋·푸시·`docs/` 반영: 이번 작업 범위 밖(지시에 따라 수행하지 않음).
