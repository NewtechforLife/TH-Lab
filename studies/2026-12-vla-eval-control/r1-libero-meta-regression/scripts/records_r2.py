"""60편+ 확장 코딩 레코드(2차 추출). 각 레코드는 brief의 36필드 스키마를 따른다.

원칙: 논문 본문·표에 인쇄된 값만. 미기재는 None(CSV 공란). note에 근거·주의를 남긴다.
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

BATCH = {}

BATCH["A"] = [
{"id": "2508.20072", "model": "Discrete Diffusion VLA", "pub": "2025-08", "params_b": 7.0,
 "backbone": "Prismatic-7B (Llama-2) + SigLIP/DINOv2", "head": "discrete_diffusion", "chunk": 8,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": None, "ft": "per_suite",
 "spatial": 97.2, "object": 99.4, "goal": 96.8, "long": 92.2, "avg": 96.4,
 "simpler": 64.1, "calvin": None, "calvin_metric": None,
 "note": "T9 LIBERO, 500 rollouts/suite(태스크당 나눗셈 미명시)라 ep_per_task 공란; 'separate policy per suite'; 224x224 resize 명시; SIMPLER=T12 Overall Average(Visual Matching+Variant Aggregation 통합); proprio/wrist는 'optional'로만 서술되어 LIBERO 사용 여부 불명",
 "table": "T9"},

{"id": "2509.09674", "model": "SimpleVLA-RL (OpenVLA-OFT+RL)", "pub": "2025-09", "params_b": 7.0,
 "backbone": "Llama-2-7B (OpenVLA-OFT)", "head": "l1_regression", "chunk": 8,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 0, "wrist": 0, "ft": None,
 "spatial": 99.4, "object": 99.1, "goal": 99.2, "long": 98.5, "avg": 99.1,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T13 'w/ ours'(Full-Trajectory SFT + RL); 'Each task is tested with 50 trials'; action chunk 8; LIBERO에서 proprio 미사용·wrist 카메라 미사용을 명시; suite별 정책 여부는 명시 없음(공란); 평가 seed 수 미기재",
 "table": "T13"},

{"id": "2511.14659", "model": "NORA-1.5 (DPO)", "pub": "2025-11", "params_b": None,
 "backbone": "Qwen-2.5-VL-3B (NORA) + flow-matching action expert", "head": "flow_matching", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": 3, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": "multi_task",
 "spatial": 98.0, "object": 96.0, "goal": 95.4, "long": 90.5, "avg": 95.0,
 "simpler": 82.8, "calvin": None, "calvin_metric": None,
 "note": "T6 NORA-1.5 (DPO); suite별 500 에피소드·3 seed 평균이나 태스크당 나눗셈 미명시로 ep 공란; 'combining data from all four subsets'=multi_task; 총 파라미터 수 미기재(NORA 백본 3B만 명시); SIMPLER=T5 Visual Matching Avg(DPO)",
 "table": "T6"},

{"id": "2511.18082", "model": "ActDistill (on OpenVLA)", "pub": "2025-11", "params_b": None,
 "backbone": "OpenVLA (Llama-2-7B)", "head": "discrete_token", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 81.8, "object": 85.8, "goal": 72.4, "long": 55.8, "avg": 73.95,
 "simpler": 74.08, "calvin": None, "calvin_metric": None,
 "note": "T12 ActDistill(Ours) 행; OpenVLA 백본의 자기회귀 헤드 유지; 파라미터 수·에피소드 수·seed 미기재; SIMPLER=CogACT 백본 Visual Matching 평균 74.08(논문 본문·T2)",
 "table": "T12"},

{"id": "2511.19528", "model": "DLR (OpenVLA, RL pretrain)", "pub": "2025-11", "params_b": None,
 "backbone": "OpenVLA", "head": "discrete_token", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": 0, "ft": "per_suite",
 "spatial": 19.88, "object": 3.67, "goal": 34.2, "long": 9.21, "avg": 16.72,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T17 'DLR (Ours)' OpenVLA 행(데모 없이 LIBERO-90 RL 사전학습 후 suite별 미세조정). 표 값은 % 단위로 인쇄(0.60=0.6%) — 타 논문과 점수 수준이 크게 달라 이상치 통제 필요. 태스크당 50 rollout·'different random seeds'(개수 미기재); third-person RGB + proprio 입력 명시; wrist 미사용",
 "table": "T17"},

{"id": "2511.19859", "model": "VITA", "pub": "2025-11", "params_b": 2.8,
 "backbone": "SigLIP(400M) + Gemma(2B), π0-style", "head": "discrete_token", "chunk": 15,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 95.9, "object": 98.9, "goal": 95.1, "long": 96.8, "avg": 96.7,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T21 VITA(ours), 열 순서 GOAL/SPATIAL/OBJECT/LONG → spatial 95.9, object 98.9, goal 95.1, long 96.8; 해상도 256x256 resize 명시; 2.8B는 'trainable parameters'로 기재; 이산 action chunk(head) 사용; 평가 에피소드·seed 미기재",
 "table": "T21"},
]

BATCH["B"] = [
{"id": "2602.12062", "model": "HoloBrain-0-QW (1.1B)", "pub": "2026-02", "params_b": 1.1,
 "backbone": "Qwen3-VL based VLM + Spatial Enhancer + Action Expert", "head": "diffusion", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": 1, "ft": None,
 "spatial": 97.2, "object": 99.6, "goal": 97.6, "long": 95.2, "avg": 97.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T13 HoloBrain-0-QW(1.1B) 행('Size' 열 1.1B); '50 independent trials per task, 500 rollouts per suite'; action expert가 denoise 샘플링(flow/diffusion 구분 별도 명시 없음); joint state 입력·wrist 카메라 결합 명시; suite별/통합 정책 여부는 LIBERO에 대해 미명시",
 "table": "T13"},

{"id": "2603.22280", "model": "DualCoT-VLA", "pub": "2026-03", "params_b": 4.0,
 "backbone": "Qwen3-VL-4B + DiT flow-matching action head", "head": "flow_matching", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": 1, "ft": None,
 "spatial": 99.4, "object": 99.8, "goal": 97.8, "long": 98.2, "avg": 98.8,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T6 DualCoT-VLA(Our); 'Qwen3-VL-4B as the VLM backbone' 기준 4.0B(총계 별도 표기 없음); '500 episodes for each task suite'(태스크당 나눗셈 미명시)로 ep 공란; wrist 카메라 명시",
 "table": "T6"},

{"id": "2606.15768", "model": "LaWAM", "pub": "2026-06", "params_b": 2.3,
 "backbone": "Qwen3-VL 16-layer + Alternate-DiT action expert", "head": "flow_matching", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": 0, "wrist": None, "ft": None,
 "spatial": 99.4, "object": 99.6, "goal": 98.4, "long": 97.0, "avg": 98.6,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T6 LaWAM 행(열 순서 Long/Goal/Object/Spatial); '2,000 trials across 40 tasks'(나눗셈 미명시)로 ep 공란; 256x256 resize; proprio 미제공 명시; action expert는 conditional flow matching",
 "table": "T6"},

{"id": "2608.29208", "model": "AdaVLA (on π0.5)", "pub": "2026-08", "params_b": 3.3,
 "backbone": "π0.5 (Paligemma 계열 VLM + flow matching expert)", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 99.4, "object": 100.0, "goal": 99.8, "long": 98.6, "avg": 99.45,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T11 π0.5(3.3B)+Ours 행; 'each task over 50 rollouts'(protocol [22] 차용); X-VLA(0.9B) 백본 변형도 98.90",
 "table": "T11"},

{"id": "2609.25627", "model": "ME-U0", "pub": "2026-09", "params_b": 35.0,
 "backbone": "Qwen3.6-35B-A3B (MoE) + Lance-initialized generation expert", "head": "flow_matching", "chunk": 24,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": 3, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 98.4, "object": 99.8, "goal": 99.0, "long": 98.6, "avg": 99.0,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T11 ME-U0(ours); 35B-A3B(총 35B) 기준; LIBERO 30개 태스크는 50 에피소드/태스크, 12개 일반화 태스크는 25+25; 3 seed; action horizon 24(LIBERO)",
 "table": "T11"},

{"id": "2609.36352", "model": "StructRL (GR00T-N1.5)", "pub": "2026-09", "params_b": None,
 "backbone": "GR00T-N1.5 (Eagle-2 VLM + flow-matching action expert)", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": None, "ft": "per_suite",
 "spatial": 92.1, "object": 99.4, "goal": 95.6, "long": None, "avg": 95.7,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T9는 Spatial/Object/Goal 3 suite만 보고(Long 미보고) → 4-suite 완전사례 아님. avg 95.7은 논문이 인쇄한 3-suite 평균. 'LIBERO-Long uses 10 tasks with 50 episodes per task'; suite별 별도 정책; proprio 포함 관측 명시",
 "table": "T9"},

{"id": "2610.07961", "model": "IronMan", "pub": "2026-10", "params_b": None,
 "backbone": "Wan2.2-5B video DiT + ~1B action DiT", "head": "diffusion", "chunk": 32,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": 1, "wrist": 1, "ft": "multi_task",
 "spatial": 99.0, "object": 100.0, "goal": 97.8, "long": 99.0, "avg": 99.0,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T11 IronMan; '50 evaluation episodes per task across all 40 tasks'; action horizon 32; 외부+wrist 224x224 resize; 'single policy trained per dataset'=multi_task; 총 파라미터 수 미기재(비디오 5B + action ~1B로만 서술)",
 "table": "T11"},

{"id": "2611.23974", "model": "LaST1.0", "pub": "2026-11", "params_b": None,
 "backbone": "Qwen3-1.7B 20-layer Transformer + flow-matching action branch", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": 3, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": 1, "ft": None,
 "spatial": 98.5, "object": 99.8, "goal": 99.1, "long": 98.5, "avg": 99.0,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T5 LaST1.0(Ours); 3회 독립 시험·태스크당 50 rollout; 세 카메라 스트림(wrist 2 + third-person) 256x256; 백본 1.7B만 명시되어 총 파라미터 공란",
 "table": "T5"},

{"id": "2611.29096", "model": "JEPA-Tuner (π0.5)", "pub": "2026-11", "params_b": None,
 "backbone": "π0.5 + JEPA guidance adapter/predictor", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 98.4, "object": 98.6, "goal": 97.8, "long": 95.6, "avg": 97.6,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T11 JEPA-Tuner(π0.5) 행, 'LIBERO-10' 열=Long; 표준 FT(π0.5) 96.9·JEPA-Tuner(GR00T) 96.8도 보고; 에피소드 수는 async 실험에서 'ten episodes per task'로 서술되어 표준 평가 프로토콜 수치 불명 → 50은 Meta-World 기준이므로 공란 처리",
 "table": "T11"},

{"id": "2611.30534", "model": "DelayOPSD", "pub": "2026-11", "params_b": None,
 "backbone": "π0.5 (flow-based VLA student)", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 94.4, "object": 97.6, "goal": 97.0, "long": 94.4, "avg": 95.85,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T44 DelayOPSD 행(4-suite, 50 episodes/task=500/suite, π0.5 기준). 별도로 T20에 다른 4-suite 세트(Sync 85.2/90.2/88.8/69.2)가 있어 프로토콜 불일치 주의 — 본 코딩은 T44 사용",
 "table": "T44"},

{"id": "2611.20314", "model": "NF-VLA", "pub": "2026-11", "params_b": 0.5,
 "backbone": "SmolVLM-500M-Instruct + normalizing flow action head", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": 1, "wrist": None, "ft": "multi_task",
 "spatial": 97.4, "object": 99.8, "goal": 98.4, "long": 97.8, "avg": 98.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T16 NF-VLA(ours); 0.5B는 SmolVLM-500M 백본 기준; '50 episodes per task, 500 per suite, 2,000 overall'; 384x384 resize; proprio 입력 명시; 'trained jointly on the full LIBERO dataset'=multi_task; normalizing flow(정확 최대우도) 헤드",
 "table": "T16"},
]

BATCH["C"] = [
{"id": "2507.05116", "model": "VOTE (Bottleneck, Chunk=8)", "pub": "2025-07", "params_b": 7.0,
 "backbone": "LLaMA2-7B (OpenVLA 계열)", "head": "regression", "chunk": 8,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 98.8, "object": 99.8, "goal": 97.6, "long": 95.6, "avg": 98.0,
 "simpler": 58.3, "calvin": None, "calvin_metric": None,
 "note": "T10 'Ours' = T20 'Bottleneck (Chunk=8)'; <ACT> 토큰 + MLP action head(연속 회귀), chunk 8; 224x224; LIBERO 에피소드 수 미기재; SIMPLER=WidowX Avg 58.3(24 trials/task)",
 "table": "T10"},

{"id": "2511.16233", "model": "FT-NCFM (10% data)", "pub": "2025-11", "params_b": None,
 "backbone": "VLA 백본(논문 내 세부 미기재) + NCFM flow head", "head": "flow_matching", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 82.8, "object": 84.5, "goal": 72.9, "long": 56.6, "avg": 74.2,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T8 FT-NCFM(Ours) 10% 데이터 행(성능-데이터 절충의 주 결과), T13 평균±표준편차(±0.9)로 seed 수 미기재; 1%/5% 행도 보고(46.9/70.3)",
 "table": "T8"},

{"id": "2510.09976", "model": "π0-FPO", "pub": "2025-10", "params_b": None,
 "backbone": "π0-FAST (PaliGemma + flow matching expert)", "head": "flow_matching", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 97.2, "object": 97.3, "goal": 89.4, "long": 65.3, "avg": 87.2,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T6 π0-FPO(Ours), 'official success criteria, per-suite SR'; 에피소드 수·seed 미기재; 파라미터 수 미기재",
 "table": "T6"},

{"id": "2509.25681", "model": "dVLA", "pub": "2025-09", "params_b": None,
 "backbone": "LaViDa 계열 VLM(LLaVA-like) + diffusion", "head": "diffusion", "chunk": None,
 "ep_per_task": 10, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": 1, "ft": "multi_task",
 "spatial": 97.4, "object": 97.9, "goal": 98.2, "long": 92.2, "avg": 96.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T2 dVLA(✓/✓) 행; 'all methods finetuned in a multi-task setting and evaluated over 10 trials per task'; 256x256; 실제 로봇에서 wrist 카메라 사용 명시",
 "table": "T2"},

{"id": "2512.16811", "model": "GeoPredict", "pub": "2025-12", "params_b": None,
 "backbone": "π0 기반 continuous-action VLA + kinematic/3DGS 모듈", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": 1, "wrist": 1, "ft": None,
 "spatial": 98.0, "object": 98.2, "goal": 95.7, "long": 94.0, "avg": 96.5,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T13 GeoPredict(Ours); '50 trials per task (500 per suite)'; 224x224 두 환경 카메라, wrist 포함; proprio 입력 명시; 표에 ±표준편차(seed 수 미기재)",
 "table": "T13"},

{"id": "2508.18269", "model": "FlowVLA", "pub": "2025-08", "params_b": 8.5,
 "backbone": "Emu3 8.5B (video world model 기반)", "head": "discrete_token", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": 1, "ft": None,
 "spatial": 93.2, "object": 95.0, "goal": 91.6, "long": 72.6, "avg": 88.1,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T5 FlowVLA(ours); 'discrete robot action chunk' 이산 토큰; 8.5B Emu3 백본; wrist 카메라 명시; LIBERO 평가 에피소드·seed 미기재",
 "table": "T5"},

{"id": "2606.22794", "model": "UniFS", "pub": "2026-06", "params_b": 0.5,
 "backbone": "Qwen2.5-0.5B + 랜덤 초기화 action expert", "head": "regression", "chunk": 8,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": 1, "ft": None,
 "spatial": 99.6, "object": 99.6, "goal": 98.2, "long": 95.6, "avg": 98.3,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T11 UniFS(Ours); third-person + wrist + proprio 입력, action chunk 8, MLP head; 0.5B는 언어 백본 기준; 에피소드 수 미기재",
 "table": "T11"},

{"id": "2611.10443", "model": "SPARK-VLA", "pub": "2026-11", "params_b": 0.5,
 "backbone": "0.5B LLM 백본 + LoRA 공간 브랜치 + knowledge router", "head": "regression", "chunk": None,
 "ep_per_task": 10, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": 1, "ft": None,
 "spatial": 99.6, "object": 99.6, "goal": 98.0, "long": 96.6, "avg": 98.5,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T11 SPARK-VLA(Ours), LLM Size 0.5B·trainable 53M; 'each task over 10 episodes'; wrist+side 카메라; 학습 파라미터 53M는 별도 표기",
 "table": "T11"},

{"id": "2609.24274", "model": "IMPACT (vla.simd)", "pub": "2026-09", "params_b": None,
 "backbone": "ACT 확장(언어 조건) — 소형 Transformer", "head": "regression", "chunk": None,
 "ep_per_task": 20, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": None, "ft": "per_suite",
 "spatial": 83.5, "object": 83.5, "goal": 84.5, "long": 54.0, "avg": 76.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T7 'IMPACT, final' 행; 'train one policy per suite', 각 태스크 20 initial states; resize/normalization 파이프라인 명시; CPU 추론 연구(로봇 사전학습 없음)",
 "table": "T7"},

{"id": "2608.25659", "model": "GaussianDream++", "pub": "2026-08", "params_b": None,
 "backbone": "PaliGemma(π0.5 계열) + World Tokens/Action Expert", "head": "flow_matching", "chunk": None,
 "ep_per_task": 20, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": 1, "ft": None,
 "spatial": 99.2, "object": 99.6, "goal": 99.0, "long": 96.6, "avg": 98.6,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T16 GaussianDream++(Ours); '20 trials per task and condition'; wrist 카메라 고정 사용 명시; 총 파라미터 미기재",
 "table": "T16"},
]

BATCH["D"] = [
{"id": "2610.38661", "model": "QbD-VLA (on pi0.5)", "pub": "2026-10", "params_b": 3.3,
 "backbone": "π0.5 (flow matching) + mixed-precision quantization", "head": "flow_matching", "chunk": None,
 "ep_per_task": 20, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 98.5, "object": 99.0, "goal": 94.0, "long": 93.5, "avg": 96.2,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T10 π0.5 + QbD-VLA W4A5.74 행; '20 initial states per task'(200 episodes/suite); FP π0.5 기준선 96.8; 양자화 모델이라 성능 손실 포함",
 "table": "T10"},

{"id": "2612.14342", "model": "RayWrist (on pi0.5)", "pub": "2026-12", "params_b": None,
 "backbone": "π0.5(frozen) + RayWrist adapter 13.75M", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": 1, "ft": "per_suite",
 "spatial": 96.0, "object": 95.8, "goal": 95.4, "long": 84.2, "avg": 92.85,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T13 RayWrist(π0.5) 행 = wrist 뷰 결손 조건(어댑터만 학습, 백본 동결); '50 evaluation episodes per task'; 'LIBERO uses one policy per suite'; 백본 동결이라 총 파라미터 미기재",
 "table": "T13"},

{"id": "2609.09941", "model": "HaWMPO (OpenVLA-OFT)", "pub": "2026-09", "params_b": None,
 "backbone": "OpenVLA-OFT + Wan2.2-TI2V-5B world model", "head": "l1_regression", "chunk": None,
 "ep_per_task": 20, "lib_tasks": 30, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 77.2, "object": 52.2, "goal": 61.6, "long": None, "avg": 63.7,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T8 HaWMPO(Ours), Spatial/Goal/Object 3 suite만(장기 suite 미보고) → 4-suite 완전사례 아님; '20 trials per method per task'; 기준선 OpenVLA-OFT-base 48.7로 표준 프로토콜과 점수 수준이 달라 주의",
 "table": "T8"},

{"id": "2610.09509", "model": "TERRA", "pub": "2026-10", "params_b": 7.0,
 "backbone": "OpenVLA-7B + temporal-effect latent action", "head": "discrete_token", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": 1, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": None, "ft": "per_suite",
 "spatial": 94.1, "object": 95.2, "goal": 93.8, "long": 90.6, "avg": 93.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T1 TERRA(ours); 'single fine-tuning seed, 10 tasks per suite, 50 rollouts per task'; 224x224 crop/resize; OpenVLA-7B에서 출발; suite별 미세조정",
 "table": "T1"},

{"id": "2608.09730", "model": "World Tokens", "pub": "2026-08", "params_b": 2.0,
 "backbone": "Qwen3-VL-2B + World Adapter + DiT-B action expert", "head": "flow_matching", "chunk": 8,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": 1, "ft": None,
 "spatial": 99.6, "object": 98.8, "goal": 97.4, "long": 97.0, "avg": 98.2,
 "simpler": 71.5, "calvin": None, "calvin_metric": None,
 "note": "T7 'World Tokens (ours)', 2B backbone·action chunk 8; '50 episodes per task, 2,000 total'; 2x224 카메라(head+wrist); SIMPLER WidowX 71.5(GoogleRobot 82.1은 T9)",
 "table": "T7"},

{"id": "2612.05971", "model": "Next-WAM", "pub": "2026-12", "params_b": None,
 "backbone": "Lance-3B MoT + 0.4B action expert", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": 1, "wrist": 1, "ft": None,
 "spatial": 98.6, "object": 99.8, "goal": 98.2, "long": 97.0, "avg": 98.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T1 Next-WAM(Ours); '50 rollouts per task'; 224x224 외부+wrist 결합, 8차원 proprio; Lance-3B + 0.4B expert로만 서술되어 총계 공란",
 "table": "T1"},

{"id": "2609.19796", "model": "LIFD (Staged)", "pub": "2026-09", "params_b": None,
 "backbone": "3D-aware slot representation + diffusion policy head", "head": "diffusion", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": 3, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": 0, "ft": None,
 "spatial": 93.6, "object": 92.8, "goal": 91.3, "long": 88.6, "avg": 91.6,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T6 LIFD (Staged) 행; 'three seeds x 50 rollouts/task/seed(150/task)'; 배포 조건은 RGB 1대+proprio라 wrist 미사용; 표준편차 ±표기",
 "table": "T6"},

{"id": "2603.10448", "model": "DiT4DiT", "pub": "2026-03", "params_b": None,
 "backbone": "video DiT(GR1 사전학습) + Action DiT", "head": "flow_matching", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": 720, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": 0, "ft": None,
 "spatial": 98.4, "object": 99.6, "goal": 98.6, "long": 97.6, "avg": 98.6,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T10 DiT4DiT(from scratch); '50 rollouts with maximum episode horizon of 720 environment steps'(max_steps 유일 기재 사례); wrist 미사용(향후 과제로 서술); proprio 입력 명시",
 "table": "T10"},

{"id": "2610.06090", "model": "EAPN", "pub": "2026-10", "params_b": None,
 "backbone": "DDPM-ACT 기반 flow/diffusion policy", "head": "flow_matching", "chunk": None,
 "ep_per_task": None, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 97.6, "object": 99.0, "goal": 96.4, "long": 92.6, "avg": 96.4,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T15 EAPN DD=1(지연 1스텝) 행; 지연(DD) 5/10/15 조건(T16)도 보고되어 대표 행을 DD=1로 선택; 에피소드·seed 미기재",
 "table": "T15"},
]

BATCH["E"] = [
{"id": "2605.02739", "model": "Latent Bridge (on pi0.5)", "pub": "2026-05", "params_b": None,
 "backbone": "π0.5 (SigLIP + DiT action head) + Latent Bridge", "head": "flow_matching", "chunk": None,
 "ep_per_task": 20, "lib_tasks": 40, "seeds": 3, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 1, "wrist": None, "ft": "per_suite",
 "spatial": 99.0, "object": 97.67, "goal": 97.33, "long": 93.67, "avg": 96.92,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T5 π0.5 + Latent Bridge(ours) 행; '3 random seeds x 20 episodes per task'; proprio 상태 qt 입력 명시; suite별 학습·평가(per_suite); 총 파라미터 미기재",
 "table": "T5"},
]

BATCH["F"] = [
{"id": "2506.21539", "model": "WorldVLA (512x512)", "pub": "2025-06", "params_b": None,
 "backbone": "Chameleon 계열 MLLM (autoregressive action world model)", "head": "discrete_token", "chunk": None,
 "ep_per_task": 50, "lib_tasks": 40, "seeds": None, "max_steps": None, "preproc": 1, "simver": 0,
 "proprio": None, "wrist": None, "ft": None,
 "spatial": 87.6, "object": 96.2, "goal": 83.4, "long": 60.0, "avg": 81.8,
 "simpler": None, "calvin": None, "calvin_metric": None,
 "note": "T4 'WorldVLA (512*512)' 행(256*256 변형은 79.1); 'each task is evaluated for 50 rollouts under different initial states'; 512 해상도; 표준 모델 known-item으로 표본 외 추가(초록에 LIBERO 없음)",
 "table": "T4"},

{"id": "2411.02359", "model": "DeeR-VLA (RoboFlamingo 3B)", "pub": "2024-11", "params_b": 3.0,
 "backbone": "RoboFlamingo (Flamingo 구조, M-3B 계열)", "head": "regression", "chunk": None,
 "ep_per_task": None, "lib_tasks": None, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": 0, "wrist": None, "ft": "multi_task",
 "spatial": None, "object": None, "goal": None, "long": None, "avg": None,
 "simpler": None, "calvin": 4.13, "calvin_metric": "avg_len",
 "note": "CALVIN LH-MTLC만 평가(LIBERO 없음): T20 DeeR(ours) 평균 완수 길이 4.13(GR-1 4.21); RGB만 입력(proprio 미사용 명시); Flamingo 3B 기반; 표준 모델 known-item으로 표본 외 추가",
 "table": "T20"},

{"id": "2311.01378", "model": "RoboFlamingo (M-3B)", "pub": "2023-11", "params_b": 3.0,
 "backbone": "Flamingo 구조(M-3B: 총 3B / LLM 1B)", "head": "regression", "chunk": None,
 "ep_per_task": None, "lib_tasks": None, "seeds": None, "max_steps": None, "preproc": 0, "simver": 0,
 "proprio": None, "wrist": None, "ft": "multi_task",
 "spatial": None, "object": None, "goal": None, "long": None, "avg": None,
 "simpler": None, "calvin": 4.09, "calvin_metric": "avg_len",
 "note": "CALVIN ABCD(Lang)→D만 평가: T14 RoboFlamingo 평균 완수 길이 4.09(1단계 성공률 0.964); T8 M-3B 총 3B·LLM 1B·학습 1B; 표준 모델 known-item으로 표본 외 추가",
 "table": "T14"},
]


def append(batch_name):
    out = BASE / "coding2.jsonl"
    have = set()
    if out.exists():
        have = {json.loads(l)["id"] for l in out.read_text().splitlines() if l.strip()}
    n = 0
    with out.open("a", encoding="utf-8") as f:
        for r in BATCH[batch_name]:
            if r["id"] in have:
                continue
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    print("appended", n, "total", len(have) + n)


if __name__ == "__main__":
    import sys
    for b in sys.argv[1:]:
        append(b)
