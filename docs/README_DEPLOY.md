# 배포 안내 — GitHub Pages (0원)

이 폴더(`docs/`)는 **정적 웹사이트 전체**입니다. 빌드 도구도, 서버도, 유료 서비스도 필요하지 않습니다. HTML·CSS·JS·PDF·PNG·zip만 있으므로 GitHub Pages 무료 티어에 그대로 올라갑니다.

- 사이트 루트: `docs/` (저장소 기준)
- 저장소: `https://github.com/NewtechforLife/TH-Lab-Pickle`
- 라이브 주소: `https://newtechforlife.github.io/TH-Lab-Pickle/`
- 공개 산출물: `assets/r1-libero-audit.pdf`(32쪽), `assets/r3-chunk-latency.pdf`(19쪽), `assets/vla_controlled_repro_kit.zip`, `assets/multi-agent-collusion.pdf`(17쪽), `assets/multi_agent_collusion_package.zip`, `assets/reward-hacking-goodhart.pdf`(21쪽), `assets/reward_hacking_package.zip`
- 저자 표기: `TechforHuman (@NewtechforLife)` · `Independent Researcher`
- 배포 전 확인: `python3 docs/validate_site.py --strict` (아래 4절)

`.nojekyll` 파일이 있으므로 GitHub Pages는 Jekyll 처리를 건너뛰고 파일을 그대로 서빙합니다. `_`로 시작하는 경로를 써도 안전합니다.

---

## 1. GitHub Pages 설정 (현재 값)

- Source: **Deploy from a branch**
- Branch: **`main`**, Folder: **`/docs`**
- 커스텀 도메인: 없음(무료 유지)
- HTTPS: GitHub 기본 제공

설정을 바꿔야 하면 저장소 → **Settings** → **Pages**에서 바꿉니다. API로도 됩니다.

```bash
gh api -X POST repos/NewtechforLife/TH-Lab-Pickle/pages \
  -f 'source[branch]=main' -f 'source[path]=/docs'
```

빌드 상태 확인:

```bash
gh api repos/NewtechforLife/TH-Lab-Pickle/pages/builds/latest --jq '.status'
```

---

## 2. 페이지 구성

```
docs/
├── index.html                    # 허브: 목적·세 축·핵심 발견·공개 원칙·AI 공개·인용
├── 404.html
├── papers/
│   ├── r1-libero-audit.html      # R1 랜딩 (Scholar 메타태그, fig1·fig4, PDF)
│   ├── r3-chunk-latency.html     # R3 랜딩 (Scholar 메타태그, fig1·fig5, PDF)
│   ├── multi-agent-collusion.html # Study 2 랜딩 (Scholar 메타태그, fig2·fig5, PDF·ZIP)
│   └── reward-hacking-goodhart.html # Study 3 랜딩 (Scholar 메타태그, fig1·fig2·fig3, PDF·ZIP)
├── kit/
│   └── repro-kit.html            # GPU 키트 안내 (18셀, Docker, CPU 69/69, GPU 미실행)
├── assets/
│   ├── style.css                 # 외부 폰트·CDN 없음
│   ├── site.js                   # 한/영 전환(localStorage), BibTeX 복사
│   ├── favicon.svg
│   ├── r1-libero-audit.pdf
│   ├── r3-chunk-latency.pdf
│   ├── vla_controlled_repro_kit.zip
│   ├── multi-agent-collusion.pdf
│   ├── multi_agent_collusion_package.zip
│   ├── reward-hacking-goodhart.pdf
│   ├── reward_hacking_package.zip
│   └── figures/                  # r1-fig1·fig2·fig4, r3-fig1·fig5, collusion-fig2·fig5, reward-hacking-fig1·fig2·fig3 (PNG)
├── robots.txt
├── sitemap.xml
├── validate_site.py              # 자체 검증 스크립트 (의존성 없음)
└── README_DEPLOY.md              # 이 문서
```

논문의 원본 소스·재현 파일은 사이트가 아니라 `studies/2026-12-vla-eval-control/` 아래에 있습니다. 사이트의 각 논문 페이지와 키트 페이지는 그 폴더로 직접 링크합니다.

---

## 3. 배포 후 3분 점검

- [ ] `/`, `/papers/r1-libero-audit.html`, `/papers/r3-chunk-latency.html`, `/papers/multi-agent-collusion.html`, `/papers/reward-hacking-goodhart.html`, `/kit/repro-kit.html` 여섯 페이지가 열린다
- [ ] 처음 열면 영문이 기본으로 보이고, 상단 `한국어` 버튼을 누르면 국문으로 바뀌며 새로 고침해도 유지된다(`?lang=ko`로도 진입된다)
- [ ] PDF 네 개와 zip 세 개가 내려받아진다
- [ ] `/sitemap.xml`, `/robots.txt`가 보이고 주소가 실제 도메인이다
- [ ] 논문 페이지 소스에서 `citation_pdf_url`이 **절대 주소**이고 그 주소로 PDF가 실제 열린다

---

## 4. 사이트 검증

```bash
python3 docs/validate_site.py            # 링크·이미지·PDF·메타태그·한영 전환 검사
python3 docs/validate_site.py --strict   # 자리표시자가 남아 있으면 실패
```

검사 항목:

- 모든 내부 `href`/`src`가 실제 파일을 가리키는가(깨진 링크 0)
- 이미지 `alt`·`width`/`height`가 있는가
- 논문 페이지에 Scholar 메타태그 4종이 있고 `citation_pdf_url`이 절대 주소인가
- 모든 페이지에 한/영 문장이 짝으로 있는가(`t-ko`/`t-en` 개수 균형)
- `robots.txt`·`sitemap.xml`이 있고 sitemap의 URL이 4개인가
- PDF·zip이 실제 파일인가(매직 바이트)
- 외부 origin에서 로드하는 리소스가 없는가(0원·무의존 원칙)

---

## 5. 원고를 고쳤을 때 (갱신 절차)

PDF가 바뀌면 사이트의 PDF와 "쪽수" 표기가 함께 바뀌어야 합니다. **숫자가 어긋난 사이트는 인용보다 해롭습니다.**

```bash
# 1) 새 PDF를 자산으로 교체 (원본은 studies/ 아래 paper/main.pdf)
cp studies/2026-12-vla-eval-control/r1-libero-meta-regression/paper/main.pdf docs/assets/r1-libero-audit.pdf
cp studies/2026-12-vla-eval-control/r3-chunk-latency/paper/main.pdf          docs/assets/r3-chunk-latency.pdf

# 2) 쪽수 확인
python3 -c "import pymupdf;print(pymupdf.open('docs/assets/r1-libero-audit.pdf').page_count)"

# 3) 쪽수·날짜·수치를 페이지에 반영 (R1은 32쪽, R3은 19쪽)
# 4) 재검증
python3 docs/validate_site.py --strict
```

> 2026-12-16 기준 실제 파일 쪽수는 **R1 32쪽, R3 19쪽**입니다. R1·R3 모두 저자란이 `TechforHuman (@NewtechforLife)` · `Independent Researcher`로 통일되어 있고 `AI-Assisted Research & Verification Disclosure` 절이 포함되어 있습니다. 초기 작업 지시서에는 R1이 "25쪽"으로 적혀 있었으나, 72편 재추출 반영본을 다시 컴파일한 결과는 32쪽입니다. **파일을 기준으로 삼으십시오.**

---

## 6. Google Scholar 색인

논문 페이지 두 개에는 Scholar가 요구하는 Highwire 메타태그가 이미 들어 있습니다.

| 태그 | R1 값 | R3 값 |
|---|---|---|
| `citation_title` | A PRISMA-style audit of reporting practice in VLA benchmarks… | Where action chunking breaks… |
| `citation_author` | TechforHuman (@NewtechforLife) | TechforHuman (@NewtechforLife) |
| `citation_publication_date` | 2026/12/16 | 2026/12/16 |
| `citation_pdf_url` | `https://newtechforlife.github.io/TH-Lab-Pickle/assets/r1-libero-audit.pdf` | `https://newtechforlife.github.io/TH-Lab-Pickle/assets/r3-chunk-latency.pdf` |

주의할 점:

- `citation_pdf_url`은 **반드시 절대 주소**여야 하고, 로그인 없이 바로 PDF가 열려야 합니다.
- 같은 논문이 여러 URL에 있으면 Scholar가 하나만 고릅니다. canonical을 실제 주소로 바꿔 두십시오.
- 색인은 제출 절차 없이 크롤링으로 이뤄지며 보통 수 주가 걸립니다. **빠르게 하려면** arXiv·OSF·Zenodo 같은 저장소에 먼저 올려 DOI를 만드는 편이 확실합니다(7절).
- 저자 이름은 페이지 텍스트와 `citation_author`가 같아야 동일 인물로 묶입니다.

---

## 7. DOI 발급 — 무료 경로 두 가지

### 7-1. OSF Preprints (preprint DOI, 심사 없음)
1. `osf.io` 가입(무료) → **Preprints** → 서버 선택
2. **Add a preprint** → PDF 업로드(`assets/r1-libero-audit.pdf`), 제목·저자·초록·키워드 입력, 라이선스 선택
3. **Submit** → 공개되면 `10.17605/OSF.IO/XXXXX` 형태의 DOI가 붙습니다
4. 두 논문을 각각 등록하면 DOI 두 개가 나옵니다

### 7-2. Zenodo (코드·데이터·PDF 묶음 DOI)
1. `zenodo.org` → GitHub 계정으로 로그인(무료)
2. **New upload** → PDF 2개 + `vla_controlled_repro_kit.zip` + (선택) 원자료 CSV/JSON 업로드
3. 메타데이터: 제목, 저자, 설명, 라이선스, 관련 DOI
4. **Publish** → `10.5281/zenodo.XXXXXXX` DOI 발급. 공개 전에 **Reserve DOI**로 미리 받아둘 수도 있습니다.

### 7-3. DOI를 사이트에 연결
1. `papers/r1-libero-audit.html`, `papers/r3-chunk-latency.html`에서 주석 처리된 줄을 살립니다.
   ```html
   <meta name="citation_doi" content="10.17605/OSF.IO/XXXXX">
   ```
2. `index.html` BibTeX의 `note`에 DOI를 추가합니다.
3. `sitemap.xml`의 `<lastmod>`를 갱신합니다.

> GitHub Pages 주소는 영구적이지 않을 수 있습니다(저장소 이름 변경·삭제). **DOI가 있으면 인용이 살아남습니다.**

---

## 8. 아직 정하지 않은 것

- **라이선스**: 모든 권리를 보유한 상태(©)로 두었습니다. 공개 라이선스(예: 텍스트 CC BY 4.0, 코드 MIT)는 정해지면 `LICENSE` 파일을 추가하십시오.
- **DOI**: 아직 없습니다(7절).
- **연락처**: 이메일·소속을 싣지 않았습니다. 필요하면 푸터에 한 줄 추가하십시오.
- **분석·추적 도구**: 넣지 않았습니다. 방문자 데이터를 수집하지 않습니다.
