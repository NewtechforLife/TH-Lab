"""코딩용 다이제스트: 논문 1편의 (1) LIBERO 4-suite 표, (2) SIMPLER/CALVIN 표,
(3) 평가 프로토콜 관련 수치 문장, (4) 모델 크기 문장, (5) 표 캡션 목록을 압축 출력."""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FT, EV = BASE / "sources/fulltext", BASE / "sources/evidence"
SUITE = ["spatial", "object", "goal", "long"]

def load(aid):
    p = FT / f"{aid}.json"
    if p.exists():
        return json.loads(p.read_text())
    p = EV / f"{aid}.json"
    d = json.loads(p.read_text())
    return {"id": aid, "source": d.get("source"), "title": d.get("title"),
            "paras": d.get("proto", []), "tables": d.get("tables", [])}

def main(aid, mode="full"):
    d = load(aid)
    print(f"### {aid} [{d.get('source')}] {d.get('title','')[:100]}")
    tabs = d.get("tables") or []
    print(f"# tables={len(tabs)} paras={len(d.get('paras') or [])}")
    suite_tabs = []
    for t in tabs:
        blob = (" ".join(t.get("rows", [])) + " " + (t.get("caption") or "")).lower()
        nsuite = sum(1 for k in SUITE if k in blob)
        if nsuite >= 3 and re.search(r"avg|average|mean", blob):
            suite_tabs.append(t)
        if mode == "caps" and (t.get("caption") or ""):
            print(f"  T{t['n']} cap={t['caption'][:110]}")
    for t in suite_tabs:
        print(f"--- T{t['n']} cap={(t.get('caption') or '')[:100]}")
        for row in t["rows"]:
            print("   |", row[:420])
    pl = d.get("paras") or []
    pats = {
        "eval": r"(\d+\s*(episodes|rollouts|trials|seeds|runs|initial states)|per task|episodes per|each task is|evaluat\w* (with|using|on))",
        "steps": r"(max(imum)?[ _-]?(episode[ _-]?)?(steps|length)|time limit|horizon of \d+)",
        "prep": r"(resiz|crop|augment|224|256|normaliz)",
        "env": r"(robosuite|mujoco|libero[_ ]?version|LIBERO-?100|libero-10|benchmark suite|version)",
        "sense": r"(proprio|wrist|third[- ]person|two cameras|single (camera|view)|no .{0,20}camera)",
        "action": r"(action chunk|chunk size|action horizon|replan|open[- ]loop|execution horizon|predicts? \w+ actions?|action dim)",
        "size": r"(\d+(\.\d+)?\s?B\b|\d+(\.\d+)?B parameters|billion parameters|parameters)",
    }
    for tag, pat in pats.items():
        rx = re.compile(pat, re.I)
        hits = []
        for p in pl:
            for s in re.split(r"(?<=[.!?])\s+", p):
                if rx.search(s) and len(s) < 500:
                    hits.append(s.strip())
        print(f"  --- {tag} ({len(hits)})")
        for s in hits[:14]:
            print("   *", s[:330])

if __name__ == "__main__":
    mode = "caps" if "--caps" in sys.argv else "full"
    for a in [x for x in sys.argv[1:] if not x.startswith("--")]:
        main(a, mode); print()

def grep(aid, pat, n=25):
    d = load(aid)
    rx = re.compile(pat, re.I)
    seen = set()
    for p in (d.get("paras") or []):
        for s in re.split(r"(?<=[.!?])\s+", p):
            s = s.strip()
            if rx.search(s) and s not in seen and len(s) < 600:
                seen.add(s); print(" *", s[:400])
    for t in (d.get("tables") or []):
        for row in t["rows"]:
            if rx.search(row):
                print(f" [T{t['n']}] {row[:300]}")

def brief(aid):
    d = load(aid)
    print(f"### {aid} {d.get('title','')[:90]}")
    tabs = d.get("tables") or []
    for t in tabs:
        blob = (" ".join(t.get("rows", [])) + " " + (t.get("caption") or "")).lower()
        n = sum(1 for k in SUITE if k in blob)
        if n >= 3 and re.search(r"avg|average|mean", blob):
            print(f"  T{t['n']}:")
            for row in t["rows"][:24]:
                print("    |", row[:300])
    pats = {
        "eval": r"\d+\s*(episodes|rollouts|trials|seeds|runs)\b|per task|episodes per|initial states",
        "steps": r"max(imum)?[ _-]?(episode[ _-]?)?(steps|length)|time limit",
        "prep": r"resiz|224|augment",
        "env": r"robosuite|mujoco|libero[_ ]?version|\bLIBERO-?(100|10|90)\b",
        "sense": r"proprio|wrist",
        "action": r"action chunk|chunk size|action horizon|replan|open[- ]loop|execution horizon",
        "ft": r"per[- ]suite|separate polic|jointly|multi[- ]task|single policy|one policy",
        "size": r"\d+(\.\d+)?\s?B\b(?!\w)|billion",
    }
    pl = d.get("paras") or []
    for tag, pat in pats.items():
        rx = re.compile(pat, re.I); hits=[]; seen=set()
        for p in pl:
            for s in re.split(r"(?<=[.!?])\s+", p):
                s=s.strip()
                if rx.search(s) and len(s)<400 and s not in seen:
                    seen.add(s); hits.append(s)
        print(f"  --{tag}({len(hits)})")
        for s in hits[:6]:
            print("    *", s[:260])
