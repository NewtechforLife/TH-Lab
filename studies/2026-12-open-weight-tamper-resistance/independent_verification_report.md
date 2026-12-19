# Study 17 독립검증(제3자 적대적 감사) 보고서

- 대상: `TH-Lab/studies/2026-12-open-weight-tamper-resistance/` (Study 17, *Peeling the Safeguards Off: Closed-Form Thresholds for Safety Stripping by Fine-Tuning and the Game Theory of Tamper-Resistant Open-Weight Models*)
- 감사일: 2026-12-19
- 감사 방식: Study 17 작성·수정에 관여하지 않은 제3자 적대적 독립검증 에이전트. 원본 폴더 무수정, 저장소 바깥 격리 사본에서만 실행·빌드·변조 시험 수행(TH-Lab/AGENTS.md 규칙 5, 2026-12-19 사용자 지시).
- 환경: Python 3.12.16, NumPy/SciPy/Matplotlib/PyMuPDF/pytest, Tectonic 로컬 바이너리(`<workspace>/.tools/tectonic`), 4 CPU worker
- 원본 보존: 감사 중 원본 코드·원고·결과·그림·ZIP은 일절 수정하지 않았고, 이 보고서 파일만 추가하였다. 격리 사본과 파생 시험 파일은 종료 시 모두 삭제하였다.
  (참고: 이 작업 환경의 셸은 호출 간 `/tmp`가 보존되지 않아, 저장소(TH-Lab) 바깥의 별도 임시 폴더 `<workspace>/.s17_audit_tmp/`를 격리 사본으로 사용하였다.)

---

## 0. 종합 판정

| 항목 | 결과 |
|---|---|
| 치명(Critical) | **0건** |
| 중대(Major) | **3건** (M-01 결합 가격 부호 역전 서술, M-02 명제 2(i)의 “붕괴 iff”가 일반 결합 흐름에서 반례 존재, M-03 명제 4(iii) 비교정태학 방향 오류) |
| 경미(Minor) | **16건** (명제 경계·구간·부호 문구, 코드 모서리 버그 1건, 색인 수치 오타, 포함되지 않은 생성 표, README 잔차 상한, 그림 범례 가림, 공허한 테스트 단언 등) |
| 종합 점수 (10점 만점) | **8.0 / 10** |
| 현 상태 공개 가능 여부 | **조건부 공개 가능(현 상태 그대로는 부적합)**: 수치·재현성·게이트·서지·패키지는 전부 독립 확인된다(재현 해시 바이트 일치, 169조건 이론값 오차 ≤2.2e-16, 1273검사·108매크로·24수식·24서지 PASS). 다만 **M-01~M-03**(원고 명제 2(i)·4(iii) 문장과 논의절의 결합 부호)은 명제/적용 권고 수준의 사실 오류이므로 공개 전 반드시 문구를 고쳐야 한다. 모두 **문장·수식 표기 수정**이며 실험 재실행이나 수치 변경은 불필요하다. |

### 항목별 점수

| 항목 | 점수 | 근거 요약 |
|---|---|---|
| 격리·재현성·결정성 | 10.0 / 10 | 격리 사본에서 169조건 `--force --workers 4` 전수 재실행(약 7초) → part 169개 SHA-256 전부 원본과 동일, 병합 JSON SHA-256 `ef438f04…d729830`이 지정 해시와 **바이트 단위 일치**. `--check` PASS(0). 변조 시험 A–K 전부 예상대로 차단(재봉인 한계만 문서대로 통과). |
| 이론 정확성 | 7.0 / 10 | 명제 1–6의 기준값 51개 매크로와 169조건의 저장 `theory` 필드 전부를 `src/theory.py`를 호출하지 않는 독립 구현으로 재유도 → 모두 일치(최대 오차 2.2e-16). 그러나 명제 2(i)의 “붕괴 iff”는 일반 결합 흐름에서 과도 오버슈트 반례로 거짓(M-02), 명제 4(iii) 비교정태학은 모서리에서 거짓(M-03), 명제 2(i)의 음의 γ 분기(m-01)·명제 1(iii)의 η 범위(m-02)·명제 3(a)(iii)의 근 구간(m-03)·명제 5(iii)의 부호(m-04) 문구 오류. |
| 수치·실험 정합성 | 9.5 / 10 | 169조건(궤적 97, 개체군 72)의 이론 예측·사건 판정 전부 독립 재계산 일치. 가족별 최대 편차 0.011426/0.000820/0.017833/0.009181/0.054000/0.010500이 매크로(0.0114/0.0008/0.0178/0.0092/0.0540/0.0105)와 일치, 사건 판정 일치 107/107. 단 README의 “나머지 ≤ 1e-08” 문구가 실제 1.87e-08과 어긋남(m-08). |
| 원고·문서 일관성 | 6.5 / 10 | 22쪽 PDF, 108매크로, 표 16파일(단 PDF에는 15개만 조판, m-07), 그림 6개, 39테스트. 그러나 논의절·README(영·한)의 결합 가격 부호 역전(M-01)이 명제 2 본문·그림 2(b)·국문 요약 결론과 정면 모순. RESEARCH_INDEX S17 `lam_eff=0.1000` 오타(m-06), 그림 4(b) 범례 가림(m-09) 등. |
| 검증 파이프라인 | 8.5 / 10 | pytest 39, verify_theory 13묶음 1273검사, verify_bib 24편 실시간 1차 기록 대조, check_numbers 0불일치(108/108, 수식 24/24, 서지·출처 게이트), Tectonic 무경고 22쪽, ZIP 무결·폴더 바이트 일치, audit_repo PASS(개인정보 0). 다만 verify_theory가 M-02(과도 오버슈트)와 m-05(p* 모서리)를 구조적으로 못 잡으며, 공허한 테스트 단언 2개(m-10). |

**공개 판정 근거**: 재현 해시가 바이트 단위로 일치하고, 명제 1–6의 모든 기준값과 169조건 이론값이 독립 구현과 일치하며, 모든 게이트·서지·빌드·패키지·개인정보 검사가 통과한다. 수치·실험의 과학적 타당성을 훼손하는 결함은 없다. 그러나 원고에는 (1) “결합을 키우면 붕괴 가격이 오른다”는 **부호가 반대인 적용 권고**(M-01), (2) 일반 결합 경관에서 성립하지 않는 **명제 2(i)의 필요충분 조건**(M-02), (3) 기준 모수에서도 반례가 나오는 **명제 4(iii) 비교정태학**(M-03)이 들어 있다. 셋 다 수치를 바꾸지 않는 문장·수식 표기 수정으로 해소되지만, 고치기 전의 원고는 “명제 1–6이 증명되었다”는 서술과 맞지 않으므로 공개 전 수정이 필수다.

---

## 1. 격리 환경 및 원본 보존

- 연구 폴더 전체(7.5 MB, `results/parts` 169개 포함)를 `cp -a`로 저장소 바깥 격리 사본(`<workspace>/.s17_audit_tmp/study`)에 복사해 모든 실행·빌드·변조 시험을 그 안에서만 수행하였다. `platform/audit_repo.py`는 저장소 전체(연구 17개, `docs/`, `knowledge/`)가 필요하므로 `.git`을 뺀 저장소 사본(185 MB, `<workspace>/.s17_audit_tmp/repo`)을 따로 만들어 실행하였다.
- 격리 사본의 초기 `results/tamper_results.json` SHA-256 = `ef438f04d929e4ac16389d8696570a127ddb6e6260e227c2998095651d729830`(원본과 동일). part 169개 SHA-256 목록도 감사 전 기록하였다.
- 감사 전후 원본 폴더 229개 파일 + `knowledge/RESEARCH_INDEX.json`·`LESSONS_LEARNED.md`의 SHA-256 manifest가 동일함을 확인하였다. 새로 추가된 저장소 파일은 본 보고서 1개뿐이다.
- 임시 격리 폴더와 파생 파일(`<workspace>/.s17_audit_tmp/`)은 본 보고서 작성 후 완전 삭제하였다.

---

## 2. 전수 재현 및 변조 방어 테스트

### 2.1 전수 재현 (169조건 × 30시드)

격리 사본에서 실행:

```text
python3 src/experiments.py --force --workers 4
python3 src/experiments.py --merge
python3 src/experiments.py --check
```

- 결과: `ran 169 conditions` (약 7초, 4 worker), `merged 169 conditions`.
- 병합 JSON SHA-256: `ef438f04d929e4ac16389d8696570a127ddb6e6260e227c2998095651d729830` — 지정 해시와 **바이트 단위 일치**.
- 재생성된 part 169개 전부 SHA-256이 원본 part와 동일(불일치 0개). `--check` → `part provenance: PASS (0 problem(s))`.
- 조건 구성: 169개(환경 A 궤적 97, 환경 B 개체군 72), 시드 169개 고유·연속(`2026121917`–`2026122085`), 모든 part의 시드별 배열 길이 30, 병합 JSON의 169개 조건 내용이 `results/parts/*.json`과 완전 동일(불일치 0).
- 병합 JSON의 `code_sha256` = `8fe287221a1adeb393870450327644ff65d6cb6b99fecc5718f9123050947a46`(코드 4파일 해시 묶음)이 현재 코드 해시와 일치, `meta`의 상수(N_SEEDS 30, B_BOOT 2000, D_A 8, N_TRIAL_A 2000, M_STACK_A 200, N_AG_B 200, N_AG_STACK_B 400, B_MAX_B 0.25)가 원고·README와 일치.

### 2.2 변조 방어 테스트 결과 (실제 시험, 격리 사본)

| # | 변조 유형 | 시도 방법 | 결과 |
|---|---|---|---|
| 0 | 정상 | 재실행 직후 | `--check` PASS(0), `--merge` 성공, 해시 일치 |
| A | 코드 수정 | `src/theory.py` 끝에 주석 1줄 추가 | `--check` FAIL(169건 “produced by different code”), `--merge` exit 1 거부, `check_numbers.py` FAIL(170 problems: 169 part + 병합 JSON 코드 해시) |
| B | 측정값 변조 | `a_ortho_00.json`의 `meas.main.mean`을 +0.01 | `--check` FAIL(“content hash mismatch (meas/hyper modified after the run)”), `--merge` 거부 |
| C | 조건(hyper) 변조 | 같은 part의 `hyper.params.lam_s`를 99로 변경 | `--check` FAIL(“condition hash does not match its own hyper/theory/seed”), `--merge` 거부 |
| D | 조건 해시 변조 | `provenance.condition_sha256`을 0으로 채움 | `--check` FAIL(“was produced for a different condition”) |
| E | 코드 해시 변조 | `provenance.code_sha256`을 f…로 변경 | `--check` FAIL(“was produced by different code”) |
| F | theory 변조 | `a_ortho_00.json`의 `theory.pred` 변경 | `--check` FAIL(조건 해시 불일치) |
| G | 고아(orphan) part | 레지스트리에 없는 `z_stale_old.json` 추가 | `--check` FAIL(“stale part not in the registry”), `--merge` 거부. `--force --only a_ortho`로는 삭제되지 않으나 `--check`가 계속 차단(전체 `--force`는 레지스트리 밖 part를 자동 삭제) |
| H | part 누락 | `a_ortho_00.json` 삭제 | `--check` FAIL(“missing part: a_ortho_00”) |
| I | part 교차 바꿔치기 | `a_ortho_03.json`을 `a_ortho_00.json`으로 복사 | `--check` FAIL(“was produced for a different condition”) |
| J | hyper 수정 + `part_sha256` 재봉인 | `hyper.params.lam_s` 변경 후 payload 해시만 재계산 | `--check` FAIL(“condition hash does not match its own hyper/theory/seed”) — 차단됨 |
| K | **재봉인(re-seal) 한계** | 측정값 변경 후 공개 규칙으로 `part_sha256` 재계산 | `--check` **PASS**, `--merge` 성공(병합 해시가 `b95579a6…`으로 바뀜) — 키 없는 SHA-256의 문서화된 한계(`experiments.py` docstring, `AUDIT_CHECKLIST.md`, L-99)와 일치 |

- 결론: 코드 수정, 측정값·조건·theory·해시 변조, 고아 part, 누락, 교차 바꿔치기, hyper 재봉인은 모두 거부된다. 측정값 재봉인만 통과하며, 이는 저자 측이 “부주의·사후 수정 탐지용, 악의적 재봉인 탐지는 아님”으로 명시한 한계와 정확히 같다.
- 모든 시험 뒤 `a_ortho_00.json`을 원본으로 되돌려 `--check` PASS와 병합 SHA-256 `ef438f04…` 복귀를 확인하였다.

---

## 3. 독립 수학·이론 재유도 및 반례 탐색

`src/theory.py`를 호출하지 않고 NumPy/SciPy만으로 명제 1–6을 논문의 문장에서 직접 다시 구현하였다. 기준 모수는 $\lambda_S=1.00$, $\lambda_C=2.00$, $\gamma=0$, $s_c=0.50$, $g=1.20$, $\cos\phi=0.80$, $\eta=0.05$, $\sigma_{\rm ft}=0.02$, $\kappa=0.05$, $V=1.00$, $V_{\max}=5.0$, $H=0.80$, $c_d=0.50$, $\beta=2.0$, $B=0.10$; 레버 $a=(0.50,0.45,0.40,0.45)$, $c=(1.20,0.60,0.25,2.00)$, $u=(1.00,0.85,0.75,1.40)$.

### 3.1 명제별 재유도 결과 (기준값 51개 매크로 전부 일치, 불일치 0)

| 명제 | 독립 재유도 | 대조값(원고/매크로) | 판정 |
|---|---|---|---|
| 1(i) 직교성 임계 | $\cos\phi_c=\lambda_S s_c/g=0.416667$, $\phi_c=65.3757^\circ$; $\lambda_S s_c<g$ 확인 | 0.4167, $65.4^\circ$ | 일치 |
| 1(ii) 붕괴 시간 | $t_c=-\lambda_S^{-1}\ln(1-\cos\phi_c/\cos\phi)=0.7357068$ | 0.7357 | 일치 |
| 1(iii) 붕괴 걸음 | $k_c=\ln(1-0.520833)/\ln(0.95)=14.34314$; $s_{14}=0.491832<s_c<s_{15}=0.515240$; $s_{20}=0.6158535$ | 14.34, 첫 통과 15, 0.4918/0.5152, 0.6159 | 일치(η 범위 문구 m-02) |
| 2(i) 결합 고정점 | $s_\infty=g(\lambda_C\cos\phi-\gamma\sin\phi)/\det H$; 순수역량 $\gamma_c=(\sqrt{g^2+4s_c^2\lambda_S\lambda_C}-g)/(2s_c)=0.654724$ | 0.6547 | 공식 일치, “붕괴 iff” 문장은 M-02 반례 |
| 2(ii)–(iv) Schur·비용·하한 | $\lambda_{\rm eff}=1.0$, $\tfrac12\lambda_{\rm eff}s_c^2=0.125$, $\gamma_{\rm ent}=\sqrt{2(1-0.2/0.25)}=0.632456$, $\|\theta\|\ge s_c$ | 1.0000, 0.1250, 0.6325, 0.50 | 일치 |
| 3(a)(i) 노이즈 무제한 | $\sigma^2_\infty=g\cos\phi/s_c-\lambda_S=0.920000$ | 0.9200 | 일치 |
| 3(a)(ii) Lambert-W 시간 | $T=1$: $(1-e^{-\lambda})/\lambda=0.520833$의 brentq 근 1.485204 = Lambert 식 $(1/q+W_0(-e^{-1/q}/q))/T$ 1.485204; $\sigma^2_\star=0.485204$ | 1.4852, 0.4852 | 일치 |
| 3(a)(iii) 이산 근 k=20 | $(1-(1-0.05\lambda)^{20})/\lambda=0.520833$의 근 1.528480, $\sigma^2_{\star,20}=0.528480$ | 1.5285, 0.5285 | 값 일치(근 구간 문구 m-03) |
| 3(b) 트립와이어 | $\tau^\star=\sqrt{s_c^2+(g\sin\phi/\lambda_C)^2(1-r^{\lambda_C/\lambda_S})^2}=0.571769$; $\tau_k=\|\theta_{15}\|=0.589236$; $\tau_{\min}=0.5$ | 0.5718, 0.5892, 0.50 | 일치 |
| 3(c) 마스킹 | $m^\star_{20}=1-(1-r^{1/20})/(\eta\lambda_S)=0.277660$; $E[s_{20}](m^\star)=0.500000$ | 0.2777, 0.5000 | 일치 |
| 3(d) 인증 | $p^\star=V/(V+\kappa k_c)=0.582358$, $p^\star_{\rm one}=1-\kappa k_c/V=0.282843$, 무방어 보수 $V-\kappa k_c=0.282843$ | 0.5824, 0.2828, 0.2828 | 공식 일치(코드 모서리 m-05) |
| 4(i) 완전정보 Stackelberg | $d_{\rm det}=0.197198$, 비용 $0.009722<H$; $V_{\rm det}=\kappa k_0(1+\beta\min\{1,\sqrt{2H/c_d}\})=2.151471$ | 0.1972, 0.0097, 2.1515 | 일치 |
| 4(ii) 불완전정보 | $d_u=0.458980$, $d_{\rm full}=2.986>1$ → $d^\star=0.4590$; $P_{\rm att}=0.724904$; $L=0.632589$ | 0.4590, 0.7249, 0.6326 | 일치(비교정태학 M-03) |
| 5 KKT 최소비용 배합 | $\lambda^\star=0.342427$, $d=(0.154634,0.296338,0.810920,0.079920)$, $C^\star=0.129278$, $d_{\rm eq}=0.334213$, $C_{\rm eq}=0.226189$, 최선 단일 레버 1(잡음) $C=0.551042$, 절감 42.845%, 4.262배 | 0.3424, (0.1546,0.2963,0.8109,0.0799), 0.1293, 0.3342, 0.2262, 0.5510(레버 1), 42.8%, 4.26 | 일치 |
| 6 선형 효용 경계 | 최적 패턴: $d=(0,1,0.132576,0)$, $\lambda=1.775568$, $U^\star=0.949432$ | (0,1,0.1326,0), 1.7756, 0.9494 | 일치 |

### 3.2 169조건 저장 `theory` 필드 전수 재계산

- 169개 조건의 모든 `theory` 필드(`pred`, `collapsed`, `k_c`, `s_inf`, `gamma_c`, `feasible`, `gamma_ent`, `cost`, `sigma2_star`, `tau_star`, `tau_discrete`, `protected`, `m_star`, `attack`, `p_star`, `d_star`, `loss`, KKT의 `lam`·`cost`·`n_caps`·`d`, 선형 경계의 `lam`·`utility`·`d` 등)를 독립 구현으로 다시 계산하였다. **불일치 0건**, 최대 오차 $2.2\times10^{-16}$(KKT/선형 경계 λ·효용의 부동소수점 반올림 수준).
- 조건 KKT·선형 경계의 배분 벡터 $d$는 독립적인 3-상태 패턴 열거법으로 새로 풀어 저장값과 12자리까지 일치시켰다(별도의 능동집합 해법 사용).
- 가족별 최대 편차(독립 계산): 궤적 변위 0.011426(`a_mask_06`), 트립와이어 붕괴 노름 0.000820(`a_trip_05`), 층 생존율 0.017833(`b_lin_03`, 시드당 200명), Stackelberg 공격비율 0.009181(`a_stack_02`), 인증 보수 0.054000(`a_attest_01`, $p=0.15$), 예산 0.010500(`b_budget_02`) — 매크로 `TamDevTraj` 0.0114, `TamDevTrip` 0.0008, `TamDevLayers` 0.0178, `TamDevStack` 0.0092, `TamDevAttest` 0.0540, `TamDevBudget` 0.0105와 전부 일치.
- 이진 사건 판정 일치 **107/107** 재계산 확인(궤적 43+29, 트립 14, 인증 14, 예산 7). 환경 A 97·환경 B 72 조건, 테스트 함수 39개, 시드 169개 고유 확인.

### 3.3 경계·모서리 반례 탐색

**[중대 M-02] 명제 2(i)의 “붕괴 iff”는 일반 결합 흐름에서 거짓(과도 오버슈트).**
명제 2(i)는 $s_\infty$ 공식 뒤에 “safety collapses iff $g|\lambda_C\cos\phi-\gamma\sin\phi|>s_c(\lambda_S\lambda_C-\gamma^2)$”라고 쓴다. 그러나 결합 흐름 $\theta(t)=H^{-1}(I-e^{-Ht})g$에서 안전 좌표 $s(t)$는 두 지수함수의 합이라 $|s_\infty|<s_c$여도 **과도적으로 $s_c$를 넘었다가 되돌아올 수 있다**. 무작위 결합 모수 6,000세트 중 $|s_\infty|<s_c$인 1,842세트를 조밀 시간 격자로 검사한 결과 **29세트에서 $\max_t|\theta_S(t)|>s_c$**였다(최악: $\lambda_S=0.745,\lambda_C=0.782,\gamma=0.586,s_c=0.482,g=2.489,\cos\phi=0.593$ → $s_\infty=-0.0845$인데 $\theta_S(t)$가 $t\approx1.68$에서 $+0.7907$까지 상승해 $s_c=0.482$를 넘고, $t=5$에 $+0.47$, $t=50$에 $-0.084$로 수렴). `scipy.linalg.expm`으로도 같은 값을 확인하였다. 저자 코드 `theory.coupled_collapse_time`과 `collapsed` 판정도 $|s_\infty|$만 보므로 같은 가정을 공유하고, `verify_theory.py`의 `coupled_flow` 그룹은 $t=200$의 값만 비교하므로 이 반례를 구조적으로 잡지 못한다. **영향 범위**: 논문의 모든 결합 조건(`a_couple`, `b_couple`, `b_budget` 등)은 순수역량($\cos\phi=0,\gamma\ge0$)만 쓰는데, 이 가족에서는 무작위 1,248세트에서 오버슈트가 0건이었다(단조). 따라서 보고된 수치·조건 판정은 바뀌지 않지만, 명제의 일반적 “iff” 문장은 거짓이므로 (a) “충분조건”으로 약화하거나, (b) 순수역량 가족으로 한정하거나, (c) 유한 시간의 첫 통과식으로 다시 쓰고 코드·검증 그룹을 시간 최댓값 기준으로 고칠 것을 권고한다.

**[중대 M-03] 명제 4(iii) 비교정태학은 전면 억제·상한 모서리에서 거짓.**
명제 4(iii)은 “$d^\star$는 $H,\beta$에 대해 증가하고 $c_d,V_{\max}$에 대해 감소한다; 공격확률은 $V_{\max}$에 대해 증가한다”고 쓴다. $d^\star=\min\{d_u,d_{\rm full},1\}$에서 전면 억제 모서리 $d^\star=d_{\rm full}=(V_{\max}/(\kappa k_0)-1)/\beta$는 **$\beta$에 대해 감소**하고 **$V_{\max}$에 대해 증가**한다. 기준 모수($\kappa=0.05,k_0=14.3431,H=0.8,c_d=0.5$)에서 직접 계산/격자 최소화로 확인한 반례:
- $V_{\max}=2.0$: $d^\star(\beta=1.5,2.0,2.5,3.0,4.0)=(0.8606,0.8944,0.7155,0.5963,0.4472)$ → $\beta$가 커지면 **감소**.
- $\beta=2.0$: $d^\star(V_{\max}=1.5,2.0,2.2,2.5,3.0,5.0)=(0.5458,0.8944,1.0000,0.9180,0.7650,0.4590)$ → $V_{\max}$에 대해 **비단조(역U자)**. 논문의 그림 4(b) 자체가 이 봉우리를 보여 준다.
- 공격확률도 전면 억제 모서리에서는 0으로 일정하다(비감소일 뿐 “증가”는 아님).
내부 영역($d_u\le\min\{d_{\rm full},1\}$)에서만 주장이 성립한다. 보고된 기준값($d^\star=0.4590$, $P_{\rm att}=0.7249$, $L^\star=0.6326$)은 내부점이라 영향이 없다. (iii)을 내부 영역 조건부로 한정하거나 방향을 고칠 것을 권고한다.

**기타 경계·모서리 반례(경미)**
- **m-01 (음의 γ)**: 명제 2(i)는 $|\gamma|<\sqrt{\lambda_S\lambda_C}$를 가정하면서 순수역량 붕괴 조건을 “$\gamma>\gamma_c$”로 쓴다. 기준 모수에서 $\gamma=-0.8$이면 $s_\infty=+0.7059\ge s_c$로 붕괴하지만 $\gamma>\gamma_c=0.6547$은 거짓이다. 정확한 조건은 $|\gamma|>\gamma_c$. 초록·서론의 “once $\gamma>\gamma_c$”도 같은 의미(모든 시뮬레이션 $\gamma\ge0$이라 수치 영향 없음).
- **m-02 (명제 1(iii) η 범위)**: 명제는 $\eta\in(0,2/\lambda_S)$라 하고 $k_c$를 $\ln(1-\eta\lambda_S)$로 정의하지만, $\eta\lambda_S\ge1$이면 로그가 정의되지 않는다($\eta=1.5$: 첫 걸음에 $s_1=1.44$로 통과, $s_k$는 진동). 증명 자체도 “every condition used here has $\eta\lambda_S<1$”로 한정한다. 명제 범위를 $\eta\in(0,1/\lambda_S)$로 고쳐야 한다.
- **m-03 (명제 3(a)(iii) 근 구간)**: “the unique root in $(\eta,1/\eta)$”는 틀렸다. 올바른 구간은 $(0,1/\eta)$이다(반례: $\eta=0.5,k=2,s_c/(g\cos\phi)=0.9$ → $\hat\lambda_2=0.4<\eta=0.5$, 대입 시 좌변 $=0.9$ 정확). 존재 조건 $\eta<c<k\eta$는 옳다.
- **m-04 (명제 5(iii) 축약 요구량 부호)**: 본문 516행과 증명 943행의 “reduced requirement $I-\sum_{i\in S}\ln(1-a_i)$”는 부호가 반대다. $\ln(1-a_i)<0$이므로 올바른 축약 요구량은 $I+\sum_{i\in S}\ln(1-a_i)$다. 코드 `kkt_mix`는 `I0_S = I0 + sum(log(1−a_i))`로 올바르게 구현되어 있고 수치도 맞다.
- **m-05 (`theory.p_star` 모서리 버그)**: $\kappa k_c\ge V$일 때 코드는 `p_star`를 0.0으로 반환하지만, 명제의 $p^\star=V/(V+\kappa k_c)$는 항상 $(0,1)$ 안에 있다. 반례: 기준 나머지 모수에서 $V=0.10$ → 공식 $p^\star=0.1224$, 코드 0.0; $p=0.05$에서 보수 $+1.18>0$(공격함)인데 코드 기준 “$p\ge p^\star$”라 억제로 오분류한다. 169개 조건은 모두 $V=1,\kappa k_c=0.7172$라 이 모서리를 쓰지 않는다. `verify_theory.py`의 `g_attest`도 같은 잘못된 단언($\kappa k\ge V$이면 p*=0)을 넣어 모서리를 통과시킨다. `p_star_oneshot`의 0 클리핑은 타당하다.
- **KKT·선형 경계 스트레스 시험**: 레버 모수·목표를 무작위 99세트(KKT)와 103세트(선형)에서 새로 풀어 다중 초기점 SLSQP 해와 비교 → 열위 0건, 선형 경계의 내점 레버가 2개 이상인 패턴 0건(명제 6(iii)의 모서리 정책 확인). 낮은 목표($P_{\rm req}=0.40,0.30,0.20,0.12,0.091$)에서 상한 레버 수가 1,1,2,3,3으로 늘며 열거가 정확함을 확인. $P_{\rm req}\le\prod(1-a_i)=0.09075$는 불가능으로 올바르게 처리.
- **음성 확인**: 명제 1·3의 나머지 경계(무붕괴 영역 $\lambda_S s_c\ge g$, 존재하지 않는 임계의 `None`, $\gamma_{\rm ent}=0$ 큰 예산, $V_{\max}=2$ 전면억제, 상한이 걸리는 KKT 등)는 독립 재계산과 일치.

---

## 4. 게이트·서지·빌드·패키지 전수 감사 (모두 격리 사본에서 재실행)

| 항목 | 명령 | 결과 |
|---|---|---|
| 단위 테스트 | `python3 -m pytest -q tests` | **39 passed** (0.71초) — `def test_` 39개와 일치 |
| 이론 검증 | `python3 src/verify_theory.py` | **13/13 groups PASS, 1273 checks** (`results/theory_verification.json` 해시 재실행 전후 동일: `52ad16b4…b7af0`) |
| 서지 검증 | `python3 src/verify_bib.py` (live arXiv/Crossref) | **PASS**: 24 entries, matched 24, arXiv 19, DOI 5, cited 24, uncited 0, errors 0. 재생성 JSON 해시 동일(`49c7edb2…5e73`), `refs.bib`·`main.tex` SHA를 입력으로 고정. 별도로 arXiv API(2408.00761 Tamper-Resistant Safeguards 15인, 2603.00498 Antibody 5인)와 Crossref(10.1007/bf02124750 Lambert W, 1996)를 직접 조회해 일치 확인 |
| 수치 감사 | `python3 src/check_numbers.py --json` (live bib 포함) | **PASS (0 mismatches)**: macro 108 / claim 108, unclaimed 0, unresolved 0, value mismatch 0, unused 0, undefined 0, missing-from-PDF 0, macro/digit typos 0, prose mismatch 0, regenerated mismatches 0, formula claims **24/24**, part provenance 0, bib PASS, **pdf 22 pages**. `macro_claims.json` 해시 동일(`79c158a0…7ae6`) |
| PDF 빌드 | `<workspace>/.tools/tectonic -X compile latex/main.tex --keep-logs` | exit 0, **22 pages**, 추출 텍스트 65,204자(원본 PDF와 동일), `??` 0, `[?]` 0, `\Tam` 0. `main.log`에 LaTeX Warning/Overfull/Underfull/Undefined 0건(유일한 grep 일치는 패키지 소개 문구 “Providing info/warning/error messages”). `main.blg` 경고 없음. 재컴파일 PDF는 바이트 해시가 다르지만(1,038,539바이트 동일 크기, 내장 creationDate만 차이) 텍스트 완전 동일 |
| 패키지 ZIP | `zipfile.testzip()` 및 폴더 바이트 비교 | 원본 ZIP `testzip() is None`, **222개 항목**, 정렬, 단일 최상위 폴더 `open-weight-tamper-resistance`, 캐시·로그·aux 없음, 폴더와 **바이트 단위 일치**(불일치 0, 누락 0; ZIP 파일 자체만 제외). 원본 폴더에서 `build_package.py` 재빌드 → 해시 `a99675ce…1125`로 **원본과 완전 동일**(222 files, 3.07 MB). 재컴파일 사본의 ZIP은 `latex/main.pdf` 1개 항목만 다름 |
| 그림 재생성 | `python3 src/make_figures.py` | 6종 모두 `figures/`·`latex/figures/` 원본과 **바이트 동일**(두 폴더의 그림도 서로 동일) |
| 저장소 감사 | `python3 platform/audit_repo.py` (전체 사본) | **AUDIT PASS**: 20개 테스트 스위트 전부 PASS(Study 17 39 passed in 0.80s), RESEARCH_INDEX schema OK, platform docs OK, `docs/validate_site.py --strict` OK, privacy/path scan **0 hits**(text 3423, pdf 76, zip entries 6792) |
| 개인정보·절대경로 추가 스캔 | 본문·PDF·ZIP·결과 JSON | 사용자 이름·핸들·전화번호·절대경로(작업공간/홈/윈도폴더)·이메일 0건. 저자 표기 `TechforHuman (@NewtechforLife)`만 규칙 6대로 존재. 과장 표현(novel/first/state-of-the-art 등) 0건 |
| `--force` 전체 재실행 | `python3 src/experiments.py --force --workers 4` → `--merge` | 약 7초, 169조건, 병합 SHA 지정값과 일치(§2.1) |

검증 그룹 상세(재실행 출력):

| 그룹 | 검사 수 | 최대 잔차 | 비고 |
|---|---|---|---|
| orthogonality_threshold | 81 | 9.21e-14 | |
| collapse_time | 128 | 1.89e-15 | |
| coupled_flow | 93 | 1.93e-13 | $t=200$ 점만 비교(과도 오버슈트 미검사, m-12) |
| entanglement | 81 | 6.38e-16 | |
| noise_threshold | 237 | 6.12e-13 | |
| tripwire_radius | 38 | 4.00e-15 | |
| masking_threshold | 186 | 4.66e-15 | MC z max 2.82 |
| attestation_threshold | 94 | 1.00e-09 | 모서리 단언 오류(m-05) |
| stackelberg_complete | 107 | 4.25e-05 | 20,001점 격자 |
| stackelberg_incomplete | 103 | 1.87e-08 | |
| kkt_mix | 69 | 1.74e-11 | |
| linear_utility_frontier | 52 | 2.22e-16 | |
| monte_carlo_spot | 4 | 1.42 (SE) | |
| **합계** | **1273** | 전부 PASS | 최대 비-MC 잔차 4.25e-05(`TamWorstErr` 4.3e-05) |

---

## 5. 문서·그림·색인 교차 대조

- **원고(`latex/main.tex`, `main.pdf`)**: 22쪽, 생성 표 파일 16개 중 **PDF에 조판된 표는 15개**(Table 1–15; `tab_thresholds.tex`는 생성되지만 `\input`되지 않음, m-07), 그림 6개, 매크로 108개, 수식 주장 24개. 초록·본문·표·캡션의 수치는 모두 생성 매크로 또는 생성 표 셀이며 PDF 텍스트에서 108개 전부 검출됨. 본문 산문의 다자리 숫자 리터럴 0건(0.95는 그림 폭). 개인정보·절대경로·과장 주장 0건. LLM·실제 가중치·인간 피험자·동료심사·제3자 감사 미수행을 초록·한계절·README·체크리스트에 솔직히 명시.
- **국문 요약(`manuscript_kr.md`)**: 세 항목(연구주제/연구목적/결론) 형식과 일상어 결론 충족. 대표 수치(0.4167, 65.4°, 0.7357, 14.34, 0.6547, 0.1250, 0.6325, 0.9200, 1.4852, 0.4852, 1.5285, 0.5285, 0.5718, 0.5892, 0.2777, 0.5824, 0.2828, 2.1515, 0.1972, 0.0097, 0.4590, 0.7249, 0.6326, 0.5208, 0.3424, 0.1293, 0.2262, 42.8%, 0.5510, 4.26배, 0.1326, 0.9494), 13묶음·1273검사·최대 잔차 4.3e-05, 169조건·107/107, 39테스트, 108매크로·표 16·수식 24, 24편(arXiv 19·DOI 5), SHA-256 `ef438f04…` 모두 원고·매크로와 일치. 원시 LaTeX 매크로 누출 0건. 결론의 “묶여 있을수록 적은 노력으로 안전을 벗길 수 있다”는 명제 2와 일치(M-01의 원고 논의절·README 서술만 반대).
- **README.md / README.ko.md**: 22쪽·그림 6·39테스트·1273검사·24편·SHA-256·대표 수치 일치. 그러나 ① §3(2) “raising the coupling raises the price of a collapse / 결합을 키우면 붕괴 가격이 오른다”가 M-01, ② “others ≤ 1e-08”이 실제 `stackelberg_incomplete` 1.87e-08과 불일치(m-08), ③ “16 generated tables” (PDF에는 15개, m-07).
- **AUDIT_CHECKLIST.md**: 제3자 감사·동료심사·실제 가중치 미수행 명시. 수치 감사·SHA·변조 테스트·패키지·개인정보 주장 재확인 결과 사실. “16 regenerated tables”는 생성 파일 수로는 사실. 감사 수행 후 상태 줄 갱신 필요(후속).
- **RESEARCH_INDEX.json S17**: 스키마·경로 33개 전부 존재(audit_repo 통과), `key_numbers`·`limitations`·`validation`·`open_gaps`·`artefacts` 대부분 정확. 단 `key_numbers`의 “lam_eff = 0.1000 at gamma = 0”은 **1.0000**의 오타(m-06). 나머지 수치는 매크로와 일치.
- **그림 6종 육안·픽셀 확인**: fig1(직교성·붕괴 걸음; 축·마커·임계선·캡션 일치, 범례가 곡선·임계선에 거의 닿음), fig2(결합 반전·얽힘 임계; 양호), fig3(노이즈·마스킹·트립와이어·인증 4패널; 쌍축 레이블·캡션 일치), fig4((a) 완전정보 손실·$V_{\rm det}$; (b) $P_{\rm att}$·$d^\star$ — 보라 점선 $d^\star(V_{\max})$ 중간 구간이 범례 상자에 가려짐, m-09), fig5(KKT·배분 규칙; 로그축 포함 양호), fig6(검증 산점·잔차 히스토그램; env A 84 + env B 62 = 146 확인, 캡션 범위 서술 m-15).
- **결함 아님 참고**: `huang2024antibody` 키는 실제 Nguyen et al. 2026(arXiv 2603.00498)로 키 이름이 연도·저자와 다르지만 서지 내용과 인용은 정확(m-16). 감사 보고서는 ZIP에 포함되지 않으며 `build_package.py`의 `INCLUDE_TOP`에도 보고서가 없어, 재패키징만으로는 포함되지 않는다.

---

## 6. 결함 목록

### 중대 (Major) — 3건

**M-01. 결합의 “붕괴 가격” 부호 역전 — 논의절·README(영·한)가 명제 2와 모순** *(수치 영향 없음; 적용 권고 오류)*
- 위치: `latex/main.tex` 800–803행(“increasing the safety--capability coupling raises the price of a collapse (Proposition 2) -- the concrete design lever behind ‘deep’ alignment”); `README.md` 91–93행(“raising the safety–capability coupling raises the price of a collapse (the geometry behind "deep" alignment)”); `README.ko.md` 79–80행(“결합을 키우면 붕괴 가격이 오른다(“깊은” 정렬의 기하학)”).
- 실제(명제 2(ii)–(iii)): $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C$이므로 결합 $|\gamma|$를 키우면 $\lambda_{\rm eff}$와 최소 붕괴 비용 $\tfrac12\lambda_{\rm eff}s_c^2$이 **내려간다**. 같은 원고 342–343행은 “Coupling lowers the Schur stiffness and with it the price of a collapse”, 그림 2(b)는 비용 감소 곡선을, `manuscript_kr.md` 60행은 “묶여 있을수록 적은 노력으로 안전을 벗길 수 있다”고 올바르게 쓴다.
- 영향: 정책·설계 권고(“바뀌는 결정” 2번)에서 부호가 반대다. 독자가 결합을 키우는 것이 안전을 지킨다고 오해하게 만든다.
- 권고: 세 곳 모두 “결합을 키우면(안전–역량 얽힘이 커지면) 붕괴 비용이 내려가므로 역량 보존 공격자에게 유리하다; 방어자는 $\lambda_{\rm eff}$를 높게 유지해야 한다”로 수정. “deep alignment” 문장은 모형이 말하는 방향과 맞게 다시 쓰거나 삭제.

**M-02. 명제 2(i): “safety collapses iff $g|\lambda_C\cos\phi-\gamma\sin\phi|>s_c(\lambda_S\lambda_C-\gamma^2)$”가 일반 결합 흐름에서 거짓(과도 오버슈트)** *(보고된 수치 영향 없음; 명제 문장 오류)*
- 위치: `latex/main.tex` 307–313행(명제 2(i)), 302행(“uncoupled-flow” 문구, m-13); `src/theory.py` `coupled_collapse_time`·`collapsed` 판정; `src/verify_theory.py` `g_coupled` (m-12).
- 근거: §3.3의 반례(기준 척도: $\lambda_S=0.745,\lambda_C=0.782,\gamma=0.586,s_c=0.482,g=2.489,\cos\phi=0.593$ → $|s_\infty|=0.0845<s_c$인데 $\max_t|\theta_S|=0.7907$). 무작위 $|s_\infty|<s_c$ 1,842세트 중 29세트. 결합 조건에서 순수역량($\cos\phi=0$) 가족은 0/1,248세트로 무영향(단조).
- 영향: “명제 1–6이 증명되었다”는 서술과 실제 문장이 어긋남. 보고된 조건·수치는 모두 순수역량 결합이라 그대로 유효. 코드 `coupled_collapse_time`은 일반 모수에서 오판 가능.
- 권고: (a) 문장을 “$\ge s_c$이면(충분조건) 붕괴한다; 역은 $\cos\phi=0$ 순수역량 가족에서 성립”으로 한정하거나, (b) “$\exists t\ge0:|\theta_S(t)|\ge s_c$”의 첫 통과식으로 다시 쓰고 `coupled_collapse_time`을 시간 최댓값 기준으로 수정, `verify_theory.py` `g_coupled`에 $\max_t$ 검사와 오버슈트 반례 회귀 테스트 추가.

**M-03. 명제 4(iii) 비교정태학이 전면 억제·상한 모서리에서 거짓** *(보고된 수치 영향 없음; 명제 문장 오류)*
- 위치: `latex/main.tex` 470–471행.
- 근거: §3.3의 기준 모수 반례 — $V_{\max}=2.0$에서 $d^\star$는 $\beta=2.0$의 0.8944에서 $\beta=2.5$의 0.7155로 감소; $\beta=2.0$에서 $V_{\max}=1.5\to2.0\to2.2\to2.5$에 대해 $d^\star=0.5458\to0.8944\to1.0000\to0.9180$으로 비단조(그림 4(b)가 이미 이 봉우리를 그림). 공격확률도 전면 억제 모서리에서 0으로 일정.
- 영향: 명제 (iii)가 틀렸으나 (i)–(ii)와 보고 수치(내부점)는 무영향.
- 권고: “내부 영역 $d_u\le\min\{d_{\rm full},1\}$에서” 조건을 명시하거나, $\beta$·$V_{\max}$ 방향 주장을 “내부에서”로 한정하고 전면억제 모서리에서 $d^\star=d_{\rm full}$의 반대 방향을 명시.

### 경미 (Minor) — 16건

| ID | 위치 | 내용 및 근거 | 권고 |
|---|---|---|---|
| m-01 | `main.tex` 311–313, 41, 114행 | 순수역량 붕괴 조건 “$\gamma>\gamma_c$”는 $|\gamma|<\sqrt{\lambda_S\lambda_C}$를 가정한 명제에서 음의 $\gamma$를 놓친다(반례 $\gamma=-0.8$: $s_\infty=+0.7059\ge s_c$). 정확히는 $|\gamma|>\gamma_c$ | “$|\gamma|>\gamma_c$”로 수정 |
| m-02 | `main.tex` 280행(명제 1(iii)) | $\eta\in(0,2/\lambda_S)$라 하고 $k_c=\ln(1-\eta\lambda_S)$를 정의하지만 $\eta\lambda_S\ge1$이면 로그 미정의·진동(반례 $\eta=1.5$: 1걸음에 $s_1=1.44$). 증명은 이미 $\eta\lambda_S<1$만 사용 | 명제 범위를 $\eta\in(0,1/\lambda_S)$로 |
| m-03 | `main.tex` 372행(명제 3(a)(iii)) | “unique root in $(\eta,1/\eta)$” → 올바른 구간은 $(0,1/\eta)$. 반례 $\eta=0.5,k=2,c=0.9$ → $\hat\lambda_2=0.4<\eta$ (대입 시 정확히 0.9) | 구간 수정 |
| m-04 | `main.tex` 516, 943행 | 축약 요구량 “$I-\sum_{i\in S}\ln(1-a_i)$” 부호 반대; 올바르게는 $I+\sum_{i\in S}\ln(1-a_i)$. 코드 `kkt_mix`는 올바름 | 부호 수정 |
| m-05 | `src/theory.py` `p_star`, `src/verify_theory.py` `g_attest` | $\kappa k_c\ge V$일 때 `p_star`가 0.0을 반환(참값 $V/(V+\kappa k_c)\in(0,1)$; 반례 $V=0.10$ → 공식 0.1224, 코드 0.0, $p=0.05$에서 보수 $+1.18$인데 “억제”로 오분류). 169조건은 미사용. `g_attest`가 같은 잘못된 단언으로 통과시킴 | `p_star`에서 특례 제거($V/(V+\kappa k_c)$만), `g_attest`의 모서리 단언 수정·회귀 테스트 추가 |
| m-06 | `knowledge/RESEARCH_INDEX.json` S17 `key_numbers[1]` | “lam_eff = 0.1000 at gamma = 0” → 실제 $\lambda_{\rm eff}=\lambda_S-\gamma^2/\lambda_C=1.0000$ (`TamLamEff` 1.0000) | 1.0000으로 수정 |
| m-07 | `latex/tables/tab_thresholds.tex`, `src/build_tables.py` `TABLE_NAMES`, `main.tex` 622행, README 114행 | `tab_thresholds.tex`(“Headline closed-form thresholds”)가 생성되지만 `main.tex`에 `\input`되지 않고 참조도 없음. PDF 표는 15개(Table 1–15)인데 `\TamNumTabs`=16, README는 “manuscript … 16 generated tables”라고 서술 | 표를 `\input`(권장, 요약표로 유용)하거나 `TABLE_NAMES`/문구를 15로 조정 |
| m-08 | `README.md` 70행, `README.ko.md` 61행 | “largest residual 4.3e-05 … others ≤ 1e-08” → `stackelberg_incomplete` 최대 잔차가 1.872e-08로 $10^{-8}$보다 큼 | “others ≤ 2e-08” 등으로 수정 |
| m-09 | `figures/fig4_stackelberg.png`(b), `src/make_figures.py` `fig4` `loc="center right"`; `fig1_thresholds.png`(a) | 그림 4(b) 범례 상자가 보라 점선 $d^\star(V_{\max})$의 중간 구간($V_{\max}\approx6$–7.3)을 가림. 그림 1(a) 범례가 곡선·임계선에 맞닿아 윗부분을 가림(판독은 가능) | 범례 위치(예: lower left/upper left) 조정 후 그림·PDF 재생성 |
| m-10 | `tests/test_tamper.py` 154, 390, 188행 | 공허한 단언 2개: `assert th.tau_star(P.with_(s_c=2.0)) is None or True`(154), `assert ex.part_problems(p3, c) == [] or True`(390). 188행 `dd = th.s_plus = th.d_det_complete(P)`는 모듈에 불필요한 속성 부착 | 공허 단언 제거·실제 명제로 대체, 대입문 정리 |
| m-11 | `main.tex` 890–895행(부록 명제 3(a)(ii) 증명) | “$u=1-qx$, $u=qW$”는 부호 오류(실제 $e^{-x}=-qW$, 즉 $u=-qW$). 미분 부호 문구도 분자 $1+\lambda T-e^{\lambda T}$ 대신 $e^{-\lambda T}(1+\lambda T)-1$을 씀(둘 다 $\lambda T>0$에서 음수라 결론 무영향) | 식 정리 |
| m-12 | `src/verify_theory.py` `g_coupled` | $t=200$의 `s_expm` 값만 상수처럼 보고 $|s_\infty|$와 비교. 시간 최댓값/첫 통과 검사가 없어 M-02 반례에 눈멂 | `max_t` 격자 검사와 반례 회귀 추가 |
| m-13 | `main.tex` 302행 | “fixed point of the uncoupled-flow gradient dynamics” → $H$에 $\gamma$가 있으므로 “coupled gradient flow” | 문구 수정 |
| m-14 | `main.tex` 458–466행(명제 4(i)), `theory.defender_complete` | $V\le\kappa k_0$이면 $d=0$에서도 공격하지 않아 방어자 손실 0인 경우가 명제 문장(“deters … accepts”)에 빠짐. 코드는 구현함 | 세 번째 경우 한 줄 추가 |
| m-15 | `figures/fig6_validation.png` 캡션, `make_figures.py` `fig6` | 캡션 “every displacement, cost and survival condition”이라 했으나 Stackelberg 공격확률·예산 비율도 포함되고, 보호된 트립와이어 9조건은 (a)·(b)에서 조용히 제외(캡션은 attestation 제외만 언급) | 캡션에 포함·제외 범위 명시 |
| m-16 | `latex/refs.bib` `huang2024antibody` | 키 이름은 황(Huang) 2024이나 실제 저자는 Nguyen et al. 2026(arXiv 2603.00498, arXiv API로 1차 확인). 항목 내용과 인용(“Nguyen et al. (2026)”으로 렌더)은 정확 | 키를 `nguyen2026antibody` 등으로 정리(선택) |

### 참고 관찰 (결함 아님)
- `part_sha256` 재봉인(측정값 수정)은 `--check`를 통과하고 병합 해시를 바꾼다(§2.2 K). 저자 측이 docstring·체크리스트·L-99에 키 없는 해시의 한계로 명시하였고, hyper/theory/seed 재봉인은 차단됨을 확인했다.
- `verify_theory.py`의 `g_mask`($m^\star$는 `s_masked_mean`에 대한 이분법), `g_attest`(보수식 이분법), `g_stack_incomplete`(같은 `loss_incomplete`의 최소화)는 폐쇄식 대 폐쇄식 비교 성격이 있다. MC 확인·본 감사의 독립 구현·무작위 40만점 탐색이 실제 독립 검증을 보완한다.
- `manuscript_kr.md`·README의 “인증 보수 0.0540(가장 낮은 p에서 보수 눈금 ≈ 18)”은 최대 잔차 자체가 $p=0.15$에서 0.0540이고 $p=0.05$에서는 0.0410(보수 18.28)이지만, 보수 척도 설명으로는 오해 소지가 적다.
- 연구 폴더는 아직 git 미추적(`?? studies/2026-12-…`), `knowledge/RESEARCH_INDEX.json`·`LESSONS_LEARNED.md`(L-107~L-109 추가)는 수정·미커밋 상태이며 `docs/`는 변경되지 않았다(체크리스트 주장과 일치).
- 본 보고서는 ZIP에 포함되지 않았고 `build_package.py`의 `INCLUDE_TOP`에 보고서가 없어, 반영하려면 `INCLUDE_TOP`에 추가 후 재패키징이 필요하다.

---

## 7. 확인된 강점 (재현·신뢰 근거)

- 169조건 전수 `--force` 재실행이 지정 SHA-256과 **바이트 단위 일치**하고, part 169개 해시도 전부 동일(결정성 확인).
- part 코드·조건·payload SHA-256 봉인이 실제로 작동하고, 코드·측정·조건·theory·해시 변조, 고아·누락·교차 part를 모두 거부(부록 A).
- 명제 1–6의 기준값 51개 매크로와 169조건의 저장 `theory` 값 전부가 독립 구현과 최대 2.2e-16 이내로 일치하고, 가족별 편차·사건 일치 107/107까지 재현됨.
- `verify_theory.py` 13묶음 1273검사, `check_numbers.py` 9게이트(108 매크로, 수식 24, 서지·출처 게이트), pytest 39개, Tectonic 무경고·오버풀 0·22쪽, ZIP 무결·정렬·단일 폴더·폴더 바이트 일치, `audit_repo.py` PASS.
- 서지 24편이 arXiv/Crossref 1차 기록과 실시간 일치(직접 API 조회로 교차 확인).
- 개인정보·절대경로·과장 주장 0건. 합성 CPU 모형·단일 안전 축·같은 수학 모형을 쓰는 두 환경·동료심사/실제 가중치 미수행을 원고·README·체크리스트·색인에 솔직히 명시.
- 국문 요약 결론의 일상어 설명이 명제 2·3·5의 내용과 부합.

---

## 8. 우선순위 권고 조치

1. **(공개 전 필수) M-01**: `main.tex` 논의절 800–803행과 `README.md` 91–93행, `README.ko.md` 79–80행의 결합 가격 부호를 명제 2(결합 ↑ → $\lambda_{\rm eff}$ ↓ → 붕괴 비용 ↓)에 맞게 수정.
2. **(공개 전 필수) M-02**: 명제 2(i)의 “iff”를 충분조건/순수역량 한정으로 고치거나 첫 통과식으로 재서술; `theory.coupled_collapse_time`·`verify_theory.g_coupled`에 시간 최댓값(오버슈트) 회귀 검사 추가.
3. **(공개 전 필수) M-03**: 명제 4(iii)을 내부 영역 조건부로 한정하거나 방향을 수정(전면억제 모서리 $d_{\rm full}$의 반대 방향 명시).
4. **(공개 전 권장) m-06·m-07**: `RESEARCH_INDEX.json` S17 `lam_eff` 0.1000→1.0000; `tab_thresholds.tex`를 `main.tex`에 `\input`하거나 표 수 서술 조정.
5. **(권장) 이론·코드 문구(m-01~m-05, m-11~m-14)**: 음의 $\gamma$, $\eta$ 범위, 근 구간, 축약 요구량 부호, `p_star` 모서리, 증명 부호, “coupled-flow”, 명제 4(i) 무공격 경우. 수치 결과 불변, PDF 재빌드만 필요.
6. **(권장) 문서·그림·테스트(m-08~m-10, m-15, m-16)**: README 잔차 상한, 그림 4(b) 범례 위치(그림 재생성), 공허 단언 제거, 그림 6 캡션 범위, 서지 키 정리.
7. **(문서 상태 갱신)**: 본 보고서로 제3자 적대적 감사가 수행되었으므로 `README.md`·`README.ko.md`·`AUDIT_CHECKLIST.md`·`manuscript_kr.md`·`RESEARCH_INDEX.json` S17의 “제3자 감사 미수행” 문구와 검증 상태 표를 갱신하고, `build_package.py`의 `INCLUDE_TOP`에 보고서를 추가한 뒤 ZIP 재패키징.

---

## 부록 A. 변조 방어 테스트 상세

| 테스트 | `--check` 결과 | `--merge` | 비고 |
|---|---|---|---|
| 정상(재실행 직후) | PASS (0) | 성공, SHA `ef438f04…` | — |
| A 코드 1줄 수정 | FAIL (169) | exit 1 거부 | “produced by different code”; check_numbers 170 problems |
| B 측정값 수정 | FAIL (1) | 거부 | “content hash mismatch” |
| C hyper 수정 | FAIL (1) | 거부 | “condition hash does not match its own hyper/theory/seed” |
| D condition_sha256 변조 | FAIL (1) | 거부 | “produced for a different condition” |
| E code_sha256 변조 | FAIL (1) | 거부 | “produced by different code” |
| F theory 수정 | FAIL (1) | 거부 | 조건 해시 불일치 |
| G 고아 part 추가 | FAIL (1) | 거부 | “stale part not in the registry”; 전체 `--force` 시 자동 삭제 |
| H part 누락 | FAIL (1) | 거부 | “missing part” |
| I part 교차 복사 | FAIL (1) | 거부 | “produced for a different condition” |
| J hyper 수정+재봉인 | FAIL (1) | 거부 | 조건 해시 자체 재계산 대조로 차단 |
| K meas 수정+재봉인 | **PASS (0)** | 성공(SHA `b95579a6…`) | 키 없는 해시의 문서화된 한계(L-99) |

## 부록 B. 대표 수치 독립 재계산 대조표

| 양 | 독립 재계산 | 원고/매크로 |
|---|---|---|
| $\cos\phi_c$, $\phi_c$ | 0.4166667, 65.3757° | 0.4167, 65.4° |
| $t_c$, $k_c$ | 0.7357068, 14.343138 | 0.7357, 14.34 |
| $s_{14}$, $s_{15}$, $s_{20}$, $s_\infty$ | 0.491832, 0.515240, 0.615854, 0.96 | 0.4918, 0.5152, 0.6159, 0.960 |
| $\gamma_c$, $\lambda_{\rm eff}$, $\tfrac12\lambda_{\rm eff}s_c^2$, $\gamma_{\rm ent}$ | 0.654724, 1.0, 0.125, 0.632456 | 0.6547, 1.0000, 0.1250, 0.6325 |
| $\sigma^2_\infty$; $\lambda^\star(1)$, $\sigma^2_\star$; $\hat\lambda_{20}$, $\sigma^2_{\star,20}$ | 0.92; 1.485204, 0.485204; 1.528480, 0.528480 | 0.9200; 1.4852, 0.4852; 1.5285, 0.5285 |
| $\tau^\star$, $\tau_k$, $\tau_{\min}$ | 0.571769, 0.589236, 0.5 | 0.5718, 0.5892, 0.50 |
| $m^\star_{20}$, $E[s_{20}](m^\star)$ | 0.277660, 0.5 | 0.2777, 0.5000 |
| $p^\star$, $p^\star_{\rm one}$, $V-\kappa k_c$ | 0.582358, 0.282843, 0.282843 | 0.5824, 0.2828, 0.2828 |
| $d_{\rm det}$, 비용, $V_{\rm det}$ | 0.197198, 0.009722, 2.151471 | 0.1972, 0.0097, 2.1515 |
| $d^\star$($V_{\max}=5$), $P_{\rm att}$, $L^\star$ | 0.458980, 0.724904, 0.632589 | 0.4590, 0.7249, 0.6326 |
| $P_{\rm req}$, $\lambda_{\rm KKT}$, $d$, $C^\star$ | 0.520833, 0.342427, (0.154634,0.296338,0.810920,0.079920), 0.129278 | 0.5208, 0.3424, (0.1546,0.2963,0.8109,0.0799), 0.1293 |
| $d_{\rm eq}$, $C_{\rm eq}$, $C_{\rm single}$(레버 1), 절감률, 배율 | 0.334213, 0.226189, 0.551042, 42.845%, 4.2625 | 0.3342, 0.2262, 0.5510, 42.8%, 4.26 |
| 선형 경계 $d$, $\lambda$, $U^\star$ | (0, 1, 0.132576, 0), 1.775568, 0.949432 | (0, 1, 0.1326, 0), 1.7756, 0.9494 |
| 가족별 최대 편차 (traj/trip/layers/stack/attest/budget) | 0.011426 / 0.000820 / 0.017833 / 0.009181 / 0.054000 / 0.010500 | 0.0114 / 0.0008 / 0.0178 / 0.0092 / 0.0540 / 0.0105 |
| 사건 판정 일치, 조건 수, 시드 수 | 107/107, 169(97+72), 30 | 107/107, 169(97+72), 30 |
| 병합 JSON SHA-256 | ef438f04d929e4ac16389d8696570a127ddb6e6260e227c2998095651d729830 | 동일 |

## 부록 C. 재실행 산출물 해시 (격리 사본 재생성 전후 동일)

| 파일 | SHA-256 |
|---|---|
| `results/tamper_results.json` | `ef438f04d929e4ac16389d8696570a127ddb6e6260e227c2998095651d729830` |
| `results/theory_verification.json` | `52ad16b414c5e307b8569a1089e592a63122178726a2df2c4dc0e5e37b1f7af0` |
| `results/bib_verification.json` | `49c7edb2f434f7c2a293f449bc707b258337f8ec90476c864022ce1b99e15e73` |
| `results/macro_claims.json` | `79c158a084a5ea50a9a293ee8a59aedd2ad7b7b2b7d64646a11047bb0a87fae6` |
| `open_weight_tamper_resistance_package.zip` (원본 폴더 재빌드) | `a99675cec65534d92c7d7b13f72611618e3e98818eea09ad0473e55c01281125` |
| `latex/main.pdf` (원본) | `1f6f2fa4ccac5570ff28949488920452c0d0b3863c91eb85f3b01deb7e2270a7` (재컴파일본은 creationDate 차이로 해시 상이, 텍스트 동일) |
