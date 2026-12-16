"""72편 전수 재추출 보조 감사기.

원 코딩(coding.jsonl + coding2.jsonl)의 각 셀을 원문(`sources/fulltext`, 없으면
`sources/evidence`)과 대조해 근거 문장·표 행을 모아 준다. 판정은 사람(에이전트)이 한다.

출력
  sources/reextraction_audit.json   : 논문별 기계 점검 결과
  sources/reextract_review/{id}.txt : 논문 1편 리뷰용 원문 발췌(표 전문 포함)

4-suite 대조 방식
  HTML에서 뽑은 표는 헤더 셀이 병합돼 열 인덱스가 어긋나는 경우가 흔하다
  (예: 'Success Rate ↑'가 두 열을 덮음). 그래서 열 인덱스 대신 **행 안의 숫자
  창(window)** 을 쓴다. 한 행에서 [0,100] 숫자 4~5개를 순서대로 잘라 suite 순서에
  대응시키고, 코딩값과 가장 많이 맞는 창을 후보로 남긴다. 창의 위치와 인쇄 평균을
  함께 보여 주므로 사람이 어느 행·어느 열인지 확인할 수 있다.
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FT = BASE / "sources" / "fulltext"
EV = BASE / "sources" / "evidence"
OUT = BASE / "sources" / "reextraction_audit.json"
REV = BASE / "sources" / "reextract_review"

SUITE = ["spatial", "object", "goal", "long"]
NUMCELL = re.compile(r"^\s*\*{0,2}\s*(\d{1,3}(?:\.\d+)?)\s*%?\s*\*{0,2}\s*$")

CHUNK_RX = re.compile(
    r"((action\s+)?chunk(\s+size)?|action horizon|execution horizon|horizon length|"
    r"predicts? (\w+|a|an|\d+)[- ]?(action|step)|n-action|H\s*=\s*\d+|N\s*=\s*\d+)", re.I)
PROPRIO_RX = re.compile(r"(propriocept|proprio|\brobot state\b|state vector|joint (state|position)|"
                        r"end[- ]effector (state|pose)|\bq_t\b|\bp_t\b|state input)", re.I)
PROPRIO_NEG = re.compile(r"(without (using )?(robot )?(state|proprioception)|no (robot )?state|"
                         r"do(es)? not (use|include) .{0,30}(state|proprio)|"
                         r"state[- ]free|without proprioception|excludes? .{0,20}(state|proprio)|"
                         r"not (use|include) .{0,20}proprio)", re.I)
WRIST_RX = re.compile(r"(wrist camera|wrist[- ]view|wrist image|gripper camera|eye[- ]in[- ]hand)", re.I)
WRIST_NEG = re.compile(r"(without .{0,30}wrist|no wrist|wrist.{0,20}(not|un)used)", re.I)
HEAD_RX = {
    "flow_matching": re.compile(r"(flow[- ]matching|rectified flow)", re.I),
    "diffusion": re.compile(r"(diffusion polic|diffusion head|denois|DDPM|action diffusion)", re.I),
    "discrete_token": re.compile(r"((action|discrete) tokens?|tokeniz\w+ action|256 bins?|"
                                 r"autoregressive(ly)? (decode|predict)|FAST tokenizer|"
                                 r"discretiz\w+ (the )?action)", re.I),
    "regression": re.compile(r"(L1 (head|loss|regression)|ℓ1|\\ell_1|MAE loss|MSE (head|regression|loss)|"
                             r"L2 (head|loss|regression)|continuous action (head|prediction)|"
                             r"regress\w+ (the )?action|l1 loss)", re.I),
}
EP_RX = re.compile(r"(\d[\d,]*)\s*(episodes?|rollouts?|trials?|demonstrations?|initial states?|"
                   r"test(ing)? (episodes|trials))", re.I)
SEED_RX = re.compile(r"(\d+)\s*(random )?(seeds?|runs?|initializations?)\b", re.I)
STEPS_RX = re.compile(r"(max(imum)?[ _-]?(episode[ _-]?)?(steps?|length)|step limit|time limit|"
                      r"horizon of \d+|\b\d{2,4}\s*(steps|timesteps))", re.I)
PARAMS_RX = re.compile(r"(\d+(?:\.\d+)?)\s?B\b|(\d+(?:\.\d+)?)\s?billion", re.I)
PREP_RX = re.compile(r"(resiz|crop|augment|224\s*[x×]|256\s*[x×]|normaliz)", re.I)
SIMVER_RX = re.compile(r"(robosuite|mujoco|libero[- _]?(v|version)|LIBERO-?100|libero_?[a-z]*\s*v?\d)", re.I)


def load(aid):
    p = FT / f"{aid}.json"
    if p.exists():
        d = json.loads(p.read_text())
        return {"id": aid, "source": d.get("source"), "title": d.get("title"),
                "paras": d.get("paras") or [], "tables": d.get("tables") or []}
    p = EV / f"{aid}.json"
    d = json.loads(p.read_text())
    return {"id": aid, "source": d.get("source"), "title": d.get("title"),
            "paras": d.get("proto") or [], "tables": d.get("tables") or [],
            "evidence_only": True}


def sentences(paras):
    out = []
    for p in paras:
        for s in re.split(r"(?<=[.!?])\s+", p):
            s = s.strip()
            if 20 <= len(s) <= 700:
                out.append(s)
    return out


def rows_num(cells):
    """(index, value, has_pct) 목록 — 0~100 범위의 첫 숫자.

    '84.7 ±\\pm 0.9%' 처럼 표준편차가 붙은 셀도 값으로 읽는다. rank 열(1·2·3)이
    suite 값처럼 섞이지 않도록, '%'가 붙은 셀이 4개 이상이면 그것만 쓴다.
    """
    out = []
    for i, c in enumerate(cells):
        m = re.search(r"(\d{1,3}(?:\.\d+)?)", c)
        if not m:
            continue
        v = float(m.group(1))
        if 0.0 <= v <= 100.0:
            out.append((i, v, "%" in c))
    pct = [x for x in out if x[2]]
    return pct if len(pct) >= 4 else out


def suite_tables(tabs):
    found = []
    for t in tabs:
        rows = t.get("rows") or []
        for hi, row in enumerate(rows[:5]):
            low = row.lower()
            if sum(1 for s in SUITE if re.search(r"\b" + s + r"\b", low)) >= 3:
                order = []
                for s in SUITE:
                    m = re.search(r"\b" + s + r"\b", low)
                    if m:
                        order.append((m.start(), s))
                found.append({"n": t.get("n"), "caption": (t.get("caption") or "")[:160],
                              "header": row, "header_index": hi,
                              "order": [s for _, s in sorted(order)],
                              "rows": rows})
                break
    return found


def windows(nums, order):
    """한 행의 숫자 목록에서 suite 순서에 맞는 창 후보들.

    rank 열이 suite 값 사이에 끼어드는 표(SR|Rank|SR|Rank...)를 잡기 위해
    stride 1(연속)과 stride 2(한 칸 건너) 시퀀스를 모두 본다.
    """
    n = len(order)
    out = []
    seqs = [nums]
    if len(nums) >= 2 * n:
        seqs.append(nums[0::2])
        seqs.append(nums[1::2])
    for seq in seqs:
        for start in range(0, max(1, len(seq) - n + 1)):
            win = seq[start:start + n]
            if len(win) < n:
                continue
            avg = None
            if len(seq) > n:
                avg = seq[start - 1][1] if start > 0 else seq[start + n][1]
            out.append({"start_index": win[0][0], "vals": {s: v for (_, v, _p), s in zip(win, order)},
                        "printed_avg": avg, "stride": 1 if seq is nums else 2})
    return out


def audit_four_suite(d, rec):
    tabs = suite_tables(d["tables"])
    coded = {s: rec.get(s) for s in SUITE}
    coded_vals = [v for v in coded.values() if v is not None]
    cands = []
    for t in tabs:
        for row in t["rows"][t["header_index"] + 1:]:
            cells = row.split("|")
            label = cells[0].strip()
            nums = rows_num(cells[1:])
            if len(nums) < 4:
                continue
            for w in windows(nums, t["order"]):
                hit = sum(1 for s, v in w["vals"].items()
                          if coded.get(s) is not None and abs(coded[s] - v) <= 0.05)
                tot = len(coded_vals)
                exact = sum(1 for s, v in w["vals"].items() if coded.get(s) is not None
                            and abs(coded[s] - v) <= 0.05)
                cands.append({"table": t["n"], "label": label[:80], "vals": w["vals"],
                              "hit": hit, "tot": tot, "printed_avg": w["printed_avg"],
                              "col_start": w["start_index"]})
    cands.sort(key=lambda c: (-c["hit"], abs((c["printed_avg"] or 0) - (rec.get("avg") or 0))))
    verdict = "no_suite_table"
    if cands:
        best = cands[0]
        if best["tot"] and best["hit"] == best["tot"]:
            verdict = "all_coded_found" if best["tot"] == 4 else "coded_cells_found"
        else:
            verdict = "not_found"
    return {"tables_with_suites": [t["n"] for t in tabs], "coded": coded,
            "candidates": cands[:10], "verdict": verdict,
            "raw_tables": [{"n": t["n"], "header": t["header"][:200],
                            "rows": [r[:240] for r in t["rows"][t["header_index"]:t["header_index"] + 14]]}
                           for t in tabs]}


def find(cands, rx, limit=6):
    out = []
    for s in cands:
        if rx.search(s):
            out.append(s)
            if len(out) >= limit:
                break
    return out


def audit_paper(rec, meta):
    aid = rec["id"]
    d = load(aid)
    S = sentences(d["paras"])
    tabtext = [" | ".join(t.get("rows") or []) for t in d["tables"]]
    res = {"id": aid, "model": rec.get("model"), "title": d.get("title"),
           "source": d.get("source")}

    pub = rec.get("pub") or ""
    res["year"] = {"coded": pub}
    if aid in meta:
        m = meta[aid]
        res["year"].update({"latest_version": m["arxiv_id_version"], "latest_ym": m["updated_latest"][:7],
                            "v1": m["published_v1"][:7]})
        cy, cm = pub.split("-")[0], pub.split("-")[1]
        ly, lm = m["updated_latest"][:4], m["updated_latest"][5:7]
        res["year"]["delta_months"] = (int(ly) - int(cy)) * 12 + (int(lm) - int(cm))
        res["year"]["ok"] = (cy == ly and cm == lm)
    else:
        res["year"]["ok"] = None

    res["four_suite"] = audit_four_suite(d, rec)

    chunk_hits = find(S + tabtext, CHUNK_RX, 8)
    nums = []
    for s in chunk_hits:
        for m in re.finditer(r"(?:chunk|horizon|\bH\b|\bN\b)\D{0,25}?(\d{1,3})\b", s):
            v = int(m.group(1))
            if 1 <= v <= 200:
                nums.append(v)
    res["chunk"] = {"coded": rec.get("chunk"), "hits": chunk_hits, "numbers_seen": sorted(set(nums))}

    ph = find(S, PROPRIO_RX, 8)
    res["proprio"] = {"coded": rec.get("proprio"), "hits": ph,
                      "negative": [s for s in ph if PROPRIO_NEG.search(s)][:3]}
    wh = find(S, WRIST_RX, 4)
    res["wrist"] = {"coded": rec.get("wrist"), "hits": wh,
                    "negative": [s for s in wh if WRIST_NEG.search(s)][:2]}
    res["head"] = {"coded": rec.get("head"),
                   "signals": {k: v for k, v in ((k, find(S, rx, 3)) for k, rx in HEAD_RX.items()) if v}}
    res["ep"] = {"coded": rec.get("ep_per_task"), "hits": find(S, EP_RX, 5)}
    res["seeds"] = {"coded": rec.get("seeds"), "hits": find(S, SEED_RX, 3)}
    res["max_steps"] = {"coded": rec.get("max_steps"), "hits": find(S + tabtext, STEPS_RX, 3)}
    res["params"] = {"coded": rec.get("params_b"), "hits": find(S, PARAMS_RX, 3)}
    res["preproc"] = {"coded": rec.get("preproc"), "hits": find(S, PREP_RX, 3)}
    res["simver"] = {"coded": rec.get("simver"), "hits": find(S + tabtext, SIMVER_RX, 3)}
    res["ft"] = {"coded": rec.get("ft"),
                 "hits": find(S, re.compile(r"(per[- ]suite|separate polic|single polic|"
                                            r"one polic|multi[- ]task polic|all four (sub)?sets|"
                                            r"combined dataset|jointly train|train a single)", re.I), 4)}
    res["note_coded"] = rec.get("note")
    res["table_coded"] = rec.get("table")
    return res, d


def review_text(res):
    L = []
    A = L.append
    A(f"### {res['id']} | {res['model']} | {res['title'][:90]} [{res['source']}]")
    y = res["year"]
    A(f"YEAR coded={y['coded']} latest={y.get('latest_version')} latest_ym={y.get('latest_ym')} "
      f"delta_m={y.get('delta_months')} ok={y.get('ok')}")
    fs = res["four_suite"]
    A(f"4SUITE verdict={fs['verdict']} coded={fs['coded']} (table_coded={res['table_coded']})")
    for c in fs["candidates"][:6]:
        mark = "MATCH" if c["tot"] and c["hit"] == c["tot"] else "     "
        A(f"   {mark} T{c['table']} [{c['label'][:44]}] {c['vals']} hit={c['hit']}/{c['tot']} avg={c['printed_avg']}")
    for t in fs["raw_tables"]:
        A(f"   RAW T{t['n']}: {t['header']}")
        for r in t["rows"][1:12]:
            A(f"        | {r}")
    A(f"CHUNK coded={res['chunk']['coded']} seen={res['chunk']['numbers_seen']}")
    for s in res["chunk"]["hits"][:4]:
        A(f"   · {s[:240]}")
    A(f"PROPRIO coded={res['proprio']['coded']} neg={len(res['proprio']['negative'])}")
    for s in res["proprio"]["hits"][:5]:
        A(f"   · {s[:240]}")
    A(f"WRIST coded={res['wrist']['coded']} neg={len(res['wrist']['negative'])}")
    for s in res["wrist"]["hits"][:3]:
        A(f"   · {s[:200]}")
    A(f"HEAD coded={res['head']['coded']} signals={ {k: len(v) for k, v in res['head']['signals'].items()} }")
    for k, v in res["head"]["signals"].items():
        A(f"   [{k}] {v[0][:220]}")
    A(f"EP coded={res['ep']['coded']}")
    for s in res["ep"]["hits"][:3]:
        A(f"   · {s[:200]}")
    A(f"SEEDS coded={res['seeds']['coded']}")
    for s in res["seeds"]["hits"][:2]:
        A(f"   · {s[:180]}")
    A(f"STEPS coded={res['max_steps']['coded']}")
    for s in res["max_steps"]["hits"][:2]:
        A(f"   · {s[:180]}")
    A(f"PARAMS coded={res['params']['coded']}")
    for s in res["params"]["hits"][:2]:
        A(f"   · {s[:180]}")
    A(f"PREPROC coded={res['preproc']['coded']} | SIMVER coded={res['simver']['coded']}")
    for s in res["preproc"]["hits"][:2]:
        A(f"   pre · {s[:160]}")
    for s in res["simver"]["hits"][:2]:
        A(f"   sim · {s[:160]}")
    A(f"FT coded={res['ft']['coded']}")
    for s in res["ft"]["hits"][:3]:
        A(f"   · {s[:180]}")
    A(f"NOTE: {res['note_coded']}")
    return "\n".join(L)


def main():
    recs = []
    for f in ("coding.jsonl", "coding2.jsonl"):
        for line in (BASE / f).read_text().splitlines():
            if line.strip():
                recs.append(json.loads(line))
    meta = json.loads((BASE / "sources" / "arxiv_meta_72.json").read_text())
    REV.mkdir(exist_ok=True)
    out = {}
    for rec in recs:
        res, _ = audit_paper(rec, meta)
        out[rec["id"]] = res
        (REV / f"{rec['id']}.txt").write_text(review_text(res))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    from collections import Counter
    print("papers", len(out))
    print("year", Counter(v["year"].get("ok") for v in out.values()))
    print("4suite", Counter(v["four_suite"]["verdict"] for v in out.values()))
    print("no_suite_table:", [k for k, v in out.items() if v["four_suite"]["verdict"] == "no_suite_table"])
    print("not_found:", [k for k, v in out.items() if v["four_suite"]["verdict"] == "not_found"])


if __name__ == "__main__":
    main()
