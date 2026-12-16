# PRISMA 방식 체계적 문헌 검토 프로토콜 및 스크리닝 기록 (R2: 60편+ 확장·재검증)

**과제**: R2 확장 — 추출 미완 20편 해소 + 주요 VLA 논문 60편+ 전수 코딩·재검증
**검색일**: 2026-12-15 (KST)
**검토 기간**: 2023-01-01 ~ 2026-12-15 (arXiv 최신 버전 게재일 기준)
**대상 벤치마크**: LIBERO(4 suite), SIMPLER(SimplerEnv), CALVIN(ABC→D)
**산출물 대응**: `vla_60plus_extraction.csv`(코딩 72편), `meta_regression.py`·`meta_regression_results.json/.out`(통계), `manuscript_draft.md`(원고)
**기준선**: `vla_30plus_extraction_baseline.csv`(32편)·`meta_regression_results_32papers.json/.out`(R1 결과)
**재현 스크립트**: `scripts/arxiv_search.py`, `identify_expand.py`, `identify_fix.py`, `build_evidence.py`, `fetch_fulltext.py`, `eligibility_sample.py`, `extend_sample.py`, `digest.py`, `citation_audit.py`, `build_csv.py`, `meta_regression.py`, `prisma_flow.py`

---

## 1. 검토 질문과 고정 결정

| 항목 | 결정 | 근거 |
|---|---|---|
| 질문 | 2023–2026 VLA·로봇 파운데이션 모델 논문이 LIBERO/SIMPLER/CALVIN에서 보고하는 성공률은, **모델 크기·아키텍처**로 설명되는가, **평가 프로토콜과 보고 관행**으로 설명되는가 | brief |
| 1차 자료 | arXiv 초록·전문(HTML/ar5iv)과 공식 GitHub 저장소 raw 파일 | brief의 "1차 원문" 요구 |
| 코딩 단위 | 논문 1편 = 1 레코드. 한 논문이 여러 모델을 보고하면 **논문이 대표로 내세우는 자체 모델 1개**의 수치를 코딩 | 재현 가능한 단일 규칙 |
| 수치 원칙 | 논문 본문·표에 인쇄된 값만. 미기재는 `NA`(CSV 공란)로 두고 **추정·역산 금지** | brief |
| 자기보고 이슈 | GitHub Issue의 재현 실패 사례는 **정량 데이터에 혼입하지 않고** Discussion의 정성 근거로만 사용 | brief |

---

## 2. 식별(Identification)

### 2.1 검색원과 질의

검색원은 arXiv API(`export.arxiv.org/api/query`) 하나이며, 질의 문자열·검색일·정렬(submittedDate 내림차순)·페이지 크기(200)를 모두 스크립트에 고정해 재실행 가능하게 했다.

| ID | 질의(축약) | totalResults | retrieved |
|---|---|---|---|
| Q1 | abs:"vision-language-action" AND (LIBERO OR CALVIN OR SIMPLER) | 869 | 869 |
| Q2 | abs:VLA AND (LIBERO OR CALVIN OR SIMPLER) | 868 | 868 |
| Q3 | ("robot foundation model" OR "generalist robot policy" OR "generalist manipulation policy") AND (LIBERO OR CALVIN OR SIMPLER) | 36 | 36 |
| Q4 | cs.RO AND "vision language action" AND (LIBERO OR CALVIN OR SIMPLER) | 762 | 762 |
| Q5 | (LIBERO OR "SimplerEnv") AND policy AND (cs.RO OR cs.CV OR cs.LG) | 842 | 842 |
| Q6 | abs:LIBERO | 1,340 | 1,340 |
| Q7 | abs:CALVIN | 206 | 206 |
| Q8b | abs:"SimplerEnv" (구문 인용) | 110 | 110 |
| Q9 | ti:"vision-language-action" OR abs:"generalist robot policy" OR abs:"robot foundation model" | 1,477 | 1,477 |
| Q10 | cs.RO AND (VLA OR generalist OR foundation model) **submitted 2023-01-01~2025-12-31** | 554 | 554 |

- **폐기한 질의**: `abs:SIMPLER`(비인용)는 arXiv 검색엔진이 `simple` 계열 토큰까지 확장해 **16,795건**이 반환되어 노이즈가 지배했다. 구문 인용(`abs:"SimplerEnv"`, 110건)으로 대체했고, 폐기 사실과 이유를 여기 기록한다(`scripts/identify_fix.py`).
- **질의별 retrieved 합계 7,064건**(Q1–Q5 3,377 + Q6–Q10 3,687, 원시 `totalResults` 합으로 질의 간 중복 포함) **→ 질의 내 중복 제거 후 4,919건**(Q1–Q5 1,232 + Q6–Q10 3,687) **→ 질의 간 중복 제거 후 고유 레코드 2,692건**.
- 세 수치를 같은 단계로 쓰면 재현이 안 된다. 7,064는 원시 합, 4,919는 질의 내 중복 제거 합, 2,692는 PRISMA의 식별 줄이다. `sources/prisma_final.json`의 `identification` 블록이 `records_retrieved_raw_sum`·`records_retrieved_after_within_query_dedup`·`records_unique_after_dedup`로 각각을 명명한다(이전에는 3,687이 "across queries"라는 이름으로 들어가 있었다).

### 2.2 알려진 한계: 초록 기반 식별의 구조적 미탐

이 분야에서 벤치마크 이름은 **초록보다 표에 등장**한다. 예를 들어 OpenVLA(2406.09246)의 초록에는 "LIBERO"가 없고, 본문 Table 12에만 있다. π0·π0.5 논문은 LIBERO를 아예 보고하지 않는다(각 0회, `research/vla-reproducibility-audit-r1.md`에서 확인). 따라서 초록 질의만으로는 2023–2024년 모델 논문이 체계적으로 과소 식별된다. 이를 보정하기 위해 두 장치를 병행했다.

1. **Q10**: 기간을 2023–2025로 고정한 모델 논문 질의(554건).
2. **known-item 검색**: brief에 명시된 30개 모델명을 arXiv `ti:` 질의로 확인(17건 실존 확인, `sources/seed_verification.json`·`known_item_resolution.json`).

---

## 3. 스크리닝(Screening)과 적격성(Eligibility)

### 3.1 단계별 편수 (R2 기준)

| 단계 | 편수 | 처리 |
|---|---|---|
| 식별(중복 제거) | **2,692** | 10개 질의 + known-item 병합 |
| 1차 스크리닝: 기간 내 + 초록에 벤치마크명 또는 모델 질의(Q10)·시드 | **1,958** | 기간 2023-01-01~2026-12-15 |
| 전문 확보 | **1,933** | HTML/ar5iv/PDF. 25편은 형식 오류·미확보로 제외 |
| 전문 형식 오류로 제외 | 2 | HTML·PDF 모두 실패 |
| 적격성 1: cs.RO 포함 | 1,739 | 비로봇 192편 제외 |
| 적격성 2: 벤치마크 결과 표 존재(느슨한 판정) | **695** | 표 미검출 1,044편 제외(1,739−1,044) |
| 적격성 2': LIBERO 4-suite 표가 **열 정렬까지 엄격히** 확인된 논문 | **488** | 인용 감사 모집단(4.2절). R2에서 재확인, 변동 없음 |
| **전문 정독 평가(R2)** | **87** | 1차 표본 63편 + 확장 블록 24편. 연도별 3/26/27/31 |
| **최종 코딩 포함** | **72** | 1차 표본에서 46편, 확장 블록에서 20편, 표본 외 known-item 6편. 연도별(최신 arXiv 버전 기준) 0/12/22/38 |

비율은 87 − 21 = 66편(표본 프레임) + 6편(프레임 밖 known-item) = 72편으로 맞는다. 다만 87편과 72편의 연도 구성은 다르고(3/26/27/31 vs 0/12/22/38), 프레임 밖 6편이 각자의 연도를 가져가므로 **연도별 차이를 제외율로 읽을 수 없다**. 코딩 72편의 연도는 2026-12-16 재추출에서 `pub`을 최신 버전 기준으로 정정한 값이다(27편 변경, 2023층은 0편이 됨). `prisma_final.json`은 두 분해를 `by_year_assessed`·`by_year_coded`로 나눠 저장하고 `assessment.accounting`에 87−21+6=72 검산을 남겼다.

### 3.2 적격 기준(사전 정의)

- **E1 기간**: 2023-01-01 ~ 2026-12-15, arXiv 최신 버전.
- **E2 로봇**: arXiv 카테고리에 `cs.RO` 포함.
- **E3 벤치마크**: LIBERO(4 suite)·CALVIN(ABC→D)·SIMPLER(SimplerEnv) 중 1개 이상의 **성공률(또는 평균 완수 길이) 수치를 논문 본문·표에 보고**.
- **E4 전문 확보 가능**(HTML/ar5iv/PDF).
- **E5 모델 유형**: 논문의 주된 기여가 **정책 모델 또는 그 학습·추론 방식**이고, 위 벤치마크에서 **그 모델 자신의** 수치를 보고. 다음은 제외: (a) 서베이·벤치마크·데이터셋 논문, (b) 공격·방어·순수 분석 논문, (c) LLM 추론·계획·에이전트 모듈만 있는 논문, (d) 벤치마크 수치를 인용만 하고 자체 결과가 없는 논문.

### 3.3 표집 설계

#### (1) 1차 표본 63편 (R1에서 결과 확인 전에 고정)

| 층 | 모집단 | 표집 | 편수 |
|---|---|---|---|
| 2023–2024 | 29 | **전수** | 29 |
| 2025 | 160 | 무작위 15 (`random.Random(20261215)`, id 정렬 후 `sample`) | 15 |
| 2026 | 506 | 무작위 15 (동일 seed) | 15 |
| known-item 추가 | brief 명시 모델 중 적격이나 미추출 | SmolVLA·BitVLA·X-VLA·CoT-VLA | 4 |
| 합계 | | | **63** |

#### (2) 확장 블록 24편 (R2, `scripts/extend_sample.py`)

같은 seed(20261215)의 **같은 RNG 스트림을 이어서** 잔여 풀에서 추가 추출했다. 1차 표본을 먼저 그대로 재현한 뒤(2023·2024 전수 → 2025 15 → 2026 15), 스트림을 계속 소비해 2025 잔여 145편에서 8편, 2026 잔여 491편에서 16편을 뽑았다. 따라서 1차 표본은 문자 그대로 보존되고, 확장분만 새로 더해진다. 결과는 `sources/sample_extension.json`에 기록했다.

| 층 | 잔여 풀 | 추가 표집 | 편수 |
|---|---|---|---|
| 2025 | 145 | 무작위 8 | 8 |
| 2026 | 491 | 무작위 16 | 16 |
| 합계 | | | **24** |

확장 규모(8·16)는 코딩 착수 전에 정했다. 최소 60편 확보를 목표로 87편 평가를 계획했고, 실제 코딩은 72편에서 끝났다(제외 21편 중 D=0).

#### (3) 표본 외 known-item 6편

SpatialVLA(2501.15830)·DexVLA(2502.05855)·NORA-Long(2504.19854)·WorldVLA(2506.21539)·RoboFlamingo(2311.01378)·DeeR-VLA(2411.02359). 모두 brief에 명시된 모델이며 **표집 확률이 1이 아니므로 편향 방향을 Discussion/Limitations에서 논의**한다(최신·대형·인용 상위 모델 쪽으로 치우칠 수 있음). R2에서 WorldVLA·RoboFlamingo·DeeR-VLA 3편을 새로 해소해 Appendix B의 "추출 미완" 항목을 모두 닫았다.

### 3.4 전문 평가 제외 사유 (R2: 21편, D=0)

| 사유 | 1차 표본 | 확장 블록 | 합계 |
|---|---|---|---|
| A 서베이·벤치마크 논문 | 4 | 0 | **4** |
| B 정책 모델을 제안하지 않는 논문(에이전트·계획·공격·분석) | 9 | 2 | **11** |
| C 대상 벤치마크(LIBERO 4-suite) 수치를 보고하지 않음 | 4 | 2 | **6** |
| D 이번 추출 단계에서 수치 표를 확정하지 못함 | **0** | **0** | **0** |
| 합계 | 17 | 4 | **21** |

**D=0의 근거(추출 미완 20편 해소, 2025-08~2026-11 논문).** R1에서 D로 남았던 20편을 ① 기존 `sources/fulltext`·`sources/evidence`의 HTML 표 재추출, ② 전문이 없던 16편의 arXiv HTML/ar5iv 재수집(`fetch_fulltext.py`), ③ 새 보조 스크립트 `scripts/digest.py`(4-suite 표 + 평가 프로토콜 문장 + 모델 크기 문장 압축 출력)로 처리했다. 20편 중 **17편은 코딩으로 편입**했고, 나머지 3편은 논문 자체를 다시 읽어 **사유를 정정**했다.

| arXiv | 모델 | R1 사유 | R2 판정 | 근거 |
|---|---|---|---|---|
| 2606.30613 | SPARK (Anchored Robotic Keypoints) | D | **B** | 학습 정책이 없는 LLM 플래너+프로그램 실행 시스템("no learned policy at runtime"), LIBERO-PRO 6셀만 보고 |
| 2610.02459 | OpenRUA | D | **B** | Claude Code 기반 로봇-사용 에이전트(RUA), 학습된 정책 없음 |
| 2411.07223 | Grounding Video Models | D | **C** | LIBERO 8-태스크 부분집합의 과제별 성공률만 있고 4-suite 수치·표가 없음 |

확장 블록의 제외 4편도 사유를 명시했다: 2611.32093(MARGIN)·2612.22199(Emerge-ICL)은 학습 정책 없는 에이전트/B, 2505.13144·2505.07395는 LIBERO 4-suite 없이 CALVIN만 보고(C, CALVIN 값은 표 단위·산출식이 확정되지 않아 공란 처리).

### 3.5 부분 코딩(4-suite 미충족)

2편은 정책 모델로 적격이고 LIBERO 수치를 보고하지만 **4-suite 표에 Long을 싣지 않았다**: StructRL(2609.36352, Spatial/Object/Goal), HaWMPO(2609.09941, Spatial/Object/Goal). HaWMPO는 4-suite 완전사례에서 제외되지만, StructRL은 별도 LIBERO-Long 표(GR00T-N1.5 + StructRL 96.6)가 있어 2026-12-16 재추출에서 Long을 추가했고 완전사례로 들어간다. 따라서 완전사례는 60편이다.

---

## 4. 자료 추출(Extraction)

### 4.1 코딩 항목과 정의 (37필드)

| 항목 | 정의·규칙 |
|---|---|
| arXiv ID / 출판월 | 최신 버전 기준 게재 연·월 (`pub`). 첫 투고 연·월은 `pub_v1`에 함께 보관해 연도 규칙 민감도를 계산한다 |
| 백본 | 논문이 밝힌 VLM/LLM 구성(예: Prismatic-7B, PaliGemma-3B) |
| 액션 헤드 | `discrete_token` / `discrete_diffusion`(이산 토큰 확산) / `flow_matching` / `diffusion` / `l1_regression` / `regression` / `autoregressive` / `na` |
| 파라미터 수 | 논문이 **모델 규모로 제시한** 총 파라미터(B). 백본 규모만 제시된 경우 그 값과 근거를 `note`에 남긴다. 두 구성요소로만 서술되어 총계가 불명하면 공란 |
| 청크 크기 | action horizon/chunk size. 미기재 공란 |
| 태스크당 에피소드 수 | "per task" 기준. suite 총계·전체 시행 수만 있고 **논문이 태스크 수로 나누는 것을 명시하지 않으면 공란** |
| 시드 수 | 학습·평가 시드 수(논문 표기 기준) |
| max_steps | 최대 에피소드 길이. **기재 여부와 값을 분리 기록** |
| 전처리 명시 | 리사이즈·크롭·증강·정규화 중 하나라도 수치와 함께 서술되면 1 |
| 시뮬레이터 버전 | mujoco/robosuite/LIBERO 버전 문자열이 있으면 1 |
| proprio / wrist | 사용 여부. "사용하지 않음"을 명시한 경우 0, **무언급은 공란** |
| FT 방식 | `per_suite`(suite별 정책) / `multi_task`(통합 1정책) / `single_task`. 무언급은 공란 |
| LIBERO 4 suite | Spatial/Object/Goal/Long 각각, 그리고 논문이 인쇄한 평균 |
| SIMPLER / CALVIN | SIMPLER 평균(태스크 집합 주석), CALVIN 평균(평균 완수 길이/5단계 성공률 단위 구분) |
| note / table | 값의 출처 표 번호와 주의사항(단위·열 순서·프로토콜 불일치) |

**R2에서 명문화한 규칙 3가지**(R1 코딩과의 차이를 투명하게 남긴다):

1. `params_b`는 논문이 모델 규모로 제시한 값만 쓴다(백본 규모 표기는 허용하되 `note`에 근거 기록). 비디오 월드모델 5B + action DiT 1B처럼 총계가 불명한 서술은 공란. 이 때문에 신규 40편 중 12편이 공란이다.
2. `ep_per_task`는 논문이 태스크당 수치를 직접 말한 경우만 채운다(예: "50 episodes per task"). "500 rollouts per suite", "2,000 trials across 40 tasks"는 나눗셈을 하지 않는다. R1의 OpenVLA(500 trials/suite ÷ 3 seed = 50/task) 같은 기재는 이 규칙보다 관대했으므로, R2 신규분과 기준선 사이에 이 필드의 엄격도 차이가 있다(Limitations 9).
3. `ft`(학습 방식)는 "suite별 정책", "통합 1정책"이 명시된 경우만 채운다. 회귀에서 `multitask` 더미는 공란을 0으로 두므로(기준선과의 비교 가능성 유지), 공란이 많은 R2 구간에서는 multitask 계수가 **0 방향으로 희석**된다. 완전사례 60편 중 ft 기재는 33편, multi_task는 15편이다.

### 4.2 인용 감사(표 수준 정량)

코딩 표와 별개로, 전문을 확보한 **1,933편 전체**를 기계적으로 스캔해 두 가지를 측정했다(`scripts/citation_audit.py`). R2에서 코퍼스·파서는 변경하지 않았으므로 이 절의 수치는 R1과 동일하다.

1. **내부 산술 일관성**: LIBERO 4-suite 표에서 인쇄된 "Average"와 4개 suite 평균의 차이(허용 0.55%p).
2. **출처 추적(provenance)**: 다른 논문이 인용한 표준 모델(π0, π0.5, π0-FAST, Octo, OpenVLA, OpenVLA-OFT, GR00T-N1, SmolVLA, SpatialVLA)의 4-suite 값이 **1차 출처 값과 일치하는지**. 1차 값은 이 감사에서 직접 확인한 값만 사용했고, 1차 논문에 해당 표가 없는 모델은 `value_in_primary_paper=false`로 표시했다.

파서는 (a) 헤더에 suite명 3개 이상, (b) 4개 suite 열의 **연속 정렬**(`long`−`spatial`=3), (c) rank 열이 없는 표, (d) 헤더와 데이터 행의 셀 수 일치, 네 조건을 모두 만족하는 표만 처리한다. 조건을 만족한 논문은 488편, 행은 5,822개다. 엄격한 조건 때문에 **일부 실제 표가 누락**되지만(재현율 < 정밀도), 인쇄된 값을 잘못 읽는 위험을 줄이는 쪽을 택했다.

### 4.3 검증 등급

- **[A]** arXiv HTML/PDF 본문·표, 저장소 raw 파일에서 직접 확인.
- **[A-계산]** [A] 값에 대한 산술(평균·차이·비율).
- **[A-이슈]** GitHub Issue 사용자 보고(원저자 미확인) — 정량 분석에서 제외, Discussion에서만 인용.
- **[해석]** 위 근거로부터의 추론.

### 4.4 추출 품질 점검 (R2 + 전수 재추출: 코딩 72편, 4-suite 60편)

| 점검 | 결과 |
|---|---|
| "논문 인쇄 평균" vs "4 suite 산술 평균" (59편) | 평균 절대차 **0.12%p**, 최대 2.79%p, 상관 **0.999**, 0.5%p 초과 3편 |
| 4-suite 표 자체 검산(1,933편·5,822행 기계 감사) | 325행(5.6%)에서 인쇄 평균 ≠ 산술 평균 |
| 신규 40편의 표 출처 기록 | 전 레코드에 `table`(표 번호)와 `note`(열 순서·단위·프로토콜 주의) 기입 |
| **블라인드 재코딩(2026-12-16)** | 20편 · 4-suite 72셀 정확 93.1%(MAE 1.18%p, ICC 0.861), 대표 모델 선택이 갈린 2편을 뺀 67셀 **100%** · 헤드 κ 0.474 · proprio κ 0.361 · 청크 κ 0.300 · 연도 κ 0.643 |
| **재코딩이 적출한 누락** | 원 코딩이 공란으로 둔 값 15건(청크 7편, proprio 4건, 4-suite 2편: QAIL 표 3·StructRL LIBERO-Long 96.6) |
| **72편 전수 재추출(2026-12-16)** | 셀 69개·논문 48편 정정: 출판 연·월 27, 청크 13, proprio 12, 액션 헤드 5, 4-suite 행 2(5셀)+인쇄 평균, 시드 2, ep/task 1, 파라미터 1, 손목 1. 완전사례 58→**60편**, 청크 결측 79.2→**61.1%** |
| **pytest(2026-12-16)** | `tests/test_meta_regression.py` 41개 전원 통과. 적출 결함 2건 수정(전역 `y` 덮어쓰기, Shapley 가중치 누락) |

R1(22편, 평균 절대차 0.25%p, 상관 0.998)에 비해 **표본이 2.7배로 늘면서 옮김 오류 지표는 오히려 개선**됐다(0.12%p, 0.999). 즉 값 전사 과정의 오류는 작고, 남는 불일치는 **논문이 스스로 인쇄한 평균이 suite 평균과 어긋나는 경우**(59편 중 3편)와 코퍼스 전체의 5.6%다.

---

## 5. 프로토콜 이탈과 변경 기록

| 시점 | 변경 | 이유 |
|---|---|---|
| 검색 설계 | `abs:SIMPLER`(비인용) → `abs:"SimplerEnv"` | 16,795건 노이즈 |
| 식별 | Q10(2023–2025 모델 질의) 추가 | 초록 기반 식별이 2023–2024 모델 논문을 과소 포함 |
| 코딩 대상(R1) | 적격 695편 전수 → 층화 표본 63편 정독 | 695편 수기 정독은 단일 실행에서 불가. 표집 규칙을 결과 확인 전에 고정하고 seed 공개 |
| 코딩 추가(R1) | SpatialVLA·DexVLA·NORA-Long 3편 표본 외 추가 | brief 명시 모델. 편향 가능성은 Limitations에 명시 |
| 통계(R1) | 3블록(프로토콜·모델·보고완전성) R² 분해로 확장 | 누락 지시자가 결과와 강하게 연관되어 별도 블록으로 분리하지 않으면 해석이 왜곡됨 |
| **표본 확장(R2)** | 1차 표본 63편 + 확장 블록 24편 = **평가 87편** | 자유도·검정력 보강. 1차 표본은 그대로 두고 같은 seed 스트림을 이어 추가 |
| **사유 재분류(R2)** | D 3편 → B 2편(2606.30613, 2610.02459)·C 1편(2411.07223) | 전문 재검토 결과 "수치 표 미확정"이 아니라 "학습 정책 없음/4-suite 수치 없음"이 정확한 사유 |
| **코딩 규칙 명문화(R2)** | `params_b`·`ep_per_task`·`ft`의 공란 기준을 4.1에 고정 | 신규 40편에서 추정을 배제하기 위해. 기준선과의 엄격도 차이는 Limitations 9 |
| **통계 추가(R2)** | Cook's D 영향력 진단 + D>4/n 제외 민감도 | 상위 1편(DLR)이 결과를 크게 움직여 강건성 보고가 필요 |
| **헤드 라벨 추가(R2)** | `discrete_diffusion`(이산 토큰 확산) 신설 | 연속 헤드 플래그(`head_continuous`)에는 포함되지 않도록 분리 |
| **헤드 라벨 재코딩(2026-12-15)** | `l1_regression` 4편(완전사례 3편) → `regression`(연속). `discrete_diffusion`(2508.20072)은 이산 유지 | 멤버십 테스트가 세 라벨만 나열하고 나머지를 모두 이산으로 처리해 L1 회귀 헤드가 이산으로 들어갔다. 4.1 정의대로 연속으로 되돌리고, 알 수 없는 라벨에서는 예외를 낸다 |
| **Shapley 가중치 수정(2026-12-16)** | 개별 변수 분해를 균등 부분집합 평균 → 정확한 Shapley 가중치 k!(n-k-1)!/n! | pytest 적출: 여섯 값의 합 0.282가 6변수 결합 R²(0.289)에 미달해 효율성 공리가 깨져 있었다. 수정 후 share가 결합 R²와 일치, 순위와 블록 LMG는 불변 |
| **모듈 전역 `y` 수정(2026-12-16)** | 연도별 출력 루프 변수 `y` → `yr` | 루프가 모듈 전역 종속변수 배열 `y`를 문자열 '2026'으로 덮어써 import 재사용 시 분석이 깨졌다. 산출물 영향 없음(재실행 바이트 동일) |
| **72편 전수 재추출(2026-12-16)** | `scripts/reextract_audit.py`(72편 기계 감사) + `apply_reextraction.py`(정정 적용), 근거는 `sources/reextraction_changelog.md` | 블라인드 재코딩이 적출한 '인쇄된 값을 공란으로 둠' 패턴을 전수로 확인. 셀 69개·논문 48편 정정. 4-suite 완전사례 58→60, 청크 결측 79.2→61.1%. `pub`을 최신 버전 규칙으로 통일(27편)하고 `pub_v1`을 추가해 규칙 민감도를 병기 |
| **블라인드 재코딩(2026-12-16)** | 무작위 20편을 AI 에이전트가 원문만 보고 재코딩(사람 제2 코더 아님). 표집 전 노출 2편 제외(프레임 70편), 시드 20261216, 비층화 | 단일 코더 한계(7.4)의 최소 검증. 4-suite 전사는 정확, 헤드·proprio·청크·연도는 중간 수준, 누락 15건. 이 재코딩의 신호를 72편으로 넓힌 전수 재추출을 별도로 수행(아래 행) |
| known-item 해소(R2) | WorldVLA·RoboFlamingo·DeeR-VLA 3편 코딩 추가 | Appendix B의 "추출 미완" 항목을 닫기 위해 |

---

## 6. 재현 방법

```bash
cd studies/2026-12-vla-eval-control/r1-libero-meta-regression
python3 scripts/arxiv_search.py        # Q1–Q5 (식별 1차)
python3 scripts/identify_expand.py     # Q6–Q9 + 시드 확인
python3 scripts/identify_fix.py        # Q8b, Q10 + 노이즈 질의 제거
python3 scripts/build_evidence.py      # 1,933편 전문 증거 추출
python3 scripts/eligibility_sample.py  # 적격성·층화 표본(1차 63편)
python3 scripts/extend_sample.py       # 확장 블록 24편(같은 seed 스트림)
python3 scripts/fetch_fulltext.py ID…  # 표본·확장분 전문 보강(없는 편만)
python3 scripts/digest.py ID…          # 코딩용 다이제스트(4-suite 표·프로토콜 문장)
python3 scripts/citation_audit.py      # 인용·산술 감사(488편/5,822행)
python3 scripts/build_csv.py           # 코딩 표 생성(coding.jsonl + coding2.jsonl → vla_60plus_extraction.csv)
python3 scripts/meta_regression.py     # 결측·회귀·R² 분해·분산 분해·기준선 비교
python3 -m pytest tests -q            # 분석 스크립트 단위 테스트 41개(LMG 합=R², 결측 대체, 헤드 분류, 3수준/로짓, Cook, 결정성)
python3 scripts/blind_sample.py        # 블라인드 재코딩 표본 20편(시드 20261216, 프레임 70편)
python3 scripts/blind_digest.py        # 표본 20편 원문 다이제스트(코딩 CSV 미열람)
python3 scripts/blind_compare.py       # 일치율·Cohen's κ·불일치 원인 → blind_recoding_results.json/.md
python3 scripts/prisma_flow.py         # PRISMA 최종 편수(87 → 72, D=0 검증 포함)
```

- 의존성: `numpy`, `scipy`, `lxml`, `requests`, `PyMuPDF`(PDF 대체 파싱), Python 3.12. `pandas`는 쓰지 않는다.
- 수기 코딩 원자료: `coding.jsonl`(R1 32편) + `coding2.jsonl`(R2 40편, `scripts/records_r2.py`에 배치별 레코드로 보존).
- 블라인드 재코딩: `sources/blind_recode_sample.json`(표본 기록), `blind_coding/digests/*.txt`(원문 다이제스트), `blind_coding/agent_codes.jsonl`(재코딩 값), `blind_recoding_results.json`·`blind_recoding_report.md`(일치도·κ·불일치 원인), `blind_coding/arxiv_meta.json`(arXiv API 버전 날짜).
- 원자료: `sources/search_all.json`(2,692 레코드), `sources/evidence/*.json`(1,933편 표·프로토콜 문장), `sources/fulltext/*.json`(979편 전문), `sources/sample_extension.json`, `sources/citation_audit.json`, `sources/prisma_final.json`.

---

## 7. 이 프로토콜의 한계(먼저 밝힘)

1. **표본은 전수가 아니다.** 적격 695편 중 87편을 정독해 66편을 코딩했고, 표본 외 known-item 6편을 더해 총 72편이다. 비율 추정에는 표집오차가 있고, 2023–2024층은 전수·2025·2026층은 무작위라 연도별 정밀도가 다르다.
2. **초록 기반 식별의 구조적 미탐**이 남아 있다. 벤치마크명이 초록에 없는 2023–2024년 논문은 Q10·known-item으로만 잡힌다.
3. **자동 파서의 재현율 손실**. 엄격한 열 정렬 조건 때문에 실제 4-suite 표 일부가 인용 감사에서 빠졌다. 보고된 비율은 "파서가 확정한 표" 기준이다.
4. **사람 제2 코더 없음**. 수기 코딩은 1인이 수행했고 사람 이중 코딩·κ가 없다. 2026-12-16에 AI 에이전트가 20편을 블라인드 재코딩했고(`blind_recoding_report.md`), 4-suite 전사는 대표 모델을 고정하면 67셀 100% 재현되나 헤드(κ 0.474)·proprio(κ 0.361)·청크(κ 0.300)·연도(κ 0.643)는 중간 수준이다. 같은 서면 규칙을 읽은 재코더이므로 사람 일치도의 상한이며 이중 코딩을 대신하지 않는다. 이 재코딩이 원 코딩의 누락 15건을 적출했고, 그 신호로 2026-12-16에 72편 전수 재추출을 수행해 69셀을 정정했다(4.5절). 재추출도 AI 에이전트의 작업이므로 사람 이중 코딩을 대신하지 않는다.
5. **버전 고정 없음**. 논문은 검색일의 최신 arXiv 버전을 코딩했다. 예: TinyVLA(2409.12514) 최신 버전에는 LIBERO가 등장하지 않아 제외했는데, 초기 버전에는 있었을 수 있다.
6. **결과 확인 후 코딩 대상의 추가 확정**. 확장 블록 24편 중 20편만 코딩됐다(4편은 C/B). 확장분에서 4-suite 표가 명확한 논문이 코딩으로 남는 선택 효과가 있으므로, 확장 구간의 포함률(20/24)은 분야 전체의 포함률 추정치가 아니다.
7. **기준선과의 엄격도 차이**. 4.1의 규칙 1~3은 R2 구간에만 엄격히 적용됐다. 따라서 필드별 결측률 변화(%p)에는 실제 보고 관행 변화와 코딩 규칙 변화가 섞여 있다(특히 `ft` +37.5%p, `proprio` +18.8%p).
8. **앵커 이상치**. 2511.19528(DLR)은 데모 없이 RL로 사전학습한 정책으로 LIBERO 평균 16.74%p이며, Cook's D 0.259로 다른 모든 논문을 압도한다. 이를 제외하면 M5의 R²가 0.201→0.422로 오른다(`meta_regression_results.out`의 영향력·민감도 줄). 4-suite 완전사례 통계는 이 1편에 민감하다.
