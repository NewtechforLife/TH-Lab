# VLA 통제 재현 실험 키트 (vla-controlled-repro-kit)

**같은 체크포인트를, 프로토콜만 바꿔서 다시 잰다.** 외부 GPU 서버(A100 / RTX 4090 / L40S)에서
바로 돌려 LIBERO 성공률이 **에피소드 수 · max_steps · 전처리 · MuJoCo 버전 · 시드** 각각에
의해 몇 %p 움직이는지를 분리 측정하고, 그 결과를 논문에 넣을 LaTeX 표까지 자동으로 만든다.

- 근거: `../r1-libero-meta-regression/paper/main.tex` §*Toward a causal follow-up* · §*Proposal: the VLA Reproducibility Card v1.1* (통제 요인 C1~C11·통계 절차), 같은 폴더의 `paper/main.pdf`
- 이 키트가 바꾸는 것: R1의 `[해석]`(프로토콜 차이가 점수를 움직인다) → `[A]`(몇 %p인지 측정된 값)
- 설계 원칙: **체크포인트는 공식 문서로 확인된 것만**, **공개되지 않은 값은 null + 사유**, **합성 데이터는 증거로 쓰지 않음**

---

## 0. 한눈에

| 항목 | 내용 |
|---|---|
| 대상 체크포인트 (확인된 공개본) | `gs://openpi-assets/checkpoints/pi05_libero` · `moojink/openvla-7b-oft-finetuned-libero-spatial` · `HuggingFaceVLA/smolvla_libero` |
| 통제 요인 | `episodes_per_task` 10/20/50 · `max_steps` 기본/280/520/720 · `preprocess` pad vs crop90 · `mujoco` 3.2.6/3.3.3/3.4.0 · `seed` 0/1/2 |
| 핵심 셀(Core Ablation) | **18셀 / 7,900 에피소드 / 약 47 GPU·h (1×A100 추정)** |
| 전체 직교 배열 | 직교곱 1,296 → 같은 프로토콜 162쌍이 접혀 **1,134셀 / 302,400 에피소드 / 약 2,561 GPU·h 추정** — 기본 실행 금지, 정의와 비용만 |
| 1-command 실행 | `./src/run_matrix.sh` (계획→빌드→실행→분석) |
| CPU에서 지금 되는 것 | `python -m pytest -q tests` (69 tests), `--dry-run`, `--backend mock` 전 구간 |
| 산출물 | 에피소드 단위 JSONL, 셀별 Reproducibility Card v1.1, CSV, LaTeX 표 4종, `report.md` |

---

## 1. 무엇을 측정하는가

### 1.1 인과 검증 매트릭스 (`configs/experiment_matrix.yaml`)

기준 셀(anchor)에서 **한 요인만** 바꾼 셀을 만들어 짝지어 비교한다. 그래야 "차이"가 요인 하나에
귀속된다. (여러 요인을 동시에 바꾼 셀은 주효과로 쓰지 않고, 교차 검증용으로만 쓴다.)

| 셀 | 체크포인트 | suite | E/task | max_steps | 전처리 | MuJoCo | seed | 무엇을 보는가 |
|---|---|---|---|---|---|---|---|---|
| **S00** | π0.5 | spatial | 50 | 220(기본) | pad | 3.2.6 | 0 | **기준(anchor)** = 공식 프로토콜 |
| S01 | π0.5 | spatial | 10 | 220 | pad | 3.2.6 | 0 | 에피소드 10회 (C1) |
| S02 | π0.5 | spatial | 20 | 220 | pad | 3.2.6 | 0 | 에피소드 20회 (C1) |
| S03 | π0.5 | spatial | 50 | 520 | pad | 3.2.6 | 0 | max_steps 520 (C2) |
| S04 | π0.5 | spatial | 50 | 720 | pad | 3.2.6 | 0 | max_steps 720 (C2) |
| S05 | π0.5 | spatial | 50 | 220 | **crop90** | 3.2.6 | 0 | 전처리 교체 (C4) |
| S06 | π0.5 | spatial | 50 | 220 | pad | 3.2.6 | **1** | 시드 변동 (C9) |
| S07 | π0.5 | spatial | 50 | 220 | pad | 3.2.6 | **2** | 시드 변동 (C9) |
| S08 | π0.5 | spatial | 50 | 220 | pad | **3.3.3** | 0 | MuJoCo 3.3.3 (C8) |
| S09 | π0.5 | spatial | 50 | 220 | pad | **3.4.0** | 0 | MuJoCo ≥3.4.0 (C8) |
| **L00** | π0.5 | **long** | 50 | 520(기본) | pad | 3.2.6 | 0 | Long 기준 |
| L01 | π0.5 | long | 50 | 720 | pad | 3.2.6 | 0 | Long에서 520→720 (C2) |
| L02 | π0.5 | long | 10 | 520 | pad | 3.2.6 | 0 | Long에서 10회 (C1) |
| O00 | **OFT 7B** | spatial | 50 | 220 | crop90 | 3.2.6 | 0 | OFT 기준(자기 공식 전처리) |
| O01 | OFT 7B | spatial | 50 | 220 | **pad** | 3.2.6 | 0 | OFT에 openpi 전처리 |
| M00 | **SmolVLA** | spatial | 50 | 220 | pad | 3.2.6 | 0 | SmolVLA 기준 |
| M01 | SmolVLA | spatial | 50 | 220 | crop90 | 3.2.6 | 0 | SmolVLA에 OFT 전처리 |
| **V00** | π0.5 | spatial | 50 | 220 | pad | **3.2.3** | 0 | **재현 충실도 점검** (openpi 공식 pin) |

`default` max_steps는 suite 기본값으로 해석된다(spatial 220 / object 280 / goal 300 / long 520).
`episodes_per_task`는 항상 **공식 초기 상태 50개의 앞 n개**(prefix)를 쓴다 — 10회와 50회가 중첩되어
짝지은 비교가 성립한다.

**이 표본으로 검출할 수 있는 최소 차이(MDE).** 10 tasks/suite 기준이므로 총 에피소드는
10/task=100, 20/task=200, 50/task=500 이다. 양측 α=0.05, power 0.8, 기준 성공률 p=0.95
(`src/reprokit/stats.py:mde_two_proportions`)에서 MDE는 각각 **8.64 / 6.11 / 3.86 %p**다.
흔히 인용되는 1.93 %p는 **2,000 에피소드(200/task)** 의 값이고 이 매트릭스에는 그 수준이 없다.
따라서 10/task 셀(S01, L02)의 Δpp는 8.6 %p보다 작으면 판정할 수 없고, 기준 셀 S00(500 ep)도
3.9 %p 미만의 차이는 "차이 없음"이 아니라 "모름"이다.

### 1.2 예상 비용 (추정)

```
cells: 18   episodes: 7,900   est. GPU hours (1× A100, ESTIMATE): 46.8
  MuJoCo 3.2.3 :   1 cells,   500 episodes,   2.2 h
  MuJoCo 3.2.6 :  15 cells, 6,400 episodes,  40.1 h
  MuJoCo 3.3.3 :   1 cells,   500 episodes,   2.2 h
  MuJoCo 3.4.0 :   1 cells,   500 episodes,   2.2 h
```

이 숫자는 `configs/experiment_matrix.yaml` 의 `cost_model`(step당 추론 시간 가정)에서 계산한 **추정**이다.
실행 로그의 `wall_ms` 로 재보정된다: `python src/analyze_causal_effects.py runs/<id> --recalibrate`.

전체 직교 배열은 정의만 해 두었다(직교곱 1,296 → 중복 접힘 1,134셀, 약 2,561 GPU·h 추정). `--grid full` 은
`--i-know-the-cost` 없이는 거부한다. 단계적 확장(`--grid A` → `B` → `C`)을 쓰라.

---

## 2. 빠른 시작

### 2.1 CPU에서 지금 바로 (GPU·시뮬레이터 불필요)

```bash
pip install -r requirements-analysis.txt

python -m pytest -q tests                     # 69 passed
python src/eval_libero_controlled.py --grid core --dry-run     # 18셀 계획·경로·비용
python src/eval_libero_controlled.py --grid smoke --backend mock --out runs/smoke
python src/analyze_causal_effects.py runs/smoke --recalibrate
```

`--backend mock` 은 시뮬레이터·모델 없이 **러너 → JSONL → 카드 → 분석 → LaTeX** 전 구간을 실제로
관통한다. 기록에는 `synthetic: true` 가 붙고, 분석 결과물에는 `SYNTHETIC DATA` 경고가 박힌다.

### 2.2 GPU 서버에서 (1-command)

```bash
# 0) 점검 (이미지 안에서)
python scripts/check_env.py --expect-mujoco 3.2.6 --render --checkpoints

# 1) 계획만 확인
./src/run_matrix.sh --dry-run

# 2) 전체: 버전별 빌드 → 셀 실행 → 분석
./src/run_matrix.sh

# 3) 일부만
./src/run_matrix.sh --cells S00,S05,S08
./src/run_matrix.sh --mujoco 3.3.3 --cells S08            # 3.3.3 이미지에서 그 셀만
./src/run_matrix.sh --mode local --cells S00               # 도커 없이 호스트에서
```

`run_matrix.sh` 는 MuJoCo 버전별로 이미지를 **한 번씩만** 빌드하고, π0.5 셀이 있으면 정책 서버를
먼저 띄워 포트가 열릴 때까지 기다린 뒤 셀을 돌리고, 마지막에 분석·LaTeX 까지 만든다.

### 2.3 셀 하나만 수동으로

```bash
# π0.5: 정책 서버(openpi venv, GPU) + LIBERO 클라이언트(시뮬레이터)
docker compose --profile openpi up -d openpi-server
MUJOCO_VERSION=3.2.6 docker compose --profile openpi run --rm eval-openpi \
  python src/eval_libero_controlled.py --cell S00 --out /kit/runs/main

# OFT / SmolVLA
MUJOCO_VERSION=3.2.6 docker compose --profile oft run --rm eval-oft \
  python src/eval_libero_controlled.py --cell O00 --out /kit/runs/main
MUJOCO_VERSION=3.2.6 docker compose --profile smolvla run --rm eval-smolvla \
  python src/eval_libero_controlled.py --cell M00 --out /kit/runs/main
```

---

## 3. GPU 사양별 실행 가이드

| GPU | VRAM | 이 키트에서 | 비고 |
|---|---|---|---|
| **A100 80GB** | 80GB | 3모델 전부, 18셀 약 47h | **권장**. OFT 논문이 A100 기준으로 보고해 비교가 가장 깨끗하다 |
| **L40S 48GB** | 48GB | 3모델 전부 가능 | 7B OFT도 여유. A100 대비 step당 시간은 늘어난다(추정) |
| **RTX 4090 24GB** | 24GB | π0.5·SmolVLA 여유, **OFT는 경계** | openpi 문서: 추론 >8GB(4090 예시). OFT 7B는 bf16 가중치만 ~15GB → 24GB에서 빠듯(추정, 미검증) |
| RTX 3090 24GB | 24GB | 위와 같음 | OFT 이슈 #106: A800→3090 교체로 결과가 달라졌다는 사용자 보고 → **한 실험 안에서 GPU를 섞지 말 것** |

- 스토리지: 이미지 합계 대략 `sim-base 6GB / oft 14GB / smolvla 12GB / openpi-server 20GB` 수준(추정) +
  체크포인트(OFT 7B 약 15GB, SmolVLA 0.9GB, π0.5 수 GB). **100GB 여유**를 권한다.
- 메모리: compose 가 `shm_size: 8gb` 를 준다. 호스트 RAM은 32GB 이상 권장.
- 한 실험(run)은 **같은 GPU 모델**에서 끝내라. GPU가 바뀌면 그 자체가 기록되지 않은 요인이 된다.

---

## 4. 산출물

```
runs/<run_id>/
├── plan.json                      # 셀·프로토콜·비용·경로·참조 커맨드
├── matrix_snapshot.yaml           # 실행 시점의 매트릭스 사본
├── episodes/<cell>.jsonl          # 에피소드 1줄 = 1레코드 (flush+fsync)
├── cards/<cell>.reproducibility_card.yaml   # Reproducibility Card v1.1
├── logs/<cell>.log
├── summary.json
└── analysis/
    ├── summary.json  cells.csv  comparisons.csv  main_effects.csv  mde.csv
    ├── report.md
    └── tables/{from_run_cells,from_run_main_effects,from_run_pairwise,from_run_mde,causal_tables}.tex
```

### 4.1 에피소드 JSONL 스키마 (필수 필드)

```json
{"schema_version":"1.0","cell_id":"S00","run_id":"…","model":"pi05_libero","suite":"libero_spatial",
 "task_id":0,"init_idx":0,"seed":0,"max_steps":220,"preprocess":"resize_with_pad","mujoco_ver":"3.2.6",
 "steps_taken":118,"success":true,"wall_ms":14203.4,
 "episodes_per_task":50,"replan_steps":5,"action_horizon":10,"policy_input_res":224,"render_res":256,
 "policy_ms_total":5123.0,"n_policy_calls":24,"status":"ok","synthetic":false,"gpu":"NVIDIA A100-SXM4-80GB",
 "python":"3.10.12","torch":null,"robosuite_ver":"1.4.1",…}
```

전체 계약은 `schema/episode_log.schema.json`. `src/reprokit/schema.py` 의 검증기가 같은 규칙을
의존성 없이 구현하며, 테스트가 두 정의가 일치하는지 확인한다.

### 4.2 Reproducibility Card v1.1

`schema/reproducibility_card_v1.1.yaml`의 v1.0 11블록 + v1.1에서 필수로 승격된 11항목
(`card_v11_required`, 논문 Table `tab:card`) + 이 실험 확장(`experiment`)으로 구성된다.

- 측정값 / 공개자가 선언한 값 / 이 실행에서 계산한 값만 채운다.
- 모르는 값은 `null` + `unknown_reason` (예: 체크포인트 학습 데이터 리비전, 학습 시드, LoRA 학습 파라미터 수).
- 공식 프로토콜과 다른 점은 `reproduction.deviations` 에 자동으로 적힌다(예: `episodes_per_task=10 (공식 보고 50)`).
- 템플릿: `schema/reproducibility_card_v1.1.yaml`

---

## 5. 분석과 논문 연동

```bash
python src/analyze_causal_effects.py runs/<run_id> --recalibrate
```

내놓는 것:

1. **셀별 성공률** + Wilson 95% 구간 + MDE
2. **요인별 주효과**: 한 요인만 다른 셀 쌍에서만 계산한 Δpp 평균·범위·McNemar p·판정
3. **짝지은 비교**: 같은 (태스크, 초기 상태, 시드)에서 갈린 쌍만 세는 McNemar + **태스크 군집 부트스트랩 95% CI** + 로지스틱 OR + **군집강건 LPM**(pp)
4. **MDE 표**: 이 표본이 검출할 수 있는 최소 차이
5. **LaTeX 표 4종** + `causal_tables.tex`

논문에 넣는 방법 (`main.tex`, `\usepackage{booktabs}` 이미 있음):

```latex
% §Toward a causal follow-up (현재 7장) 본문에서
\input{tables/causal_tables}
```

- R1 보고서 §4.5("0.5~1.5%p SOTA 경신 주장 검증")의 판정을 **측정된 Δpp와 CI로 교체**할 수 있다.
- 논문 §5.2(카드 v1.1 제안)의 "required, to be verified" 11항목이 실제로 생성되는지 보여주는 증거가 된다.
- 표 캡션에 이미 검정·구간·MDE가 들어가므로 §5.2 보고 규칙 (i)(ii)를 자동으로 만족한다.

**해석 규칙 (스크립트가 report.md 에도 적는다)**

- Δpp가 MDE 미만이면 "차이 없음"이 아니라 **"이 표본으로는 모름"**.
- 이항 p값만 인용하지 말 것. 같은 suite·태스크에서 갈린 쌍(McNemar)과 과제 군집 CI를 함께 본다.
- 요인은 무작위 배정이 아니라 셀 설계로 고정했다. Δ는 "이 체크포인트·이 suite·이 조건에서 프로토콜을 바꿨을 때"의 값이다.

---

## 6. 재현 충실도 점검 (V00)

V00 셀은 **공식 pin(MuJoCo 3.2.3)** 에서 π0.5 의 공개 수치(LIBERO-Spatial 98.8)를 재현하는지 본다.

- `|측정 − 98.8| ≤ 3.0%p` → 하네스가 공식 프로토콜을 재현했다고 보고, 이후 모든 Δ를 같은 자로 읽는다.
- 벗어나면 **요인 효과를 해석하지 말고 먼저 하네스를 고친다.** 원인 후보: 렌더 해상도, LIBERO 커밋, robosuite 버전, 체크포인트 리비전, 이미지 전처리 구현 차이.
- 분석 스크립트가 `summary.json` 의 `validation` 블록과 `report.md` 첫 절에 PASS/FAIL로 적는다.

---

## 7. 검증 범위 — 무엇이 검증되었고 무엇이 아닌가

**이 환경(4 vCPU, GPU 없음)에서 실제로 검증한 것**

- 69개 pytest: 매트릭스 파싱·셀 확장·중복 프로토콜 거부·비용 계산 / dry-run(JSON·텍스트·경로) /
  GPU 라이브러리를 import 하지 않는지(차단된 import 로 강제 검증) / mock 전 구간 실행 / **중단 후 재개** /
  JSONL 스키마와 JSON Schema 일치 / 카드 v1.1 11항목·미확인 사유·편차 기록 / 통계(Wilson·MDE·요구표본·
  McNemar·군집 부트스트랩·로지스틱·LPM) / 분석이 **알려진 성공률과 효과를 정확히 복원**하는지 /
  LaTeX 표 생성과 열 수 일치 / zip 무결성 / **Dockerfile 줄바꿈·sh 토큰화**(whitespace 인자 0개) /
  **전처리 라이브러리 단일화**(auto=어느 모드든 Pillow, TF는 명시적 옵션) /
  **어댑터 청크 존중**(replan_steps>1인데 1개만 반환하면 BackendError) / SmolVLA 이미지 키를 체크포인트 config에서 유도.
- `--dry-run` 이 18셀·7,900 에피소드·버전별 그룹·로그 경로를 산출.
- `run_matrix.sh` 문법 검사와 `--dry-run` 경로.

**검증하지 못한 것 (정직하게)**

- **GPU·시뮬레이터 실행 자체**: 이미지 빌드(`Dockerfile`)와 세 백엔드(openpi 서버 / OFT / LeRobot)의
  실제 평가 경로는 이 환경에서 돌려보지 못했다. 코드는 각 저장소의 공식 진입점·함수를 그대로 호출하도록
  작성했지만, **첫 실행은 `scripts/check_env.py --render` 로 반드시 점검**하라.
- **전처리 패리티**: 기본 경로(`impl="auto"`)는 **두 모드 모두 Pillow**를 쓴다. pad와 crop의 대비가
  "전처리 방식" 하나만 바뀌도록 라이브러리를 고정한 것이며, TensorFlow 경로는 `impl="tf"` 명시 옵션으로만
  쓸 수 있다(TF가 없으면 조용히 대체하지 않고 오류). TF↔Pillow 차이는 `preprocess.check_parity()` 로
  측정하며, 이 환경에서는 TF 미설치로 여전히 미측정이다. 어떤 구현을 썼는지는 에피소드 레코드의
  `preprocess_impl` 에 남는다.
- **Docker 빌드 자체**: 이 환경에서는 이미지를 빌드하지 못했다. 다만 빌드를 첫 줄에서 죽이던 결함
  (pip install 줄의 백슬래시 뒤 공백 → sh 가 `" "` 인자를 전달)은 제거했고, 줄바꿈·sh 토큰화를
  `tests/test_cpu_patch_regressions.py` 가 상시 검사한다. 그 뒤에 숨은 다른 실패는 첫 GPU 빌드에서
  확인해야 한다.
- **비용 추정치**(47 GPU·h): 가정 기반 추정. 실측 `wall_ms` 로 재보정할 것.
- **이미지 크기·VRAM 추정**: 공식 문서에 있는 값(openpi >8GB)만 [A], 나머지는 추정으로 표기했다.

---

## 8. 확인된 공식 저장소·체크포인트 (추정 없음)

| 모델 | 저장소 | 체크포인트 | 확인 문서 | 등급 |
|---|---|---|---|---|
| π0.5 LIBERO | https://github.com/Physical-Intelligence/openpi | `gs://openpi-assets/checkpoints/pi05_libero` | openpi `README.md`(Fine-Tuned Models 표) + `examples/libero/README.md`(Results) | A |
| OpenVLA-OFT | https://github.com/moojink/openvla-oft | `moojink/openvla-7b-oft-finetuned-libero-spatial` (외 object/goal/10, 통합본) | `LIBERO.md` 체크포인트 목록 | A |
| SmolVLA | https://github.com/huggingface/lerobot | `HuggingFaceVLA/smolvla_libero` | HF 모델카드 + lerobot issue #1494 원저자 댓글 | A |
| LIBERO | https://github.com/Lifelong-Robot-Learning/LIBERO | 커밋 `8f1084e3132a39270c3a13ebe37270a43ece2a01` | master HEAD (2026-12-15) | A |

**π0 LIBERO 체크포인트는 넣지 않았다.** openpi 예제 README 가 보고한 π0 의 LIBERO 네 suite 값은
96.8 / 98.8 / 95.8 / 85.2 이고, 그 산술평균이 **94.15** 다. π0 논문 본문에는 LIBERO 표가 없으므로
(전문 확인) 이 값은 "π0 의 공식 LIBERO 성능"이 아니라 **저장소 예제 설정(`pi0_libero`)의 성능**이며,
현재 공식 문서의 공개 체크포인트 목록에는 `pi05_libero` 만 있다. 따라서 "공개 체크포인트로 바로 평가"가
불가능하고, π0 를 넣으려면 30k step 파인튜닝을 먼저 해야 한다(그 사실 자체가 R1 §2.5의 논점).
이전 버전의 이 문단은 94.15 를 "30k step 파인튜닝 결과"라는 별개 실체로 적었는데, 그 서술은 같은
저자의 R1 provenance 표(`sources/citation_audit.json`: canonical [96.8, 98.8, 95.8, 85.2])와
모순이었다. 정정한다.

---

## 9. 알려진 편차·위험

| 항목 | 내용 | 대응 |
|---|---|---|
| numpy 핀 | LIBERO 공식 핀은 1.22.4, 이미지는 1.26.4(mujoco≥3.2·robosuite 1.4.1 호환) | 카드 `reproduction.deviations` 에 자동 기록. 엄격 재현은 빌드 인자로 조정 |
| robosuite | LIBERO master 는 1.4.0, openpi/OFT 는 1.4.1 → **1.4.1 로 통일** | V00 이 공식 수치를 재현하는지로 검증 |
| **robosuite 1.4.1 ↔ MuJoCo 덮어쓰기** | robosuite 1.4.1 의 의존성은 `mujoco>=2.3.0` (상한 없음, setup.py 확인)이라 이미지 마지막 단계의 `pip install --no-deps mujoco==${MUJOCO_VERSION}` 는 **설치 단계에서 아무 경고도 내지 않는다**(openpi 의 LIBERO lock 은 robosuite 1.4.1 + mujoco **3.2.3** 조합이다). 즉 3.3.3·3.4.0 셀(S08·S09)은 robosuite 가 시험한 적 없는 조합으로 조용히 돌고, 실패하면 그것이 "행동 변화"인지 "스택/물리 파손"인지 런타임 전에는 구분되지 않는다 | 3.3.3/3.4.0 이미지는 `check_env.py --render` 와 `--cell S08/S09` 스모크를 먼저 통과해야 요인 효과를 해석한다. 임포트·렌더·초기 상태 로드가 깨지거나 V00 대비 초기 상태가 달라지면 그 셀은 카드에 "미지원(MuJoCo 상향 비호환)"으로 적고 요인 해석에서 제외한다. `--skip-mujoco-check` 금지 |
| `lerobot`/`openvla-oft`/`openpi` ref | 기본 `main` (움직이는 브랜치) | 운영 시 `--build-arg LEROBOT_REF=<tag>` 등으로 커밋 고정. 카드의 `code.commit` 확인 |
| 체크포인트 리비전 | 기본은 미지정(HF `main`). `--model-revision <sha>` 는 **SmolVLA(HF)** 경로에 배선되어 있다. OFT는 HF 저장소지만 upstream 로더가 revision 인자를 받지 않아 코드 ref로, π0.5는 `gs://` 경로 고정으로 핀한다 | SmolVLA는 `--model-revision`, 세 스택 공통은 `--build-arg *_REF=<commit>` 로 고정. 카드 `checkpoint.revision`/`code.commit` |
| OFT transformers fork | `moojink/transformers-openvla-oft` (git dependency) | 이미지 빌드 시 자동 설치. 버전 불일치가 성능을 바꾼다는 보고(이슈 #106) |
| MuJoCo ≥3.4.0 | `libero_spatial` 5번 과제 초기 상태 전제 붕괴(lerobot #4390, 사용자 보고) | S09 셀이 **그 효과를 재는 셀**이다. 실패율이 아니라 초기 상태를 확인하려면 `check_env.py` 로 렌더 확인 |
| 동일 GPU | OFT 문서: A100이 아니면 결과가 조금 달라질 수 있음 | 한 run 안에서 GPU 모델 고정 |
| 무작위성 | GR00T 문서: 비결정 증강으로 5~6% 변동 | 시드 요인 S06/S07 로 우리 스택의 변동을 직접 측정 |

---

## 10. 문제 해결

| 증상 | 원인/대응 |
|---|---|
| `mujoco is not importable` / `MuJoCo version mismatch` | 그 셀의 MuJoCo 로 빌드된 이미지가 아니다. `MUJOCO_VERSION=<v>` 로 빌드. 러너는 일부러 즉시 실패한다 |
| EGL 오류 (`glfw`/`EGL_NOT_INITIALIZED`) | 드라이버 EGL 미지원. `MUJOCO_GL=osmesa` 로 재시도, `check_env.py --render` 로 확인 |
| `policy server did not open port 8000` | `docker compose logs openpi-server`. 첫 실행은 체크포인트 다운로드로 수 분 걸린다 |
| OOM | 배치 없음(에피소드 순차). OFT 24GB 에서 실패하면 L40S/A100 사용 |
| 중간에 죽었다 | 같은 `--out` 으로 다시 실행하면 **이미 기록된 에피소드는 건너뛴다**(`--resume` 기본). 마지막 줄이 반쯤 쓰였다면 그 줄만 잘라내고 이어간다(로그가 깨지지 않는다). `--retry-errors` 로 오류만 재시도. `--no-resume` 은 기존 로그를 `.bak-<시각>` 으로 옮긴 뒤 새로 쓴다(지우지 않는다) |
| 셀을 잘못 돌렸다 | `--out` 을 새로. 기존 JSONL 을 지우지 말 것(증거) |
| 분석이 셀을 못 묶는다 | JSONL 의 `cell_id`·`model`·`suite`·`episodes_per_task`·`max_steps`·`preprocess`·`mujoco_ver`·`seed` 가 셀 정체성이다. 다른 러너가 만든 로그는 이 필드가 필요 |

---

## 11. 구조

```
vla-controlled-repro-kit/
├── Dockerfile                 # analysis / openpi-server / openpi / oft / smolvla 타깃, ARG MUJOCO_VERSION
├── docker-compose.yml         # 프로필: openpi · oft · smolvla · analysis
├── Makefile                   # test / smoke / dryrun / package / check / build-*
├── configs/experiment_matrix.yaml     # 요인·모델·18셀·전체배열·비용모델 (단일 진실 원천)
├── src/
│   ├── eval_libero_controlled.py      # 러너 CLI (--dry-run, --resume, 재개, 카드)
│   ├── analyze_causal_effects.py      # 주효과·McNemar·부트스트랩·LPM·LaTeX
│   ├── run_matrix.sh                  # 버전별 빌드→서버→셀→분석
│   └── reprokit/                      # matrix · schema · preprocess · backends · runner · card · stats · report · fingerprint
├── schema/
│   ├── episode_log.schema.json        # JSONL 계약
│   └── reproducibility_card_v1.1.yaml # 카드 v1.1 템플릿(사람이 쓰는 판)
├── scripts/
│   ├── check_env.py                   # GPU 서버 환경 점검(EGL 렌더 포함)
│   └── make_package.py                # zip + MANIFEST(sha256) + 무결성 검증
├── tests/                     # 69 tests (CPU 전용)
└── vla_controlled_repro_kit.zip + MANIFEST.json
```

---

## 12. 배포 zip 무결성

```bash
python scripts/make_package.py           # 빌드 + 검증(결정적 zip: 정렬·고정 타임스탬프)
python scripts/make_package.py --verify  # 기존 zip 만 검증
```

`MANIFEST.json` 에 파일별 sha256·개수·총 바이트가 있고, 스크립트가 ① `zipfile.testzip()` ② 파일별 해시
③ zip 에만/디스크에만 있는 파일까지 확인한다. `tests/test_package_zip.py` 가 같은 검사를 pytest 로 반복한다.

---

## 참고 문헌

- R1 메타회귀 논문: `../r1-libero-meta-regression/paper/main.tex` (§*Toward a causal follow-up*, §*Proposal: the VLA Reproducibility Card v1.1*), PDF는 `../r1-libero-meta-regression/paper/main.pdf`
- LIBERO: arXiv 2306.03310 · openpi: arXiv 2504.16054(π0.5, LIBERO 표 없음 — 수치는 저장소 README) · OpenVLA-OFT: arXiv 2502.19645 · SmolVLA: arXiv 2506.01844
