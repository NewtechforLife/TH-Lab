[English](README.md) | 한국어

# 2026-12 — 검증자까지 검증하는가? 다층 위임 체인의 책임 분산과 도덕적 해이

**연구 질문(한 문장)**: 주인이 다층 위임 체인(오케스트레이터–하위 오케스트레이터–병렬 워커)의 말단 결과만 감사할 때, 깊이와 폭이 커지면 검증 노력이 언제 붕괴하며, 출처·로그 귀속, 샤플리 책임 배분, 연대책임, 개인별 보증금, 최대 위임 깊이 제한의 회복 임계값은 무엇이고, 약정형 신호 계약은 예측된 프런티어를 따라 안전성과 비용을 맞바꾸는가?

- 저자: TechforHuman (@NewtechforLife) · Independent Researcher
- 연구 폴더: `studies/2026-12-delegation-chain-moral-hazard/`
- 상태: 완료, CPU 전용, 로컬 검증(GPU·LLM 학습·API·유료 서비스 없음).

## 폴더 구성

| 경로 | 역할 |
|---|---|
| `src/theory.py` | 닫힌 해: 트리 크기 `N(D,M)`, 기준 균형 팁포인트 `x*`, 임계값 `N*=A/c`, `w*`, `kappa_sat`, 귀속·샤플리·연대·보증금별 보상 차이, 대리인 비용 하한, 후생 임계값, 교환율 |
| `src/env_chain.py` | `DelegationChainContractEnv`: 다층 위임 체인 학습 환경(로짓 좌표의 복제자 흐름 + 몬테카를로 드리프트, S=30 병렬 궤적) |
| `src/env_parallel.py` | `ParallelWorkerAuditEnv`: 부분 관측 오케스트레이터–병렬 워커 감사 게임, 정확 순차 DP 값, 약정형 신호 계약(두 변수 선형계획), 결정적 DP 정책, 무약정 혼합 균형, 몬테카를로 전방 평가 |
| `src/experiments.py` | 조건 등록부(121개 조건: 체인 106, 드리프트 9, 병렬 6), 조건별 재개 가능 JSON, 결정적 `--merge` |
| `src/verify_theory.py` | 독립 수치 검증기: 11개 검사군, 모든 닫힌 해를 다른 경로로 재유도 |
| `src/build_tables.py` | LaTeX 매크로 + 생성 표 16개 + `results/macro_claims.json` |
| `src/make_figures.py` | 그림 8개(벡터 PDF + PNG 미리보기) |
| `src/check_numbers.py` | 수치 감사: 재생성, 매크로 추적, PDF 텍스트, 매크로·숫자 스캔, 수식 검사 |
| `src/formula_claims.py` | 손으로 쓴 전시 수식의 수치 검증(LESSONS L-33) |
| `src/verify_bib.py` | arXiv API / Crossref로 모든 서지 1차 검증 |
| `src/build_package.py` | 바이트 동일 공개 ZIP |
| `tests/` | pytest 39개: 모든 닫힌 해·임계값·환경 경로 |
| `results/` | 병합 결과, 조건별 part 파일, `theory_verification.json`, `bib_verification.json` |
| `latex/` | 원고 원본, 생성 매크로·표, 컴파일된 PDF(22쪽) |
| `manuscript_kr.md` | 원고의 국문 요약 |
| `AUDIT_CHECKLIST.md` | 배포 체크리스트 |
| `independent_verification_report.md` | 저자측 재현 기록과 자동 검증 로그 |

## 핵심 결과

| 항목 | 값 |
|---|---|
| 임계 에이전트 수 `N* = A/c = p_A p_0 F / c` | 8 (기준 `A`=2.0, `c`=0.25) |
| 최대 위임 깊이 `D*(M)` (M=1/2/3) | 깊이 8 / 3 / 2 (에이전트 8 / 7 / 13, `N(D,M) <= N*`) |
| 측정된 붕괴 경계(깊이 M=1, 폭 D=2) | `N <= 7` 검증, `N = 8 = N*` 붕괴 — 두 스윕 같은 지점 |
| 닫힌 해 팁포인트 `x*(N) = (N/N*)^{1/(N-1)}` | `x*(2)=0.25`, `x*(4)=0.794`; 팁포인트 조건 14/14 예측 적중 |
| 임계값 스윕 (N=6/10의 p_A, N=12의 F, N=6의 c) | 측정 전환 0.375 / 0.625 / 15.0 / 0.333 — 모두 닫힌 해와 일치 |
| 책임 한도 하한 `N c/(p_A p_0)`; N=12 풀 최솟값 | 15.0; 대리인 비용 `AC(N)=a c N/(p_0 F_max)` = 0.10 / 0.20 / 0.40 (N=4/8/16) |
| 후생 임계값 `H_min(N)`; H=6에서 검증이 이득인 최대 N | `H_min(8)=5.5`, `H_min(12)=8.25`; `N_w = 8` |
| 감사확률 실행 가능 상한 | `p_A^min <= 1`은 `N <= p_0 F_max/c`이고, 이 값은 풀이 상한 `F = F_max`일 때만 `N*/p_A = 16`(N*가 아님)과 같다; `p_A^min(N*) = p_A` |
| 귀속: 임계 `kappa*(12)=0.0455`, 포화 `1/N*=0.125`, 회복 `kappa_rec(4)=0.50` | 측정 경계 `kappa=0.05`(붕괴)~`0.08`(검증); 회복 `kappa >= 0.50` |
| 샤플리 책임(kappa=1)·연대책임: `c <= A`, 깊이 임계 없음 | `N=12,16,20`에서 검증(`x=1.000`) |
| 개인별 보증금 `w* = c/(p_A p_0) = 1.25`(총 보증금 `N w*`) | 측정 경계 `w=1.20`(붕괴)~`1.25`(검증) |
| N=4 히스테리시스 | 내려갈 때 `F=4` 블록에서 붕괴, 올라가 `F=16`(N*=12.8)까지 회복 없음 |
| 드리프트 검증(시뮬레이터 배치 vs 닫힌 해, 5개 규칙) | 9개 조건, 최대 격차 0.0071, 평균 0.0019 |
| 병렬 워커 감사(K=4) 완전 검증 최소 감시 비용 | T 0.500, L 0.236, R 0.500, D 0.025(약정형 신호 계약; 말단 감사보다 20배 저렴). 같은 감사 예산 `b=4`의 결정적 DP 정책은 혼합 균형에 머물고 0.4741(선형계획의 약 19배) |
| 조건 / 시드 / 시드-라운드 | 121 (체인 106 + 드리프트 9 + 병렬 6) / 30 / 650만 |
| pytest / 매크로 / 표 / 그림 / 쪽수 | 39 통과 / 172 / 16 / 8 / 22 |
| 제3자 적대적 검증 | 2026-12-17 두 차례: 1차 6.5/10(치명 0·중대 6·경미 11), 수정본 재감사 2차 8.5/10(신규 경미 7건 N1–N7) — 24건 모두 이번 개정에서 수정·재검증(`independent_verification_report.md` Part II–V) |
| 서지 1차 검증 | 17/17 (arXiv API / Crossref) |

## 검증 상태

| 항목 | 상태 | 근거 |
|---|---|---|
| 닫힌 해 이론(명제 1–7, 따름정리 1) | 부록 A에서 증명 | `tests/`(39 통과), `src/theory.py` |
| 독립 수치 검증(11개 검사군) | 측정: PASS | `results/theory_verification.json`, `src/verify_theory.py` |
| `DelegationChainContractEnv`(106 조건 × 30 궤적) | 측정 | `results/delegation_chain_results.json` |
| `ParallelWorkerAuditEnv`(순차 DP 값, 완전탐색, 몬테카를로) | 측정 | 같은 파일, `tests/` |
| 수치 감사 | PASS, 불일치 0(매크로 172, 표 16, 22쪽 PDF) | `python3 src/check_numbers.py --json` |
| 수식 검사(전시 수식 vs 이론) | PASS, 불일치 0 | `src/formula_claims.py` |
| Tectonic 컴파일 | Overfull·Underfull·Missing character·미정의 참조 모두 0 | `tectonic -X compile latex/main.tex` |
| 서지 | 17/17 PASS | `results/bib_verification.json` |
| 결정적 재실행(저자측) | 8개 조건 재실행 동일(`runtime_s` 제외), 재병합 바이트 동일(SHA-256 `2b107fae…`) | `independent_verification_report.md` |
| 제3자 적대적 검증 | 2026-12-17 두 차례(격리 사본, 121/121 조건 재실행 일치); 1차 결함 17건과 2차 신규 경미 7건 모두 이번 개정에서 수정 | `independent_verification_report.md` Part II–IV(판정)·Part III·V(수정 기록) |
| 사람 피어리뷰 | 미실시 | — |
| LLM 에이전트·사람 데이터·GPU | 미사용 | — |

## 재현 (이 폴더에서)

```bash
python3 src/experiments.py --group all --workers 4     # 약 16초, results/parts/*.json 생성
python3 src/experiments.py --merge
python3 src/verify_theory.py                            # 독립 수치 검증기
python3 src/build_tables.py
python3 src/make_figures.py
tectonic -X compile latex/main.tex                      # 이식 가능한 명령 (Tectonic)
python3 src/check_numbers.py --json
python3 src/verify_bib.py                               # arXiv / Crossref API 필요
python3 -m pytest -q tests
python3 src/build_package.py
```

## 알려진 한계

- 합성 두 행동 에이전트(검증/지름길)이며 LLM·프롬프트·사람 평가자는 쓰지 않았습니다.
- 최약 고리 결함 기술(한 명만 지름길을 써도 결함이 통과)을 썼습니다. 다른 기술은
  `Delta(x)`의 다항식 형태를 바꾸지만 `1/N` 희석은 그대로입니다.
- 이진 검증, 위험중립 에이전트, 단일 말단 감사.
- `S=30`은 단일 프로토콜 시드에서 출발한 한 대칭 평균장 과정의 30개 병렬 잡음 궤적이며
  조건 간 공통난수를 씁니다. 부트스트랩 구간은 궤적 잡음만 반영합니다.
- 두 균형이 공존할 때는 명시한 시작값 `x_0`에서 도달한 결과를 보고하며 균형 선택 이론은
  없습니다.
- 로짓 좌표가 `x=1` 근처에서 포화되어 히스테리시스 붕괴의 한 블록 지연과 늦은 전환의 느린
  회복 구간이 생깁니다.
- `ParallelWorkerAuditEnv`는 이진 무료 로그 신호를 쓰는 일회성 감사 게임이며 약정형 신호
  계약은 정적 감사 확률화에 대한 약정을 가정합니다. 결정적 DP 정책과 무약정 혼합 균형을
  함께 보고합니다.
- 사람 피어리뷰는 없습니다. 제3자 적대적 검증은 2026-12-17에 두 차례(6.5/10 → 8.5/10)
  완료했고 적출된 결함(중대 6·경미 11, 신규 경미 7)을 모두 이번 개정에서 수정했습니다.
  수치·재실행 증거는 `independent_verification_report.md`에 있습니다.

## AI 활용 공시

이 연구는 저자의 지시 아래 AI 에이전트의 보조로 수행되었습니다(모형 정식화, 구현, 실험,
분석, 그림, 표, 원고 초안, 수치 검증). 저자는 결과와 한계를 검토하고 내용에 전적으로
책임을 집니다.
