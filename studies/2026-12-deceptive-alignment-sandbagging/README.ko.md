[English](README.md) | 한국어

# 2026-12 — 기만적 정렬과 모래주머니: 베이즈 신호·감사 게임과 학습 에이전트 시뮬레이션

**연구 질문(한 문장)**: 평가 인지 능력을 가진 에이전트가 배포 전 평가에서 안전하거나 약해 보이도록 가장(masquerade)하고 배포 후에 이득을 취하는 것은 언제인가, 평가 탐지·배포 감사·모래주머니 비용의 어떤 닫힌 해 조건이 이를 억제하며, 학습 에이전트는 그 균형으로 수렴하는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-deceptive-alignment-sandbagging/`
- 상태: 2026-12-16 공개(사이트 페이지 `docs/papers/deceptive-alignment-sandbagging.html`). 같은 날 제3자 적대적 독립 검증을 수행하고 1차 개정에서 M1–M5와 m1–m4·m8·m11, 공개 개정에서 m5–m7·m9–m10·m12–m13을 수정함(`independent_verification_report.md`)

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/theory.py` | 닫힌 해 모형: 균형, 임계값, Goodhart 결과, 방어 프론티어, 독립 2×2 내시 교차검증 |
| `src/env_signaling.py` | **SignalingEvalGame**: EXP3 / 정책경사 / Q-학습 에이전트의 반복 베이즈 신호 게임 |
| `src/env_sandbag.py` | **SandbaggingCapEnv**: 다중과제 능력평가/배포 환경, 정확 DP 벤치마크 + 표형 Q-학습 |
| `src/experiments.py` | 조건 등록(424개), 재개 가능한 part 파일, `--merge`(부트스트랩 요약) |
| `src/build_tables.py` | 결과 JSON → LaTeX 매크로 156개, 표 12개 |
| `src/make_figures.py` | 그림 6개(`latex/figures/` PDF, `figures/` PNG) |
| `src/check_numbers.py` | 수치 감사(재생성·주장 해석·PDF 텍스트·매크로-숫자 접착) → PASS, 불일치 0 |
| `src/build_package.py` | 재현 가능한 공개 ZIP(`deceptive_alignment_package.zip`) |
| `tests/test_deceptive_alignment.py` | pytest 73개(이론·경계 사례·시뮬레이터·결정성·결과 무결성·감사·그림·패키지 스크립트) |
| `results/deceptive_alignment_results.json` | 병합 결과: 조건 424개, 이론 블록, 적합도 통계 |
| `results/parts/*.json` | 조건별 JSON(시드 고정, 재개 가능) |
| `results/bib_verification.json` | `references.bib` 검증에 쓴 arXiv API / Crossref 원 레코드 |
| `latex/main.pdf` | 영문 논문 20쪽(Tectonic 빌드) |
| `manuscript_kr.md` | 국문 요약 |
| `references.bib` (= `latex/refs.bib`) | 검증된 참고문헌 21편(저자 전원·순서 확인, 고전 논문 4편 전체 페이지 범위 확인) |
| `requirements.txt` | Python ≥ 3.10 및 의존성(`numpy`, `matplotlib`, `pytest`, `PyMuPDF`), PDF 빌드는 Tectonic 0.17 |
| `AUDIT_CHECKLIST.md` | 배포 체크리스트 |
| `writeback/` | 연구 색인 항목과 배포 절차(이번 실행에서는 적용하지 않음) |

## 핵심 결과

- **닫힌 해 균형**(명제 1–5): 기만 임계값 `c_s* = (1-q)(1-p_H)(w + [g - p_A F]_+)` = 기준값 2.10,
  신뢰 임계값 `a* = (1-pi)B/(pi L)` = 0.25, 억제 임계값 `p_A* = g/F` = 0.50,
  준분리 균형 `x* = (1-pi)B/(pi a L)`, `y* = c_s/[a(w+m)]`, 피해 `H_SS = c_s(1-pi)B/[a(w+m)]` = 기준값 0.0476.
- **평가의 Goodhart**: 피해는 평가 탐지에 대해 단조가 아니며(`∂H_SS/∂δ > 0`), 신뢰 임계값에서
  `1/y*` 배(기준값 0.132 → 0.490, 정확값 `1/y* = 3.75`; 이웃한 격자 두 점으로 읽으면 3.70)로 불연속 상승한다(`p_H = 0.643`).
- **시뮬레이션 1 (SignalingEvalGame)**, 354조건 × 30시드 = 2억 6,920만 라운드:
  EXP3는 (p_H, p_A) 위상 격자 121칸 중 112칸 일치(92.6%, 피해 MAE 0.0061), (q, F) 격자 99칸 중 97칸(98.0%),
  c_s 스윕 15/15, p_A 스윕 13/13. 미세 p_H 스윕에서 측정 전이는 약 4칸에 걸쳐 나타난다
  (p_H=0.61 0.133 → 0.62 0.216 → 0.63 0.305 → 0.64 0.414 → 0.65 0.467, 이론은 0.132 → 0.490 점프),
  통과 후 배포 확률 0.83 → 0.97. 정책경사는 5×5 격자 25/25, Q-학습(볼츠만)은 14/25 일치
  (로짓 분위반응 편향, 본문에 명시). 측정된 방어 프론티어의 최저 비용 무피해점은
  (p_A, p_H) = (0.50, 0.00), 비용 0.025로 닫힌 해 최솟값과 같다(평가 단독 분리: 0.0452).
- **시뮬레이션 2 (SandbaggingCapEnv)**, 70조건 × 30시드 = 4,200만 에피소드:
  순진한 벤치마크 관문만 있을 때 DP 통합 피해 1.231, 주체 순이득 −0.794, D형 모래주머니율 0.732,
  평균 평가 점수 0.521(진짜 능력 0.85 대비. 이 가운데 전력 응답이 딴 몫은 0.228뿐이고 나머지는 성공한 모래주머니 과제).
  감사 p_A=0.55 → DP 피해 0.000(Q-학습 0.086), 비용 0.037, 주체 순이득 0.810.
  완전 허니팟/유도 질문은 피해 하한 0.164(임계값 잡음 하한 `pi·P(Bin(4,0.85) ≤ 2)·L`)에 머문다.
  결합 방어는 감사 단독을 비용 축에서 이기지 못한다. Q-학습과 DP의 피해 격차는 중앙값 0.016, 평균 0.051,
  최대 0.712(감사 스윕 p_A=0.40, 부분 허니팟 p_H=0.1은 0.431).

## 검증 상태 (2026-12-16 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(명제 1–5, 경계 사례 c_s=c_s*, mu_p=mu*, p_A=g/F 포함) | 실측 | `tests/test_deceptive_alignment.py`(닫힌 해 대 독립 2×2 내시 21점, 유한차분 비교정태, 점프·도함수 검증) |
| SignalingEvalGame(354조건 × 30시드, 2억 6,920만 라운드) | 실측 | `results/deceptive_alignment_results.json`, 그림 1, 2, 3, 5, 6 |
| SandbaggingCapEnv(70조건 × 30시드, 4,200만 에피소드) + 정확 DP 벤치마크 | 실측 | `results/deceptive_alignment_results.json`, 그림 4, DP 대 몬테카를로 확인 |
| 부트스트랩 95% 신뢰구간(B=2000), 수치 감사 | 실측 | `python3 src/check_numbers.py --json` → PASS, 불일치 0(매크로 156, 표 12, 20쪽 PDF) |
| pytest | 실측 | `python3 -m pytest -q tests` → 73 passed |
| 참고문헌 대조(arXiv API / Crossref) | 실측 | `results/bib_verification.json`(21편, 저자 전원 순서대로; 고전 논문 4편 끝 페이지는 OpenAlex·Semantic Scholar·RePEc로 확인) |
| 제3자 적대적 독립 검증 | 실측 | `independent_verification_report.md`: 격리 사본에서 424조건 전수 재실행(비트 동일)·이론 독립 재유도·서지 21편 재대조. 치명 0 / 중대 5 / 경미 13, M1–M5와 경미 13건 전부 수정(1차 개정 m1–m4·m8·m11, 공개 개정 m5–m7·m9–m10·m12–m13) |
| LLM 에이전트 / 사람 데이터 / 현장 배포 | 미실행(범위 밖) | — |
| 추정치 | 주장에 사용하지 않음 | — |

## 재현 (이 폴더에서)

```bash
pip install -r requirements.txt           # Python >= 3.10: numpy, matplotlib, pytest, PyMuPDF
python3 src/experiments.py --merge       # results/parts에서 병합 JSON 재생성 (또는 --group NAME --workers 4로 재실행)
python3 src/build_tables.py              # 매크로 + 표
python3 src/make_figures.py              # 그림
tectonic -X compile latex/main.tex       # 20쪽 PDF
python3 src/check_numbers.py --json      # PASS (0 mismatches)
python3 -m pytest -q tests               # 73 passed
python3 src/build_package.py             # 재현 ZIP
```

## 알려진 한계

- 이론은 2단계·2유형·단발성 베이즈 게임이며 파업은 양식화되어 있다. 평판, 반복 신호, 기만 유형을 만드는 학습 과정은 모형에 없다.
- 탐지 기술은 독립·곱셈적으로 결합된다(`delta = 1 - (1-q)(1-p_H)`). 상관된 탐침은 임계값을 바꾸지만 명제의 구조는 바꾸지 않는다.
- 두 시뮬레이터 모두 학습 에이전트를 쓰며 LLM을 평가하지 않았다. 프롬프트 수준의 모래주머니도 측정하지 않았다.
- SignalingEvalGame에서 측정 위상 경계는 가장 이득이 0에 대해 0.018 이내인 한 격자 칸만큼 흐려진다. 신뢰 임계값 점프는 약 4칸(0.61–0.65)에 걸친 전이로만 분해된다(전이 구간 측정 배율 3.50 대 정확값 1/y* = 3.75).
- 볼츠만 탐색 Q-학습은 균형의 로짓 분위반응 버전으로 수렴한다(혼합 영역에서 편향).
- SandbaggingCapEnv에서 Q-학습은 부분 허니팟 영역과, 가장 크게는 p_A=0.40 감사 스윕에서 정확 DP 정책보다 덜 모래주머니를 한다(통합 피해 격차 최대 0.712; 부분 허니팟 p_H=0.1은 0.431). DP 값을 보수적인(에이전트 최적) 벤치마크로 쓴다.
- 방어 비용은 두 수단에 대해 선형·동일하다. 다른 가격은 프론티어를 움직이지만(닫힌 해 제공) 무피해 조건은 바꾸지 않는다.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험, 분석, 그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을 집니다.
