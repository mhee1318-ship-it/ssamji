# 쌈지 홈페이지 + 매일 1편 SEO 자동화

`쌈지 - 나만의 작은 주머니` / `Ssamji - My Little Pouch` 의 한·영 소개 사이트와, 구글 웹 검색의 정보성 검색어를 하루 1편씩 차분히 가져오는 SEO 자동화예요. Python 표준 라이브러리만 써요. **아직 어디에도 올리지 않았어요** — 검토한 뒤 직접 공개해 주세요.

## 폴더

| 폴더/파일 | 내용 |
| --- | --- |
| `site_config.json` | **설정은 여기 한 곳만**: `SITE_URL`, `launch_status`, Play 주소, 개인정보처리방침 주소, GSC 확인 태그 |
| `build_site.py` | 정적 사이트 빌더 (`src/` → `docs/`) |
| `src/content/ko`, `src/content/en` | 안내 글 원본 (Markdown + front matter) |
| `src/templates/` | HTML 템플릿 (`base`, `root`, `landing.ko/en`, `guide`) |
| `src/assets/` | CSS, 아이콘, 줄인 스크린샷 (webp) |
| `docs/` | 빌드 결과 = GitHub Pages 출력 (직접 고치지 마세요, 빌드할 때마다 새로 만들어요) |
| `seo-bot/` | `daily_seo.py`, `gsc_fetcher.py`, `validate_site.py`, `seed_keywords.json`, `SETUP_GSC.md` |
| `preview/` | 모바일·데스크톱 화면 스크린샷 |

## 빌드와 검증

```
python3 build_site.py                 # docs/ 생성
python3 seo-bot/validate_site.py      # 오류 0 이어야 함 (오류가 있으면 exit 1)
```

로컬에서 보기: `python3 -m http.server -d docs 8000` 후 `http://localhost:8000/` (링크가 모두 상대 경로라 `docs/index.html` 을 파일로 바로 열어도 돼요).

검증기가 보는 것: 금지 표현, 이메일·전화번호·주소, 가격(20,000원 / $20 만), 20자리 복구코드·2GB 백업 제한, 깨진 내부 링크, 루트 기준(`/...`) 링크, canonical·hreflang, sitemap.xml, robots.txt, 모든 CTA의 Play 주소와 출시 전 안내, CNAME.

## 도메인 바꾸기 (github.io → ssamji.app)

`site_config.json` 의 한 줄만 바꾸고 다시 빌드해요.

```json
"SITE_URL": "https://ssamji.app"
```

- canonical, hreflang, sitemap.xml, robots.txt, og 주소가 모두 따라 바뀌어요.
- 사용자 도메인이면 `docs/CNAME`(`ssamji.app`)이 자동으로 생기고, github.io 로 되돌리면 자동으로 사라져요.
- 사이트 안 링크는 모두 페이지 기준 상대 경로라 `/ssamji` 접두사가 있어도 없어도 그대로 동작해요. (404 페이지만 GitHub Pages 특성상 `SITE_URL` 기준 절대 주소)
- 도메인 회사 DNS 설정과 GitHub Pages의 Custom domain 입력은 직접 해 주세요.

## 출시 상태 바꾸기

```json
"launch_status": "live"
```

- `pre_launch`(기본): 모든 "앱 받기 / Get Ssamji" 버튼이 Play 스토어로 가고, 옆에 "현재 Google Play 비공개 테스트 중이며 곧 정식 출시됩니다" / "Currently in Google Play closed testing — launching soon" 안내가 보여요.
- `live`: 버튼은 그대로, 안내 문구만 사라져요. 다시 빌드하면 끝이에요.

## 안내 글 쓰기

`src/content/<ko|en>/<slug>.md`:

```
---
title: 제목
description: 검색 결과에 보일 한두 문장
lang: ko
slug: ascii-slug
date: 2026-12-27
keyword: 이 글이 노리는 검색어
alt: 다른 언어 짝 글의 slug (있으면 hreflang 으로 연결)
related: [관련-slug-1, 관련-slug-2]
weight: 5
---
본문 (## 제목, 문단, - 목록, 1. 목록, > 메모, | 표 |, **굵게**, [링크](/ko/guides/slug/))
<!-- cta -->   ← 글 중간 앱 받기 버튼 자리 (글 끝 버튼은 자동)
```

사이트 안 링크는 `/ko/guides/slug/` 처럼 **SITE_URL 기준 경로**로 쓰면 빌더가 상대 경로로 바꿔 줘요.

## 매일 1편 SEO 루프

```
python3 seo-bot/daily_seo.py --source seed --mode draft --dry-run   # 계획만 보기 (claude 호출 없음)
python3 seo-bot/daily_seo.py                                        # 기본: --source auto --mode draft
python3 seo-bot/daily_seo.py --publish-draft seo-bot/drafts/<폴더>   # 검토한 초안 발행
```

| 옵션 | 뜻 |
| --- | --- |
| `--source auto\|seed\|gsc` | auto: GSC 자격 증명이 있으면 GSC, 없거나 쓸 검색어가 없으면 Seed |
| `--mode draft\|publish` | draft(기본): `seo-bot/drafts/` 에 글 + 내부 링크 diff + 검증 보고서. publish: 검증 통과 시 바로 `src/content` 에 넣고 `docs/` 다시 빌드 |
| `--lang ko\|en` | 생략하면 글이 적은 언어 (GSC 는 검색어 언어) |
| `--dry-run` | claude 를 부르지 않고 고른 검색어와 계획만 출력 |
| `--force` | 하루 1편 제한 무시 |
| `--gsc-csv FILE` | API 대신 GSC 화면에서 내보낸 CSV 사용 |

하는 일: 검색어 1개 고르기 → `claude -p` 로 그 검색어에 딱 맞는 안내 글 1편 → 관련 기존 글 1~2개에 새 글로 가는 자연스러운 문장 추가 → 글 품질 검사(길이, 섹션, CTA 표시, 검색어 도배, 내부 링크) + 임시 빌드 후 `validate_site.py` → 통과한 것만 초안/발행. 실패한 글은 발행하지 않고, 하루 1편 기록에도 세지 않아요. 기록은 `seo-bot/state/history.json`.

처음 1~2주는 draft 모드로 사람이 읽고 발행하세요. 익숙해지면 `--mode publish` 로 바꿀 수 있어요. GitHub 업로드는 자동화가 하지 않아요.

GSC 연결은 [`seo-bot/SETUP_GSC.md`](seo-bot/SETUP_GSC.md) 를 봐 주세요.

## 쓰지 않는 것

- 외부 CDN·글꼴·분석 스크립트 없음, 바닥글에 공식 문의 메일 `mhee1318+ssamji@gmail.com` 만 표시 (다른 이메일·전화번호·주소는 넣지 않음)
- 앱에 없는 기능(iOS, 클라우드 동기화, 지문 잠금 등)은 쓰지 않아요.
- 금지 표현 목록은 `seo-bot/validate_site.py` 의 `FORBIDDEN_TERMS` 에 있어요.
