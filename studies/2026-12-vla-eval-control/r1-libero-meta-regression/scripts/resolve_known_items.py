"""brief 명시 모델의 1차 레코드 확인(known-item 해석).

arXiv API `ti:` 질의로 후보를 찾고, 제목 문자열로 확정한다. 실존 레코드가 없으면
`exists=False`로 남긴다(추정 금지).
"""
import json, re, time, urllib.request, urllib.parse
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "sources"
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-audit)"}
NAMES = {
    "OpenVLA": "OpenVLA: An Open-Source Vision-Language-Action Model",
    "Octo": "Octo: An Open-Source Generalist Robot Policy",
    "RDT-1B": "RDT-1B: a Diffusion Foundation Model for Bimanual Manipulation",
    "pi0": "A Vision-Language-Action Flow Model for General Robot Control",
    "pi0-FAST": "FAST: Efficient Action Tokenization",
    "pi0.5": "a Vision-Language-Action Model with Open-World Generalization",
    "SmolVLA": "SmolVLA: A Vision-Language-Action Model",
    "BitVLA": "BitVLA: 1-bit Vision-Language-Action Models",
    "WALL-OSS": "Wall-OSS",
    "X-VLA": "X-VLA: Soft-Prompted Transformer",
    "GR00T N1": "GR00T N1: An Open Foundation Model",
    "GR00T N1.5": None,
    "GR00T N1.7": None,
    "CogACT": "CogACT: A Foundational Vision-Language-Action Model",
    "SpatialVLA": "SpatialVLA",
    "TraceVLA": "TraceVLA: Visual Trace Prompting",
    "HybridVLA": "HybridVLA",
    "UniVLA": "UniVLA: Learning to Act Anywhere",
    "WorldVLA": "WorldVLA",
    "DexVLA": "DexVLA",
    "NorA": "NorA",
    "RoboFlamingo": "RoboFlamingo",
    "DeeR-VLA": "DeeR-VLA",
    "TinyVLA": "TinyVLA: Towards Fast, Data-Efficient",
    "Emma-VLA": "Emma",
    "FastVLA": "FastVLA: Task-Conditioned",
    "CoT-VLA": "CoT-VLA: Visual Chain-of-Thought",
    "pi*0.6": "*0.6",
    "pi0.7": "0.7",
}


def q(query):
    url = ("https://export.arxiv.org/api/query?search_query=" + urllib.parse.quote(query, safe="+:%22")
           + "&max_results=6")
    for a in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode()
        except Exception as e:
            print("   retry", a, e); time.sleep(8 * (a + 1))
    return ""


def entries(xml):
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
        aid = re.search(r"<id>.*?/abs/([^<]+)</id>", e).group(1)
        ti = " ".join(re.search(r"<title>(.*?)</title>", e, re.S).group(1).split())
        pub = re.search(r"<published>(.*?)</published>", e).group(1)[:10]
        out.append((re.sub(r"v\d+$", "", aid), ti, pub))
    return out


res = {}
for label, hint in NAMES.items():
    if hint is None:
        res[label] = {"exists": None, "note": "제목 기반 arXiv 레코드 없음(기술보고서/블로그 단계)"}
        print(label, "-> no arXiv title hint"); continue
    hits = entries(q(f'ti:"{hint}"'))
    best = [h for h in hits if re.search(re.escape(hint.split(":")[0]), h[1], re.I)]
    res[label] = {"exists": bool(best), "candidates": hits[:4], "chosen": best[0] if best else None}
    print(f"{label:14s} -> {best[0] if best else hits[:2]}")
    time.sleep(4)

(SRC / "known_item_resolution.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
