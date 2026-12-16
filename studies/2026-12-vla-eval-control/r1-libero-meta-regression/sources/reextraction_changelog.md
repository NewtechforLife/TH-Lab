# 72편 전수 재추출 변경 이력 (2026-12-16)

코딩 72편 전체를 원문(`sources/fulltext` 69편, 없으면 `sources/evidence` 3편)과 다시 대조한 결과다. 기계 점검은 `scripts/reextract_audit.py`(논문별 발췌는 `sources/reextract_review/`), 변경 반영은 `scripts/apply_reextraction.py`.

**사람 제2 코더가 아니라 AI 에이전트의 전수 재추출**이다. 블라인드 재코딩(`blind_recoding_report.md`)이 20편에서 찾은 누락 패턴을 72편 전체로 넓혀 확인했다.

변경 셀 **69개**, 영향 논문 **47편**.

| 필드 | 셀 수 |
|---|---|
| pub | 27 |
| params_b | 1 |
| head | 5 |
| chunk | 13 |
| ep_per_task | 1 |
| seeds | 2 |
| proprio | 12 |
| wrist | 1 |
| spatial | 1 |
| object | 1 |
| goal | 1 |
| long | 2 |
| avg | 2 |

## 출판 연·월

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2311.01378 | RoboFlamingo (M-3B) | 2023-11 | 2024-02 | arXiv 2311.01378v3 updated 2024-02-05 (v1 2023-11-02); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2406.07837 | VKT | 2024-06 | 2024-10 | arXiv 2406.07837v3 updated 2024-10-14 (v1 2024-06-12); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2406.09246 | OpenVLA | 2024-06 | 2024-09 | arXiv 2406.09246v3 updated 2024-09-05 (v1 2024-06-13); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2409.09016 | CLOVER | 2024-09 | 2024-10 | arXiv 2409.09016v3 updated 2024-10-16 (v1 2024-09-13); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2410.15959 | DiT-Policy (Dita) | 2024-10 | 2025-03 | arXiv 2410.15959v6 updated 2025-03-23 (v1 2024-10-21); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2411.00508 | CLIP-RT+ | 2024-11 | 2025-05 | arXiv 2411.00508v4 updated 2025-05-10 (v1 2024-11-01); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2412.07215 | RoboTron-Mani | 2024-12 | 2025-11 | arXiv 2412.07215v2 updated 2025-11-04 (v1 2024-12-10); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2412.10345 | TraceVLA | 2024-12 | 2025-06 | arXiv 2412.10345v3 updated 2025-06-05 (v1 2024-12-13); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2412.14803 | VPP | 2024-12 | 2025-05 | arXiv 2412.14803v2 updated 2025-05-04 (v1 2024-12-19); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2412.20451 | CoA-VLA | 2024-12 | 2025-07 | arXiv 2412.20451v2 updated 2025-07-31 (v1 2024-12-29); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2501.15830 | SpatialVLA | 2025-01 | 2025-05 | arXiv 2501.15830v5 updated 2025-05-19 (v1 2025-01-27); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2502.05855 | DexVLA | 2025-02 | 2025-08 | arXiv 2502.05855v3 updated 2025-08-09 (v1 2025-02-09); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2505.06111 | UniVLA | 2025-05 | 2025-11 | arXiv 2505.06111v3 updated 2025-11-03 (v1 2025-05-09); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2506.07530 | BitVLA | 2025-06 | 2026-03 | arXiv 2506.07530v2 updated 2026-03-01 (v1 2025-06-09); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2506.08822 | FreqPolicy (OpenVLA-FreqPolicy) | 2025-06 | 2026-02 | arXiv 2506.08822v2 updated 2026-02-18 (v1 2025-06-10); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2507.05116 | VOTE (Bottleneck, Chunk=8) | 2025-07 | 2026-07 | arXiv 2507.05116v5 updated 2026-07-08 (v1 2025-07-07); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2508.18269 | FlowVLA | 2025-08 | 2025-10 | arXiv 2508.18269v3 updated 2025-10-07 (v1 2025-08-25); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2508.20072 | Discrete Diffusion VLA | 2025-08 | 2026-05 | arXiv 2508.20072v4 updated 2026-05-31 (v1 2025-08-27); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2510.00600 | HyT | 2025-10 | 2026-05 | arXiv 2510.00600v2 updated 2026-05-19 (v1 2025-10-01); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2510.05580 | MetaVLA (NORA-Long) | 2025-10 | 2026-01 | arXiv 2510.05580v3 updated 2026-01-28 (v1 2025-10-07); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2510.09976 | π0-FPO | 2025-10 | 2026-06 | arXiv 2510.09976v2 updated 2026-06-25 (v1 2025-10-11); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2511.18082 | ActDistill (on OpenVLA) | 2025-11 | 2026-04 | arXiv 2511.18082v3 updated 2026-04-13 (v1 2025-11-22); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2511.18960 | AVA-VLA | 2025-11 | 2026-06 | arXiv 2511.18960v4 updated 2026-06-14 (v1 2025-11-24); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2511.19859 | VITA | 2025-11 | 2026-01 | arXiv 2511.19859v2 updated 2026-01-29 (v1 2025-11-25); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2512.16811 | GeoPredict | 2025-12 | 2026-04 | arXiv 2512.16811v2 updated 2026-04-07 (v1 2025-12-18); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2606.15768 | LaWAM | 2026-06 | 2026-10 | arXiv 2606.15768v2 updated 2026-10-25 (v1 2026-06-14); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |
| 2608.29208 | AdaVLA (on π0.5) | 2026-08 | 2026-09 | arXiv 2608.29208v2 updated 2026-09-11 (v1 2026-08-29); 프로토콜 4.1 '최신 버전 기준 게재 연·월' |

## 파라미터

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2412.07215 | RoboTron-Mani | 공란 | 4.0 | 'The RoboTron-Mani model, with 4 billion parameters in bf16 precision' |

## 액션 헤드

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2408.05107 | Depth Helps (RoboFlamingo+Depth) | autoregressive | regression | RoboFlamingo 정책 헤드: 'the desired relative pose is optimized via regression loss (MSE)' — 2311.01378 원문 |
| 2409.09016 | CLOVER | diffusion | regression | 'The controller is optimized via an inverse dynamics objective' — diffusion은 시각 플래너(액션 헤드 아님) |
| 2411.00508 | CLIP-RT+ | discrete_token | regression | 'we simply add a 0.3B-parameter action decoder ... to predict continuous actions' 및 'We use the L1 regression-based objective to optimize the model' — 인용된 VLA들의 토큰 방식을 논문 자신의 헤드로 오독 |
| 2509.06951 | F1 | discrete_token | flow_matching | 'we employ a chunked action prediction ... and a flow-matching objective in continuous action space.' (VQ 토큰은 foresight 이미지용) |
| 2510.00600 | HyT | autoregressive | l1_regression | 'we chose to implement HyT in combination with the OFT fine-tuning recipe, which employs action chunking and continuous actions prediction (L1 head).' 256-bin 문장은 일반 VLA 서술 |

## 액션 청크

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2411.00508 | CLIP-RT+ | 공란 | 8 | (근거 미기록) |
| 2503.22020 | CoT-VLA-7B | 공란 | 10 | 'We use an action chunk size of 10.' |
| 2504.19854 | NORA-Long | 공란 | 5 | 'NORA-Long ... uses an action chunk size of 5.' |
| 2505.06111 | UniVLA | 공란 | 12 | 'allowing efficient action chunk prediction (we use a chunk size of 12 in practice).' |
| 2506.07530 | BitVLA | 공란 | 10 | 'utilizing a batch size of 64 and action chunk size of 10.' |
| 2511.14659 | NORA-1.5 (DPO) | 공란 | 5 | 'In NORA-1.5, we use the exact same horizon length as NORA-Long, i.e N=5.' |
| 2511.18960 | AVA-VLA | 공란 | 8 | 'The action chunk size is set to Lc=8.' (LIBERO 설정; RoboCasa·실기 설정은 25) |
| 2512.16811 | GeoPredict | 공란 | 50 | '... an action chunk A_t=[a_t,...,a_t+H-1], where we set H=50.' |
| 2611.20314 | NF-VLA | 공란 | 10 | 'We used action chunks with H=10 and da=7.' |
| 2611.23974 | LaST1.0 | 공란 | 8 | 'By default, the action-chunk horizon is H=8.' |
| 2611.29096 | JEPA-Tuner (π0.5) | 공란 | 50 | 'We use chunk size H=50 and a nominal execution horizon of E=10.' |
| 2611.30534 | DelayOPSD | 공란 | 50 | 'π0.5 is fine-tuned ... and predicts chunks of H=50 actions.' |
| 2612.05971 | Next-WAM | 공란 | 16 | T21 'H=16, E=10 \| 98.60 \| 99.80 \| 98.00 \| 96.40 \| 98.20' 및 'At H=16, executing 10 actions ...' |

## 태스크당 에피소드

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2411.09153 | VidMan | 공란 | 25 | 'We report average success rates on 25 evaluation episodes per task' |

## 시드

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2407.05996 | MDT | 공란 | 3 | 'we test all models on all tasks with 20 rollouts each and average the results over 3 seeds' |
| 2508.20072 | Discrete Diffusion VLA | 공란 | 3 | 'All experiments are run with 3 random seeds and the mean is reported' |

## proprio

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2311.01378 | RoboFlamingo (M-3B) | 공란 | 1 | 'the agent ... does not have access to the ground-truth state of the environment, but visual observations ... and its own proprioception states' |
| 2505.06111 | UniVLA | 공란 | 1 | 'we use 2 multi-head attention blocks to process the latent action and visual embeddings, with a MLP layer to process proprioceptive states' (사전학습에서는 제외, 정책 디코더는 사용) |
| 2506.01844 | SmolVLA (0.45B) | 공란 | 1 | 'The model ... accepts three RGB images, sensorimotor states, and a language instruction as inputs.' |
| 2509.06951 | F1 | 공란 | 1 | 'where q_t denotes the proprioception information at time t' (모델 입력식) |
| 2509.25681 | dVLA | 공란 | 1 | 'The input sequence combines M images, language instructions, and robot state' |
| 2511.19859 | VITA | 공란 | 1 | 'Given the language instruction x, initial observation I_0 and robot state s' |
| 2608.25659 | GaussianDream++ | 공란 | 1 | 'Let o_t denote the current multi-view observation, l the language instruction, and r_t the robot state.' |
| 2608.29208 | AdaVLA (on π0.5) | 공란 | 1 | 'The observation o_t is a multimodal input consisting of images ..., a language instruction, and the current robot state q_t' |
| 2609.24274 | IMPACT (vla.simd) | 공란 | 1 | 'it maps two camera views, robot state, and an instruction to a 50-action chunk' |
| 2609.25627 | ME-U0 | 공란 | 1 | 'Conditioned on task instructions, visual observations, and robot states, the two experts ...' |
| 2611.29096 | JEPA-Tuner (π0.5) | 공란 | 1 | 'The policy receives two 640x480 overhead views, one 320x240 wrist view, the instruction, and six state coordinates.' |
| 2612.14342 | RayWrist (on pi0.5) | 공란 | 1 | 'VLAs generate robot actions from camera observations, language instructions, and robot state' |

## 손목 카메라

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2611.29096 | JEPA-Tuner (π0.5) | 공란 | 1 | 같은 문장의 'one 320x240 wrist view' |

## Spatial

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2412.01034 | QAIL (quantization-aware IL) | 공란 | 84.4 | 논문 Table 3 (=파서 T10) 'QAIL + QBC \| INT4 \| 84.4% \| 83.6% \| 76.4% \| *50.4% \| 73.1%' |

## Object

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2412.01034 | QAIL (quantization-aware IL) | 공란 | 83.6 | 같은 표·같은 행 |

## Goal

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2412.01034 | QAIL (quantization-aware IL) | 공란 | 76.4 | 같은 표·같은 행 |

## Long

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2412.01034 | QAIL (quantization-aware IL) | 47.8 | 50.4 | 같은 표·같은 행의 *50.4%. 이전 값 47.8은 Table 2(파서 T7) 'QAIL+QBC 47.8%'(wQBC 절제 실험)에서 온 것 |
| 2609.36352 | StructRL (GR00T-N1.5) | 공란 | 96.6 | LIBERO-Long 표(파서 T6) 'StructRL (ours) \| 96.6' (GR00T-N1.5). 4-suite 표(T9)는 Spatial/Object/Goal만 인쇄 |

## 인쇄 평균

| arXiv | 모델 | 이전 | 이후 | 근거 |
|---|---|---|---|---|
| 2412.01034 | QAIL (quantization-aware IL) | 공란 | 73.1 | 같은 표의 Average 열 73.1% |
| 2609.36352 | StructRL (GR00T-N1.5) | 95.7 | 공란 | T9의 95.7은 3-suite 평균이라 4-suite 평균 열에서 제외 |

