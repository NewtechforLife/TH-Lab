# AI 통제 프로토콜의 파레토 프런티어: 고의적 태업 방어의 닫힌 해와 이중 CPU 시뮬레이션

기술보고 요약 (국문)

## 1. 연구주제

강한 미신뢰 모델(Red)이 고의적으로 태업(sabotage)할 수 있는 배포에서, 약한 신뢰 모델과 제한된 감사 예산을 가진 Blue가 쓸 수 있는 AI 통제 프로토콜 — 신뢰 감시(Trusted Monitoring, TM), 신뢰 모델 위임(Defer-to-Trusted, DTT), 신뢰 편집(Trusted Editing, TE), 재샘플링(Resampling, RS), 감사·위임 혼합(Hybrid, HYB), 지연·집중 감사(Delayed/Concentrated Auditing, DCA) — 의 **안전성(Safety)–유용성(Usefulness)–감사비용(Audit Cost) 3자 파레토 프런티어**를 닫힌 해로 유도하고, 스택켈베르그/제로섬 근사 제어 게임으로 정식화한다.

## 2. 연구목적

- 신뢰 모델 감시자를 단일 매개변수 ROC 족 $t = g(f) = 1-(1-f)^\alpha$ (정직한 후보 점수 $U(0,1)$, 태업 시도 점수 $\mathrm{Beta}(\alpha,1)$)로 세워, 여섯 프로토콜 각각의 안전성 $S$, 유용성 $U$, 감사비용 $C$의 닫힌 해를 얻는다 (명제 1).
- Red의 최적 공격 정책을 푼다: 모든 프로토콜에 대해 "전작업 공격"($x=1$)이 최적이며, TM의 안전성은 예산에 의해 $\min(a,t)$로 상한이 걸리고 예산 희석(flooding)으로도 이를 넘지 못한다 (명제 2).
- 프로토콜 간 우세 순서와 전환 조건을 닫힌 해로 제시한다 (명제 3–4): HYB는 TM·DTT를 지배, RS는 $K\ge2,\alpha>1$에서 DTT를 모든 안전 수준에서 엄격히 지배, TE는 $\delta\le(1-r)f(e)$이면 우세·$\delta\ge e(1-r)$이면 열세(중간 구간은 단일 교차), DCA는 $\kappa a\le1$에서 $\rho\kappa\ge1$이면 TM을, $\kappa a\ge1$에서는 $\rho\ge\min(a,t)$이면 TM을 이기고, HYB의 무비용 구간은 $\kappa a\le1$에서 $\rho\kappa>g(a)/a$, $\kappa a\ge1$에서 $\rho>g(a)$이면 이긴다.
- 안전성 그림자 가격 $\lambda$와 감사비용 그림자 가격 $\mu$ 아래 최적 임계값 $f^*=1-(m/(c\alpha\lambda))^{1/(\alpha-1)}$, 최적 감사예산 $a^*=1-(\mu/(\lambda\alpha))^{1/(\alpha-1)}$, 가치함수, 껍데기(envelope) 전환 가격을 닫힌 해로 유도한다 (명제 5–8).
- M단계 연속 배포에서 경성 예산 $B$의 동적 게임을 정확히 풀어, 온라인 감시의 정확한 가치 $V(n,b)=n-\mathbb{E}[\min(b,X_n)]$ ($X_n\sim\mathrm{Bin}(n,t)$), 적응적 Red 타이밍의 무력함, 블록 집중 감사의 이항 격차 회수, 지연 감사 배수의 전환 조건을 보인다 (명제 9–10).
- 이중 CPU 시뮬레이터(ControlProtocolGameEnv, SequentialDeploymentControlEnv; 총 374개 조건 × 30시드)로 모든 공식을 검증하고, 이론 모듈과 대수를 공유하지 않는 독립 수치 검증기(14개 검사군)로 교차검증한다.

## 3. 결론

1. **프로토콜 공식(명제 1)** — 임계값 $t$ ($f=f(t)$), 예산 $a$에서
   - TM: $S=\min(a,t)$, $U=1$, $C=\min(a,t)$
   - DTT: $S=t$, $U=1-(1-r)f$, $C=0$
   - TE: $S=e\,t$, $U=1-\delta f$, $C=0$
   - RS: $S=t^{K}$, $U=1-(1-r)f^{K}$, $C=0$
   - HYB: $S=t$, $U=1-(1-r)\max(0,f-a)$, $C=\min(a,t)$
   - DCA: $S=\rho\min(1,\kappa a)$, $U=1$, $C=a$
   모든 프로토콜에서 Red의 최적 공격은 $x=1$(전작업 공격)이다.
2. **감사 예산 상한(명제 2)** — TM의 안전성은 정확히 $\min(a,t)$이며, 예산 희석형 프로토콜 $q(x)=\min(1,a/D(x))$의 손해 곡선은 예산이 구속되는 구간에서 볼록해 최댓값이 경계 $x=1$에서 나온다 (기준점: $S_{\rm TM}=0.1000$).
3. **우세 순서(명제 3–4)** — HYB는 모든 $a>0$에서 TM·DTT를 약하게 지배하고 $S\le g(a)=0.271$까지 $U=1$을 유지한다. RS는 $K\ge2,\alpha>1$에서 모든 $S\in(0,1)$에 대해 DTT를 엄격히 지배한다(곱셈 보조정리 $\psi(xy)\ge\psi(x)\psi(y)$와 $K$에 대한 귀납으로 증명). TE vs DTT는 $e=0.75$에서 경계값 $(1-r)f(e)=0.1110$과 $e(1-r)=0.225$로 갈리고, $e=0.5$ 구간에서는 교차점이 $S^\star=0.4537$이다. DCA는 $\kappa a\le1$이면 $\rho\kappa\ge1$일 때 TM을 이기고($\kappa a\ge1$이면 $\rho\ge\min(a,t)$가 필요해 $\rho\kappa\ge1$만으로는 부족하다), HYB의 무비용 구간은 $\kappa a\le1$에서 $\rho\kappa>g(a)/a=2.71$이면 뒤집힌다 (기본값 $\rho\kappa=1.50$).
4. **그림자 가격(명제 5–8)** — 최적 임계값은 닫힌 해 $f^*=1-(m/(c\alpha\lambda))^{1/(\alpha-1)}$ (DTT: $(m,c)=(1-r,1)$, TE: $(\delta,e)$), HYB는 $f^*=\max(a,f^*_{\rm DTT})$이고 그 가치는 $f^*_{\rm DTT}\ge a$일 때만 $W_{\rm DTT}+(1-r)a$를 쓰고 그 밖에는 $1+\lambda g(a)$이다. 최적 예산은 $a^*=1-(\mu/(\lambda\alpha))^{1/(\alpha-1)}=0.6349$ (기준 $\lambda=0.50,\mu=0.20$), DCA는 모서리해 $a=1/\kappa$. 고정 예산 $a=0.10,\mu=0$에서 껍데기는 $\lambda_1=0.0883$ (HYB→RS), $\lambda_2=11.8470$ (RS→HYB) 두 번만 바뀌고, 같은 예산에서 DCA의 점 $S=\rho\min(1,\kappa a)=0.1500$은 HYB의 무비용 점 $S=g(a)=0.271$에 지배되어 껍데기에 오르지 않는다. 예산까지 최적화하면 $(\lambda,\mu)=(0.50,0.20)$에서 RS가 $1.3581$로 이긴다(차점 HYB $1.3487$).
5. **순차 배포(명제 9–10)** — 경성 예산 $B$, $M$단계에서 온라인 TM의 정확한 가치는 $V(n,b)=n-\mathbb{E}[\min(b,X_n)]$이고 전작업 공격이 최적이다(적응적 타이밍 정책은 이를 넘지 못한다; 측정 최대 타 정책 손해율 0.4643 vs 전작업 0.8750). 블록 집중 감사는 전작업 공격에서 이항 격차를 결정적으로 회수한다: $t=0.25,a=0.25$에서 온라인 DP 손해율 0.7847 vs 집중 감사 0.7500 (안전성 이득 0.0347). 지연 보상 $\rho$와 배수 $\kappa$는 곱으로 작용해 평균장 전환 조건은 $\rho\kappa\gtrless1$이다 (측정 오차 최대 0.0001). 표 형식 Q-러너는 정확 DP 값과의 차이 0.00063 이내로 수렴한다.
6. **검증** — 374개 조건 × 30시드의 몬테카를로 측정이 닫힌 해와 몬테카를로 오차 이내로 일치(임계값 스위프 최대 $|\Delta S|=0.0011$, $|\Delta U|=0.0013$; 예산 스위프 0.0015/0.0008; 재샘플링 0.0010/0.0010; 편집 0.0011/0.0001; 공격 스위프 0.0012; DCA 0.0027; 동일 안전성 전환군 0.0006/0.0012). 독립 수치 검증기 14/14 통과(최대 수치 격차 $1.0\times10^{-7}$; 고정 예산 껍데기 검사군이 $W_\Pi(\lambda)\le1+\lambda$와 전환 가격 2개를 브루트포스로 재확인). 수치 감사 PASS(매크로 137개, 표 17개, 22쪽 PDF, 불일치 0, `main.tex` 본문 산문의 수식 밖 숫자 미감사 0 - 생성 표와 수식 안 숫자는 결과 JSON 재생성과 수식 청구로 감사), 참고문헌 18/18 1차 API(arXiv/Crossref) 대조 통과, 테스트 71개 통과.
7. **한계** — 합성 점수·합성 에이전트 모형이며 실제 LLM 가중치나 API 평가가 아니다. ROC는 단일 매개변수 거듭제곱 족이고 점수는 i.i.d.이다. 제3자 적대적 감사(독립 검증 에이전트)는 2026-12-17에 수행되어 중대 3건·경미 12건을 적출했고, 전건을 수정한 뒤 이 문서를 갱신했다(`independent_verification_report.md`).

## 주요 산출물

- 논문 PDF: `latex/main.pdf` (22쪽), 원고: `latex/main.tex`, 참고문헌: `latex/refs.bib`
- 이론: `src/theory.py` · 독립 검증: `src/verify_theory.py` → `results/theory_verification.json`
- 환경: `src/env_control.py` (ControlProtocolGameEnv), `src/env_sequential.py` (SequentialDeploymentControlEnv)
- 실험: `src/experiments.py` → `results/ai_control_results.json` (조건 374개, part 파일 `results/parts/`)
- 표/매크로: `src/build_tables.py` → `latex/macros.tex`, `latex/tables/*.tex` (17개)
- 그림: `figures/fig1_frontier.png` … `figures/fig7_learn.png` (7개; 사본 `latex/figures/`)
- 수치 감사: `src/check_numbers.py` (PASS, 불일치 0; 매크로 청구·PDF·산문 숫자·수식 청구) · 수식 청구: `src/formula_claims.py`
- 문헌 검증: `src/verify_bib.py` → `results/bib_verification.json` (18/18 PASS)
- 재현 패키지: `ai_control_protocol_pareto_package.zip`
- 단위 테스트: `tests/test_ai_control.py` + `tests/test_skeleton.py` (71 passed)
