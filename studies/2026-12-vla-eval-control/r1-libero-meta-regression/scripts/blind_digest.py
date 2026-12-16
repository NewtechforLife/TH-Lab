"""블라인드 재코딩용 다이제스트 생성 (코딩 CSV를 읽지 않는다).

입력: sources/blind_recode_sample.json(표본 id), sources/fulltext|evidence/*.json(전문),
      arXiv API(최신 버전 날짜·분류)
출력: ../blind_coding/digests/{id}.txt, ../blind_coding/arxiv_meta.json

다이제스트에는 (1) arXiv 메타(버전 날짜·분류·제목·초록), (2) LIBERO 관련 표 전체 행,
(3) 액션 헤드·청크·proprio·평가 프로토콜 관련 문장만 담는다. 코딩 값이나 note는
어디에서도 읽지 않으므로 재코더는 원문만 보고 코딩한다.
"""
import json, re, sys, time
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "blind_coding"
FT, EV = BASE / "sources" / "fulltext", BASE / "sources" / "evidence"
SUITE = ["spatial", "object", "goal", "long"]


def load(aid):
    p = FT / f"{aid}.json"
    if p.exists():
        return json.loads(p.read_text())
    d = json.loads((EV / f"{aid}.json").read_text())
    return {"id": aid, "source": d.get("source"), "title": d.get("title"),
            "paras": d.get("proto", []), "tables": d.get("tables", [])}


def arxiv_meta(ids):
    out = {}
    for i in range(0, len(ids), 20):
        r = requests.get("http://export.arxiv.org/api/query",
                         params={"id_list": ",".join(ids[i:i + 20]), "max_results": 50},
                         timeout=60)
        r.raise_for_status()
        for m in re.finditer(r"<entry>(.*?)</entry>", r.text, re.S):
            e = m.group(1)
            gid = re.search(r"<id>http://arxiv.org/abs/([^<]+)</id>", e).group(1)
            base = gid.split("v")[0]
            out[base] = {
                "arxiv_id_version": gid,
                "published_v1": re.search(r"<published>(.*?)</published>", e).group(1),
                "updated_latest": re.search(r"<updated>(.*?)</updated>", e).group(1),
                "title": re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", e, re.S).group(1)).strip(),
                "abstract": re.sub(r"\s+", " ", re.search(r"<summary>(.*?)</summary>", e, re.S).group(1)).strip(),
                "categories": re.findall(r'term="([^"]+)"', e)[:4],
            }
        time.sleep(3)  # arXiv API 예절
    return out


HEAD_PAT = re.compile(r"(flow[ -]?matching|diffusion|denois|regress|l1|l2|discret|token|autoregressive|"
                      r"action expert|gaussian|bin)", re.I)
CHUNK_PAT = re.compile(r"(action chunk|chunk size|chunk length|action horizon|execution horizon|"
                       r"open[- ]loop|replan|predicts? (a )?(sequence|chunk)|d ?=? ?\d+ ?(steps|actions)|"
                       r"\d+ actions? (per|at a time|each)|horizon)", re.I)
PROP_PAT = re.compile(r"(proprio|proprioce|end[- ]effector|robot state|state vector|wrist|"
                      r"camera|view|tactile|joint)", re.I)
EVAL_PAT = re.compile(r"(\d*\s*(episodes|rollouts|trials|seeds|runs|initial states|attempts)|per task|"
                      r"each task|evaluat\w*|success rate|LIBERO|benchmark suite)", re.I)


def sents(paras):
    for p in paras:
        for s in re.split(r"(?<=[.!?])\s+", p):
            s = s.strip()
            if 20 < len(s) < 600:
                yield s


def hits(paras, rx, exclude=None, cap=22):
    out, seen = [], set()
    for s in sents(paras):
        if rx.search(s) and (exclude is None or not exclude.search(s)) and s not in seen:
            seen.add(s)
            out.append(s)
    return out[:cap]


def digest(aid, meta):
    d = load(aid)
    m = meta.get(aid, {})
    L = []
    L.append(f"### {aid}  [{d.get('source')}]")
    L.append(f"TITLE: {m.get('title') or d.get('title')}")
    L.append(f"V1: {m.get('published_v1')}   LATEST: {m.get('updated_latest')}   "
             f"VERSION: {m.get('arxiv_id_version')}")
    L.append(f"CATEGORIES: {m.get('categories')}")
    L.append(f"ABSTRACT: {(m.get('abstract') or '')[:900]}")
    paras = d.get("paras") or []
    tabs = d.get("tables") or []
    L.append(f"# paras={len(paras)} tables={len(tabs)} chars={sum(len(p) for p in paras)}")

    allblob = (" ".join(paras) + " " + " ".join(" ".join(t.get("rows", [])) for t in tabs)
               + " " + " ".join((t.get("caption") or "") for t in tabs)).lower()
    L.append("MENTIONS: " + "  ".join(f"{k}={allblob.count(k)}" for k in SUITE + ["libero", "calvin", "simpler"]))

    L.append("\n== TABLES mentioning LIBERO or 2+ suite names ==")
    n = 0
    for t in tabs:
        blob = (" ".join(t.get("rows", [])) + " " + (t.get("caption") or "")).lower()
        if "libero" not in blob and sum(1 for k in SUITE if k in blob) < 2:
            continue
        n += 1
        L.append(f"--- TABLE {t['n']} caption: {(t.get('caption') or '')[:200]}")
        for row in t["rows"][:40]:
            L.append("   | " + row[:400])
        if n >= 8:
            break

    L.append("\n== ALL TABLE CAPTIONS ==")
    for t in tabs:
        cap = (t.get("caption") or "").strip()
        if cap:
            L.append(f"  T{t['n']}: {cap[:180]}")

    L.append("\n== LIBERO SENTENCES ==")
    for s_ in hits(paras, re.compile(r"LIBERO|spatial|long-horizon suite", re.I), cap=10):
        L.append(" * " + s_[:240])

    L.append("\n== HEAD / ACTION REPRESENTATION ==")
    for s in hits(paras, HEAD_PAT, cap=16):
        L.append(" * " + s[:240])

    L.append("\n== CHUNK / REPLAN ==")
    for s in hits(paras, CHUNK_PAT, cap=12):
        L.append(" * " + s[:240])

    L.append("\n== PROPRIOCEPTION / CAMERA / STATE ==")
    for s in hits(paras, PROP_PAT, cap=12):
        L.append(" * " + s[:240])

    L.append("\n== EVALUATION PROTOCOL / TASK COUNTS ==")
    for s in hits(paras, EVAL_PAT, cap=12):
        L.append(" * " + s[:240])
    return "\n".join(L)


def main(ids=None):
    rec = json.loads((BASE / "sources" / "blind_recode_sample.json").read_text())
    ids = ids or rec["sampled_ids"]
    (OUT / "digests").mkdir(parents=True, exist_ok=True)
    meta_path = OUT / "arxiv_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    need = [i for i in ids if i not in meta]
    if need:
        meta.update(arxiv_meta(need))
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    for aid in ids:
        txt = digest(aid, meta)
        (OUT / "digests" / f"{aid}.txt").write_text(txt)
        print(f"{aid}: {len(txt)} chars")


if __name__ == "__main__":
    main([a for a in sys.argv[1:] if not a.startswith("-")] or None)
