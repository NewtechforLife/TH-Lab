# 블라인드 재코딩 일치도 (에이전트 제2 코더, 사람 아님)

> **후속(2026-12-16)**: 이 재코딩이 적출한 누락 패턴을 72편 전체로 넓힌 전수 재추출을 수행했다
> (`scripts/reextract_audit.py`, 변경 내역 `sources/reextraction_changelog.md`). 셀 69개·논문 48편이
> 정정되어 완전사례 58→60편, 청크 결측 79.2→61.1%가 됐다. 아래 수치는 재코딩 시점의 원 코딩을
> 기준으로 한 기록이며, 현행 코딩값은 `vla_60plus_extraction.csv`다.

표본 20편 · 시드 20261216 · 프레임 70편(표집 전 노출 2편 제외) · 단순 무작위(비층화)

| 항목 | 일치율 | Cohen's κ | n |
|---|---|---|---|
| head (continuous/discrete) | 80.0% | 0.474 | 20 |
| head (raw label, 3-4 levels) | 65.0% | 0.504 | 20 |
| chunk size reported | 65.0% | 0.300 | 20 |
| proprioception (yes/no/unreported) | 65.0% | 0.361 | 20 |
| year (latest version) | 80.0% | 0.643 | 20 |

4-suite 점수 72셀: 정확 일치 93.1%, ±0.5%p 이내 93.1%, ±1.0%p 이내 93.1%, MAE 1.183%p, ICC(2,1) 0.861, Spearman 0.912

| suite | 양쪽 기재 | 정확 | ±0.5 | MAE | ICC(2,1) |
|---|---|---|---|---|---|
| spatial | 18 | 17 | 17 | 0.694 | 0.851 |
| object | 18 | 17 | 17 | 0.6 | 0.857 |
| goal | 18 | 17 | 17 | 1.078 | 0.78 |
| long | 18 | 16 | 16 | 2.361 | 0.841 |

## 불일치 사례

### head 이산/연속: 4건
- `2505.06111` agent=discrete_token vs coded=regression — **recoder-ambiguity** 잠재 액션 토큰을 자가회귀 생성한 뒤 L1 디코더로 연속 액션을 냄. 토큰 측/디코더 측 중 무엇을 헤드로 볼지 원문이 갈린다(원 코딩 regression도 방어 가능).
- `2509.06951` agent=flow_matching vs coded=discrete_token — **coder-misread** 원문: 'a flow-matching objective in continuous action space', 표에도 Denoise Steps=10. 원 코딩 discrete_token은 VQ 토큰을 쓰는 생성 전문가(월드모델)와 액션 전문가를 혼동한 것으로 보인다.
- `2510.00600` agent=l1_regression vs coded=autoregressive — **coder-misread** 원문: 'we chose to implement HyT in combination with the OFT fine-tuning recipe, which employs action chunking and continuous actions prediction (L1 head)'. 256-bin 문장은 일반 VLA(OpenVLA) 서술이다.
- `2610.22146` agent=l1_regression vs coded=discrete_token — **model-choice** 논문이 OpenVLA와 OpenVLA-OFT 두 백본에서 평가. 원 코딩은 OpenVLA(H=1·토큰), 재코딩은 OFT(L1·H=8)를 대표로 삼았다.

### head 라벨: 7건
- `2409.09016` agent=regression vs coded=diffusion — **label-granularity** 액션 헤드는 MSE 회귀(연속)이고 diffusion은 시각 플래너(월드모델)다. 원 코딩은 diffusion으로 적었다.
- `2505.06111` agent=discrete_token vs coded=regression — **recoder-ambiguity** 잠재 액션 토큰을 자가회귀 생성한 뒤 L1 디코더로 연속 액션을 냄. 토큰 측/디코더 측 중 무엇을 헤드로 볼지 원문이 갈린다(원 코딩 regression도 방어 가능).
- `2509.06951` agent=flow_matching vs coded=discrete_token — **coder-misread** 원문: 'a flow-matching objective in continuous action space', 표에도 Denoise Steps=10. 원 코딩 discrete_token은 VQ 토큰을 쓰는 생성 전문가(월드모델)와 액션 전문가를 혼동한 것으로 보인다.
- `2510.00600` agent=l1_regression vs coded=autoregressive — **coder-misread** 원문: 'we chose to implement HyT in combination with the OFT fine-tuning recipe, which employs action chunking and continuous actions prediction (L1 head)'. 256-bin 문장은 일반 VLA(OpenVLA) 서술이다.
- `2609.24274` agent=l1_regression vs coded=regression — **label-granularity** l1_regression과 regression은 같은 연속 클래스다(연속/이산 플래그는 일치).
- `2610.22146` agent=l1_regression vs coded=discrete_token — **model-choice** 논문이 OpenVLA와 OpenVLA-OFT 두 백본에서 평가. 원 코딩은 OpenVLA(H=1·토큰), 재코딩은 OFT(L1·H=8)를 대표로 삼았다.
- `2611.10443` agent=l1_regression vs coded=regression — **label-granularity** 원문은 'ℓ1 regression' — 연속/이산 플래그는 일치하고 라벨 표기만 다르다.

### chunk: 8건
- `2504.19854` agent=5 vs coded=None — **coder-omission** 원문: 'NORA-Long ... action chunk size of 5'(NORA는 1).
- `2505.06111` agent=12 vs coded=None — **coder-omission** 원문: 'we use a chunk size of 12 in practice'.
- `2509.06951` agent=30 vs coded=None — **recoder-ambiguity** 표 13 'Action Chunk Size' 행이 평탄화되어 LIBERO 열 값(30)을 확신하기 어렵다. 재코딩도 low confidence.
- `2511.14659` agent=5 vs coded=None — **coder-omission** 원문: 'we use the exact same horizon length as NORA-Long, i.e N=5'.
- `2609.24274` agent=50 vs coded=None — **coder-omission** 원문: 'maps two camera views, robot state, and an instruction to a 50-action chunk'.
- `2610.22146` agent=8 vs coded=1.0 — **model-choice** 원 코딩 OpenVLA(H=1), 재코딩 OFT(H=8). 위 head 항목과 같은 원인.
- `2611.29096` agent=50 vs coded=None — **coder-omission** 원문: 'SmolVLA and π0.5 generate 50-action chunks'.
- `2611.30534` agent=50 vs coded=None — **coder-omission** 원문: 'π0.5 ... predicts chunks of H=50 actions'.

### proprio: 7건
- `2412.01034` agent=unreported vs coded=no — **coder-misread** 원 코딩 0(미사용)이지만 해당 문장은 없다. 기저 OpenVLA 입장도 아님 — 무언급이 정확.
- `2509.06951` agent=yes vs coded=unreported — **coder-omission** 모델식에 proprioception q_t가 입력으로 들어간다.
- `2608.09730` agent=no vs coded=unreported — **recoder-ambiguity** 입력은 'RGB views + language'로만 서술 — 미사용으로 읽었으나 명시적 부정은 아니다.
- `2609.24274` agent=yes vs coded=unreported — **coder-omission** 'robot state'/'end-effector state'가 입력에 포함된다.
- `2610.22146` agent=unreported vs coded=no — **coder-misread** 압축 기법 논문이라 proprio를 '향후 방향'으로만 언급 — 0으로 적을 근거는 없다.
- `2611.29096` agent=yes vs coded=unreported — **coder-omission** proprioceptive state가 조건 입력에 포함된다.
- `2611.30534` agent=yes vs coded=unreported — **coder-omission** 문맥 c_t=(o_t,p_t)에 상태 p_t가 들어간다.

### year: 4건
- `2507.05116` agent=2026 vs coded=2025 — **rule-difference** v5가 2026-07 갱신. 프로토콜은 '최신 버전' 기준인데 원 코딩은 v1 연도(2025)를 썼다.
- `2510.00600` agent=2026 vs coded=2025 — **rule-difference** v2 2026-05. 원 코딩 v1(2025-10).
- `2511.18082` agent=2026 vs coded=2025 — **rule-difference** v3 2026-04. 원 코딩 v1(2025-11).
- `2512.16811` agent=2026 vs coded=2025 — **rule-difference** v2 2026-04. 원 코딩 v1(2025-12).

### 4-suite: 9셀
- `2412.01034` spatial: agent 84.4 vs coded None — **coder-omission** 표 3이 4 suite를 모두 인쇄한다(QAIL+QBC 84.4/83.6/76.4/50.4, 평균 73.1). 원 코딩은 다른 표의 LIBERO-Long 한 값(47.8)만 기록했다.
- `2412.01034` object: agent 83.6 vs coded None — **coder-omission** 같은 원인(표 3 미확인).
- `2412.01034` goal: agent 76.4 vs coded None — **coder-omission** 같은 원인(표 3 미확인).
- `2412.01034` long: agent 50.4 vs coded 47.8 — **coder-omission** 원 코딩 값 47.8은 다른 표의 QAIL+QBC 행이다. 표 3의 같은 행은 50.4다.
- `2609.36352` long: agent 96.6 vs coded None — **coder-omission** LIBERO-Long 전체(Overall) 성공률 96.6이 표 1에 인쇄되어 있다. 원 코딩은 4-suite 표에 없다는 이유로 Long을 공란 처리했다.
- `2610.22146` spatial: agent 97.8 vs coded 85.3 — **model-choice** 원 코딩 OpenVLA 백본, 재코딩 OpenVLA-OFT 백본.
- `2610.22146` object: agent 98.0 vs coded 87.2 — **model-choice** 같은 원인.
- `2610.22146` goal: agent 97.0 vs coded 77.6 — **model-choice** 같은 원인.
- `2610.22146` long: agent 93.1 vs coded 53.2 — **model-choice** 같은 원인.

## 불일치 원인 집계

- coder-omission: 15
- model-choice: 7
- coder-misread: 6
- recoder-ambiguity: 4
- rule-difference: 4
- label-granularity: 3

## 민감도: 대표 모델 선택이 갈린 2편 제외 → 67셀, 정확 100.0%, ±0.5 100.0%, MAE 0.0, ICC(2,1) 1.0

## 완전사례 영향: 원 코딩 58편, 되살릴 수 있는 논문 ['2412.01034', '2609.36352'] → 상한 60편. 표본 20편 중 2편(QAIL 2412.01034, StructRL 2609.36352)은 원 코딩이 공란으로 둔 4-suite 값을 논문이 실제로 인쇄하고 있다. 표본 비율(2/20)을 전체로 외삽하면 완전사례 58편은 하한이고 실제는 60편 안팎일 수 있다.
## 해석과 한계

- 재코더는 **사람이 아니라 AI 에이전트**이며, 원 코딩과 같은 서면 규칙을 읽고 일했으므로 위 일치도는 사람 제2 코더가 도달할 값의 **상한**이다. 이중 코딩을 대신하지 않는다.
- 4-suite 값 전사는 대표 모델 선택이 갈린 2편(QAIL·FastVLA)을 빼면 67셀 전부 일치한다. 즉 값 옮김 오류는 없고, 불일치는 대부분 '무엇을 코딩 대상으로 삼았는가'와 '원문의 어느 표를 읽었는가'에서 온다.
- 가장 큰 오류군은 **코더 누락**(15건)이다. 원 코딩이 비워 둔 값이 원문에 인쇄되어 있었으므로, 결측률 수치(특히 청크 79.2%)와 완전사례 58편은 각각 상한·하한으로 읽어야 한다.
- κ는 유병률에 민감하다. 예컨대 헤드 플래그는 20편 중 12편이 연속이라 우연 일치 기대값이 높아 κ(0.474)가 일치율(80.0%)보다 낮다.

