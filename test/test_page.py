#!/usr/bin/env python3
"""일당계산소 — 실제 브라우저 동작 확인 (Playwright).

로컬 서버로 사이트를 띄워 모바일 화면(390×844)에서
 - 콘솔 오류·가로 스크롤 없음
 - 공유 링크(?w=..)로 열면 입력값이 복원되는지
 - 결과 공유 버튼이 안내 문구를 남기는지(클립보드 대체 경로)
 - 공유 미리보기 이미지가 실제로 200으로 응답하는지
를 확인합니다.

실행(이 환경):
  python3 sites/niche-calc-01/test/test_page.py
"""
import functools
import http.server
import pathlib
import socket
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
failures = []


def check(name, cond, detail=""):
    if cond:
        print(f"  PASS  {name}")
    else:
        failures.append(f"{name} :: {detail}")
        print(f"  FAIL  {name} :: {detail}")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main():
    port = free_port()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(BASE))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    root = f"http://127.0.0.1:{port}"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        print("== 모바일 화면 ==")
        page.goto(f"{root}/index.html", wait_until="load")
        check("제목", page.title().startswith("일용직 실수령액 계산기"), page.title())
        brand_box = page.evaluate("document.querySelector('.brand').getBoundingClientRect().toJSON()")
        check("브랜드 한 줄 표시", brand_box["height"] <= 40, brand_box)
        check("브랜드 글자 세로로 깨지지 않음",
              page.evaluate("document.querySelector('.brand span').getBoundingClientRect().width") >= 55,
              page.evaluate("document.querySelector('.brand span').getBoundingClientRect().width"))
        check("상단 메뉴 노출", page.locator(".site-nav a").first.is_visible())
        nav_box = page.evaluate("document.querySelector('.site-nav a').getBoundingClientRect().toJSON()")
        brand_right = page.evaluate("document.querySelector('.brand').getBoundingClientRect().right")
        check("메뉴가 브랜드와 겹치지 않음", nav_box["left"] >= 0 and nav_box["width"] >= 40, [nav_box, brand_right])
        header_h = page.evaluate("document.querySelector('.site-header').getBoundingClientRect().height")
        check("헤더 높이 100px 이하", header_h <= 100, header_h)
        check("가로 스크롤 없음",
              page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
              page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
        check("공유 버튼 보임", page.locator("#share-result").is_visible())
        check("공유 버튼 터치 높이 44px 이상",
              page.evaluate("document.getElementById('share-result').getBoundingClientRect().height") >= 44)
        check("결과 카드 렌더", page.locator("#result-net").inner_text().endswith("원"),
              page.locator("#result-net").inner_text())

        print("== 결과 공유 (클립보드 대체 경로) ==")
        page.fill("#day-wage", "250000")
        page.fill("#days", "10")
        page.check("#check-pension")
        page.uncheck("#check-employ")
        page.click("input[name='pay-mode'][value='lump']", force=True)
        page.click("#share-result")
        page.wait_for_timeout(300)
        status = page.locator("#share-status").inner_text()
        check("공유 안내 문구", ("복사" in status) or ("공유" in status), status)
        check("주소창에 결과 파라미터", "w=250000" in page.url, page.url)
        check("결과 계산값", page.locator("#result-net").inner_text() == "2,249,866원",
              page.locator("#result-net").inner_text())
        page.screenshot(path="browser/ildang-share-2026-12-10.png", full_page=False)

        print("== 공유 링크로 다시 열기 ==")
        page2 = browser.new_page(viewport={"width": 390, "height": 844})
        page2.goto(page.url, wait_until="load")
        check("링크 복원 — 일당", page2.input_value("#day-wage") == "250000", page2.input_value("#day-wage"))
        check("링크 복원 — 일수", page2.input_value("#days") == "10", page2.input_value("#days"))
        check("링크 복원 — 국민연금 체크", page2.is_checked("#check-pension"))
        check("링크 복원 — 고용보험 해제", not page2.is_checked("#check-employ"))
        check("링크 복원 — 결과 동일", page2.locator("#result-net").inner_text() == "2,249,866원",
              page2.locator("#result-net").inner_text())

        print("== 공유 카드 ==")
        r = page.request.get(f"{root}/assets/og-index.png")
        check("og-image 응답 200", r.status == 200, r.status)
        check("og-image content-type", r.headers.get("content-type", "").startswith("image/png"),
              r.headers.get("content-type"))
        meta = page.evaluate("document.querySelector('meta[property=\"og:image\"]').content")
        check("og:image 절대 주소", meta.startswith("https://") and meta.endswith("/assets/og-index.png"), meta)

        print("== 계산 과정 보기 ==")
        page.goto(f"{root}/index.html", wait_until="load")
        page.fill("#day-wage", "200000")
        page.fill("#days", "5")
        page.click("input[name='pay-mode'][value='lump']", force=True)
        page.wait_for_timeout(200)
        steps_closed = page.evaluate("document.querySelector('.calc-steps').open")
        check("계산 과정은 기본 접힘", steps_closed is False, steps_closed)
        page.click(".calc-steps > summary")
        page.wait_for_timeout(150)
        step_count = page.locator("#calc-steps-list li").count()
        check("계산 과정 펼치면 단계 표시", step_count == 7, step_count)
        first_step = page.locator("#calc-steps-list li").first.inner_text()
        check("계산 과정 첫 단계 문구", "1,000,000원" in first_step, first_step)
        check("가로 스크롤 없음(계산 과정 펼친 뒤)",
              page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
              page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))

        print("== 퇴직금 계산기 (모바일) ==")
        page3 = browser.new_page(viewport={"width": 390, "height": 844})
        errs3 = []
        page3.on("console", lambda m: errs3.append(m.text) if m.type == "error" else None)
        page3.on("pageerror", lambda e: errs3.append(str(e)))
        page3.goto(f"{root}/toejikgeum.html", wait_until="load")
        check("퇴직금 페이지 제목", page3.title().startswith("일용직 퇴직금 계산기"), page3.title())
        check("퇴직금 기본값 결과", page3.locator("#sev-amount").inner_text() == "6,575,342원",
              page3.locator("#sev-amount").inner_text())
        check("적용 임금 표시", page3.locator("#sev-applied").inner_text() == "200,000원",
              page3.locator("#sev-applied").inner_text())
        check("지급 대상 안내", "지급 대상" in page3.locator("#sev-status").inner_text(),
              page3.locator("#sev-status").inner_text())
        page3.fill("#sev-service", "300")
        page3.wait_for_timeout(200)
        check("1년 미만이면 0원", page3.locator("#sev-amount").inner_text() == "0원",
              page3.locator("#sev-amount").inner_text())
        page3.fill("#sev-service", "365")
        page3.fill("#sev-wage", "150000")
        page3.wait_for_timeout(200)
        check("15만원 1년 → 4,500,000원", page3.locator("#sev-amount").inner_text() == "4,500,000원",
              page3.locator("#sev-amount").inner_text())
        check("퇴직금 페이지 가로 스크롤 없음",
              page3.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
              page3.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))
        check("퇴직금 페이지 콘솔 오류 없음", not errs3, errs3[:3])
        r2 = page3.request.get(f"{root}/assets/og-severance.png")
        check("퇴직금 공유 카드 200", r2.status == 200, r2.status)
        page3.screenshot(path="browser/ildang-severance-2026-12-11.png", full_page=False)

        print("== 콘솔 ==")
        check("콘솔 오류 없음", not errors, errors[:3])

        browser.close()

    httpd.shutdown()
    print()
    if failures:
        print(f"실패 {len(failures)}건")
        for f in failures:
            print(" -", f)
        return 1
    print("전체 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
