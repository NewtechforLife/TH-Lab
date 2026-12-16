[English](README.md) | 한국어

# TH-Lab

**0원 공개 연구 아카이브: 재현 가능한 VLA 평가 연구, 다중 에이전트 알고리즘 담합, 보상 해킹과 Goodhart 붕괴.**

첫 번째 연구는 같은 모델, 같은 LIBERO 벤치마크인데 논문마다 성공률이 다른 이유를 문헌·이론·통제
실험 설계 세 방향에서 추적합니다. 두 번째 연구는 자기 이익만 좇는 독립 학습 에이전트들의 암묵적
담합과 그에 대한 정렬 개입을 CPU 시뮬레이션으로 다룹니다. 세 번째 연구는 프록시 보상 최적화에서의
Goodhart 붕괴 임계점을 닫힌 해로 유도하고 네 가지 정렬 방어를 시뮬레이션합니다. 이 저장소는 (1) 공개 웹사이트,
(2) 연구별 소스·데이터·논문 원본, 그리고 (3) 어떤 AI 에이전트가 작업하든 각 연구를 다음 연구를
위한 교훈과 도구로 축적하는 플랫폼을 함께 담습니다.

- 라이브 사이트: **<https://newtechforlife.github.io/TH-Lab-Pickle/>** (영문이 기본, 상단 `한국어` 버튼으로 전환)
- 운영: TechforHuman (@NewtechforLife) · Independent Researcher
- 언어: 영어/한국어

---

## 저장소 구조

```
TH-Lab/
├── README.md                              # 영문 (기본)
├── README.ko.md                           # 국문 (이 문서)
├── AGENTS.md                              # 모든 AI 에이전트가 가장 먼저 읽는 표준 프로토콜
├── knowledge/                             # 에이전트 비종속 누적 지식 베이스
│   ├── RESEARCH_INDEX.json                # 전체 산출물의 기계 판독용 인덱스
│   ├── LESSONS_LEARNED.md                 # 실제 적출 결함과 방어 규칙
│   └── METHODS_AND_TOOLS.md               # 재사용 가능한 시뮬레이션·통계·LaTeX/Tectonic·pytest 레시피
├── platform/
│   ├── new_study.py                       # studies/YYYY-MM-slug/ 골격 생성 CLI
│   └── audit_repo.py                      # 커밋·푸시 전 통합 품질 게이트
├── tests/test_platform.py                 # 플랫폼 도구·지식 인덱스 테스트
├── docs/                                  # GitHub Pages 사이트 루트 (main 브랜치 /docs)
│   ├── index.html                         # 허브
│   ├── papers/                            # 논문 랜딩 페이지 (Scholar 메타태그 포함)
│   ├── kit/                               # 실험 키트 안내
│   ├── assets/                            # CSS·JS·PDF·zip·그림
│   ├── robots.txt · sitemap.xml · 404.html
│   ├── validate_site.py                   # 사이트 자체 검증 (외부 의존성 없음)
│   └── README_DEPLOY.md                   # 배포·갱신·DOI 절차
└── studies/
    ├── 2026-12-vla-eval-control/          # 연구 1 (YYYY-MM-slug)
    │   ├── README.md · README.ko.md
    │   ├── r1-libero-meta-regression/     # R1: 문헌 감사 + 메타회귀
    │   ├── r3-chunk-latency/              # R3: 이론 + CPU 시뮬레이션
    │   └── vla-controlled-repro-kit/      # GPU 통제 재현 실험 키트
    ├── 2026-12-multi-agent-collusion/     # 연구 2: 암묵적 담합 + 정렬 개입
    │   ├── README.md · README.ko.md · manuscript_kr.md
    │   ├── src/ · tests/ · results/ · figures/ · latex/
    │   └── multi_agent_collusion_package.zip
    └── 2026-12-reward-hacking-goodhart/  # 연구 3: 보상 해킹과 Goodhart 붕괴
        ├── README.md · README.ko.md · manuscript_kr.md
        ├── src/ · tests/ · results/ · figures/ · latex/
        └── reward_hacking_package.zip
```

`studies/`의 각 연구 폴더는 **자기완결적**입니다. 스크립트·테스트·결과·논문 원본(LaTeX/PDF)을
그 폴더 안에 두고, 다른 연구를 import하지 않습니다. (키트 README가 R1 논문을 인용하는 것은
문서 참조일 뿐 코드 의존이 아닙니다.)

---

## 연구 목록

### 연구 1 — `2026-12-vla-eval-control` (VLA 평가 재현성)

| 축 | 폴더 | 무엇을 하는가 | 공개 산출물 |
|---|---|---|---|
| **R1** | [`r1-libero-meta-regression/`](studies/2026-12-vla-eval-control/r1-libero-meta-regression/) | arXiv 2,692편 식별 → 488편(5,822행) 기계 감사 → 72편 항목 코딩 → 결측·회귀·LMG 분해 | [32쪽 PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r1-libero-audit.pdf) · [랜딩](https://newtechforlife.github.io/TH-Lab-Pickle/papers/r1-libero-audit.html) |
| **R3** | [`r3-chunk-latency/`](studies/2026-12-vla-eval-control/r3-chunk-latency/) | 추론 지연 하 청크 실행의 정체·노후·경계 저크 한계를 닫힌 형태로 유도, 1,053셀×20시드 CPU로 검증 | [19쪽 PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/r3-chunk-latency.pdf) · [랜딩](https://newtechforlife.github.io/TH-Lab-Pickle/papers/r3-chunk-latency.html) |
| **Kit** | [`vla-controlled-repro-kit/`](studies/2026-12-vla-eval-control/vla-controlled-repro-kit/) | 같은 체크포인트에서 프로토콜만 바꿔 성공률 이동을 분리 측정하는 18셀(7,900 에피소드) 설계 + Docker·테스트 | [zip](https://newtechforlife.github.io/TH-Lab-Pickle/assets/vla_controlled_repro_kit.zip) · [안내](https://newtechforlife.github.io/TH-Lab-Pickle/kit/repro-kit.html) |

### 연구 2 — `2026-12-multi-agent-collusion` (다중 에이전트 알고리즘 담합)

| 연구 | 폴더 | 무엇을 하는가 | 공개 산출물 |
|---|---|---|---|
| **S2** | [`2026-12-multi-agent-collusion/`](studies/2026-12-multi-agent-collusion/) | 반복 로짓 베르트랑 과점(N=2–4)과 공유자원 대조 게임에서 Q-learning·UCB1·EXP3·regret matching·혼합 아키텍처를 CPU로 시뮬레이션; 91개 조건 × 30시드 × 800,000기; 소비자 후생 페널티·탐색 하한·확률적 감사와 과징금·(α,γ) 격자·이탈-보복 충격반응 | [17쪽 PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/multi-agent-collusion.pdf) · [랜딩](https://newtechforlife.github.io/TH-Lab-Pickle/papers/multi-agent-collusion.html) · [ZIP](https://newtechforlife.github.io/TH-Lab-Pickle/assets/multi_agent_collusion_package.zip) |

### 연구 3 — `2026-12-reward-hacking-goodhart` (보상 해킹과 Goodhart 붕괴)

| 연구 | 폴더 | 무엇을 하는가 | 공개 산출물 |
|---|---|---|---|
| **S3** | [`2026-12-reward-hacking-goodhart/`](studies/2026-12-reward-hacking-goodhart/) | 해킹 가능 채널 가우시안 프록시 모델의 Goodhart 붕괴 닫힌 해(최고점 0.667 at t=0.500, 붕괴 t*=2.00; CMDP 점근 d_c=2.00과 모든 압력 무붕괴 d_nc=1.886 분리)와 네 정렬 방어(KL 정규화, 표적·전체 불확실성 보수화, CMDP 예산, 주기적 재감사); 조건 167개 × 30시드 = 경사 단계 651만 + 6×6 SafetyGrid CMDP(LP·원-쌍대 Q-러닝) | [21쪽 PDF](https://newtechforlife.github.io/TH-Lab-Pickle/assets/reward-hacking-goodhart.pdf) · [랜딩](https://newtechforlife.github.io/TH-Lab-Pickle/papers/reward-hacking-goodhart.html) · [ZIP](https://newtechforlife.github.io/TH-Lab-Pickle/assets/reward_hacking_package.zip) |

### 검증 범위 (2026-12-16 기준)

**실측 완료**
- R1: 2,692편 식별, 1,933편 전문 확보, 488편 기계 감사, 72편 코딩, 회귀 재실행, pytest 41개
- R1 보조: AI 에이전트 블라인드 재코딩(20편)과 72편 전수 재추출 — *사람 제2 코더 아님*
- R3: 닫힌 형태 유도 + 1,053셀×20시드 CPU 실험, pytest 47개, 수치 감사 0불일치
- Kit: CPU에서 pytest 69/69, `--dry-run`·`--backend mock` 전 구간 통과
- S2: 조건 91개(고유 실행 87개) × 시드 30개 × 800,000기 = 47억 5,200만 에이전트-기 스텝, CPU 실행; pytest 38개; 수치 감사 0불일치(매크로 134개·표 11개·17쪽 PDF); 독립 적대적 검증 8.0/10 및 결함 6건 전부 수정; 결정성 재실행 최대 절대차 0.0
- S3: 닫힌 해 이론 + 조건 167개(고유 실행 165개) × 시드 30개 = 경사 단계 651만(CPU) + 6×6 SafetyGrid CMDP; pytest 51개; 수치 감사 0불일치(매크로 278개·표 13개·21쪽 PDF); Tectonic Missing character 0; 독립 적대적 검증 7.5/10(치명 0·중대 4·경미 7 — 전부 수정); 결정성 재실행 최대 절대차 0.0, 병합 JSON SHA-256 `1073db94…d8067aa3`

**미실행 (설계만)**
- R1 **사람 이중 코딩 Cohen's κ** — 제2 코더 없음. AI 재코딩으로 대체한 것은 최소 검증이지 사람 κ가 아님
- R3 **학습 정책·물리 시뮬레이터** — 플랜트는 해석적 PD 루프. VLA 체크포인트·MuJoCo LIBERO 미사용
- Kit **Docker 빌드·GPU 실측** — 이 환경에 GPU 없음. 46.8 GPU·h는 비용 모델 추정치이며 측정치 아님
- S2 **LLM 가격 에이전트·N≥3 전체 이력 상태** — 표 기반·밴딧 학습자만 실험(LLM API 미호출), N≥3은 압축 K² 상태 사용
- S3 **LLM 에이전트·인간 보상모델·현장 데이터** — 합성 환경의 선형 가우시안 정책 경사·표 기반 학습자만 사용; CMDP d=0.1 행은 미수렴으로 명시(해킹 노름 0.171 vs 예산 0.100)

> 이 구분은 사이트 허브의 "검증 상태" 표와 같은 내용입니다. **실행한 것과 설계만 한 것을 같은
> 문장에 섞지 않는 것**이 이 저장소의 기본 규칙입니다.

---

## 연구 플랫폼 (에이전트 비종속·자기강화)

어떤 AI 에이전트(Claude, Codex, Gemini, Cursor, 피클, 일반 스크립트)든 같은 프로토콜에서
시작하고, 끝난 연구는 공유 지식 베이스에 다시 기록합니다.

| 경로 | 역할 |
|---|---|
| `AGENTS.md` | 진입 프로토콜: 착수 전 인덱스·교훈 열람, 실행 규칙 10개, 완료 후 교훈·인덱스 갱신 의무 |
| `knowledge/RESEARCH_INDEX.json` | R1·R3·Kit·S2·S3 5개 산출물의 질문·핵심 수치·한계·검증 상태·후속 공백을 담은 기계 판독용 인덱스 |
| `knowledge/LESSONS_LEARNED.md` | R1·R3·S2·S3에서 실제 적출한 결함 20건과 방어 규칙(1스텝 오일러 적분기 착시, EPV·중앙값 대체 함정, 매크로+숫자 접착, arXiv 공저자 누락, 대조 모형 welfare 지표 방향 오기, 비영 랜덤 기준선 Δ_rand, 점근 임계 vs 모든 압력 임계, 매크로 문맥, 그림 캡션 교차점, 제약 위반 보고 등) |
| `knowledge/METHODS_AND_TOOLS.md` | 재사용 가능한 시뮬레이션·통계·JSON→LaTeX→PDF 수치 감사·Tectonic·pytest·독립 검증·사이트 배포 레시피 |
| `platform/new_study.py` | 새 연구 폴더(`studies/YYYY-MM-slug/`)와 표준 골격(README.md, README.ko.md, tests/, src/check_numbers.py, AUDIT_CHECKLIST.md) 자동 생성 CLI |
| `platform/audit_repo.py` | 커밋·푸시 전 통합 품질 게이트: 전체 연구 테스트, RESEARCH_INDEX 스키마, `docs/validate_site.py --strict`, 텍스트+PDF+ZIP 개인정보·내부경로 스캔 |
| `tests/test_platform.py` | 플랫폼 도구와 지식 인덱스 검증 테스트 |

```bash
python3 platform/new_study.py --slug my-study --title "Short title" --question "...?"
python3 platform/audit_repo.py      # AUDIT PASS 여야 함
```

루프: `knowledge/` 열람 → 연구 수행 → 결함 수정 → `LESSONS_LEARNED.md`에 교훈 1건 이상 추가 및
`RESEARCH_INDEX.json` 갱신 → `audit_repo.py` PASS → 커밋·푸시.

---

## 저장소 규칙 (모든 기여자·에이전트 공통)

### 1. 개인정보·내부 경로 금지
공개 저장소입니다. 커밋 전에 아래를 저장소 전체에서 검사해 **0건**으로 만드십시오.

```bash
# 실명·개인 이메일·전화번호·로컬 절대경로 패턴 검사
grep -rn -E "[/]workspace|[/]Users|[/]home|C:.{0,2}Users|@(gmail|naver)[.]com|010-[0-9]{4}-[0-9]{4}" .
```

- 실명·개인 이메일·전화번호·집 주소·로컬 절대경로를 넣지 않습니다.
- 저자 표기는 `TechforHuman (@NewtechforLife)` · `Independent Researcher`로 통일합니다.
- 비밀값(토큰·쿠키·비밀번호)과 서드파티 전문(full text PDF 등)은 올리지 않습니다. 링크로 대신합니다.

### 2. 새 연구 추가 (`Adding New Studies`)

1. **폴더 생성** — `python3 platform/new_study.py --slug <slug> --title "<title>" --question "<question>"`이 `studies/<YYYY-MM-slug>/`와 표준 골격(`README.md`, `README.ko.md`, `tests/`, `src/check_numbers.py`, `AUDIT_CHECKLIST.md`)을 만듭니다
2. **`studies/<...>/README.md` 필수 항목** (영문, `README.ko.md`가 국문 대응)
   - 연구 질문 한 문장
   - 산출물 목록(논문 PDF, 데이터, 코드)과 각 파일의 역할
   - **검증 상태 표**: 실행 완료 / 미실행(설계만) / 추정치를 명시적으로 구분
   - 재현 명령(그 폴더에서 바로 실행되는 형태)과 예상 소요
   - 알려진 한계
3. **코드 규약**
   - `src/`(또는 `scripts/`), `tests/`, `results/`, `paper/` 하위 구조
   - 결과는 스크립트가 **재생성**할 수 있어야 하고, 결과 JSON/CSV를 함께 커밋합니다
   - `__pycache__`, `.pytest_cache`, LaTeX 보조 파일은 커밋하지 않습니다(`.gitignore` 참고)
   - 가능하면 무거운 의존성 없이 CPU에서 `pytest`가 도는 테스트를 남깁니다
4. **사이트에 카드 추가**
   - `docs/index.html`의 `#axes` 섹션 `<ul class="card-grid">`에 `<li class="card">` 하나 추가
     (`card-tag`, `h3`, `p`, `card-link` — 기존 카드를 복사해 문구만 교체)
   - 논문이면 `docs/papers/<slug>.html`을 만들고 Scholar 메타태그 4종을 넣습니다
     (`citation_title`, `citation_author`, `citation_publication_date`, `citation_pdf_url` — **절대 https 주소**)
   - `docs/sitemap.xml`에 URL 추가, `docs/robots.txt`의 Sitemap 줄은 유지
   - **한/영 문장을 짝으로** 넣습니다(`t-ko`/`t-en` 개수가 같아야 검증을 통과)
5. **검증 후 커밋**

   ```bash
   python3 docs/validate_site.py --strict     # 깨진 링크·메타태그·한영 균형·외부 로드 검사
   python3 platform/audit_repo.py             # 전체 연구 테스트 + 인덱스 스키마 + 사이트 + 개인정보·경로 스캔
   git add -A && git commit -m "study(<slug>): add <short title>"
   git push
   ```

   `knowledge/LESSONS_LEARNED.md`에 교훈을 1건 이상 추가하고 `knowledge/RESEARCH_INDEX.json`도 갱신합니다(`AGENTS.md` §2).

   Pages는 `main`의 `/docs`를 그대로 서빙합니다. 빌드 단계는 없고 반영에 1~2분 걸립니다.

### 3. 커밋 메시지
`study(<slug>): ...`, `docs: ...`, `site: ...` 형태로 무엇을 어디에 넣었는지 남깁니다.

### 4. 출처·검증 등급
수치에는 근거 등급을 붙입니다. `[A]` 1차 원문·저장소에서 직접 확인, `[B]` 공식 문서의 서술,
`[해석]` 추론, `미확인` 확인 불가. **추정치를 측정치로 쓰지 않습니다.**

---

## 라이선스

별도 `LICENSE` 파일이 없는 한 모든 권리는 저자에게 있습니다(© TechforHuman).
공개 라이선스(예: 텍스트 CC BY 4.0, 코드 MIT)는 추후 정해지면 이 절과 `LICENSE`를 함께 갱신합니다.
