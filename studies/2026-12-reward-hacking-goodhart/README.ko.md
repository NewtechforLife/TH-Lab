[English](README.md) | 한국어

# 2026-12 — 보상 해킹과 Goodhart 붕괴: 닫힌 해 임계점과 네 가지 정렬 방어

**연구 질문(한 문장)**: 프록시 보상이 오지정되어 있을 때 최적화 압력을 높이면 진짜 보상은 언제 기준 정책 아래로 떨어지는가(Goodhart 붕괴), 그리고 네 가지 정렬 방어—KL 정규화, 불확실성 보수화, CMDP 안전 제약, 주기적 재감사—는 언제 어떤 비용으로 붕괴를 막는가?

- 논문 PDF: `latex/main.pdf` (21쪽, 영문) · 원본 `latex/main.tex`
- 패키지(이 폴더와 같은 내용): `reward_hacking_package.zip`
- 저자: TechforHuman (@NewtechforLife) · Independent Researcher · 2026-12-16
- 상태: 로컬 연구 완료. 적대적 독립 검증을 **AI 검증 에이전트가 격리 사본에서** 수행(7.5/10, 치명 0·중대 4·경미 7 — 결함 11건 모두 수정·재검증). **인간 동료심사는 하지 않았다.** 로컬 `docs/` 페이지는 준비했으나 **push·배포는 하지 않음**(지시에 따름).

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `latex/main.pdf` · `latex/main.tex` | 영문 논문(21쪽), LaTeX 원본, 매크로 284개·표 13개 |
| `manuscript_kr.md` | 논문 국문 요약 |
| `src/theory.py` | 닫힌 해 이론: 해킹 가능 채널 가우시안 프록시 모델, 임계점, 상관 모델, 보수화, CMDP, 재감사, 이질 채널 수치해 |
| `src/env_pref.py` | 주 모형 PrefProxy-MDP(연속 문맥 MDP)와 Rao–Blackwellised 정책 경사 학습기, 네 가지 방어항 |
| `src/env_cmdp.py` | 대조 모형 SafetyGrid CMDP: 점유측도 LP, KL 소프트 가치반복, 원-쌍대 표 Q-러닝 |
| `src/experiments.py` | 조건 등록(167개, 고유 실행 165개), 재개 가능한 part 파일, 결정적 `--merge`(부트스트랩 요약·이론 참조값 포함) |
| `src/build_tables.py` | `latex/macros.tex`, 표 13개, `results/macro_claims.json` 생성 |
| `src/make_figures.py` | 그림 1–5 생성(`latex/figures/*.pdf` + `figures/*.png`) |
| `src/check_numbers.py` | 수치 감사: 재생성, JSON 주장 해석, PDF 텍스트 대조, 매크로 사용, 매크로-숫자 접착 검사 |
| `tests/test_reward_hacking.py` | pytest 52개(이론 항등식, 학습기, CMDP 해법, 결정성, Polyak 평균 창 회귀 테스트, 결과 무결성, 수치 감사, M1 반례, CMDP 제약 위반 공시) |
| `results/reward_hacking_results.json` | 병합 결과(이론, 167개 조건, 부트스트랩 요약) |
| `results/parts/*.json` | 고유 실행별 원본 결과(165개) |
| `results/macro_claims.json` | 수치 감사에 쓰는 매크로 ↔ 결과 JSON 매핑 |
| `results/polyak_lastiter_reference.json` | Polyak 평균 수정 전(마지막 정책) 요약값 참조본 |
| `polyak_fix_comparison.md` | 평균 창 수정 전/후 전 조건 비교 |
| `figures/fig1..fig5 (*.png)` | 그림 육안 확인용 PNG |
| `latex/figures`, `latex/tables` | 그림 PDF와 표 13개 원본 |
| `references.bib` | 1차 검증한 참고문헌(`latex/refs.bib`와 동일) |
| `independent_verification_report.md` | 제3자 적대적 독립 검증 보고서(연구 폴더에만 보관, 공개 ZIP 미포함) |

## 검증 상태 (2026-12-16 기준)

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(정리 1–6, 따름정리, 비고) | **실측** | `latex/main.tex` 유도; `tests/test_reward_hacking.py` 항등식 검사; 정리 5(iii)는 점근 임계 $d_c=\sqrt{K/\gamma}=2$와 모든 $t$ 무붕괴 임계 $d_{nc}=2\sqrt{m}K/(A+K)=1.886$을 분리하고 $1.886<d<2$의 음수 창을 테스트로 검증 |
| PrefProxy-MDP 시뮬레이션 | **실측** | 167개 조건(고유 165개) × 30시드 = 경사 단계 651만, 문맥 샘플 2억 832만, CPU 전용 |
| 시뮬레이션–닫힌 해 일치 | **실측** | 전 격자 최대 절대 오차 0.0118 — 미수렴 CMDP 행 $d=0.1$에서 발생, 나머지 CMDP 행 최대 0.0018(KL 압력 격자 0.0010, 재감사 0.0000) |
| SafetyGrid CMDP(LP·소프트 VI·Q-러닝) | **실측** | 예산 12개 정확 LP 경계; 원-쌍대 Q-러닝 30시드, 시간평균 비용이 LP 경계와 일치. $d=0.1$은 2,400회 반복으로 미수렴(평균 해킹 노름 0.183 vs 예산 0.100, 83.5% 초과; $\nu$ 7.907 vs 13.617)으로 본문·표에 명시. $d=0.25$는 0.257 vs 0.250(2.7% 초과) |
| 단위·통합 테스트 | **통과** | `python3 -m pytest -q tests` → 52 passed |
| 수치 감사 | **통과, 0 불일치** | `python3 src/check_numbers.py --json`: 매크로 284개, 표 13개 재생성, 284/284 JSON 주장, 284/284 PDF 대조, 매크로-숫자 접착 0건 |
| 결정적 재실행 | **측정(저자·독립 검증자)** | 조건 재실행 시 시드 배열 완전 동일(테스트), `--merge` 두 번 실행 결과 바이트 동일(SHA-256 `259d5481…7bc91264c0`). 독립 검증자가 대표 5개 조건 × 30시드를 재실행해 최대 절대차 0.0을 확인한 것은 **수정 전 코드**에 대한 진술이며, 이번 개정의 재실행 수치에 대한 보증은 아니다 |
| 적대적 독립 검증 | **완료(AI 에이전트), 전 결함 수정** | 격리 사본 보고서 `independent_verification_report.md`: 7.5/10, 치명 0·중대 4(M1–M4)·경미 7(m1–m7); 전부 수정(정리·코드·테스트, 매크로 문맥, 유한 β 교차점, 제약 위반 공시, m1–m7) 후 컴파일·감사·테스트로 재확인. 검증자는 별도 **AI 시스템**이며 인간 심사자가 아니다 |
| 인간 동료심사 | **미수행** | 심사자·편집자·외부 전문가의 검토는 없다. AI 에이전트의 자동 재현·적대적 감사가 유일한 외부 점검이다 |
| Polyak 평균 수정·전수 재실행 | **완료** | 보고 정책이 이제 논문 서술대로 후반 절반 iterate의 평균이다(들여쓰기 버그로 마지막 iterate를 보고했음). PrefProxy-MDP 115개 조건 전부 재실행, 평균 진짜 보상 최대 변화 0.0064, 임계·순서 변화 없음 — `polyak_fix_comparison.md` |
| 공개 사이트 페이지·저장소 push | **미실행** | 로컬 `docs/` 페이지·카드·sitemap·검증기 갱신은 준비했으나 사용자 지시로 `git push`·GitHub Pages 배포는 수행하지 않음 |
| LLM 에이전트·인간 보상모델·현장 데이터 | **미실행(범위 밖)** | 합성 환경의 표·선형 가우시안 정책 경사 학습자만 사용 |

## 재현 (이 폴더에서)

```bash
# 1. 테스트 (약 7초)
python3 -m pytest -q tests

# 2. 실험 (4워커 기준 약 31초; 조건별 JSON으로 재개 가능)
python3 src/experiments.py --list
python3 src/experiments.py --group all --workers 4
python3 src/experiments.py --merge

# 3. 매크로·표, 그림, PDF, 수치 감사
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex
python3 src/check_numbers.py --json   # PASS (0 mismatches)여야 함
```

## 알려진 한계

- 보상은 이차·정책은 선형 가우시안이며, 채널 분해는 프록시 상관을 이상화한 것이다. LLM 에이전트, 인간 선호 보상모델, 언어모델 최적화는 사용하지 않았다.
- PrefProxy-MDP는 매 단계 문맥을 독립 추출하는 문맥적 밴딧 MDP이며, 해킹 가능 채널 구조는 학습된 것이 아니라 내장한 것이다.
- SafetyGrid는 6×6 격자·단일 위험 지름길 행동이며, 안전 비용을 진짜 피해와 동일시했으므로 CMDP 예산이 오라클과 자연스럽게 정렬된다. 실제로는 그렇지 않을 수 있다.
- CMDP 제약 최적해는 예산을 전부 쓰므로 예산 자체가 가치 판단이다. 오라클은 $d=0$에서만 나온다. 점근 임계 $d_c=2$와 모든 $t$ 무붕괴 임계 $d_{nc}=1.886$은 구별되며, 그 사이에서는 유한 압력 구간에서 진짜 보상이 음수다.
- 학습기가 시드에 대해 거의 결정적이고 조건 간 공통 난수를 쓰므로 부트스트랩 구간이 좁다. 후반 절반 평균이 남은 궤적 잡음을 지워 CMDP 여러 행은 폭이 0이 된다. 이 구간은 한 프로토콜 안 궤적 간 변동만 반영하며, 환경·보상모델·인간 평가자 간 변동은 측정하지 않는다.
- 감사 효율 $\eta$와 불확실성 계수 $\sigma$는 스타일화된 값(결정적 편향 보정, 베이지안 선형 보상모델 설계)이며 실제 감사 절차의 추정치가 아니다.
- 가장 타이트한 CMDP 예산 $d=0.1$의 원-쌍대 학습기는 2,400회 반복으로 수렴하지 못했다(평균 해킹 노름 0.183 vs 예산 0.100, 83.5% 초과; $d=0.25$는 2.7% 초과). $d=0.1$ 행의 수치는 실행 가능한 정책 값이 아니다.
- 30개 시드는 독립 환경 30개나 인간·LLM 30개가 아니라, 단일 프로토콜 시드(20261216)에서 갈라진 30개 병렬 학습 궤적이다.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험, 분석, 그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로 책임을 집니다. 검증 상태 절의 독립 검증 역시 AI 에이전트가 격리 사본에서 수행한 자동 재현·감사이며, 인간 동료심사가 아닙니다.
