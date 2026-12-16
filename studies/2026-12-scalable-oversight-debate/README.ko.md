[English](README.md) | 한국어

# 2026-12 — 감독자를 넘어서는 확장 가능한 감독: Debate 깊이, 교차심문, 약한 감독→강한 학생 외삽

**연구 질문(한 문장)**: 잡음이 있는 판별자와 제한된 검증 예산 아래에서, 교차심문을 포함한 다라운드
Debate는 언제 직접 약한 감독보다 강한 모델의 격차를 더 많이 회수하며, 난독화와 동조는 언제 그것을
붕괴시키는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-scalable-oversight-debate/`
- 상태: 완결, CPU 전용, 로컬 검증 완료(GPU·LLM API·유료 서비스 없음).

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/theory.py` | 닫힌 해: 정확한 Debate 정확도, 우세/깊이/붕괴 임계값, 난독화 상한, 동조, 약한→강한, 파레토 |
| `src/env_debate.py` | `DebateTreeGame`: 논증 트리 위의 밴딧 기만자·판별자 |
| `src/env_oversight.py` | `WeakToStrongOversightEnv`: 프로토콜 메뉴, 정확 DP, 신뢰도 게이트 UCB 학습자 |
| `src/experiments.py` | 조건 등록, 조건별 재개 가능 JSON, 결정적 `--merge` |
| `src/build_tables.py` | LaTeX 매크로 + 생성 표 13개 + `results/macro_claims.json` |
| `src/make_figures.py` | 그림 6개(벡터 PDF + PNG 미리보기) |
| `src/check_numbers.py` | 수치 감사: 재생성, 주장 해석, PDF 텍스트, 매크로/숫자 스캔 |
| `src/verify_bib.py` | 모든 인용을 arXiv API·Crossref와 1차 대조 |
| `src/build_package.py` | 폴더와 바이트 동일한 공개 ZIP |
| `tests/` | pytest 85개: 모든 닫힌 해·임계값·지수·시뮬레이션 규약 |
| `results/` | 병합 결과 + 조건별 part 파일 + `bib_verification.json` |
| `latex/` | 원고 원본, 생성 매크로·표, 컴파일된 PDF(18쪽) |
| `manuscript_kr.md` | 원고의 국문 요약 |
| `AUDIT_CHECKLIST.md` | 배포 체크리스트 |
| `independent_verification_report.md` | AI 제3자 적대적 검증 보고서(인간 동료심사 아님) |

## 핵심 수치

| 항목 | 값 |
|---|---|
| 닫힌 해 vs 시뮬레이션(Debate 전 조건) | 최대 \|차이\| 0.0062, 평균 0.0017 (103개 조건) |
| 기준점($v=0.70$, $o=0.62$, $k=8$)의 우세 임계값 | $c^*_k=0.6619$ |
| $c=0.60$에서 정확 깊이 임계값 / 정규근사 | 2 / 4.47 (근사가 보수적) |
| 붕괴 | 정확히 $o=v$ (모든 깊이에서 $c^*_k=1/2$) |
| 난독화 상한 $k=1$ / $k=8$ | 0.6087 / 0.6522, $v=0.70$으로 상승 |
| 난독화 가격 임계값(양의 깊이 정직 균형 출현) | $\kappa_o^{\mathrm{deb}}=0.261$; $d=0$ 붕괴 균형은 모든 가격에서 존재 |
| 임계값 아래 / 위의 학습 결과 | 붕괴($o=0.647$, 정확도 0.586) / Debate($o=0.075$, 정확도 0.954) |
| 깊이 4에서 동조 임계값 | $\sigma^*=0.3438$ |
| 약한→강한 닫힌 해 $A(\pi)=\pi^2-\pi+1$ | 라벨 0.60 → 학생 0.7600, 이득 0.16 |
| 24단위/12문항 감독 프런티어 | 정확 DP 0.8768, 게이트 0.8686, UCB 0.8567 vs 무료 라벨 0.7600 |

## 검증 상태

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(명제 1–9) | 대수적 주장은 부록에서 증명, 단조성·보수성은 수치 관찰로 명시 | `tests/`(85 통과), `src/theory.py` |
| DebateTreeGame 시뮬레이션(103개 조건 × 30 시드) | 실측 | `results/scalable_oversight_results.json` |
| WeakToStrongOversightEnv(21개 조건 × 30 시드 + 정확 DP) | 실측 | 같은 파일, `theory/oversight` |
| 단위 테스트 | 85 통과 | `python3 -m pytest -q tests` |
| 수치 감사 | PASS, 0 불일치 | `python3 src/check_numbers.py --json` |
| 서지 1차 대조 | PASS, 11/11 | `python3 src/verify_bib.py` |
| $P_k$의 깊이 단조성 | 관찰(증명 아님) | 원고 비고 1, 격자에서 확인 |
| 제3자 AI 독립검증(적대적 감사) | **2026-12-16 수행**; C/M/m 결함과 잔존 N1–N5 전부 수정·재검증 | `independent_verification_report.md` |
| 격리 사본 결정적 재실행 | 수행, 최대 절대차 0.0 | `independent_verification_report.md` |
| 제3자 인간 동료심사 | **미수행** | — |
| LLM 에이전트·실제 모델 | **미수행**(범위 밖) | 합성 게임만 |

**범위 경고.** 시뮬레이션은 **밴딧 학습자를 쓰는 합성 게임**입니다. $S=30$은 하나의 프로토콜 시드에서
갈라진 30개의 병렬 학습 궤적이며, 독립 환경 30개도, LLM 30개도 아닙니다. 파이프라인 어디에도 LLM은
쓰이지 않습니다. 원고는 동료심사를 거치지 않았습니다.

## 재현 (이 폴더에서)

```bash
python3 -m pytest -q tests
python3 src/experiments.py --group all --workers 8   # 약 25초
python3 src/experiments.py --merge
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json                  # PASS (0 불일치)
python3 src/verify_bib.py                            # PASS (네트워크 필요)
python3 src/build_package.py
```

## 알려진 한계

- 합성 증거 모형: 라운드는 교환 가능하고, 판별자는 부호검정이며, 난독화는 검증 확률을 낮출 뿐
  검증 자체를 오염시키지는 않습니다.
- 약한→강한 닫힌 해는 보정된 신뢰도와 라벨 오류의 독립성을 가정합니다. 둘 다 강한 가정이며,
  그렇지 않으면 이득 $(1-\pi)^2$은 상한입니다.
- 기만 게임에는 깊이 0의 붕괴 균형이 모든 난독화 가격에서 존재합니다(격자에서 셋). $\kappa_o^{\mathrm{deb}}=0.261$ 이상에서는 정직한 양의 깊이 균형이 함께 존재합니다. 학습자는 선택 장치일 뿐 선택 이론이 아닙니다.
- 모든 조건이 하나의 프로토콜 시드를 공유합니다(공통난수). 따라서 조건 간 표본은 독립이 아니며, 이는 조건 간 잡음을 줄일 뿐 독립성 주장이 아닙니다.
- 기만자 쪽 EXP3는 Debate 영역에서 균형에 도달하지 못합니다(보고함).
- 정확도와 우세 임계값의 깊이 단조성은 격자에서 확인했을 뿐 증명하지 않았습니다.
- 동조는 외생적 뒤집힘 확률이며 전략적 판별자의 결과가 아닙니다.
- 인간 동료심사 없음. 수치는 기계적으로 감사되었으나 기계 감사는 틀린 모형을 잡지 못합니다.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험, 분석, 그림,
표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을 집니다.
