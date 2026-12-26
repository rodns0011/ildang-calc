#!/usr/bin/env python3
"""일당계산소 — 정적 사이트 검사.

- HTML 태그 짝, 중복 id, 내부 링크 대상 존재
- JSON-LD 파싱
- 메타태그 길이
- 본문 텍스트 분량(애드센스 '가치 있는 콘텐츠' 기준 1,500자 이상)
- 외부 의존(스크립트/폰트 CDN) 여부
실행: python3 sites/niche-calc-01/test/test_site.py
"""
import html as html_mod
import json
import pathlib
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

BASE = pathlib.Path(__file__).resolve().parent.parent
# GitHub Pages 같은 하위 경로 배포 주소에서도 검사가 통과하도록 접두 경로를 인정한다.
SITE_PATHS = ("", "/ildang-calc")
PAGES = ["index.html", "toejik.html", "toejikgeum.html", "insurance.html", "about.html", "privacy.html", "contact.html", "404.html"]

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
        "source", "track", "wbr"}

problems = []


def fail(msg):
    problems.append(msg)
    print("  FAIL ", msg)


class Checker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.ids = []
        self.links = []
        self.text_parts = []
        self.skip_depth = 0
        self.ld_json = []
        self.in_script = None
        self.script_buf = []
        self.metas = {}
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
        if tag == "meta":
            if a.get("name"):
                self.metas[a["name"]] = a.get("content", "")
            if a.get("property"):
                self.metas[a["property"]] = a.get("content", "")
        if tag == "title":
            self.in_title = True
        if tag in ("script", "style"):
            self.skip_depth += 1
            if tag == "script" and a.get("type") == "application/ld+json":
                self.in_script = "ld"
                self.script_buf = []
            else:
                self.in_script = "js" if tag == "script" else "css"
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            if self.skip_depth:
                self.skip_depth -= 1
            if self.in_script == "ld":
                self.ld_json.append("".join(self.script_buf))
            self.in_script = None
            self.script_buf = []
        if tag == "title":
            self.in_title = False
        if tag in VOID:
            return
        if not self.stack:
            fail(f"닫는 태그 </{tag}> 짝이 없음")
            return
        if self.stack[-1] != tag:
            # HTML은 암묵적 닫힘을 허용하지만 여기서는 느슨하게 확인
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()
            else:
                fail(f"예상치 못한 닫는 태그 </{tag}>")
        else:
            self.stack.pop()

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.in_script == "ld":
            self.script_buf.append(data)
            return
        if self.skip_depth:
            return
        self.text_parts.append(data)


def visible_text(html):
    c = Checker()
    c.feed(html)
    text = " ".join("".join(c.text_parts).split())
    return text


def main():
    print("== 파일 구성 ==")
    required = ["index.html", "toejik.html", "toejikgeum.html", "insurance.html", "about.html", "privacy.html", "contact.html",
                "sitemap.xml", "robots.txt", "DEPLOY.md", "assets/style.css",
                "assets/calc.js", "assets/app.js",
                "assets/og-index.png", "assets/og-insurance.png",
                "assets/og-toejik.png", "assets/og-severance.png", "assets/og-default.png"]
    for name in required:
        p = BASE / name
        if p.exists() and p.stat().st_size > 0:
            print(f"  PASS  {name} ({p.stat().st_size:,} bytes)")
        elif name == "DEPLOY.md":
            # 배포용 복사본에는 운영 안내(DEPLOY.md)를 넣지 않는다.
            print("  SKIP  DEPLOY.md (배포본에는 포함하지 않음)")
        else:
            fail(f"{name} 없음 또는 빈 파일")

    print("== HTML 구조·링크·JSON-LD ==")
    files = sorted([p.name for p in BASE.glob("*.html")])
    for name in files:
        html = (BASE / name).read_text(encoding="utf-8")
        c = Checker()
        try:
            c.feed(html)
            c.close()
        except Exception as e:  # noqa: BLE001
            fail(f"{name}: 파싱 오류 {e}")
            continue
        if c.stack:
            fail(f"{name}: 닫히지 않은 태그 {c.stack[:5]}")
        dupes = {i for i in c.ids if c.ids.count(i) > 1}
        if dupes:
            fail(f"{name}: 중복 id {sorted(dupes)}")
        for href in c.links:
            if href.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            path = href.split("#")[0]
            for prefix in SITE_PATHS:
                if prefix and path.startswith(prefix + "/"):
                    path = path[len(prefix) + 1:]
                    break
            target = (BASE / path.lstrip("/"))
            if not target.exists():
                fail(f"{name}: 링크 깨짐 → {href}")
        for block in c.ld_json:
            try:
                json.loads(block)
            except Exception as e:  # noqa: BLE001
                fail(f"{name}: JSON-LD 파싱 실패 {e}")
        if c.ld_json:
            types = [json.loads(b).get("@type") for b in c.ld_json]
            print(f"  PASS  {name} — 태그 균형, 링크 {len(c.links)}개, 구조화 데이터 {types}")
        else:
            print(f"  PASS  {name} — 태그 균형, 링크 {len(c.links)}개")

    print("== 메타태그 ==")
    for name in ["index.html", "toejik.html", "toejikgeum.html", "insurance.html", "about.html", "privacy.html", "contact.html"]:
        html = (BASE / name).read_text(encoding="utf-8")
        c = Checker()
        c.feed(html)
        title = " ".join(c.title.split())
        desc = c.metas.get("description", "")
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        ok = True
        if not (10 <= len(title) <= 80):
            fail(f"{name}: title 길이 {len(title)}자 — {title}")
            ok = False
        if not (50 <= len(desc) <= 200):
            fail(f"{name}: description 길이 {len(desc)}자")
            ok = False
        if not canonical:
            fail(f"{name}: canonical 없음")
            ok = False
        if "og:title" not in c.metas or "og:description" not in c.metas:
            fail(f"{name}: Open Graph 태그 누락")
            ok = False
        if ok:
            print(f"  PASS  {name} — title {len(title)}자, description {len(desc)}자, canonical·OG 확인")

    print("== 공유 미리보기(og:image) ==")
    cards = {
        "index.html": "assets/og-index.png",
        "insurance.html": "assets/og-insurance.png",
        "toejik.html": "assets/og-toejik.png",
        "toejikgeum.html": "assets/og-severance.png",
        "about.html": "assets/og-default.png",
        "contact.html": "assets/og-default.png",
        "privacy.html": "assets/og-default.png",
    }
    for name, card in cards.items():
        html = (BASE / name).read_text(encoding="utf-8")
        c = Checker()
        c.feed(html)
        img = c.metas.get("og:image", "")
        tw_card = c.metas.get("twitter:card", "")
        tw_img = c.metas.get("twitter:image", "")
        ok = True
        if not img:
            fail(f"{name}: og:image 없음")
            ok = False
        elif not img.startswith("https://") or not img.endswith(card):
            fail(f"{name}: og:image 주소가 맞지 않음 → {img}")
            ok = False
        if tw_card != "summary_large_image":
            fail(f"{name}: twitter:card 가 summary_large_image 가 아님 → {tw_card}")
            ok = False
        if tw_img != img:
            fail(f"{name}: twitter:image 와 og:image 불일치")
            ok = False
        if c.metas.get("og:image:width") != "1200" or c.metas.get("og:image:height") != "630":
            fail(f"{name}: og:image 크기 메타 누락")
            ok = False
        if not c.metas.get("og:image:alt"):
            fail(f"{name}: og:image:alt 누락")
            ok = False
        if ok:
            print(f"  PASS  {name} — {card} (1200×630, summary_large_image)")

    for card in sorted(set(cards.values())):
        path = BASE / card
        if not path.exists() or path.stat().st_size < 10240:
            fail(f"{card} 없음 또는 너무 작음")
            continue
        head = path.read_bytes()[:26]
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            fail(f"{card}: PNG 파일이 아님")
            continue
        w = int.from_bytes(head[16:20], "big")
        h = int.from_bytes(head[20:24], "big")
        if (w, h) != (1200, 630):
            fail(f"{card}: 크기 {w}×{h} (1200×630 이어야 함)")
        else:
            print(f"  PASS  {card} — {w}×{h}, {path.stat().st_size:,} bytes")

    print("== 결과 공유 UI ==")
    share_pages = {
        "index.html": ("share-result", "copy-result"),
        "toejik.html": ("t-share-result", "t-copy-result"),
        "toejikgeum.html": ("s-share-result", "s-copy-result"),
        "insurance.html": ("i-share-result", "i-copy-result"),
    }
    for share_name, (share_id, copy_id) in share_pages.items():
        share_html = (BASE / share_name).read_text(encoding="utf-8")
        if f'id="{share_id}"' not in share_html:
            fail(f"{share_name}: 결과 공유 버튼 없음")
        elif f'id="{copy_id}"' not in share_html:
            fail(f"{share_name}: 결과 복사 버튼 없음")
        else:
            print(f"  PASS  {share_name} — 결과 복사·공유 버튼")

    print("== FAQ 화면·구조화 데이터 정합성 ==")

    def _strip(x):
        x = re.sub(r"<br\s*/?>", " ", x)
        x = re.sub(r"</p>\s*<p[^>]*>", " ", x)
        x = re.sub(r"<[^>]+>", "", x)
        return " ".join(html_mod.unescape(x).split())

    for name in ["index.html", "toejik.html", "toejikgeum.html", "insurance.html"]:
        faq_html = (BASE / name).read_text(encoding="utf-8")
        c2 = Checker()
        c2.feed(faq_html)
        faq_blocks = [json.loads(b) for b in c2.ld_json if json.loads(b).get("@type") == "FAQPage"]
        if not faq_blocks:
            fail(f"{name}: FAQPage JSON-LD 없음")
            continue
        blk = re.search(r'<div class="faq">(.*?)(?:<!--.*?-->\s*)?<h2 id="sources">', faq_html, re.S)
        vis_html = blk.group(1) if blk else ""
        pairs = re.findall(r"<details[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>", vis_html, re.S)
        summaries = [_strip(q) for q, _ in pairs]
        answers = [_strip(a) for _, a in pairs]
        ld_q = [" ".join(q["name"].split()) for q in faq_blocks[0]["mainEntity"]]
        ld_a = [" ".join(q["acceptedAnswer"]["text"].split()) for q in faq_blocks[0]["mainEntity"]]
        if not summaries:
            fail(f"{name}: 화면 FAQ(div.faq) 없음")
        elif ld_q != summaries:
            fail(f"{name}: FAQ 질문 불일치 — JSON-LD {len(ld_q)}개 / 화면 {len(summaries)}개")
            for i, (a, b) in enumerate(zip(summaries, ld_q)):
                if a != b:
                    fail(f"   질문 {i}: 화면 '{a}' != JSON-LD '{b}'")
        elif ld_a != answers:
            fail(f"{name}: FAQ 답변 불일치 — JSON-LD / 화면")
            for i, (a, b) in enumerate(zip(answers, ld_a)):
                if a != b:
                    fail(f"   답변 {i}: 화면 '{a[:70]}...' != JSON-LD '{b[:70]}...'")
        else:
            print(f"  PASS  {name} — FAQ {len(ld_q)}문항 질문·답변 일치")

    print("== 본문 분량 ==")
    for name in ["index.html", "toejik.html", "toejikgeum.html", "insurance.html", "about.html", "privacy.html", "contact.html"]:
        html = (BASE / name).read_text(encoding="utf-8")
        # 헤더·푸터 공통 문구를 빼고 본문만 대략 측정
        body = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
        text = visible_text(body.group(1)) if body else ""
        n = len(text)
        label = "OK" if n >= 1500 else "짧음"
        print(f"  {'PASS' if n >= 1500 else 'INFO'}  {name} 본문 {n:,}자 ({label})")
        if name in ("index.html", "toejik.html", "toejikgeum.html", "insurance.html") and n < 1500:
            fail(f"{name}: 본문 1,500자 미만 ({n}자)")

    print("== 외부 의존 ==")
    # 애드센스 게시자 스크립트는 사이트 운영에 필요한 정식 승인 스크립트라 허용하고,
    # 그 밖의 외부 스크립트·폰트 CDN은 계속 금지한다(오프라인 동작·개인정보 보호).
    ALLOWED_EXTERNAL = ("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js",)
    for name in files:
        html = (BASE / name).read_text(encoding="utf-8")
        externals = re.findall(r'<script[^>]+src="(https?://[^"]+)"', html)
        externals += re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="(https?://[^"]+)"', html)
        externals = [u for u in externals if not u.startswith(ALLOWED_EXTERNAL)]
        if externals:
            fail(f"{name}: 외부 리소스 참조 {externals}")
    print("  PASS  외부 스크립트·폰트 참조 없음(애드센스 스크립트 제외, 자체 파일만 사용)")

    print("== 허브 연결·유료 서비스 안내 ==")
    for name in PAGES[:-1]:  # 404.html 제외
        html = (BASE / name).read_text(encoding="utf-8")
        if 'href="https://rodns0011.github.io/"' not in html:
            fail(f"{name}: 허브(루트) 링크 없음")
        if 'https://kmong.com/gig/907014' not in html:
            fail(f"{name}: 검산 대행(#907014) 링크 없음")
    print("  PASS  7개 페이지 — 허브 링크·검산 대행 링크 확인")
    idx = (BASE / "index.html").read_text(encoding="utf-8")
    if 'class="link-card" href="https://kmong.com/gig/907014"' not in idx:
        fail("index.html: 검산 대행 카드 없음")
    else:
        print("  PASS  index.html — 검산 대행 카드")
    for name in ("index.html", "insurance.html", "toejik.html", "toejikgeum.html"):
        html = (BASE / name).read_text(encoding="utf-8")
        m = re.search(r'"position": 1, "name": "일당계산소", "item": "([^"]+)"', html)
        if not m or m.group(1) != "https://rodns0011.github.io/":
            fail(f"{name}: BreadcrumbList 1단계가 허브 루트가 아님 ({m.group(1) if m else '없음'})")
    print("  PASS  BreadcrumbList 1단계 = 허브 루트")

    print("== 배포 파일 ==")
    sitemap = (BASE / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>([^<]+)</loc>", sitemap)
    for loc in locs:
        path = urlsplit(loc).path or "/"
        for prefix in SITE_PATHS:
            if prefix and (path == prefix or path.startswith(prefix + "/")):
                path = "/" + path[len(prefix) + 1:]
                break
        slug = "index.html" if path == "/" else path.lstrip("/")
        if not (BASE / slug).exists():
            fail(f"sitemap URL 대상 없음: {loc}")
    print(f"  PASS  sitemap {len(locs)}개 URL 확인")
    lastmods = re.findall(r"<lastmod>([^<]+)</lastmod>", sitemap)
    stale = [d for d in lastmods if d < "2026-12-11"]
    if stale:
        fail(f"sitemap lastmod 가 오래됨: {sorted(set(stale))}")
    else:
        print(f"  PASS  sitemap lastmod {len(lastmods)}개 모두 2026-12-11 이후")
    robots = (BASE / "robots.txt").read_text(encoding="utf-8")
    if "Sitemap:" not in robots:
        fail("robots.txt 에 Sitemap 줄 없음")
    else:
        print("  PASS  robots.txt Sitemap 선언")

    print()
    if problems:
        print(f"문제 {len(problems)}건")
        return 1
    print("전체 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
