#!/usr/bin/env python3
"""쌈지 홈페이지 정적 사이트 빌더 (Python 표준 라이브러리만 사용).

    python3 build_site.py            # src/ -> docs/

설정은 site_config.json 한 곳에서만 바꾼다.
  - SITE_URL       : canonical, hreflang, sitemap, robots, CNAME 이 모두 따라 바뀐다.
  - launch_status  : "pre_launch" (기본) 또는 "live".

사이트 안의 링크는 모두 "현재 페이지 기준 상대 경로"로 만든다. 그래서
https://<user>.github.io/ssamji/ 처럼 경로 접두사가 있어도, https://ssamji.app/ 처럼
루트 도메인이어도, 로컬에서 파일로 열어도 똑같이 동작한다. 절대 주소는 canonical,
hreflang, sitemap, og 태그, 404 페이지에서만 쓴다.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import posixpath
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
CONTENT_DIR = SRC / "content"
TEMPLATE_DIR = SRC / "templates"
ASSET_DIR = SRC / "assets"
OUT_DIR = ROOT / "docs"
CONFIG_PATH = ROOT / "site_config.json"

LANGS = ("ko", "en")
LAUNCH_STATES = ("pre_launch", "live")
FORBIDDEN_OUT_NAMES = {"dist", "build", "out", "coverage", "target"}

# --------------------------------------------------------------------------
# 문구 (UI)
# --------------------------------------------------------------------------
UI = {
    "ko": {
        "app_name": "쌈지 - 나만의 작은 주머니",
        "short_name": "쌈지",
        "locale": "ko_KR",
        "nav_home": "소개",
        "nav_guides": "안내 글",
        "other_lang_label": "English",
        "cta_button": "앱 받기",
        "cta_notice": "현재 Google Play 비공개 테스트 중이며 곧 정식 출시됩니다",
        "cta_mid_title": "사진을 이 휴대폰 안에만 두고 싶다면",
        "cta_mid_text": "쌈지는 인터넷 권한이 없는 사진 주머니예요. 패턴으로만 열리고, 만든 사람도 대신 열어 줄 수 없어요.",
        "cta_end_title": "쌈지 - 나만의 작은 주머니",
        "cta_end_text": "무료로 사진·영상 50개까지 담을 수 있고, 평생 회원은 20,000원 한 번만 결제해요. 구독이 아니에요.",
        "guides_title": "안내 글",
        "guides_desc": "휴대폰 사진을 조용히, 안전하게 보관하는 방법을 하나씩 정리했어요. 안드로이드 기본 기능부터 쌈지까지 솔직하게 비교합니다.",
        "related": "함께 읽으면 좋은 글",
        "toc": "이 글의 순서",
        "read_min": "{n}분 읽기",
        "updated": "업데이트",
        "privacy": "개인정보처리방침",
        "contact": "문의는 개인정보처리방침 페이지의 안내를 이용해 주세요.",
        "footer_note": "쌈지는 안드로이드 앱이에요. 인터넷 권한이 없어 사진과 패턴이 휴대폰 밖으로 나가지 않아요.",
        "breadcrumb_home": "홈",
        "all_guides": "안내 글 모두 보기",
        "read_in_other": "Read in English",
        "notfound_title": "페이지를 찾을 수 없어요",
        "notfound_text": "주소가 바뀌었거나 없는 페이지예요.",
    },
    "en": {
        "app_name": "Ssamji - My Little Pouch",
        "short_name": "Ssamji",
        "locale": "en_US",
        "nav_home": "About",
        "nav_guides": "Guides",
        "other_lang_label": "한국어",
        "cta_button": "Get Ssamji",
        "cta_notice": "Currently in Google Play closed testing — launching soon",
        "cta_mid_title": "Want your photos to stay on this phone?",
        "cta_mid_text": "Ssamji is a photo pouch with no internet permission. It opens only with your pattern, and even the person who made it cannot open it for you.",
        "cta_end_title": "Ssamji - My Little Pouch",
        "cta_end_text": "Free for up to 50 photos and videos. Lifetime is a single $20 payment — not a subscription.",
        "guides_title": "Guides",
        "guides_desc": "Calm, practical guides to keeping the photos on your phone private — from Android's built-in tools to Ssamji, compared honestly.",
        "related": "Related guides",
        "toc": "In this guide",
        "read_min": "{n} min read",
        "updated": "Updated",
        "privacy": "Privacy policy",
        "contact": "For questions, please use the contact details on the privacy policy page.",
        "footer_note": "Ssamji is an Android app. It has no internet permission, so your photos and pattern never leave your phone.",
        "breadcrumb_home": "Home",
        "all_guides": "See all guides",
        "read_in_other": "한국어로 읽기",
        "notfound_title": "Page not found",
        "notfound_text": "This page has moved or does not exist.",
    },
}


class BuildError(Exception):
    pass


# --------------------------------------------------------------------------
# 설정
# --------------------------------------------------------------------------
def load_config(path: Path = CONFIG_PATH) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    site_url = str(cfg.get("SITE_URL", "")).strip().rstrip("/")
    parsed = urlparse(site_url)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise BuildError(f"SITE_URL 이 올바르지 않아요: {site_url!r}")
    status = cfg.get("launch_status", "pre_launch")
    if status not in LAUNCH_STATES:
        raise BuildError(f"launch_status 는 {LAUNCH_STATES} 중 하나여야 해요: {status!r}")
    cfg["SITE_URL"] = site_url
    cfg["host"] = parsed.netloc
    cfg["base_path"] = parsed.path.rstrip("/")  # 예: "/ssamji" 또는 ""
    cfg["is_github_io"] = parsed.netloc.endswith(".github.io")
    cfg.setdefault("play_url", "https://play.google.com/store/apps/details?id=kr.ssamji")
    cfg.setdefault("privacy_url", "https://sites.google.com/view/ssamji-privacy")
    cfg["google_site_verification"] = str(cfg.get("google_site_verification") or "").strip()
    return cfg


# --------------------------------------------------------------------------
# 경로 도우미
# --------------------------------------------------------------------------
def abs_url(cfg: dict, page: str) -> str:
    """사이트 안 경로("" , "ko/", "ko/guides/x/") -> 절대 주소."""
    return cfg["SITE_URL"] + "/" + page


def rel(from_page: str, to: str) -> str:
    """from_page 에서 to 로 가는 상대 경로. 둘 다 SITE_URL 기준 경로."""
    from_dir = from_page if (from_page == "" or from_page.endswith("/")) else posixpath.dirname(from_page) + "/"
    frag = ""
    if "#" in to:
        to, frag = to.split("#", 1)
        frag = "#" + frag
    r = posixpath.relpath("/" + to, "/" + from_dir.rstrip("/") if from_dir else "/")
    if to == "" or to.endswith("/"):
        r = "./" if r == "." else r.rstrip("/") + "/"
    return r + frag


def out_file(out_dir: Path, page: str) -> Path:
    if page == "" or page.endswith("/"):
        return out_dir / page / "index.html"
    return out_dir / page


# --------------------------------------------------------------------------
# Front matter + 아주 작은 Markdown
# --------------------------------------------------------------------------
def parse_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        raise BuildError("front matter(--- ... ---)가 없어요")
    end = text.find("\n---", 3)
    if end < 0:
        raise BuildError("front matter 끝(---)을 찾을 수 없어요")
    meta: dict = {}
    for line in text[3:end].strip().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise BuildError(f"front matter 줄을 읽을 수 없어요: {line!r}")
        key, val = line.split(":", 1)
        key, val = key.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            meta[key] = [v.strip().strip("\"'") for v in val[1:-1].split(",") if v.strip()]
        elif val.lower() in ("true", "false"):
            meta[key] = val.lower() == "true"
        elif re.fullmatch(r"-?\d+", val):
            meta[key] = int(val)
        else:
            meta[key] = val.strip("\"'")
    body = text[end + 4:].lstrip("\n")
    return meta, body


CTA_MARKER = "<!-- cta -->"


def inline_md(text: str, page: str) -> str:
    """인라인: **굵게**, `코드`, [링크](주소). 먼저 HTML 이스케이프."""
    out = []
    pos = 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+)\)", text):
        out.append(_inline_basic(text[pos:m.start()]))
        label, href = m.group(1), m.group(2)
        if href.startswith("/"):
            out.append(f'<a href="{html.escape(rel(page, href.lstrip("/")))}">{_inline_basic(label)}</a>')
        elif href.startswith(("http://", "https://")):
            out.append(f'<a href="{html.escape(href)}" rel="noopener">{_inline_basic(label)}</a>')
        else:
            out.append(f'<a href="{html.escape(href)}">{_inline_basic(label)}</a>')
        pos = m.end()
    out.append(_inline_basic(text[pos:]))
    return "".join(out)


def _inline_basic(text: str) -> str:
    s = html.escape(text, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


def markdown_to_html(md: str, page: str) -> tuple[str, list[tuple[str, str]]]:
    """간단한 Markdown -> HTML. (html, [(h2 id, h2 제목)]) 반환.

    지원: ## / ### 제목, 문단, - 목록, 1. 목록, > 메모 상자, | 표 |, <!-- cta -->.
    """
    lines = md.splitlines()
    blocks: list[str] = []
    toc: list[tuple[str, str]] = []
    i = 0
    para: list[str] = []

    def flush_para():
        if para:
            blocks.append("<p>" + inline_md(" ".join(s.strip() for s in para), page) + "</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            flush_para(); i += 1; continue
        if stripped == CTA_MARKER:
            flush_para(); blocks.append(CTA_MARKER); i += 1; continue
        m = re.match(r"^(#{2,3})\s+(.*)$", stripped)
        if m:
            flush_para()
            level = len(m.group(1))
            title = m.group(2).strip()
            if level == 2:
                hid = f"s{len(toc) + 1}"
                toc.append((hid, title))
                blocks.append(f'<h2 id="{hid}">{inline_md(title, page)}</h2>')
            else:
                blocks.append(f"<h3>{inline_md(title, page)}</h3>")
            i += 1; continue
        if re.match(r"^[-*]\s+", stripped) or re.match(r"^\d+\.\s+", stripped):
            flush_para()
            ordered = bool(re.match(r"^\d+\.\s+", stripped))
            pat = r"^\d+\.\s+" if ordered else r"^[-*]\s+"
            items: list[str] = []
            while i < len(lines) and lines[i].strip():
                s = lines[i].strip()
                if re.match(pat, s):
                    items.append(re.sub(pat, "", s, count=1))
                elif items:  # 이어지는 줄
                    items[-1] += " " + s
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            blocks.append(f"<{tag}>" + "".join(f"<li>{inline_md(it, page)}</li>" for it in items) + f"</{tag}>")
            continue
        if stripped.startswith(">"):
            flush_para()
            quote: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            paras = [p for p in "\n".join(quote).split("\n\n") if p.strip()]
            inner = "".join("<p>" + inline_md(" ".join(p.split("\n")), page) + "</p>" for p in paras)
            blocks.append(f'<aside class="note">{inner}</aside>')
            continue
        if stripped.startswith("|"):
            flush_para()
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                head = "".join(f"<th scope=\"col\">{inline_md(c, page)}</th>" for c in rows[0])
                body = "".join("<tr>" + "".join(f"<td>{inline_md(c, page)}</td>" for c in r) + "</tr>" for r in rows[1:])
                blocks.append(f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
            continue
        para.append(line)
        i += 1
    flush_para()
    return "\n".join(blocks), toc


# --------------------------------------------------------------------------
# 템플릿
# --------------------------------------------------------------------------
def render(template: str, **values: str) -> str:
    def sub(m):
        key = m.group(1)
        if key not in values:
            raise BuildError(f"템플릿 값이 없어요: {{{{ {key} }}}}")
        return str(values[key])
    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", sub, template)


def load_template(name: str) -> str:
    return (TEMPLATE_DIR / name).read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# 콘텐츠 읽기
# --------------------------------------------------------------------------
def load_guides(content_dir: Path) -> list[dict]:
    guides = []
    for lang in LANGS:
        d = content_dir / lang
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.startswith("_"):
                continue
            meta, body = parse_front_matter(f.read_text(encoding="utf-8"))
            if meta.get("draft") is True:
                continue
            for key in ("title", "description", "slug", "date"):
                if not meta.get(key):
                    raise BuildError(f"{f}: front matter '{key}' 가 필요해요")
            if meta.get("lang", lang) != lang:
                raise BuildError(f"{f}: lang 이 폴더({lang})와 달라요")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", meta["slug"]):
                raise BuildError(f"{f}: slug 는 영문 소문자·숫자·하이픈만 써요: {meta['slug']!r}")
            meta["lang"] = lang
            meta["body"] = body
            meta["source"] = f
            meta["page"] = f"{lang}/guides/{meta['slug']}/"
            meta.setdefault("related", [])
            meta.setdefault("weight", 0)
            meta.setdefault("updated", meta["date"])
            guides.append(meta)
    seen = set()
    for g in guides:
        if g["page"] in seen:
            raise BuildError(f"slug 가 겹쳐요: {g['page']}")
        seen.add(g["page"])
    return guides


# --------------------------------------------------------------------------
# 조각 HTML
# --------------------------------------------------------------------------
def cta_html(cfg: dict, lang: str, kind: str, assets: str) -> str:
    t = UI[lang]
    title = t["cta_mid_title"] if kind == "mid" else t["cta_end_title"]
    text = t["cta_mid_text"] if kind == "mid" else t["cta_end_text"]
    notice = ""
    if cfg["launch_status"] == "pre_launch":
        notice = f'<p class="cta-notice">{html.escape(t["cta_notice"])}</p>'
    button = f'<a class="cta-button" href="{html.escape(cfg["play_url"])}" rel="noopener">{html.escape(t["cta_button"])}</a>'
    if kind == "hero":
        return f'<div class="cta cta-hero">{button}{notice}</div>'
    return (
        f'<aside class="cta cta-{kind}" aria-label="{html.escape(t["cta_button"])}">'
        f'<img class="cta-icon" src="{assets}img/icon-180.png" alt="" width="56" height="56" loading="lazy">'
        f'<div class="cta-body"><p class="cta-title">{html.escape(title)}</p>'
        f'<p class="cta-text">{html.escape(text)}</p>'
        f'{button}{notice}</div></aside>'
    )


def alternates_html(alts: list[tuple[str, str]]) -> str:
    return "\n".join(f'<link rel="alternate" hreflang="{h}" href="{html.escape(u)}">' for h, u in alts)


def guide_card(g: dict, from_page: str) -> str:
    return (
        f'<li class="card"><a href="{rel(from_page, g["page"])}">'
        f'<span class="card-title">{html.escape(g["title"])}</span>'
        f'<span class="card-desc">{html.escape(g["description"])}</span></a></li>'
    )


def reading_minutes(lang: str, body: str) -> int:
    text = re.sub(r"[#>*`|\-\[\]()]", " ", body)
    if lang == "ko":
        n = len(re.sub(r"\s", "", text)) / 500
    else:
        n = len(text.split()) / 200
    return max(1, round(n))


# --------------------------------------------------------------------------
# 페이지 조립
# --------------------------------------------------------------------------
def page_shell(cfg: dict, *, page: str, lang: str, title: str, description: str,
               content: str, alternates: list[tuple[str, str]], other_lang_page: str | None,
               jsonld: list[dict] | None = None, canonical: bool = True,
               absolute_links: bool = False, robots: str = "index,follow",
               og_type: str = "website") -> str:
    t = UI[lang]

    def link(to: str) -> str:
        return abs_url(cfg, to) if absolute_links else rel(page, to)

    assets = (cfg["SITE_URL"] + "/assets/") if absolute_links else rel(page, "assets/")
    content = content.replace("{{assets}}", assets)
    other = ""
    if other_lang_page is not None:
        other_lang = "en" if lang == "ko" else "ko"
        other = (f'<a class="lang-switch" href="{link(other_lang_page)}" hreflang="{other_lang}" '
                 f'lang="{other_lang}">{html.escape(t["other_lang_label"])}</a>')
    ld = ""
    for obj in jsonld or []:
        ld += '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    return render(
        load_template("base.html"),
        lang=lang,
        title=html.escape(title),
        description=html.escape(description),
        canonical=(f'<link rel="canonical" href="{html.escape(abs_url(cfg, page))}">' if canonical else ""),
        alternates=alternates_html(alternates),
        robots=robots,
        verification=(f'<meta name="google-site-verification" content="{html.escape(cfg["google_site_verification"])}">'
                      if cfg.get("google_site_verification") else ""),
        og_type=og_type,
        og_locale=t["locale"],
        og_url=html.escape(abs_url(cfg, page)),
        og_image=html.escape(cfg["SITE_URL"] + "/assets/img/icon-256.png"),
        site_name=html.escape(t["app_name"]),
        assets=assets,
        home=link(f"{lang}/"),
        guides=link(f"{lang}/guides/"),
        nav_home=html.escape(t["nav_home"]),
        nav_guides=html.escape(t["nav_guides"]),
        short_name=html.escape(t["short_name"]),
        lang_switch=other,
        content=content,
        privacy_url=html.escape(cfg["privacy_url"]),
        privacy=html.escape(t["privacy"]),
        contact=html.escape(t["contact"]),
        footer_note=html.escape(t["footer_note"]),
        year=str(date.today().year),
        jsonld=ld,
    )


def build_root(cfg: dict) -> str:
    alts = [("ko", abs_url(cfg, "ko/")), ("en", abs_url(cfg, "en/")), ("x-default", abs_url(cfg, ""))]
    content = render(load_template("root.html"), ko=rel("", "ko/"), en=rel("", "en/"), assets="{{assets}}")
    html_out = page_shell(cfg, page="", lang="ko", title="쌈지 - 나만의 작은 주머니 · Ssamji - My Little Pouch",
                          description="쌈지는 인터넷 권한 없이 휴대폰 안에만 사진을 담아 두는 안드로이드 앱이에요. Ssamji is an offline Android photo pouch that opens only with your pattern.",
                          content=content, alternates=alts, other_lang_page=None)
    return html_out


def build_landing(cfg: dict, lang: str, guides: list[dict]) -> str:
    page = f"{lang}/"
    other = "en" if lang == "ko" else "ko"
    t = UI[lang]
    top = sorted([g for g in guides if g["lang"] == lang], key=lambda g: (-g["weight"], g["date"]))[:3]
    cards = "".join(guide_card(g, page) for g in top)
    content = render(
        load_template(f"landing.{lang}.html"),
        assets="{{assets}}",
        cta_hero=cta_html(cfg, lang, "hero", "{{assets}}"),
        cta_end=cta_html(cfg, lang, "end", "{{assets}}"),
        guide_cards=cards,
        guides_link=rel(page, f"{lang}/guides/"),
        all_guides=html.escape(t["all_guides"]),
        privacy_url=html.escape(cfg["privacy_url"]),
    )
    alts = [("ko", abs_url(cfg, "ko/")), ("en", abs_url(cfg, "en/")), ("x-default", abs_url(cfg, ""))]
    jsonld = [{
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": t["app_name"],
        "operatingSystem": "Android",
        "applicationCategory": "PhotographyApplication",
        "url": abs_url(cfg, page),
        "installUrl": cfg["play_url"],
        "inLanguage": lang,
        "image": cfg["SITE_URL"] + "/assets/img/icon-256.png",
    }]
    title = ("쌈지 - 나만의 작은 주머니 | 인터넷 없이 휴대폰 안에만 두는 사진 주머니" if lang == "ko"
             else "Ssamji - My Little Pouch | An offline photo pouch for Android")
    desc = ("쌈지는 패턴으로만 열리는 안드로이드 사진 주머니예요. 인터넷 권한이 없어 사진과 패턴이 휴대폰 밖으로 나가지 않고, 만든 사람도 대신 열 수 없어요. 평생 회원 20,000원, 한 번만 결제."
            if lang == "ko" else
            "Ssamji is an Android photo pouch that opens only with your pattern. No internet permission, no account — even the person who made it cannot open it. Lifetime is a single $20 payment.")
    return page_shell(cfg, page=page, lang=lang, title=title, description=desc, content=content,
                      alternates=alts, other_lang_page=f"{other}/", jsonld=jsonld)


def build_guides_index(cfg: dict, lang: str, guides: list[dict]) -> str:
    page = f"{lang}/guides/"
    other = "en" if lang == "ko" else "ko"
    t = UI[lang]
    mine = sorted([g for g in guides if g["lang"] == lang], key=lambda g: (g["date"], g["weight"]), reverse=True)
    cards = "".join(guide_card(g, page) for g in mine)
    content = (
        f'<nav class="crumbs"><a href="{rel(page, f"{lang}/")}">{html.escape(t["breadcrumb_home"])}</a> › '
        f'<span>{html.escape(t["guides_title"])}</span></nav>'
        f'<header class="page-head"><h1>{html.escape(t["guides_title"])}</h1>'
        f'<p class="lead">{html.escape(t["guides_desc"])}</p></header>'
        f'<ul class="cards">{cards}</ul>'
        + cta_html(cfg, lang, "end", "{{assets}}")
    )
    alts = [("ko", abs_url(cfg, "ko/guides/")), ("en", abs_url(cfg, "en/guides/")), ("x-default", abs_url(cfg, ""))]
    title = "안내 글 | 쌈지 - 나만의 작은 주머니" if lang == "ko" else "Guides | Ssamji - My Little Pouch"
    return page_shell(cfg, page=page, lang=lang, title=title, description=t["guides_desc"], content=content,
                      alternates=alts, other_lang_page=f"{other}/guides/")


def guide_alternates(cfg: dict, g: dict, by_key: dict) -> tuple[list[tuple[str, str]], str]:
    """(hreflang 목록, 다른 언어 링크 대상) — 짝 글이 없으면 다른 언어 목록 페이지로."""
    other = "en" if g["lang"] == "ko" else "ko"
    alt = by_key.get((other, g.get("alt", "")))
    if alt and alt.get("alt") == g["slug"]:
        ko_g = g if g["lang"] == "ko" else alt
        en_g = alt if g["lang"] == "ko" else g
        alts = [("ko", abs_url(cfg, ko_g["page"])), ("en", abs_url(cfg, en_g["page"])),
                ("x-default", abs_url(cfg, en_g["page"]))]
        return alts, alt["page"]
    alts = [(g["lang"], abs_url(cfg, g["page"])), ("x-default", abs_url(cfg, g["page"]))]
    return alts, f"{other}/guides/"


def build_guide(cfg: dict, g: dict, guides: list[dict], by_key: dict) -> str:
    lang, page = g["lang"], g["page"]
    t = UI[lang]
    body_html, toc = markdown_to_html(g["body"], page)
    mid = cta_html(cfg, lang, "mid", "{{assets}}")
    if CTA_MARKER in body_html:
        body_html = body_html.replace(CTA_MARKER, mid, 1).replace(CTA_MARKER, "")
    else:  # 표시가 없으면 가운데쯤 h2 앞에 넣는다
        parts = body_html.split('<h2 id="')
        if len(parts) > 2:
            k = (len(parts) + 1) // 2
            body_html = '<h2 id="'.join(parts[:k]) + mid + '<h2 id="' + '<h2 id="'.join(parts[k:])
        else:
            body_html += mid
    toc_html = ""
    if len(toc) >= 3:
        toc_html = (f'<nav class="toc" aria-label="{html.escape(t["toc"])}"><p class="toc-title">{html.escape(t["toc"])}</p><ol>'
                    + "".join(f'<li><a href="#{hid}">{inline_md(title, page)}</a></li>' for hid, title in toc)
                    + "</ol></nav>")
    related = []
    for slug in g["related"]:
        r = by_key.get((lang, slug))
        if r and r is not g and r not in related:
            related.append(r)
    for r in sorted([x for x in guides if x["lang"] == lang], key=lambda x: -x["weight"]):
        if len(related) >= 3:
            break
        if r is not g and r not in related:
            related.append(r)
    related_html = ""
    if related:
        related_html = (f'<section class="related"><h2>{html.escape(t["related"])}</h2><ul class="cards">'
                        + "".join(guide_card(r, page) for r in related[:3]) + "</ul></section>")
    alts, other_page = guide_alternates(cfg, g, by_key)
    meta_line = f'<time datetime="{g["date"]}">{g["date"]}</time> · {t["read_min"].format(n=reading_minutes(lang, g["body"]))}'
    if g["updated"] != g["date"]:
        meta_line += f' · {t["updated"]} <time datetime="{g["updated"]}">{g["updated"]}</time>'
    content = render(
        load_template("guide.html"),
        crumbs=(f'<a href="{rel(page, f"{lang}/")}">{html.escape(t["breadcrumb_home"])}</a> › '
                f'<a href="{rel(page, f"{lang}/guides/")}">{html.escape(t["guides_title"])}</a>'),
        title=html.escape(g["title"]),
        lead=html.escape(g["description"]),
        meta=meta_line,
        toc=toc_html,
        body=body_html,
        cta_end=cta_html(cfg, lang, "end", "{{assets}}"),
        related=related_html,
    )
    jsonld = [{
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": g["title"],
        "description": g["description"],
        "inLanguage": lang,
        "datePublished": g["date"],
        "dateModified": g["updated"],
        "mainEntityOfPage": abs_url(cfg, page),
        "image": cfg["SITE_URL"] + "/assets/img/icon-256.png",
        "publisher": {"@type": "Organization", "name": t["app_name"]},
    }, {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": t["breadcrumb_home"], "item": abs_url(cfg, f"{lang}/")},
            {"@type": "ListItem", "position": 2, "name": t["guides_title"], "item": abs_url(cfg, f"{lang}/guides/")},
            {"@type": "ListItem", "position": 3, "name": g["title"], "item": abs_url(cfg, page)},
        ],
    }]
    suffix = " | 쌈지" if lang == "ko" else " | Ssamji"
    return page_shell(cfg, page=page, lang=lang, title=g["title"] + suffix, description=g["description"],
                      content=content, alternates=alts, other_lang_page=other_page, jsonld=jsonld,
                      og_type="article")


def build_404(cfg: dict) -> str:
    ko, en = UI["ko"], UI["en"]
    content = (
        '<section class="notfound">'
        f'<h1>{ko["notfound_title"]}</h1><p>{ko["notfound_text"]}</p>'
        f'<p lang="en">{en["notfound_title"]} — {en["notfound_text"]}</p>'
        f'<p class="lang-buttons"><a class="btn" href="{abs_url(cfg, "ko/")}">한국어 홈</a> '
        f'<a class="btn" href="{abs_url(cfg, "en/")}" lang="en">English home</a></p></section>'
    )
    # GitHub Pages 는 어느 깊이에서든 404.html 을 보여 주므로 이 페이지만 절대 주소를 쓴다.
    return page_shell(cfg, page="404.html", lang="ko", title="404 | 쌈지 · Ssamji", description=ko["notfound_text"],
                      content=content, alternates=[], other_lang_page=None, canonical=False,
                      absolute_links=True, robots="noindex")


# --------------------------------------------------------------------------
# sitemap / robots / CNAME
# --------------------------------------------------------------------------
def build_sitemap(cfg: dict, entries: list[dict]) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for e in entries:
        out.append("  <url>")
        out.append(f"    <loc>{html.escape(abs_url(cfg, e['page']))}</loc>")
        if e.get("lastmod"):
            out.append(f"    <lastmod>{e['lastmod']}</lastmod>")
        for h, u in e.get("alternates", []):
            out.append(f'    <xhtml:link rel="alternate" hreflang="{h}" href="{html.escape(u)}"/>')
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def build_robots(cfg: dict) -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {cfg['SITE_URL']}/sitemap.xml\n"


# --------------------------------------------------------------------------
# 빌드
# --------------------------------------------------------------------------
def safe_clean(out_dir: Path) -> None:
    out_dir = out_dir.resolve()
    if out_dir.name in FORBIDDEN_OUT_NAMES:
        raise BuildError(f"출력 폴더 이름으로 {out_dir.name!r} 는 쓰지 않아요")
    if out_dir == ROOT or out_dir in ROOT.parents or out_dir == SRC or SRC.is_relative_to(out_dir):
        raise BuildError(f"이 폴더는 지울 수 없어요: {out_dir}")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)


def build(content_dir: Path = CONTENT_DIR, out_dir: Path = OUT_DIR, cfg: dict | None = None,
          quiet: bool = False) -> dict:
    cfg = cfg or load_config()
    guides = load_guides(content_dir)
    by_key = {(g["lang"], g["slug"]): g for g in guides}
    for g in guides:
        for slug in g["related"]:
            if (g["lang"], slug) not in by_key:
                raise BuildError(f"{g['source']}: related 의 '{slug}' 글이 없어요")

    safe_clean(out_dir)
    shutil.copytree(ASSET_DIR, out_dir / "assets")
    pages: dict[str, str] = {}
    entries: list[dict] = []
    today = date.today().isoformat()
    newest = {lang: max([g["updated"] for g in guides if g["lang"] == lang] or [today]) for lang in LANGS}

    pages[""] = build_root(cfg)
    entries.append({"page": "", "lastmod": max(newest.values()),
                    "alternates": [("ko", abs_url(cfg, "ko/")), ("en", abs_url(cfg, "en/")), ("x-default", abs_url(cfg, ""))]})
    for lang in LANGS:
        pages[f"{lang}/"] = build_landing(cfg, lang, guides)
        pages[f"{lang}/guides/"] = build_guides_index(cfg, lang, guides)
        for p in (f"{lang}/", f"{lang}/guides/"):
            sub = p[3:]
            entries.append({"page": p, "lastmod": newest[lang],
                            "alternates": [("ko", abs_url(cfg, "ko/" + sub)), ("en", abs_url(cfg, "en/" + sub)),
                                           ("x-default", abs_url(cfg, ""))]})
    for g in guides:
        pages[g["page"]] = build_guide(cfg, g, guides, by_key)
        entries.append({"page": g["page"], "lastmod": g["updated"], "alternates": guide_alternates(cfg, g, by_key)[0]})
    pages["404.html"] = build_404(cfg)

    for page, text in pages.items():
        f = out_file(out_dir, page)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    (out_dir / "sitemap.xml").write_text(build_sitemap(cfg, entries), encoding="utf-8")
    (out_dir / "robots.txt").write_text(build_robots(cfg), encoding="utf-8")
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")
    cname = None
    if not cfg["is_github_io"]:
        if cfg["base_path"]:
            raise BuildError("사용자 도메인은 경로 없이 써 주세요 (예: https://ssamji.app)")
        cname = cfg["host"]
        (out_dir / "CNAME").write_text(cname + "\n", encoding="utf-8")

    summary = {"pages": len(pages), "guides": len(guides), "site_url": cfg["SITE_URL"],
               "launch_status": cfg["launch_status"], "cname": cname, "out": str(out_dir)}
    if not quiet:
        print(f"빌드 완료: {out_dir}")
        print(f"  SITE_URL      : {cfg['SITE_URL']}")
        print(f"  launch_status : {cfg['launch_status']}")
        print(f"  페이지 {len(pages)}개 (안내 글 {len(guides)}편: "
              + ", ".join(f"{l} {sum(1 for g in guides if g['lang'] == l)}" for l in LANGS) + ")")
        print(f"  sitemap.xml, robots.txt, .nojekyll" + (f", CNAME ({cname})" if cname else " (github.io: CNAME 없음)"))
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="쌈지 정적 사이트 빌드 (src/ -> docs/)")
    ap.add_argument("--content", type=Path, default=CONTENT_DIR, help="글 원본 폴더 (기본 src/content)")
    ap.add_argument("--out", type=Path, default=OUT_DIR, help="출력 폴더 (기본 docs)")
    args = ap.parse_args(argv)
    try:
        build(args.content, args.out)
    except BuildError as e:
        print(f"빌드 오류: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
