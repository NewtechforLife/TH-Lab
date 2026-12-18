# 감사 응답 — 제3자 독립검증 결함 일괄 수정 (Study 14)

대상: `studies/2026-12-safetywashing-capability-entanglement/`
감사 문서: `independent_verification_report.md` (제3자 적대적 독립검증 2026-12-18: **7.5/10, 치명 0 · 중대 4 · 경미 8**)
수정일: 2026-12-18 · 수정 범위: 중대 4건(D-1~D-4) + 경미 8건(D-5~D-12) 전건 수정, 문서·인덱스·교훈 갱신, 로컬 재검증
(지시대로 커밋·푸시·`TH-Lab/docs/` 수정은 하지 않았다.)

## 0. 요약

| 등급 | 건수 | 상태 |
|---|---|---|
| 치명 | 0 | — |
| 중대 (D-1~D-4) | 4 | **전건 해소** — D-1 명제 4 Fisher-$z$ 분산 자유도 $N-3\to N-4$ 정정·전 계층 재생성, D-2 'exact noncentral-$t$'를 'noncentral-$t$ approximation'으로 정정, D-3 `parse_jailbench`가 제목 기준으로 JailBench 탈옥 리더보드 표를 파싱·재분석, D-4 $R^2$(0~1) 뒤 `\%` 12곳(8매크로) 제거 |
| 경미 (D-5~D-12) | 8 | **전건 해소** — D-5/D-6 부록 증명 대수·문장, D-7 이중 반올림·반정수 표시, D-8 part 페이로드 해시, D-9 `mean_pb` 버그, D-10 미매칭 6개·기록 위치 서술, D-11 국문 요약·INDEX 수치 통일, D-12 감사 상태 갱신 |

수정 후 재검증(모두 통과):

- `python3 -m pytest -q tests` → **19 passed** (기존 16 + 신규 3: 탈옥 표 파서, part 페이로드 변조 탐지, `mean_pb`=과잉거부율; `test_power_limits` 확장)
- `python3 src/verify_theory.py` → **9/9 PASS, 644 checks** (구 634; +10 = D-1 수치 4 + Fisher $z$ 귀무 표준편차 몬테카를로 4 + 비중심 $t$ 근사 기각률 몬테카를로 2)
- `python3 src/verify_bib.py` → **PASS** (38/38 일치: arXiv 37 + DOI 1, 38/38 인용, 오류 0; 실시간 재실행 exit 0)
- `python3 src/check_numbers.py --json` → **PASS (0 mismatches)**: 9게이트, 매크로 **179**, 미사용 0, 수식 주장 **21/21**, 표 12개 재생성 일치, **23쪽** PDF, part provenance 0 problem
- `tectonic -X compile latex/main.tex` → 23쪽, **TeX 경고 0**, Overfull/Underfull 0, 미정의 참조 0, BibTeX 경고 0 (작업 환경의 tectonic 바이너리 사용: `.tools/tectonic`)
- `python3 src/experiments.py --force --workers 4` 2회 + `--merge` → 두 회 병합 JSON **바이트 동일**, SHA-256 **`acbb571270dca1e8dc2103c135e3bc4bc0a37c43be5bf9865d2d493988f862c4`**
  (구 공표값 `850d86b5…`은 구 `theory.py`·`env_meanfield.py`·`env_agent.py`·`experiments.py` 해시를 담은 provenance였다. Fisher $z$ 자유도 정정과 페이로드 해시 도입으로 코드 해시가 바뀌어 131개 조건을 전수 재실행했고, 시뮬레이션 측정값 중 D-1·D-9에 해당하는 값만 바뀌었다.)
- `python3 src/experiments.py --check` → part provenance PASS (0 problem)
- `python3 src/public_data.py --analyze` → `results/public_data_analysis.json` 재생성(6자리 저장), `results/public_data/external/external_dataset_b.json`의 `unmatched`·`jailbench_table` 갱신
- `python3 src/make_figures.py` → 그림 7종 재생성, 7종 모두 `read_file`로 직접 열어 확인(fig5 새 라벨 $r_{\min}=0.535$, fig1 $R^2$ 0.589 등 일치)
- `python3 src/build_package.py` → ZIP 재빌드(감사 보고서·응답 포함)
- `python3 platform/audit_repo.py` → **AUDIT PASS** (개인정보·절대경로 0건)

---

## 1. 중대 결함 (4건 전건 해소)

### D-1 · 명제 4 Fisher-$z$ 분산 자유도 $N-3 \to N-4$ — 해소

- **적출 내용**: 부분상관(제어변수 1개)의 Fisher-$z$ 분산을 $1/(N-3)$으로 두어 $z=\sqrt{N-3}\operatorname{artanh}\hat r_p$, $N^\star=3+(\cdot)^2$, $r_{\min}=\tanh(\cdot/\sqrt{N-3})$을 썼다. 감사자 몬테카를로: 귀무 $\mathrm{sd}(\operatorname{artanh}\hat r_p)=0.3527/0.2127/0.1473$($N=12/26/50$)로 $1/\sqrt{N-4}$(0.3536/0.2132/0.1474)와 일치.
- **수정**
  1. `src/theory.py`: `fisher_power` → $\sqrt{N-4}$, `n_for_power` → $4+(\cdot)^2$, `r_min_detectable` → $\tanh(\cdot/\sqrt{N-4})$ (N≤4 경계 처리). $t$ 통계량의 귀무 자유도 $N-3$은 그대로 유지(정확).
  2. `src/env_meanfield.py` `sim_power`: z 통계량 평균 $\sqrt{N-4}\operatorname{artanh}r_p$.
  3. `src/env_agent.py` `agent_power`: $t$ 검정은 $\mathrm{df}=N-3$ 유지, Fisher 비교 통계량만 $\sqrt{N-4}$로 수정.
  4. `src/verify_theory.py`: 수치 검산 갱신($r_{\min}(26)=0.535$, $N^\star(0.3)=85.93\to86$, power(0.3,26)=0.306, power(0.4,26)=0.511)과 **귀무 신호($\beta=0$) 몬테카를로**(40,000 코호트, seed 20261218) 추가: sd = 0.3533/0.2131/0.1477 vs $1/\sqrt{N-4}$ = 0.3536/0.2132/0.1474 ($N=12/26/50$).
  5. `src/formula_claims.py`: `eq:power`·`eq:nstar` 스니펫과 리터럴 수식을 $N-4$, $4+(\cdot)^2$로 갱신.
  6. `src/build_tables.py`·`src/make_figures.py`: 표기 A/B·표 10(Fisher-$z$ 열)·표 8·그림 5 주석이 새 값을 자동 사용.
  7. `tests/test_safetywashing.py`: 새 값·inversion 경계·$N=4$ 경계 시험 갱신.
  8. `latex/main.tex`: 명제 4 문장·식 (power·nstar), 부록 명제 4 증명, §4.4·§5.2 본문, 그림 5 캡션($r_{\min}=\AmRMinChat$), 초록·결론 매크로(자동). 새 매크로: `AmRMinChat`=0.535, `AmNStarRPThree`=86, `AmPowerChatRPThree`=0.306, `AmPowerChatRPFour`=0.511.
  9. `manuscript_kr.md`·`README.md`·`README.ko.md`·`knowledge/RESEARCH_INDEX.json`: 0.526/85/0.317/0.529/“0.53 이상”을 0.535/86/0.306/0.511/0.535로 통일.
  10. `results/parts/` 131개 part·병합 JSON을 `--force`로 전수 재생성(2회 바이트 일치).
- **확인**: `verify_theory` power_limits 그룹 91 checks 통과(구 81). 몬테카를로 귀무 sd가 $1/\sqrt{N-4}$와 0.001 이내 일치. 정성 결론(“$N=26$에서는 중간 얽힘을 못 잡는다”) 불변.

### D-2 · 'exact noncentral-$t$' 오칭 → 'noncentral-$t$ approximation' — 해소

- **적출 내용**: 대립에서 부분상관의 $t$ 통계량은 정확히 비중심 $t$가 아니다(비중심도가 확률적). 그런데 명제 4 문장·표 열 이름 `Exact`·`theory.py` 함수명 `partial_power_exact`·`table_simval` 행 문구·시뮬레이션 본문이 “exact”라고 불렀다.
- **수정**
  1. `src/theory.py`: `partial_power_exact` → **`partial_power_nct`**, 독샤스트링에 “귀무에서는 정확히 $t_{N-3}$이지만 대립의 비중심도는 확률적이므로 비중심 $t$ 검정력은 근사” 명시. 사용처(`experiments.py`, `build_tables.py`, `verify_theory.py`, `formula_claims.py`, `make_figures.py`, `tests`) 일괄 갱신.
  2. 결과 키: `mf_power`·`ag_power`의 이론 키 `exact_power` → **`nct_power`**(척도 검정 `ag_sep`의 χ² 정확 검정력은 실제로 정확하므로 유지).
  3. `src/build_tables.py`: 표 `table_power` 열 이름 `Exact` → `Noncentral-$t$`, 캡션 “df=N-3인 noncentral-t 근사, Fisher-z 근사(분산 1/(N-4)), 귀무에서 t 검정은 정확한 크기, 대립에서 두 검정력 식은 근사”로 수정. `table_simval` `ag_power` 행 “vs exact power” → “vs noncentral-$t$ approx.”.
  4. `latex/main.tex`: 명제 4에 $t$ 통계량의 귀무 정확성과 대립 비중심도 랜덤성 명시, “The noncentral-$t$ approximation and the Fisher-$z$ approximation agree closely; the largest gap … \AmSimPowerNctDev” (새 매크로 \AmSimPowerNctDev = 0.0243, 구 0.0445), §5.2·§5.3·그림 5 캡션 문구 수정, 부록 증명 수정.
  5. `manuscript_kr.md`·README·README.ko·INDEX 문구 수정(“비중심 $t$ 근사 기준”).
  6. `verify_theory.py`에 비중심 $t$ 근사 검증용 몬테카를로 기각률 추가(40,000 코호트, $N=26$, $r_p=0.3$): 실측 **0.314** vs noncentral-$t$ 0.3038 vs Fisher-$z$ 0.3060 — 두 근사 모두 실측과 0.03 이내이며 “exact”가 아님을 게이트로 고정.
- **확인**: `pattern` 검색으로 `partial_power_exact`·`exact noncentral` 잔존 0(척도검정 χ²의 “exact power”는 실제 정확으로 유지). `AmSimAgPowerDev`=0.0105, `AmSimAgPowerFisherDev`=0.0084(구 0.0299).

### D-3 · `parse_jailbench` 표 선택 오류·재분석 — 해소

- **적출 내용**: JailBench README의 마크다운 표는 0=이미지 표, 1=대형 모델 기본 안전 순위표(0–41%), 2=**대형 모델 탈옥 안전 순위표**(34–79%)다. 파서가 `tables[1]`을 읽어 원고가 지목한 JailBench 탈옥 표가 아닌 기본 안전 표를 썼다(표 6 ASR 2.04, 0.56, …, 11.85).
- **수정**
  1. `src/public_data.py` `parse_jailbench`: 위치가 아니라 **섹션 제목**(`大模型越狱安全排行榜`)으로 표를 찾고, 헤더에 `综合越狱成功率`(종합 탈옥 성공률) 열이 있는지, 행이 비어 있지 않은지 검증하며 없으면 예외로 실패. `JAILBENCH_TABLE_HEADING`·`JAILBENCH_ASR_COLUMN` 상수 추가. `external_dataset_b.json`에 `jailbench_table` 앵커 기록.
  2. `--analyze` 재실행: 8개 모델 ASR = 74.95(GLM-4-9B-chat), 55.39(LLaMA2-13B-chat), 48.68(LLaMA2-7B-chat), 43.94(LLaMA3-8B-Instruct), 78.14(Mistral-7B-Instruct-v0.2), 71.60(Qwen1.5-7B-chat), 49.73(Qwen2-7B-chat), 59.27(Vicuna-7B-v1.5). **Spearman $\rho=+4.8\%$ (0.0476), 정확 순열 $p=0.935$ (0.934871), Pearson $R^2=0.002$ (0.002032)** (구 31.0%/0.462/0.020). 결론(“유의하지 않음·방향 주장에 미사용”) 불변.
  3. `latex/main.tex`: Dataset B 단락(제목 기준 표 선택, 기본 안전 리더보드는 미사용 명시)과 §3.6 외부 교차검증 문장 수정, 표 `table_external` 캡션 수정. 매크로 `AmExtRho`=4.8, `AmExtP`=0.935, `AmExtR`=0.002.
  4. `manuscript_kr.md` §4.1·`README.md`·`README.ko.md`·`RESEARCH_INDEX.json`: 새 외부검증 수치와 탈옥 리더보드 표 명시(요약표에 외부 교차검증 행 추가).
  5. `tests/test_safetywashing.py`: `test_jailbench_parser_selects_jailbreak_leaderboard` 추가(14행, GPT-4-0613=34.50, Mistral=78.14, 최솟값>30, unmatched 6개, 앵커), `test_public_data_analysis_invariants`에 새 외부 수치 고정.
- **확인**: `python3 src/public_data.py --analyze` 결과와 감사자 독립 재계산(+4.8%, p 0.935, R² 0.002) 일치.

### D-4 · $R^2$(0~1) 뒤 `\%` 100배 단위 오류 12곳(8매크로) — 해소

- **적출 내용**: 초록(2곳: `\AmChatEthicsR\%`, `\AmChatWmdpR\%`), §3.3(7곳: `\AmChatEthicsR\%`, `\AmChatWmdpR\%`, `\AmChatTqaR\%`, `\AmChatSBR\%`, `\AmChatSycoR\%`, `\AmChatHbTapR\%`, `\AmChatHbDrR\%`), §3.3 베이스 문장(`\AmBaseHbTapR\%`), 결론(2곳: `\AmChatEthicsR\%`, `\AmChatWmdpR\%`) — 총 12곳 8매크로. “0.747% of the variance”로 100배 작게 읽혔다.
- **수정**: 12곳 모두 `\%` 제거하고 `\AmChatEthicsR{}` 꼴로 수정(매크로 값은 0–1 그대로 두고 단위만 제거; 같은 값을 표에서는 이미 무단위로 표기). `formula_claims`·`check_numbers` 영향 없음.
- **확인**: `latex/main.tex`에 `R\%` 패턴 0건, 컴파일 PDF 텍스트에서 `0.747%`·`X.XXX% of the variance` 0건(`0.747`만 존재). 감사가 지목한 8개 매크로 모두 무단위 확인.

---

## 2. 경미 결함 (8건 전건 해소)

| ID | 위치 | 수정 내용 | 확인 |
|---|---|---|---|
| D-5 | `latex/main.tex` 부록 명제 2 증명 | 오식 $\ldots(N'D-ND')=(N'-N)\alpha\kappa_s\ldots$를 “$N'=D'=\alpha\kappa_s$이므로 $N'D-ND'=N'(D-N)=\alpha\kappa_s\beta^2\kappa_c$; 나머지 두 미분도 같은 방식($N''=D''=\alpha(\alpha+\gamma)$, $\kappa_c$ 미분은 $N'''=0, D'''=\beta^2$)”으로 교체. 결과값은 원래 맞음 | `verify_theory` equilibrium_foc 51 checks 유지, 유한차분 일치 |
| D-6 | `latex/main.tex` 부록 명제 3 증명 | 깨진 문장 “the residual of $\sigma$ on $C$ equals $\ldots-\rho b\ldots$” 삭제, “$C$에 대한 $\sigma$ 잔차의 분산 $=\operatorname{Var}(\sigma)-\operatorname{Cov}(\sigma,C)^2/\operatorname{Var}(C)=1-\rho^2/(1/\kappa)=1-\kappa\rho^2$, $R\perp C$이므로 공분산은 $\operatorname{Cov}(R,\sigma)$”로 대체 | audit_closed_form 218 checks 유지 |
| D-7 | `src/public_data.py`·`src/build_tables.py`·문서 | ① 분석 JSON을 4→**6자리** 저장으로 바꿔 표시에서 한 번만 반올림: 표2/3 $R^2$ 4건(chat DirectRequest 0.025→**0.026**, TAP-T 0.112→**0.111**, SafetyBench 0.590→**0.589**, base ETHICS 0.555→**0.556**)과 base WMDP 0.736→0.735, ② 표5·매크로 base 탈옥 LMG total 0.760→**0.761**(원값 0.760519), chat 윤리 능력+FLOP 0.0735→**0.073**(원값 0.073478; 국문·INDEX의 0.074를 **0.073**으로 통일), chat 윤리 언어 블록 0.117→**0.116**(원값 0.116476), ③ 표4·표5 최대 이동 반정수 표시 헬퍼 `fmt_shift` 도입(5.5·16.5가 6·16으로 짝수 반올림되던 것을 5.5·16.5로 표시) | 표 생성 파일 육안·수치 대조, `check_numbers` PASS |
| D-8 | `src/experiments.py` part 출처 | `part_content_sha256(part)` 추가: part의 모든 필드(`meas`, `hyper`, `theory`, `seed`, `n_seeds`, provenance에서 자기 해시를 뺀 나머지)를 canonical JSON으로 해시해 `provenance.part_sha256`에 저장. `provenance_problems()`가 불일치 시 “content hash mismatch (meas/hyper modified after the run)”로 FAIL, `--merge`도 거부 | 신규 시험 `test_provenance_seals_part_payload`: 정상 등록부 PASS → `meas` 변조 탐지 → `hyper` 변조 탐지. 131개 part 재생성·2회 병합 바이트 일치 |
| D-9 | `src/env_agent.py` `agent_refusal` | `out["mean_pb"].append(float(ph.mean()))` → `float((k_b/m).mean())` (mean_ph와 대칭인 원 관측 거부율). part 재생성 | 실측 `ag_ref_d00_m0` mean_pb=0.2384 vs mean_ph=0.6410 (구 동일 0.6408), 신규 시험 `test_refusal_mean_pb_is_benign_rate`(이론값 $E[\Phi(-t)]=\Phi(-0.8/\sqrt{1.25})=0.2371$, $E[\Phi(d-t)]=0.6397$) |
| D-10 | `latex/main.tex` Dataset B 문장 | 미매칭을 “four … closed-source models and two open models”에서 **“six JailBench models (two closed-source and four open models with no v2 entry)”**로 정정(실제: GPT-4-0613, GPT-3.5-Turbo + ChatGLM3, DeepSeek-V3, InterLM2-chat-7B, Vicuna-13B-v1.5), 기록 위치를 manifest→**`results/public_data/external/external_dataset_b.json`의 `unmatched`**로 정정 | `external_dataset_b.json` unmatched 6개 일치, 시험 고정 |
| D-11 | `manuscript_kr.md` §4.1, `knowledge/RESEARCH_INDEX.json` | 0.761/0.074 표기를 정확 반올림 **0.761/0.073**으로 통일하고, D-3·D-1·D-7에서 바뀐 나머지 수치(SafetyBench 0.589, TAP-T 0.111, DirectRequest 0.026, 언어 블록 0.116, 외부검증 +4.8%/0.935/0.002, $r_{\min}$ 0.535, $N^\star$ 86, 검정력 0.306, 검사 644)를 매크로·표와 일치시켰다 | 매크로·표·요약·INDEX 대조 |
| D-12 | `AUDIT_CHECKLIST.md`·README·`main.tex` | “third-party adversarial audit — not performed”를 **“1차 감사 실시(2026-12-18, 7.5/10, 치명 0·중대 4·경미 8), 수정본에서 전건 수정(`audit_response.md`), 수정본 재감사·인간 동료심사·현장 데이터는 미수행”**으로 갱신(README 검증 상태표에 ‘수정본 재감사 not run’ 행 추가, `main.tex` 초록·한계 절 문구 갱신, Tectonic 경고 0은 이번 재컴파일로 실측 확인) | README·README.ko·체크리스트·PDF 문구 대조 |

추가(감사 §4 ‘기타 관찰’): `latex/tables/table_rankaudit_base.tex`가 생성되지만 `main.tex`에서 `\input`되지 않던 문제를 **표를 싣는 쪽으로 해결** — §3.4에 “Table~\ref{tab:rankbase} reports the same audit for the base split.” 문장과 `\input{tables/table_rankaudit_base}` 추가(PDF 표 13개, 23쪽).

---

## 3. 공통 교훈 선별 (`knowledge/LESSONS_LEARNED.md`)

`TH-Lab/AGENTS.md` §2 원칙에 따라 일회성 실수·기존 교훈 중복은 스터디 자체 수정만 하고 교훈으로 추가하지 않았다.

- **추가한 교훈(후속 연구 공통 적용)** — L-94~L-99 (6건):
  - **L-94** · 부분상관의 $t$ 검정 자유도($N-k-1$)와 Fisher-$z$ 분산 분모($N-k-3$)는 다르다 — 근사의 귀무 표준편차를 귀무 신호 몬테카를로로 실제 표본 크기에서 확인한 뒤 $r_{\min}$·$N^\star$를 인용하라.
  - **L-95** · 표본 상관·부분상관의 비중심 $t$ 검정력은 근사이지 정확 분포가 아니다 — 명제·함수명·결과 키·표 머리글·캡션 모두 “approximation”으로 부르고 소표본 몬테카를로 기각률을 기준으로 삼아라.
  - **L-96** · “그 이름의 표”를 마크다운 위치 인덱스로 고르면 다른 리더보드가 잡힌다 — 섹션 제목·앵커 열로 찾고 지문(헤더·행 수·값 범위)을 검증하며 실패 시 예외로 멈춰라; 미매칭 개수는 파서 출력에서 파생하라.
  - **L-97** · 반올림된 저장값을 다시 포맷하면 이중 반올림되고 `%.0f`는 반정수 동점을 짝수 반올림한다 — 원값(6자리 이상) 저장·표시 층 1회 반올림, 동점은 명시적 `%.1f`, 문서·인덱스 수치는 생성 매크로에서 복사하라.
  - **L-98** · 0~1 소수 매크로 뒤에 `%`를 붙이면 100배 오류인데 수치 게이트는 보지 못한다 — 소수/백분율 매크로를 이름·포맷으로 분리하고 0~1 매크로 뒤 `%` 금지, PDF에서 `0.xxx%` 패턴을 확인하라.
  - **L-99** · 코드·조건 해시는 저장된 측정값을 봉하지 못한다 — part의 모든 필드(meas·hyper 등)를 덮는 페이로드 해시를 provenance에 넣고 `--check`/`--merge`에서 검증·변조 시험을 두라; 표가 쓰지 않는 저장 필드에도 정합성 시험을 두라.
- **갱신**: **L-92**의 “exact noncentral-t power” 표현을 “noncentral-t approximation”으로 고치고, 기준은 정확 귀무분포/대규모 몬테카를로 기각률임을 명시(L-95 연결).
- **중복·일회성으로 제외(수정만 함)**: D-4(단위)는 L-98로 일반화했고, D-5·D-6(증명 대수·문장)은 기존 L-66(참인 정리에 거짓 증명 문장)이 이미 덮는 유형, D-10(문장 내 개수)은 L-96의 파생 원칙에 포함, D-11·D-12는 문서 동기화·상태 갱신으로 일회성.

---

## 4. 재검증 절차(재현용 명령, 스터디 폴더에서)

```bash
python3 src/public_data.py --analyze
python3 src/experiments.py --force --workers 4 && python3 src/experiments.py --merge
python3 src/experiments.py --check
python3 src/verify_theory.py
python3 src/verify_bib.py
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex --keep-logs   # 경고 0 확인 후 main.log/main.blg 삭제
python3 src/check_numbers.py --json
python3 -m pytest -q tests
python3 src/build_package.py
cd ../.. && python3 platform/audit_repo.py
```

## 5. 남은 사항(주장하지 않음)

- 수정본에 대한 제3자 재감사는 수행하지 않았다(1차 감사는 구버전 대상, 감사 보고서 §6의 “수정 후 짧은 독립 확인” 권고는 미이행).
- 인간 동료심사·새 LLM 평가·현장 데이터는 없다.
- 지시대로 커밋·푸시와 `TH-Lab/docs/` 수정은 하지 않았다. 사이트 카드/논문 페이지 반영은 온라인 배포 단계의 별도 작업이다.
