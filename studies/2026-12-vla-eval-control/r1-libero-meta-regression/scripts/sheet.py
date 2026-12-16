"""코딩용 증거 시트 출력기.

사용: python3 sheet.py ID [ID ...] [--maxrows N]
증거 파일(sources/evidence/{id}.json)이 없으면 그 자리에서 수집한다.
"""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
sys.path.insert(0, str(BASE / "scripts"))
from build_evidence import build  # noqa: E402

PROTO_KEYS = [
    ("episodes/trials", re.compile(r"episodes?|trials?|rollouts?|demonstrations? per|평가", re.I)),
    ("steps", re.compile(r"max(imum)?[ _-]?(episode[ _-]?)?steps?|time ?limit|horizon|step limit", re.I)),
    ("seed", re.compile(r"seeds?|random(ly)? (init|state)", re.I)),
    ("chunk", re.compile(r"action (chunk|horizon)|chunk size|replan|open[- ]loop|n_action_steps", re.I)),
    ("obs", re.compile(r"propriocept|wrist|resolution|resize|crop|augment", re.I)),
    ("env", re.compile(r"mujoco|robosuite|simulator version|libero version", re.I)),
    ("params", re.compile(r"\d+(\.\d+)?\s?[BM]\b (parameters|params)|parameters?|billion", re.I)),
    ("ft", re.compile(r"single[- ]task|multi[- ]task|fine[- ]?tun|per[- ]suite|one policy", re.I)),
]


def sheet(aid, maxrows=26, maxtables=4):
    fp = SRC / "evidence" / f"{aid}.json"
    if not fp.exists():
        build(aid)
    rec = json.loads(fp.read_text())
    out = [f"### {aid} | {rec['title'][:120]} | src={rec['source']}"]
    # 벤치마크 표
    tabs = [t for t in rec["tables"]]
    out.append(f"[tables matching benchmark = {len(tabs)}]")
    for t in tabs[:maxtables]:
        rows = [r for r in t["rows"] if r.strip(" |")]
        out.append(f"--T{t['n']} cap: {t['caption'][:150]}")
        for r in rows[:maxrows]:
            out.append("   " + r[:300])
        if len(rows) > maxrows:
            out.append(f"   ...({len(rows)-maxrows} rows)")
    # 프로토콜 문장
    seen, picks = set(), []
    for label, pat in PROTO_KEYS:
        n = 0
        for p in rec["proto"]:
            if n >= 3:
                break
            if pat.search(p) and p not in seen:
                seen.add(p)
                picks.append(f"  [{label}] {p[:420]}")
                n += 1
    out.append("[protocol sentences]")
    out += picks[:22]
    return "\n".join(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for aid in args:
        print(sheet(aid))
        print()
