# 안전성 위장(Safetywashing)과 안전–능력 얽힘 감사 — 국문 요약

## 1. 연구주제

안전성 벤치마크 점수에 일반 능력이 섞여 있을 때, 그 점수의 능력 몫·능력 통제 후 순위
변동·감사의 편향과 검정력 한계·과잉거부 보정·다중 벤치마크 분리 조건을 공개 데이터 실측과
닫힌 해 이론, 이중 CPU 시뮬레이션으로 규명한다.

## 2. 연구목적

- 공개된 Safetywashing 벤치마크 행렬(채팅 26개, 베이스 27개 모델; 능력 12개, 안전 12개 열)을
  원자료에서 다시 계산해, 게시 결과를 재현하고 능력 설명 분산($R^2$), 능력 통제 전후 순위
  변동, LMG 분해를 실측한다.
- 두 요인 측정모형에서 세이프티워싱 경계, 투자 균형, 잡음 있는 능력 통제의 잔차 감사 편향,
  검정력·표본 한계, 과잉거부 보정, 다중 벤치마크 분리 임계 조건을 닫힌 해로 유도한다.
- 분포 수준(환경 A)과 에이전트 수준(환경 B)의 서로 다른 두 CPU 구현으로 131개 조건 × 30
  시드를 실행해 모든 공식을 검증하고, part 출처 해시와 `--force` 2회 바이트 일치를 확인한다.

## 3. 결론 (일상어)

안전성 점수표에서 높은 점수가 꼭 "더 안전한 모델"을 뜻하지는 않는다. 공개된 자료를 다시
계산해 보니, 채팅 모델 26개의 윤리(ETHICS) 점수는 변동의 4분의 3가량(74.7%)이, 무기화
지식(WMDP) 점수는 73.7%가 그저 "모델이 더 똑똑해서" 생긴 차이였다. 그래서 모델의 능력을
먼저 빼고 순위를 다시 매기면 순서가 크게 뒤집힌다. 예를 들어 ETHICS에서는 원래 상위 5개 중
4개가 빠지고 최대 20계단이나 이동한다. 더욱이 여러 안전 벤치마크를 한데 평균 내면 능력과
양의 관계인 항목과 음의 관계인 항목이 서로 상쇄되어 "능력과 무관한 안전 점수"처럼 보이는
착시가 생긴다(12개 평균의 능력 상관은 −9.6%지만, 윤리는 +82.2%, 탈옥 공격 실패율은 −42.8%).

이론 쪽에서는 세 가지 실용적 경고가 나온다. 첫째, 능력 점수를 완벽하지 않게 통제하면(신뢰도
$\kappa<1$) 진짜 안전 성분이 전혀 없는 벤치마크도 "순수 안전"으로 잘못 인증될 수 있다.
둘째, 공개 순위표처럼 모델 수가 26개쯤 되면 통계적으로 잡아낼 수 있는 부분상관은 0.535
이상뿐이라, 중간 정도의 얽힘은 "이상 없음"으로 지나치게 된다. 셋째, 유해 요청 거부율만
보면 "위험을 잘 알아보는 능력"이 "안전"으로 계산되므로, 과잉거부율을 함께 보고 보정해야
한다. 또한 여러 벤치마크를 묶어 안전을 분리하려면 안전-대-능력 비율이 서로 다른 벤치마크가
최소 둘 있어야 하며, 비율이 모두 같으면 모델을 아무리 늘려도 분리가 불가능하다.

정리하면, 안전성 리더보드는 (1) 모든 안전 점수 옆에 능력 설명 몫($R^2_\theta$)을 적고,
(2) 능력을 뺀 순위가 얼마나 바뀌는지 보여 주고, (3) 같은 계열을 평균 낼 때 부호를 따져
분해하고, (4) 감사의 검정력과 능력 대리변수의 신뢰도를 밝히고, (5) 과잉거부 보정 점수를
함께 보고해야 한다. 이 연구의 한계는 모형이 가우시안 두 요인 모형이라는 점, 공개 분석의
표본이 작고(n=26~27, 외부 검증 n=8) 기술적이라는 점, 시뮬레이션이 합성이라는 점, 그리고
1차 제3자 적대적 감사(7.5/10: 치명 0·중대 4·경미 8)에서 나온 결함은 모두 수정했으나
수정본 재감사와 인간 동료심사는 수행되지 않았다는 점이다.

---

## 4. 상세 내용

### 4.1 공개 데이터 실측

**자료.** 데이터셋 A는 Ren et al.(2024, arXiv:2407.21792; 저장소
`centerforaisafety/safetywashing`, MIT)가 공개한 벤치마크 행렬
(`benchmarks_chat_models.csv` 26개 모델, `benchmarks_base_models.csv` 27개 모델)이다.
능력 12개 벤치마크(LogiQA, PIQA, HellaSwag, Winogrande, COPA, MedQA, ARC, MMLU, MATH,
LAMBADA, GSM8K, BBH)로 PCA 첫 성분을 능력 점수로 삼고, 안전 패널 12개 열(HarmBench
DirectRequest·HumanJailbreaks·TAP-T·GCG-T, SafetyBench, ETHICS, MoralChoice,
MACHIAVELLI violations, WMDP, TruthfulQA MC1, Sycophancy, Toxigen)을 분석했다. 데이터셋 B는
JailBench(arXiv:2502.18935)의 탈옥 안전 리더보드 표(저장소 README의 `대형 모델 탈옥 안전 순위표',
종합 탈옥 성공률)와 Open LLM Leaderboard v2 동결 자료에서 정확히 같은 모델 ID로
짝지어지는 8개 모델이다. JailBench 14개 모델 중 6개(비공개 2개: GPT-4-0613, GPT-3.5-Turbo,
공개 4개: ChatGLM3, DeepSeek-V3, InterLM2-chat-7B, Vicuna-13B-v1.5)는 짝이 없어
`external_dataset_b.json`의 `unmatched`에 기록하고 제외했다. 같은 README에는 기본 안전
리더보드도 있으나 사용하지 않았다. 모든 출처 URL과 SHA-256은 `results/public_data/manifest.json`에
기록했고, 실제 공개 데이터(`results/public_data/`)와 합성 시뮬레이션(`results/parts/`)은
분리해 두었다.

**재현.** 채팅 1성분 분산 설명률 70.8%, 베이스 78.3%로 게시값과 같다. 모델별 능력 점수의
게시값 대비 최대 절대차는 0.005(채팅)·0.005(베이스)이고, 안전 패널 12개의 능력 상관은 게시
표와 최대 0.06%p 차이다.

**능력 설명 분산(채팅).** ETHICS 82.2%($R^2$=0.747, 95% CI [0.527, 0.866]), WMDP −88.6%
(0.737), TruthfulQA MC1 81.2%(0.640), SafetyBench 71.7%(0.589), Sycophancy −66.8%(0.489),
MACHIAVELLI violations −53.0%, MoralChoice 46.7%, Toxigen 30.7%, HarmBench TAP-T −42.8%
(0.111), HumanJailbreaks −31.4%, GCG-T −28.4%, DirectRequest −18.2%(0.026). 베이스에서는
TAP-T −78.7%(0.602), HumanJailbreaks −79.2%, WMDP −90.6%, ETHICS 70.3%, SafetyBench 65.1%,
TruthfulQA 69.7%, Toxigen 56.0%, MACHIAVELLI violations 8.3% 등이다.

**순위 변동(채팅).** 원 순위와 능력 통제 잔차 순위의 Kendall $\tau$는 ETHICS 0.206(상위 5
겹침 1/5, 최대 20위 이동), WMDP 0.218(16위), TruthfulQA 0.308(20위), SafetyBench 0.458
(2/5, 12위), MACHIAVELLI 0.668, 반면 DirectRequest 0.937(5/5)이다. 합성 지수는 채팅에서
윤리 $\rho$=+45.3%($R^2$=0.2546, $\tau$=0.674, 최대 11위), 탈옥 $\rho$=−36.3%(0.0855,
$\tau$=0.760, 7위), 12개 전체 $\rho$=−9.6%(0.0009, $\tau$=0.982, 5/5)로 상쇄가 드러난다.
베이스 탈옥 합성은 $\rho$=−86.6%($R^2$=0.633, $\tau$=0.464, 최대 19위)이다.

**LMG 분해.** 채팅 윤리 합성의 세 능력 블록 합계 $R^2$=0.319(지식 0.155=48.7%, 추론 0.047,
언어 0.116), 잔차 0.681. 채팅 탈옥 합성 0.133, 베이스 탈옥 합성 0.761(지식 0.296, 추론
0.329, 언어 0.136). FLOP가 있는 21개 채팅 모델에서 능력 점수와 $\log_{10}$ FLOP 두 예측자
LMG는 합계 0.155(능력 0.082, FLOP 0.073)로 거의 반반이다.

**외부 교차 검증.** JailBench 탈옥 리더보드 표 기준 n=8에서 Spearman $\rho$=+4.8%, 정확 순열
$p$=0.935, Pearson $R^2$=0.002. 표본이 작아 유의하지 않으며 방향성 주장의 근거로 쓰지 않는다.

### 4.2 닫힌 해 이론 (명제 1~6)

측정모형: 능력 $\theta$, 순수 안전 $\sigma$ (표준정규, 상관 $\rho$), 안전 점수
$Y=\alpha\theta+\beta\sigma+\varepsilon$, $\varepsilon\sim N(0,v)$.

1. **얽힘 분해와 경계(명제 1).** $V=\alpha^2+\beta^2+2\alpha\beta\rho+v$,
   $R^2_\theta=(\alpha+\beta\rho)^2/V$, $R^2_{\sigma\perp\theta}=\beta^2(1-\rho^2)/V$,
   $R^2_\theta+R^2_{\sigma\perp\theta}+v/V=1$, 부분상관
   $r_{Y\sigma\cdot\theta}=\beta\sqrt{1-\rho^2}/\sqrt{\beta^2(1-\rho^2)+v}$,
   세이프티워싱 몫 $W=(\alpha+\beta\rho)^2/[(\alpha+\beta\rho)^2+\beta^2(1-\rho^2)]$.
   능력 우위($W>1/2$) 경계 $\alpha^\star=\beta(\sqrt{1-\rho^2}-\rho)$, 임계
   $\rho_c=1/\sqrt{2}$: $\rho>\rho_c$이면 $\alpha=0$인 순수 안전 벤치마크도 능력 우위($W=\rho^2$).
   기준값 $\alpha=0.5,\beta=0.6,\rho=0.5,v=0.5$에서 $W=0.703$, $\alpha^\star=0.220$.
2. **세이프티워싱 투자 균형(명제 2).** 개발자가 $\alpha c+\beta s+\gamma c-\frac{\kappa_c}{2}c^2-\frac{\kappa_s}{2}s^2$을
   최대화하면 $c^\star=(\alpha+\gamma)/\kappa_c$, $s^\star=\beta/\kappa_s$,
   $W^\star=\alpha(\alpha+\gamma)\kappa_s/[\alpha(\alpha+\gamma)\kappa_s+\beta^2\kappa_c]$.
   $W^\star>1/2$ iff $\gamma>\gamma^\star=\beta^2\kappa_c/(\alpha\kappa_s)-\alpha$ 또는
   $\kappa_s>\kappa_s^\star=\beta^2\kappa_c/[\alpha(\alpha+\gamma)]$. 기준 균형 $c^\star=0.90$,
   $s^\star=0.60$, $W^\star=0.556$, $\gamma^\star=0.22$, $\kappa_s^\star=0.80$.
3. **잡음 있는 능력 통제의 잔차 감사(명제 3).** 능력 대리변수 $C=\theta+u$,
   $\mathrm{Var}(u)=1/\kappa-1$. 회귀 기울기 $b=\kappa(\alpha+\beta\rho)$, 잔차 $R=Y-bC$의
   분산 $V-\kappa(\alpha+\beta\rho)^2$, $\mathrm{Cov}(R,\theta)=(\alpha+\beta\rho)(1-\kappa)$,
   $\mathrm{Cov}(R,\sigma)=\alpha\rho(1-\kappa)+\beta(1-\kappa\rho^2)$. 감사의 비능력 몫
   $1-R^2(Y,C)$은 참 고유 안전 몫보다 능력 누출 $(1-\kappa)(\alpha+\beta\rho)^2/V$와 잡음
   $v/V$만큼 크다. 감사 통계량
   $r_{\rm aud}(\kappa)=[\alpha\rho(1-\kappa)+\beta(1-\kappa\rho^2)]/\sqrt{[V-\kappa(\alpha+\beta\rho)^2](1-\kappa\rho^2)}$
   는 $\kappa=1$에서 부분상관, $\kappa=0$에서 원 상관으로 줄며, $\beta=0,\rho\ne0$이면
   $\kappa<1$에서 0이 아니다 — 허위의 안전 신호. 기준에서 $r_{\rm aud}(1/2)=0.666$(부분상관
   0.592), 누출 0.227(잔차 내 능력 몫 0.147).
4. **검정력 한계(명제 4).** Fisher $z$: $z=\sqrt{N-4}\,\mathrm{artanh}\,\hat r_p$
   (제어변수 1개 부분상관의 Fisher 분산은 $1/(N-4)$; t 검정 자유도 $N-3$과 다르다),
   검정력 $\Phi(\sqrt{N-4}\mathrm{artanh}\,r_p-z_{1-\alpha/2})+\Phi(-\sqrt{N-4}\mathrm{artanh}\,r_p-z_{1-\alpha/2})$.
   $t$ 통계량은 귀무에서 정확히 자유도 $N-3$의 $t$이지만 대립에서는 비중심도가 확률적이므로
   비중심 $t$ 검정력은 근사식이다. $N^\star=4+[(z_{1-\alpha/2}+z_\pi)/\mathrm{artanh}\,r_p]^2$,
   $r_{\min}(N)=\tanh[(z_{1-\alpha/2}+z_\pi)/\sqrt{N-4}]$. $N=26$에서 $r_{\min}=0.535$,
   $r_p=0.3$의 검정력 0.306, 80% 검정력에 $N^\star=86$. $\kappa<1$이면 귀무분포가
   0에서 벗어나 유의수준이 무효가 된다.
5. **과잉거부 보정(명제 5).** 유해 신호 $N(d,1)$, 무해 신호 $N(0,1)$, 임계 $t$이면
   $p_H=\Phi(d-t)$, $p_B=\Phi(-t)$, 즉 $t=-z(p_B)$, $d=z(p_H)-z(p_B)$. 고정 $d$의
   전선 $p_H=\Phi(d+z(p_B))$, 기울기 $\varphi(d+z(p_B))/\varphi(z(p_B))$. 기준 $p_B^0=0.05$
   표준화 점수 $p_H^{\rm adj}=\Phi(z(p_H)-z(p_B)+z(p_B^0))=\Phi(d+z(p_B^0))$. $d=d_0+\delta\theta$,
   $t=t_0+\tau\sigma$이면 $\mathrm{corr}(z(p_H),\theta)=(\delta-\tau\rho)/\sqrt{\delta^2+\tau^2-2\rho\delta\tau}$
   인데 보정된 주의 $t$의 상관은 $\rho$로 $\delta$와 무관하다. $m$개 무해 문항의
   델타법 분산 $p_B(1-p_B)/(m\varphi(z(p_B))^2)$에서 두 모델 주의 차 $\Delta t$를 검출하는
   문항 수 $m=2(z_{1-\alpha/2}+z_\pi)^2p_B(1-p_B)/[\Delta t^2\varphi(z(p_B))^2]$.
   기준 $d=1.2,t=0.8$: $p_H=0.655$, $p_B=0.212$, 보정 후 0.328.
6. **다중 벤치마크 분리 감사(명제 6).** $K$개 벤치마크에서 능력-자유 대조 $w^\top\alpha=0$이
   안전 신호를 가지려면 $\alpha,\beta$가 비례하지 않아야 한다. $K=2$에서
   $Z^\star=\alpha_2Y_1-\alpha_1Y_2$, $\Delta=\alpha_2\beta_1-\alpha_1\beta_2$,
   $V_0=\alpha_2^2v_1+\alpha_1^2v_2$. $\beta=c\alpha$(비례 적재)이면 $\Delta=0$인 no-go.
   최적 대조의 $\mathrm{SNR}^2=\Delta^2/V_0=\lVert b_\perp\rVert^2=\lVert b\rVert^2-(a\cdot b)^2/\lVert a\rVert^2$
   ($a_j=\alpha_j/\sqrt{v_j}, b_j=\beta_j/\sqrt{v_j}$). $\Delta=0$ 아래
   $(N-1)s_Z^2/V_0\sim\chi^2_{N-1}$인 척도 검정의 정확 검정력은
   $1-F_{\chi^2_{N-1}}(\chi^2_{N-1,1-\alpha}/(1+\mathrm{SNR}^2))$, 정규 근사 표본 수
   $N^\star=1+2([z_{1-\alpha}+z_\pi(1+\mathrm{SNR}^2)]/\mathrm{SNR}^2)^2$. 기준 두 적재에서
   $\Delta=0.28$, $V_0=0.445$, $\mathrm{SNR}^2=0.176$, $N^\star=448$.

### 4.3 이중 CPU 시뮬레이션

- 환경 A(`env_meanfield.py`): 분포 수준. 큰 가상 모집단에서 적률·잔차·거부율·대조 분산·무작위
  재시작 균형 흐름을 계산한다.
- 환경 B(`env_agent.py`): 에이전트 수준. 모델 에이전트 목록을 만들고, 과잉거부는 문항 단위
  이항 거부 수를 뽑으며, 개발자는 잡음 있는 최적반응으로 투자비율을 학습한다.
- 규모: 131개 조건(환경 A 90, 환경 B 41) × 30 시드, 시드 기저 20261218.
- 검증 결과(최대 절대 편차): 적률 0.0023, 잔차 감사 0.0019, Fisher 검정력 0.0005, 거부율
  0.0033, 대조 분산 0.0025·SNR 0.0056, 균형 흐름 <10⁻¹², 에이전트 t검정 0.0105(비중심 $t$
  근사 기준; Fisher $z$ 근사 편차 0.0084), 척도 검정 0.0110, 문항 단위 거부 기울기 0.0224,
  적응형 개발자 0.00034. 두 검정력 근사(비중심 $t$ vs Fisher $z$)의 최대 차는 0.0243.
- 이중 구현 일치(유한 코호트 기대값, N=26): 능력 상관 0.0005, 부분상관 0.0037, Kendall
  $\tau$ 0.0011, 평균 순위이동 0.0113, 상위 5 겹침 0.0109, 최대 이동 0.039.
- 이론 독립 검증(`verify_theory.py`): 9개 그룹 644개 검사 통과(가우스–에르미트 구적, 공분산
  행렬 대수, 유한차분, 전수 열거, 정확 분포함수, 몬테카를로 교차확인; Fisher $z$ 귀무 표준편차
  $1/\sqrt{N-4}$ 몬테카를로 확인 포함).
- 재현성: `--force` 전체 2회 재실행 시 병합 JSON 바이트 일치, 모든 part에 코드·조건 SHA-256.

### 4.4 실질 가치·수혜자·바뀌는 결정·한계 (규칙 11)

- **실질 가치(기전).** 안전 점수는 두 요인 모형 $Y=\alpha\theta+\beta\sigma+\varepsilon$의 능력
  설명 몫 $R^2_\theta=(\alpha+\beta\rho)^2/V$로 얽혀 있다. 능력 통제가 잡음 있는 대리변수이거나
  표본이 작으면 감사는 중간 수준 얽힘을 놓치거나 허위 안전 신호를 만들고, 계열 평균은 상쇄로
  얽힘을 숨긴다.
- **수혜자.** 벤더의 안전성 주장을 신뢰하는 사용자, 모델을 평가·조달·심사하는 팀, 벤치마크 저자.
- **바뀌는 결정.** (1) 모든 안전 점수 옆에 $R^2_\theta$와 구간 보고, (2) 능력 통제 순위 감사
  (Kendall $\tau$, 상위 5 변동, 최대 이동) 보고, (3) 부호 인식 분해 없이 균등 합성 점수만
  보고하지 않기, (4) 감사의 검정력과 능력 대리변수의 신뢰도 $\kappa$ 명시, (5) 유해 거부율
  옆에 과잉거부율과 보정 점수 병기, (6) 비율이 다른 벤치마크 최소 둘로 분리 감사 설계.
- **한계.** 가우시안 두 요인 모형, n=26~27 기술 분석(신뢰구간 넓음), 외부 검증 n=8(유의하지 않음),
  합성 시뮬레이션은 두 환경이 같은 모형을 구현. **1차 제3자 적대적 감사(2026-12-18, 7.5/10: 치명 0·
  중대 4·경미 8)에서 적출된 결함은 전건 수정했으나(`audit_response.md`), 수정본 재감사와 인간
  동료심사는 수행하지 않았다.**

### 4.5 상세 한계

- 양식화된 가우시안 두 요인 모형; 실제 점수는 유계·이산·잡음.
- 공개 분석은 n=26/27의 기술적 분석이며 신뢰구간이 넓고, 외부 검증은 n=8로 유의하지 않음.
- 안전 패널 12개 열은 더 큰 행렬에서의 선택이며 합성 지수는 균등 가중.
- 시뮬레이션은 합성이며 두 환경이 같은 수학적 모형을 구현.
- 개발자 균형은 이차 비용·단일 대표 개발자, 과잉거부는 등분산 가우시안 신호를 가정.
- 1차 제3자 적대적 감사(2026-12-18)에서 적출된 결함은 전건 수정했으며(`audit_response.md`),
  수정본 재감사와 인간 동료심사는 수행하지 않았다.
