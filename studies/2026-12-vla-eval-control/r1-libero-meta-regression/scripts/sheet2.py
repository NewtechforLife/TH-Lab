"""코딩용 증거 시트 v2 — 필드별 표적 추출 + LIBERO 4-suite 행 자동 후보.

사용: python3 sheet2.py ID [ID ...]
출력은 (1) LIBERO 표 자동 후보 행, (2) CALVIN/SIMPLER 표, (3) 필드별 후보 문장(짧게).
"""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SRC = BASE / "sources"
sys.path.insert(0, str(BASE / "scripts"))
from build_evidence import build  # noqa: E402

SUITE = ["spatial", "object", "goal", "long"]
NUM = re.compile(r"-?\d+(?:\.\d+)?")

FIELD_PATTERNS = {
    "EPISODES": [r"(\d+)\s*(?:evaluation\s+)?(?:episodes?|trials?|rollouts?)\s*(?:per|for each|/)\s*task",
                 r"(?:per|each)\s*task[^.]{0,40}?(\d+)\s*(?:episodes?|trials?|rollouts?)",
                 r"(\d+)\s*(?:episodes?|trials?|rollouts?)\s*per\s*(?:task|suite)"],
    "MAXSTEPS": [r"max(?:imum)?[ _-]?(?:episode[ _-]?)?steps?[^.\n]{0,60}?(\d{2,4})",
                 r"(\d{3,4})\s*(?:maximum\s*)?(?:environment\s*)?steps"],
    "SEEDS": [r"(\d+)\s*(?:random\s*)?seeds?", r"seed[^.\n]{0,30}?(\d+)"],
    "CHUNK": [r"action\s*(?:chunk(?:ing)?|horizon)[^.\n]{0,50}?(\d+)",
              r"chunk\s*size[^.\n]{0,40}?(\d+)"],
    "PARAMS": [r"(\d+(?:\.\d+)?)\s*B(?:illion)?\s*(?:parameters|params)", r"(\d+(?:\.\d+)?)\s*B\b",
               r"(\d+)\s*M\s*parameters"],
    "PROPRIO": [r"propriocepti[^.]{0,160}"],
    "WRIST": [r"wrist[^.]{0,160}"],
    "ENVV": [r"(?:mujoco|robosuite|libero)\s*(?:version\s*)?v?(\d+\.\d+(?:\.\d+)?)"],
    "RESIZE": [r"(?:resize|resolution)[^.]{0,120}"],
    "FT": [r"(?:single|multi)[- ]task[^.]{0,160}"],
}


def cells(row):
    return [c.strip() for c in row.split("|")]


def strip_std(s):
    s = re.sub(r"±\s*\\?pm?\s*[\d.]+", "", s)
    s = re.sub(r"±\s*[\d.]+", "", s)
    s = re.sub(r"\\pm\s*[\d.]+", "", s)
    return s


def libero_row(t):
    """4-suite 헤더 표에서 'ours' 성격 행을 찾아 suite별 첫 숫자를 뽑는다."""
    rows = t["rows"]
    for hi, r in enumerate(rows[:4]):
        low = r.lower()
        if sum(s in low for s in SUITE) >= 3:
            hdr = cells(r)
            idx = {}
            for i, c in enumerate(hdr):
                cl = c.lower()
                for s in SUITE:
                    if s in cl and s not in idx:
                        idx[s] = i
                if ("avg" in cl or "average" in cl or "mean" in cl) and "avg" not in idx:
                    idx["avg"] = i
            for r2 in rows[hi + 1:hi + 14]:
                c2 = cells(r2)
                lab = " ".join(c2[:2]).lower()
                if any(k in lab for k in ["ours", "fine-tuned", "finetuned", "libero"]) or len(idx) == 5:
                    vals = {}
                    for s, i in idx.items():
                        if i < len(c2):
                            m = NUM.search(strip_std(c2[i]))
                            if m:
                                vals[s] = float(m.group())
                    if len(vals) >= 4:
                        return lab.strip()[:60], vals
    return None, {}


def targeted(paras, pats, n=2, width=200):
    hits = []
    for p in paras:
        for pat in pats:
            for m in re.finditer(pat, p, re.I):
                a = max(0, m.start() - 70)
                hits.append(p[a:m.end() + width].replace("\n", " ")[:300])
                if len(hits) >= n:
                    return hits
    return hits


def sheet(aid):
    fp = SRC / "evidence" / f"{aid}.json"
    if not fp.exists():
        build(aid)
    rec = json.loads(fp.read_text())
    out = [f"### {aid} | {rec['title'][:110]} | {rec['source']}"]
    lib_tabs = [t for t in rec["tables"] if re.search(r"libero|spatial", (t["caption"] + " ".join(t["rows"])).lower())]
    out.append(f"[LIBERO-candidate tables: {len(lib_tabs)}]")
    for t in lib_tabs[:2]:
        lab, vals = libero_row(t)
        out.append(f"--T{t['n']} cap:{t['caption'][:90]}")
        for r in t["rows"][:12]:
            out.append("   " + r[:230])
        if lab:
            out.append(f"   AUTO rows~'{lab}' -> " + " ".join(f"{k}={v}" for k, v in vals.items()))
    for kind, pat in [("CALVIN", r"calvin"), ("SIMPLER", r"simpler|visual matching")]:
        for t in rec["tables"]:
            if re.search(pat, (t["caption"] + " ".join(t["rows"])).lower()):
                out.append(f"--{kind} T{t['n']} cap:{t['caption'][:90]}")
                for r in t["rows"][:9]:
                    out.append("   " + r[:230])
                break
    out.append("[field candidates]")
    for f, pats in FIELD_PATTERNS.items():
        hs = targeted(rec["proto"], pats)
        for h in hs[:1]:
            out.append(f"  {f}: ...{h[:260]}")
    return "\n".join(out)


if __name__ == "__main__":
    for aid in [a for a in sys.argv[1:] if not a.startswith("--")]:
        print(sheet(aid)); print()
