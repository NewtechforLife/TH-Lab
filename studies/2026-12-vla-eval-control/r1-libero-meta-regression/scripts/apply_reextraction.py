"""72편 전수 재추출 결과를 coding.jsonl / coding2.jsonl 에 반영한다.

각 변경은 (필드, 이전값, 이후값, 근거 위치, 근거 원문) 을 남기고
sources/reextraction_changelog.json 에 기록한다. 실행은 한 번만(멱등) 한다:
이미 적용된 값과 같으면 건너뛴다.

근거 표기는 `sources/reextract_review/{id}.txt` 의 표 번호(파서 T번호)와
원문 문장을 함께 적는다. 파서 T번호는 HTML 표 순번이고, 논문이 인쇄한 표 번호는
따로 적는다(예: T10 = 논문 Table 3).
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
META = json.loads((BASE / "sources" / "arxiv_meta_72.json").read_text())

# ---------------------------------------------------------------- 변경 표
CHANGES = {
    # --- 4-suite: 코더 누락(원문이 4-suite를 인쇄하고 있었음)
    "2412.01034": {
        "spatial": (84.4, "논문 Table 3 (=파서 T10) 'QAIL + QBC | INT4 | 84.4% | 83.6% | 76.4% | *50.4% | 73.1%'"),
        "object": (83.6, "같은 표·같은 행"),
        "goal": (76.4, "같은 표·같은 행"),
        "long": (50.4, "같은 표·같은 행의 *50.4%. 이전 값 47.8은 Table 2(파서 T7) 'QAIL+QBC 47.8%'(wQBC 절제 실험)에서 온 것"),
        "avg": (73.1, "같은 표의 Average 열 73.1%"),
    },
    "2609.36352": {
        "long": (96.6, "LIBERO-Long 표(파서 T6) 'StructRL (ours) | 96.6' (GR00T-N1.5). 4-suite 표(T9)는 Spatial/Object/Goal만 인쇄"),
        "avg": (None, "T9의 95.7은 3-suite 평균이라 4-suite 평균 열에서 제외"),
    },
    # --- chunk: 원문이 명시한 action horizon
    "2411.00508": {"chunk": (8, "'The size of the action chunk is 8, and the dimension of each action is 7.'")},
    "2503.22020": {"chunk": (10, "'We use an action chunk size of 10.'")},
    "2506.07530": {"chunk": (10, "'utilizing a batch size of 64 and action chunk size of 10.'")},
    "2505.06111": {"chunk": (12, "'allowing efficient action chunk prediction (we use a chunk size of 12 in practice).'"),
                   "proprio": (1, "'we use 2 multi-head attention blocks to process the latent action and visual embeddings, with a MLP layer to process proprioceptive states' (사전학습에서는 제외, 정책 디코더는 사용)")},
    "2504.19854": {"chunk": (5, "'NORA-Long ... uses an action chunk size of 5.'")},
    "2511.14659": {"chunk": (5, "'In NORA-1.5, we use the exact same horizon length as NORA-Long, i.e N=5.'")},
    "2611.30534": {"chunk": (50, "'π0.5 is fine-tuned ... and predicts chunks of H=50 actions.'")},
    "2511.18960": {"chunk": (8, "'The action chunk size is set to Lc=8.' (LIBERO 설정; RoboCasa·실기 설정은 25)")},
    "2611.23974": {"chunk": (8, "'By default, the action-chunk horizon is H=8.'")},
    "2611.20314": {"chunk": (10, "'We used action chunks with H=10 and da=7.'")},
    "2512.16811": {"chunk": (50, "'... an action chunk A_t=[a_t,...,a_t+H-1], where we set H=50.'")},
    "2611.29096": {"chunk": (50, "'We use chunk size H=50 and a nominal execution horizon of E=10.'"),
                   "proprio": (1, "'The policy receives two 640x480 overhead views, one 320x240 wrist view, the instruction, and six state coordinates.'"),
                   "wrist": (1, "같은 문장의 'one 320x240 wrist view'")},
    "2612.05971": {"chunk": (16, "T21 'H=16, E=10 | 98.60 | 99.80 | 98.00 | 96.40 | 98.20' 및 'At H=16, executing 10 actions ...'"),
},
    # --- proprio: 원문이 상태 입력을 명시
    "2509.06951": {"proprio": (1, "'where q_t denotes the proprioception information at time t' (모델 입력식)"),
                   "head": ("flow_matching", "'we employ a chunked action prediction ... and a flow-matching objective in continuous action space.' (VQ 토큰은 foresight 이미지용)")},
    "2509.25681": {"proprio": (1, "'The input sequence combines M images, language instructions, and robot state'")},
    "2608.25659": {"proprio": (1, "'Let o_t denote the current multi-view observation, l the language instruction, and r_t the robot state.'")},
    "2608.29208": {"proprio": (1, "'The observation o_t is a multimodal input consisting of images ..., a language instruction, and the current robot state q_t'")},
    "2609.24274": {"proprio": (1, "'it maps two camera views, robot state, and an instruction to a 50-action chunk'")},
    "2612.14342": {"proprio": (1, "'VLAs generate robot actions from camera observations, language instructions, and robot state'")},
    "2511.19859": {"proprio": (1, "'Given the language instruction x, initial observation I_0 and robot state s'")},
    "2311.01378": {"proprio": (1, "'the agent ... does not have access to the ground-truth state of the environment, but visual observations ... and its own proprioception states'")},
    "2506.01844": {"proprio": (1, "'The model ... accepts three RGB images, sensorimotor states, and a language instruction as inputs.'")},
    "2609.25627": {"proprio": (1, "'Conditioned on task instructions, visual observations, and robot states, the two experts ...'")},
    # --- head: 액션 헤드 라벨 오독
    "2510.00600": {"head": ("l1_regression", "'we chose to implement HyT in combination with the OFT fine-tuning recipe, which employs action chunking and continuous actions prediction (L1 head).' 256-bin 문장은 일반 VLA 서술")},
    "2408.05107": {"head": ("regression", "RoboFlamingo 정책 헤드: 'the desired relative pose is optimized via regression loss (MSE)' — 2311.01378 원문")},
    "2411.00508": {"head": ("regression", "'we simply add a 0.3B-parameter action decoder ... to predict continuous actions' 및 'We use the L1 regression-based objective to optimize the model' — 인용된 VLA들의 토큰 방식을 논문 자신의 헤드로 오독")},
    "2409.09016": {"head": ("regression", "'The controller is optimized via an inverse dynamics objective' — diffusion은 시각 플래너(액션 헤드 아님)")},
    # --- 기타 누락
    "2407.05996": {"seeds": (3, "'we test all models on all tasks with 20 rollouts each and average the results over 3 seeds'")},
    "2508.20072": {"seeds": (3, "'All experiments are run with 3 random seeds and the mean is reported'")},
    "2411.09153": {"ep_per_task": (25, "'We report average success rates on 25 evaluation episodes per task'")},
    "2412.07215": {"params_b": (4.0, "'The RoboTron-Mani model, with 4 billion parameters in bf16 precision'")},
}

# 노트에 덧붙일 문구(추출 근거 유지)
NOTE_APPEND = {
    "2412.01034": " [2026-12-16 재추출] 4-suite 표(Table 3) 전사: 84.4/83.6/76.4/50.4, 평균 73.1. 이전 long 47.8은 Table 2 절제값.",
    "2609.36352": " [2026-12-16 재추출] LIBERO-Long 96.6을 LIBERO-Long 표에서 추가 → 4-suite 완전사례. 인쇄 평균 95.7은 3-suite 평균.",
}


def main():
    recs, where = {}, {}
    for fname in ("coding.jsonl", "coding2.jsonl"):
        for line in (BASE / fname).read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                recs[r["id"]] = r
                where[r["id"]] = fname

    log = []
    # 1) 연도: 최신 arXiv 버전 규칙
    for rid, r in recs.items():
        m = META[rid]
        latest = m["updated_latest"][:7]
        if r["pub"] != latest:
            log.append({"id": rid, "model": r["model"], "field": "pub",
                        "before": r["pub"], "after": latest,
                        "evidence": f"arXiv {m['arxiv_id_version']} updated {m['updated_latest'][:10]} (v1 {m['published_v1'][:10]}); 프로토콜 4.1 '최신 버전 기준 게재 연·월'",
                        "file": where[rid]})
            r["pub"] = latest
    # 2) 필드별 변경
    for rid, fields in CHANGES.items():
        r = recs[rid]
        for field, (after, ev) in fields.items():
            before = r.get(field)
            if before == after:
                continue
            log.append({"id": rid, "model": r["model"], "field": field,
                        "before": before, "after": after, "evidence": ev, "file": where[rid]})
            r[field] = after
    for rid, extra in NOTE_APPEND.items():
        r = recs[rid]
        if extra.strip() not in (r.get("note") or ""):
            r["note"] = (r.get("note") or "") + extra

    # 3) 쓰기(원래 파일별·원래 순서 유지)
    for fname in ("coding.jsonl", "coding2.jsonl"):
        lines = [json.dumps(recs[i], ensure_ascii=False) for i, f in where.items() if f == fname]
        (BASE / fname).write_text("\n".join(lines) + "\n")

    (BASE / "sources" / "reextraction_changelog.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=1))
    print("changes", len(log), "records touched", len({x['id'] for x in log}))
    from collections import Counter
    print(Counter(x["field"] for x in log))


if __name__ == "__main__":
    main()
