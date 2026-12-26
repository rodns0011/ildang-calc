#!/usr/bin/env python3
"""일당계산소 — 화면(DOM) 연결 동작 검증.

브라우저 없이 QuickJS에서 가짜 document 를 만들어 app.js 의 렌더 함수가
실제 HTML 요소 id 에 값을 쓰는지 확인합니다. 시나리오는 JS 한 조각에서 실행해
결과를 JSON으로 돌려받아 검사합니다(엔진 스코프 차이를 피하기 위해).
실행: python3 sites/niche-calc-01/test/test_dom.py
"""
import json
import pathlib
import re
import sys

import quickjs

BASE = pathlib.Path(__file__).resolve().parent.parent
calc_js = (BASE / "assets" / "calc.js").read_text(encoding="utf-8")
app_js = (BASE / "assets" / "app.js").read_text(encoding="utf-8")
index_html = (BASE / "index.html").read_text(encoding="utf-8")
toejik_html = (BASE / "toejik.html").read_text(encoding="utf-8")
toejikgeum_html = (BASE / "toejikgeum.html").read_text(encoding="utf-8")
insurance_html = (BASE / "insurance.html").read_text(encoding="utf-8")

STUB = r"""
(function () {
  var RADIOS = { 'pay-mode': 'daily', 'income-type': 'employee' };
  function El(id) {
    this.id = id;
    this.value = '';
    this.checked = false;
    this.disabled = false;
    this.type = 'text';
    this.textContent = '';
    this.className = '';
    this.colSpan = 1;
    this.style = {};
    this.children = [];
    this.handlers = {};
    this.tBodies = [];
    var dummy = { className: '', classList: { add: function(){}, remove: function(){} } };
    this.parentNode = dummy;
    this.classList = {
      _set: {},
      add: function (c) { this._set[c] = true; },
      remove: function (c) { delete this._set[c]; },
      contains: function (c) { return !!this._set[c]; }
    };
  }
  El.prototype.addEventListener = function (t, fn) {
    if (!this.handlers[t]) this.handlers[t] = [];
    this.handlers[t].push(fn);
  };
  El.prototype.appendChild = function (c) {
    this.children.push(c);
    if (c.tagName === 'tbody') { this.tBodies = [c]; }
    return c;
  };
  Object.defineProperty(El.prototype, 'innerHTML', {
    get: function () { return ''; },
    set: function (v) { if (v === '') { this.children = []; } }
  });
  Object.defineProperty(El.prototype, 'firstChild', {
    get: function () { return this.children.length ? this.children[0] : null; }
  });
  El.prototype.removeChild = function (c) {
    var i = this.children.indexOf(c);
    if (i >= 0) this.children.splice(i, 1);
    if (c.tagName === 'tbody') { this.tBodies = this.tBodies.filter(function (x) { return x !== c; }); }
    return c;
  };

  var REGISTRY = {};
  var documentStub = {
    getElementById: function (id) { return REGISTRY[id] || undefined; },
    createElement: function (tag) { var el = new El('created-' + tag); el.tagName = tag; return el; },
    querySelector: function (sel) {
      var m = /name="([^"]+)"\]:checked/.exec(sel);
      if (m && RADIOS[m[1]]) return { value: RADIOS[m[1]] };
      var v = /name="([^"]+)"\]\[value="([^"]+)"\]/.exec(sel);
      if (v) {
        var name = v[1], value = v[2];
        var obj = {};
        Object.defineProperty(obj, 'checked', {
          get: function () { return RADIOS[name] === value; },
          set: function (x) { if (x) RADIOS[name] = value; }
        });
        return obj;
      }
      return null;
    },
    querySelectorAll: function () { return []; },
    addEventListener: function () {}
  };

  window.__T = {
    document: documentStub,
    build: function (ids, names) {
      REGISTRY = {};
      for (var i = 0; i < ids.length; i++) REGISTRY[ids[i]] = new El(ids[i]);
      for (var j = 0; j < names.length; j++) REGISTRY[names[j]] = new El(names[j]);
      return REGISTRY;
    },
    el: function (id) { return REGISTRY[id]; },
    txt: function (id) { return REGISTRY[id] ? String(REGISTRY[id].textContent) : ''; },
    radio: function (name, value) { RADIOS[name] = value; }
  };
})();
"""


def ids_of(html: str):
    return sorted(set(re.findall(r'id="([^"]+)"', html)))


def run(html: str, ids, names, scenario: str):
    ctx = quickjs.Context()
    ctx.eval("var window = globalThis;")
    ctx.eval(STUB)
    ctx.eval("window.document = window.__T.document;")
    ctx.eval("__T.build(" + json.dumps(ids) + ", " + json.dumps(names) + ");")
    ctx.eval(calc_js)
    ctx.eval(app_js)
    result = ctx.eval("(function(){ var g = __T.el, txt = __T.txt, radio = __T.radio, doc = window.document;\n"
                      + scenario +
                      "\n return JSON.stringify(OUT); })()")
    return json.loads(result)


failures = []


def check(name, actual, expected):
    ok = actual == expected
    if ok:
        print(f"  PASS  {name}")
    else:
        failures.append(f"{name} :: 기대 {expected!r} / 실제 {actual!r}")
        print(f"  FAIL  {name} :: 기대 {expected!r} / 실제 {actual!r}")


index_ids = ids_of(index_html) + ["pay-mode", "income-type"]
INDEX_SCENARIO = r"""
var OUT = {};
var doc = window.document;

// 1) 20만원 x 5일, 한꺼번에 지급, 고용보험 공제
g('day-wage').value = '200000';
g('days').value = '5';
g('check-employ').checked = true;
g('check-pension').checked = false;
radio('income-type', 'employee');
radio('pay-mode', 'lump');
IldangApp.renderIndex(doc);
OUT.lump_net = txt('result-net');
OUT.lump_tax = txt('v-income-tax');
OUT.lump_local = txt('v-local-tax');
OUT.lump_emp = txt('v-employ');
OUT.lump_perday = txt('result-perday');
OUT.lump_basis = txt('result-basis');
OUT.lump_notes = g('calc-notes').children.length;

// 2) 같은 조건, 매일 지급
radio('pay-mode', 'daily');
IldangApp.renderIndex(doc);
OUT.daily_net = txt('result-net');
OUT.daily_local = txt('v-local-tax');

// 3) 18만원 x 5일 일괄(합계 기준 과세)
g('day-wage').value = '180000';
radio('pay-mode', 'lump');
IldangApp.renderIndex(doc);
OUT.b18_net = txt('result-net');
OUT.b18_tax = txt('v-income-tax');

// 4) 18만7천원 20일 매일(소액부징수)
g('day-wage').value = '187000';
g('days').value = '20';
radio('pay-mode', 'daily');
g('check-employ').checked = false;
IldangApp.renderIndex(doc);
OUT.small_tax = txt('v-income-tax');
OUT.small_net = txt('result-net');
OUT.small_note = g('calc-notes').children.length ? String(g('calc-notes').children[0].textContent) : '';

// 5) 사업소득 3.3%
g('day-wage').value = '200000';
g('days').value = '1';
g('check-employ').checked = true;
radio('income-type', 'business33');
IldangApp.renderIndex(doc);
OUT.b33_tax = txt('v-income-tax');
OUT.b33_local = txt('v-local-tax');
OUT.b33_net = txt('result-net');
OUT.b33_disabled = g('check-employ').disabled === true;
OUT.b33_emp = txt('v-employ');

// 6) 4대보험 포함
radio('income-type', 'employee');
g('day-wage').value = '200000';
g('days').value = '20';
radio('pay-mode', 'lump');
g('check-employ').checked = true;
g('check-pension').checked = true;
IldangApp.renderIndex(doc);
OUT.ins_pension = txt('v-pension');
OUT.ins_health = txt('v-health');
OUT.ins_net = txt('result-net');
OUT.enabled_again = g('check-employ').disabled === false;

// 7) 빈 입력
g('day-wage').value = '';
g('days').value = '';
g('check-pension').checked = false;
IldangApp.renderIndex(doc);
OUT.empty_net = txt('result-net');
OUT.empty_tax = txt('v-income-tax');

// 8) initIndex 정상 동작(리스너 연결 후 재계산)
IldangApp.initIndex(doc);
OUT.init_ok = true;

// 9) 빠른 선택 프리셋 (18만 7,037원 = 소액부징수 경계)
IldangApp.applyPreset(doc, '187037');
OUT.preset_wage = String(g('day-wage').value);
OUT.preset_net = txt('result-net');
OUT.preset_tax = txt('v-income-tax');
OUT.monthly_text = txt('result-monthly');

// 10) 결과 복사(클립보드 없는 환경)
OUT.copy_text = IldangApp.copyResult(doc);
OUT.copy_status = txt('copy-status');
"""

print("== index.html 요소 연결 ==")
res = run(index_html, index_ids, [], INDEX_SCENARIO)
check("일괄 20만원×5일 실수령", res["lump_net"], "983,580원")
check("일괄 20만원×5일 소득세", res["lump_tax"], "6,750원")
check("일괄 20만원×5일 지방소득세", res["lump_local"], "670원")
check("일괄 20만원×5일 고용보험", res["lump_emp"], "9,000원")
check("일괄 20만원×5일 하루 평균", res["lump_perday"], "196,716원")
check("계산 조건 문구(지급 방식)", res["lump_basis"], "일당 200,000원 × 5일 · 일용근로소득 · 한꺼번에 지급")
check("매일 지급 실수령", res["daily_net"], "983,600원")
check("매일 지급 지방소득세", res["daily_local"], "650원")
check("18만원×5일 일괄 실수령", res["b18_net"], "887,450원")
check("18만원×5일 일괄 소득세", res["b18_tax"], "4,050원")
check("18만7천원 매일 소득세 0원", res["small_tax"], "0원")
check("18만7천원 매일 실수령", res["small_net"], "3,740,000원")
check("소액부징수 안내 문구", "소액부징수" in res["small_note"], True)
check("3.3% 소득세", res["b33_tax"], "6,000원")
check("3.3% 지방소득세", res["b33_local"], "600원")
check("3.3% 실수령", res["b33_net"], "193,400원")
check("3.3% 고용보험 0원 처리", res["b33_emp"], "0원")
check("3.3% 처리 시 고용보험 잠금", res["b33_disabled"], True)
check("4대보험 국민연금", res["ins_pension"], "190,000원")
check("4대보험 건강보험·장기요양", res["ins_health"], "162,695원")
check("4대보험 실수령", res["ins_net"], "3,581,605원")
check("3.3% 해제 후 항목 복원", res["enabled_again"], True)
check("빈 입력 실수령", res["empty_net"], "0원")
check("빈 입력 소득세", res["empty_tax"], "0원")
check("initIndex 예외 없음", res["init_ok"], True)
check("프리셋 적용 일당", res["preset_wage"], "187037")
check("프리셋 18만7,037원 소득세 0원", res["preset_tax"], "0원")
check("프리셋 18만7,037원 실수령", res["preset_net"], "185,354원")
check("월 20일 환산 문구", res["monthly_text"],
      "월 20일 일하면 실수령 3,685,104원 (한꺼번에 지급 기준, 월 소득 3,740,740원)")
check("복사용 요약 문구", res["copy_text"],
      "일당 187,037원 × 1일 · 일용근로소득 · 한꺼번에 지급 → 실수령 185,354원 (공제 1,683원)")
check("복사 미지원 안내", "복사를 지원하지 않습니다" in res["copy_status"], True)

print("== 공유 링크·공유 버튼 ==")
SHARE_SCENARIO = r"""
var OUT = {};
var doc = window.document;

// 주소창·기록·공유 API 흔적
window.history = { urls: [], replaceState: function (a, b, url) { this.urls.push(String(url)); } };
window.location = { origin: 'https://rodns0011.github.io', pathname: '/ildang-calc/',
                   host: 'rodns0011.github.io', protocol: 'https:',
                   search: '?w=250000&d=10&p=lump&t=employee&e=0&n=1' };
var sharedPayload = null, copiedText = null;
window.navigator = {
  share: function (p) { sharedPayload = p; return { then: function (ok) { ok(); return this; } }; },
  clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } }
};

// 공유받은 링크로 페이지를 열었을 때: 입력값이 그대로 돌아온다
g('day-wage').value = '';
g('days').value = '';
IldangApp.initIndex(doc);
OUT.url_wage = String(g('day-wage').value);
OUT.url_days = String(g('days').value);
OUT.url_employ = g('check-employ').checked;
OUT.url_pension = g('check-pension').checked;
OUT.url_basis = txt('result-basis');
OUT.url_net = txt('result-net');
OUT.synced_url = window.history.urls.length ? window.history.urls[window.history.urls.length - 1] : '';

// 결과 공유: 공유 시트를 쓸 수 있는 브라우저
var shareUrl = IldangApp.shareResult(doc);
OUT.shared_url = shareUrl;
OUT.shared_title = sharedPayload ? sharedPayload.title : '';
OUT.shared_text = sharedPayload ? sharedPayload.text : '';
OUT.shared_link = sharedPayload ? sharedPayload.url : '';
OUT.share_status = txt('share-status');

// 공유 시트가 없는 브라우저: 결과 + 링크를 복사
window.navigator = { clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } } };
IldangApp.shareResult(doc);
OUT.copied_has_url = copiedText ? copiedText.indexOf('https://rodns0011.github.io/ildang-calc/?w=250000') === 0 || copiedText.indexOf('https://rodns0011.github.io/ildang-calc/?w=250000') > 0 : false;
OUT.copied_text = copiedText || '';
OUT.fallback_status = txt('share-status');
"""

share_res = run(index_html, index_ids, [], SHARE_SCENARIO)
check("링크로 열면 일당 복원", share_res["url_wage"], "250000")
check("링크로 열면 일수 복원", share_res["url_days"], "10")
check("링크로 열면 고용보험 해제", share_res["url_employ"], False)
check("링크로 열면 국민연금 선택", share_res["url_pension"], True)
check("링크로 열면 지급 방식 복원", share_res["url_basis"].endswith("한꺼번에 지급"), True)
check("링크로 열면 결과 재계산", share_res["url_net"], "2,249,866원")
check("주소창 동기화", share_res["synced_url"],
      "/ildang-calc/?w=250000&d=10&p=lump&t=employee&e=0&n=1")
check("공유 링크에 입력값 포함", share_res["shared_link"],
      "https://rodns0011.github.io/ildang-calc/?w=250000&d=10&p=lump&t=employee&e=0&n=1")
check("공유 제목", share_res["shared_title"], "일용직 실수령액 계산 결과")
check("공유 본문에 실수령액", "2,249,866원" in share_res["shared_text"], True)
check("공유 완료 안내", share_res["share_status"], "공유했습니다.")
check("공유 미지원 시 링크 복사", share_res["copied_has_url"], True)
check("공유 미지원 안내", "복사했습니다" in share_res["fallback_status"], True)

print("== 프리셋·복사 UI ==")
preset_values = re.findall(r'data-wage="(\d+)"', index_html)
check("프리셋 4개", preset_values, ["150000", "187037", "200000", "250000"])
check("결과 복사 버튼", 'id="copy-result"' in index_html, True)
check("월 환산 문구 요소", 'id="result-monthly"' in index_html, True)

TOEJIK_SCENARIO = r"""
var OUT = {};
var doc = window.document;
g('t-after2026').value = '152';
g('t-from2020').value = '100';
IldangApp.renderToejik(doc);
OUT.principal = txt('t-principal');
OUT.days = txt('t-days');
OUT.special = txt('t-special');
OUT.status = txt('t-status');
OUT.pct = txt('t-progress-label');
OUT.width = String(g('t-progress').style.width);
OUT.tbody = g('t-breakdown').children.length;
OUT.rows = g('t-breakdown').children.length ? g('t-breakdown').children[0].children.length : 0;
OUT.first_row_days = (g('t-breakdown').children.length && g('t-breakdown').children[0].children.length) ? String(g('t-breakdown').children[0].children[0].children[1].textContent) : '';

g('t-after2026').value = '1008';
g('t-from2020').value = '';
IldangApp.renderToejik(doc);
OUT.special1008 = txt('t-special');
OUT.special1008_note = txt('t-special-note');

g('t-after2026').value = '';
g('t-from2020').value = '100';
IldangApp.renderToejik(doc);
OUT.p100 = txt('t-principal');
OUT.p100_status = txt('t-status');
OUT.p100_pct = txt('t-progress-label');

g('t-from2020').value = '';
g('t-from2008').value = '10';
IldangApp.renderToejik(doc);
OUT.old_principal = txt('t-principal');
OUT.old_rows = g('t-breakdown').children.length ? g('t-breakdown').children[0].children.length : 0;

g('t-after2026').value = '152';
g('t-from2020').value = '100';
g('t-from2008').value = '';
g('t-age').value = '45';
g('t-claim-status').value = 'working';
IldangApp.renderToejik(doc);
OUT.claim_45_working = txt('t-claim');
OUT.claim_45_working_class = g('t-claim').classList.contains('ok');

g('t-claim-status').value = 'retired';
IldangApp.renderToejik(doc);
OUT.claim_45_retired = txt('t-claim');
OUT.claim_45_retired_class = g('t-claim').classList.contains('ok');

g('t-age').value = '65';
g('t-claim-status').value = 'working';
g('t-after2026').value = '';
g('t-from2020').value = '100';
IldangApp.renderToejik(doc);
OUT.claim_65_100 = txt('t-claim');
OUT.claim_65_100_class = g('t-claim').classList.contains('ok');

g('t-age').value = '';
IldangApp.renderToejik(doc);
OUT.claim_noage = txt('t-claim');

g('t-after2026').value = '252';
g('t-from2020').value = '';
g('t-rate').value = '0.38';
g('t-months').value = '12';
IldangApp.renderToejik(doc);
OUT.int_12m = txt('t-interest-out');
OUT.int_12m_ok = g('t-interest-out').classList.contains('ok');

g('t-months').value = '';
IldangApp.renderToejik(doc);
OUT.int_empty = txt('t-interest-out');
OUT.int_empty_ok = g('t-interest-out').classList.contains('ok');

IldangApp.initToejik(doc);
OUT.init_ok = true;
"""

print("== toejik.html 요소 연결 ==")
res2 = run(toejik_html, ids_of(toejik_html), [], TOEJIK_SCENARIO)
check("적립 원금", res2["principal"], "1,866,400원")
check("적립일수", res2["days"], "252일")
check("252일 특별퇴직공제금 0원", res2["special"], "0원")
check("1,008일 특별퇴직공제금 100,000원", res2["special1008"], "100,000원")
check("1,008일 특별퇴직공제금 안내", "4년 이상 7년 미만" in res2["special1008_note"], True)
check("252일 충족 안내", "요건을 충족" in res2["status"], True)
check("진행률", res2["pct"], "100%")
check("진행바 너비", res2["width"], "100%")
check("내역 표 생성", res2["tbody"], 1)
check("내역 행 개수", res2["rows"], 2)
check("첫 행 일수", res2["first_row_days"], "152일")
check("100일 원금", res2["p100"], "620,000원")
check("100일 안내", "152일 남았습니다" in res2["p100_status"], True)
check("100일 진행률", res2["p100_pct"], "39.7%")
check("2008~2017 4,000원 적용", res2["old_principal"], "40,000원")
check("이전 시기 행 1개", res2["old_rows"], 1)
check("initToejik 예외 없음", res2["init_ok"], True)
check("청구 판정: 252일·45세·재직 → 60세 안내·ok 아님", ("아직" in res2["claim_45_working"] and "만 60세" in res2["claim_45_working"] and res2["claim_45_working_class"] is False), True)
check("청구 판정: 252일·45세·퇴직 → 청구 가능·ok", ("지금 청구할 수 있어요" in res2["claim_45_retired"] and res2["claim_45_retired_class"] is True), True)
check("청구 판정: 100일·65세 → 청구 가능·ok", ("지금 청구할 수 있어요" in res2["claim_65_100"] and res2["claim_65_100_class"] is True), True)
check("청구 판정: 나이 미입력 → 입력 안내", ("만 나이를 입력하면" in res2["claim_noage"]), True)
check("이자 추정: 252일·월 0.38%·12개월 → 약 96,222원·ok", ("96,222원" in res2["int_12m"] and res2["int_12m_ok"] is True), True)
check("이자 추정: 기간 비움 → 입력 안내·ok 아님", ("평균 보관기간" in res2["int_empty"] and res2["int_empty_ok"] is False), True)

print("== toejik.html 결과 복사·공유 (입력값 링크) ==")
TOEJIK_SHARE_SCENARIO = r"""
var OUT = {};
var doc = window.document;
window.history = { urls: [], replaceState: function (a, b, url) { this.urls.push(String(url)); } };
window.location = { origin: 'https://rodns0011.github.io', pathname: '/ildang-calc/toejik.html',
                   host: 'rodns0011.github.io', protocol: 'https:',
                   search: '?a=152&b=100&age=45&st=1&mo=24' };
var sharedPayload = null, copiedText = null;
window.navigator = {
  share: function (p) { sharedPayload = p; return { then: function (ok) { ok(); return this; } }; },
  clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } }
};

IldangApp.initToejik(doc);
OUT.url_a = String(g('t-after2026').value);
OUT.url_b = String(g('t-from2020').value);
OUT.url_age = String(g('t-age').value);
OUT.url_st = String(g('t-claim-status').value);
OUT.url_months = String(g('t-months').value);
OUT.principal = txt('t-principal');
OUT.claim = txt('t-claim');
OUT.synced = window.history.urls.length ? window.history.urls[window.history.urls.length - 1] : '';

var url = IldangApp.shareToejikResult(doc);
OUT.share_url = url;
OUT.share_title = sharedPayload ? sharedPayload.title : '';
OUT.share_text = sharedPayload ? sharedPayload.text : '';
OUT.share_link = sharedPayload ? sharedPayload.url : '';
OUT.share_status = txt('t-share-status');

OUT.copy_text = IldangApp.copyToejikResult(doc);
OUT.copy_status = txt('t-copy-status');

// 공유 시트가 없는 브라우저: 결과 + 링크를 복사
window.navigator = { clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } } };
IldangApp.shareToejikResult(doc);
OUT.copied_has_url = copiedText ? copiedText.indexOf('https://rodns0011.github.io/ildang-calc/toejik.html?a=152&b=100&age=45&st=1&mo=24') >= 0 : false;
OUT.fallback_status = txt('t-share-status');

// 입력이 없을 때 복사
window.navigator = {};
g('t-after2026').value = '';
g('t-from2020').value = '';
g('t-age').value = '';
g('t-months').value = '';
IldangApp.renderToejik(doc);
OUT.empty_copy = IldangApp.copyToejikResult(doc);
"""

share2 = run(toejik_html, ids_of(toejik_html), [], TOEJIK_SHARE_SCENARIO)
check("링크로 열면 2026년 일수 복원", share2["url_a"], "152")
check("링크로 열면 2020~2026년 일수 복원", share2["url_b"], "100")
check("링크로 열면 만 나이 복원", share2["url_age"], "45")
check("링크로 열면 퇴직 선택 복원", share2["url_st"], "retired")
check("링크로 열면 보관기간 복원", share2["url_months"], "24")
check("링크로 열면 원금 재계산", share2["principal"], "1,866,400원")
check("링크로 열면 청구 판정 재계산", "지금 청구할 수 있어요" in share2["claim"], True)
check("주소창 동기화", share2["synced"], "/ildang-calc/toejik.html?a=152&b=100&age=45&st=1&mo=24")
check("공유 링크에 입력값 포함", share2["share_url"], "https://rodns0011.github.io/ildang-calc/toejik.html?a=152&b=100&age=45&st=1&mo=24")
check("공유 제목", share2["share_title"], "건설근로자 퇴직공제금 계산 결과")
check("공유 본문: 원금·이자", share2["share_text"],
      "퇴직공제금 예상 원금 1,866,400원 (적립 252일 · 252일 요건 충족) · 참고 이자 약 177,865원 (월 0.38% × 24개월)")
check("공유 완료 안내", share2["share_status"], "공유했습니다.")
check("복사 문장", share2["copy_text"],
      "퇴직공제금 예상 원금 1,866,400원 (적립 252일 · 252일 요건 충족) · 참고 이자 약 177,865원 (월 0.38% × 24개월)")
check("복사 완료 안내", share2["copy_status"], "복사했습니다.")
check("공유 미지원 시 링크 복사", share2["copied_has_url"], True)
check("공유 미지원 안내", "복사했습니다" in share2["fallback_status"], True)
check("입력 없이 복사하면 0원 요약", share2["empty_copy"],
      "퇴직공제금 예상 원금 0원 (적립 0일)")
check("퇴직공제금 복사·공유 버튼", ('id="t-copy-result"' in toejik_html and 'id="t-share-result"' in toejik_html), True)

print("== toejikgeum.html 결과 복사·공유 (입력값 링크) ==")
SEVERANCE_SHARE_SCENARIO = r"""
var OUT = {};
var doc = window.document;
window.history = { urls: [], replaceState: function (a, b, url) { this.urls.push(String(url)); } };
window.location = { origin: 'https://rodns0011.github.io', pathname: '/ildang-calc/toejikgeum.html',
                   host: 'rodns0011.github.io', protocol: 'https:',
                   search: '?sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91' };
var sharedPayload = null, copiedText = null;
window.navigator = {
  share: function (p) { sharedPayload = p; return { then: function (ok) { ok(); return this; } }; },
  clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } }
};

IldangApp.initSeverance(doc);
OUT.url_wage = String(g('sev-wage').value);
OUT.url_service = String(g('sev-service').value);
OUT.url_workdays = String(g('sev-workdays').value);
OUT.url_total = String(g('sev-wagetotal').value);
OUT.url_period = String(g('sev-period').value);
OUT.amount = txt('sev-amount');
OUT.applied = txt('sev-applied');
OUT.synced = window.history.urls.length ? window.history.urls[window.history.urls.length - 1] : '';

var url = IldangApp.shareSeveranceResult(doc);
OUT.share_url = url;
OUT.share_title = sharedPayload ? sharedPayload.title : '';
OUT.share_text = sharedPayload ? sharedPayload.text : '';
OUT.share_link = sharedPayload ? sharedPayload.url : '';
OUT.share_status = txt('s-share-status');

OUT.copy_text = IldangApp.copySeveranceResult(doc);
OUT.copy_status = txt('s-copy-status');

// 공유 시트가 없는 브라우저: 결과 + 링크를 복사
window.navigator = { clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } } };
IldangApp.shareSeveranceResult(doc);
OUT.copied_has_url = copiedText ? copiedText.indexOf('https://rodns0011.github.io/ildang-calc/toejikgeum.html?sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91') >= 0 : false;
OUT.fallback_status = txt('s-share-status');

// 입력이 없을 때 복사
window.navigator = {};
g('sev-wage').value = '';
IldangApp.renderSeverance(doc);
OUT.empty_copy = IldangApp.copySeveranceResult(doc);
OUT.empty_status = txt('s-copy-status');
"""

share3 = run(toejikgeum_html, ids_of(toejikgeum_html), [], SEVERANCE_SHARE_SCENARIO)
check("링크로 열면 일당 복원", share3["url_wage"], "200000")
check("링크로 열면 재직일수 복원", share3["url_service"], "400")
check("링크로 열면 3개월 근무일수 복원", share3["url_workdays"], "60")
check("링크로 열면 3개월 임금총액 복원", share3["url_total"], "19000000")
check("링크로 열면 3개월 총일수 복원", share3["url_period"], "91")
check("링크로 열면 퇴직금 재계산", share3["amount"], "6,864,361원")
check("링크로 열면 적용 임금 재계산", share3["applied"], "208,791원")
check("주소창 동기화", share3["synced"], "/ildang-calc/toejikgeum.html?sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91")
check("공유 링크에 입력값 포함", share3["share_url"], "https://rodns0011.github.io/ildang-calc/toejikgeum.html?sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91")
check("공유 제목", share3["share_title"], "일용직 퇴직금 계산 결과")
check("공유 본문", share3["share_text"], "일당 200,000원 · 재직 1년 35일 → 예상 퇴직금 6,864,361원 (적용 1일 임금 208,791원)")
check("공유 완료 안내", share3["share_status"], "공유했습니다.")
check("복사 문장", share3["copy_text"], "일당 200,000원 · 재직 1년 35일 → 예상 퇴직금 6,864,361원 (적용 1일 임금 208,791원)")
check("복사 완료 안내", share3["copy_status"], "복사했습니다.")
check("공유 미지원 시 링크 복사", share3["copied_has_url"], True)
check("공유 미지원 안내", "복사했습니다" in share3["fallback_status"], True)
check("입력 없이 복사하면 빈 문장", share3["empty_copy"], "")
check("입력 없이 복사 안내 문구", share3["empty_status"], "먼저 일당을 입력해 주세요.")
check("퇴직금 복사·공유 버튼", ('id="s-copy-result"' in toejikgeum_html and 'id="s-share-result"' in toejikgeum_html), True)

print("== insurance.html 결과 복사·공유 (입력값 링크) ==")
INSURANCE_SHARE_SCENARIO = r"""
var OUT = {};
var doc = window.document;
window.history = { urls: [], replaceState: function (a, b, url) { this.urls.push(String(url)); } };
window.location = { origin: 'https://rodns0011.github.io', pathname: '/ildang-calc/insurance.html',
                   host: 'rodns0011.github.io', protocol: 'https:',
                   search: '?insw=3000000&inse=0' };
var sharedPayload = null, copiedText = null;
window.navigator = {
  share: function (p) { sharedPayload = p; return { then: function (ok) { ok(); return this; } }; },
  clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } }
};

IldangApp.initInsurance(doc);
OUT.url_wage = String(g('ins-wage').value);
OUT.url_enrolled = g('ins-enrolled').checked;
OUT.total = txt('ins-total');
OUT.net = txt('ins-net');
OUT.synced = window.history.urls.length ? window.history.urls[window.history.urls.length - 1] : '';

var url = IldangApp.shareInsuranceResult(doc);
OUT.share_url = url;
OUT.share_title = sharedPayload ? sharedPayload.title : '';
OUT.share_text = sharedPayload ? sharedPayload.text : '';
OUT.share_link = sharedPayload ? sharedPayload.url : '';
OUT.share_status = txt('i-share-status');

OUT.copy_text = IldangApp.copyInsuranceResult(doc);
OUT.copy_status = txt('i-copy-status');

// 공유 시트가 없는 브라우저: 결과 + 링크를 복사
window.navigator = { clipboard: { writeText: function (t) { copiedText = t; return { then: function (ok) { ok(); return this; } }; } } };
IldangApp.shareInsuranceResult(doc);
OUT.copied_has_url = copiedText ? copiedText.indexOf('https://rodns0011.github.io/ildang-calc/insurance.html?insw=3000000&inse=0') >= 0 : false;
OUT.fallback_status = txt('i-share-status');

// 입력이 없을 때 복사
window.navigator = {};
g('ins-wage').value = '';
IldangApp.renderInsurance(doc);
OUT.empty_copy = IldangApp.copyInsuranceResult(doc);
OUT.empty_status = txt('i-copy-status');
"""

share4 = run(insurance_html, ids_of(insurance_html), [], INSURANCE_SHARE_SCENARIO)
check("링크로 열면 월 보수 복원", share4["url_wage"], "3000000")
check("링크로 열면 가입 체크 해제 복원", share4["url_enrolled"], False)
check("링크로 열면 부담 합계 재계산", share4["total"], "27,000원")
check("링크로 열면 공제 후 재계산", share4["net"], "2,973,000원")
check("주소창 동기화", share4["synced"], "/ildang-calc/insurance.html?insw=3000000&inse=0")
check("공유 링크에 입력값 포함", share4["share_url"], "https://rodns0011.github.io/ildang-calc/insurance.html?insw=3000000&inse=0")
check("공유 제목", share4["share_title"], "일용직 4대보험 계산 결과")
check("공유 본문", share4["share_text"], "월 보수 3,000,000원 · 국민연금·건강보험 미가입 · 고용보험 포함 → 근로자 부담 27,000원 (공제 후 2,973,000원, 실효 0.9%)")
check("공유 완료 안내", share4["share_status"], "공유했습니다.")
check("복사 문장", share4["copy_text"], "월 보수 3,000,000원 · 국민연금·건강보험 미가입 · 고용보험 포함 → 근로자 부담 27,000원 (공제 후 2,973,000원, 실효 0.9%)")
check("복사 완료 안내", share4["copy_status"], "복사했습니다.")
check("공유 미지원 시 링크 복사", share4["copied_has_url"], True)
check("공유 미지원 안내", "복사했습니다" in share4["fallback_status"], True)
check("입력 없이 복사하면 빈 문장", share4["empty_copy"], "")
check("입력 없이 복사 안내 문구", share4["empty_status"], "먼저 월 보수를 입력해 주세요.")
check("4대보험 복사·공유 버튼", ('id="i-copy-result"' in insurance_html and 'id="i-share-result"' in insurance_html), True)

print("== insurance.html 요소 연결 ==")
INSURANCE_SCENARIO = r"""
var OUT = {};
var doc = window.document;
g('ins-wage').value = '2000000';
g('ins-enrolled').checked = true;
IldangApp.renderInsurance(doc);
OUT.total = txt('ins-total');
OUT.net = txt('ins-net');
OUT.rate = txt('ins-rate');
OUT.pension = txt('v-ins-pension');
OUT.health = txt('v-ins-health');
OUT.ltc = txt('v-ins-ltc');
OUT.employ = txt('v-ins-employ');
OUT.deduction = txt('v-ins-total');
OUT.net_row = txt('v-ins-net');
OUT.basis = txt('ins-basis');
OUT.notes = g('ins-notes').children.length;

g('ins-wage').value = '200000';
IldangApp.renderInsurance(doc);
OUT.low_pension = txt('v-ins-pension');
OUT.low_health = txt('v-ins-health');
OUT.low_notes = g('ins-notes').children.length;
OUT.low_note0 = g('ins-notes').children.length ? String(g('ins-notes').children[0].textContent) : '';

g('ins-wage').value = '10000000';
IldangApp.renderInsurance(doc);
OUT.high_pension = txt('v-ins-pension');

g('ins-wage').value = '';
IldangApp.renderInsurance(doc);
OUT.empty_total = txt('ins-total');
OUT.empty_rate = txt('ins-rate');
OUT.empty_basis = txt('ins-basis');

g('ins-wage').value = '2000000';
g('ins-enrolled').checked = false;
IldangApp.renderInsurance(doc);
OUT.uninsured_pension = txt('v-ins-pension');
OUT.uninsured_health = txt('v-ins-health');
OUT.uninsured_employ = txt('v-ins-employ');
OUT.uninsured_notes = g('ins-notes').children.length;

IldangApp.initInsurance(doc);
OUT.init_ok = true;
"""
res3 = run(insurance_html, ids_of(insurance_html), [], INSURANCE_SCENARIO)
check("200만원 부담 합계", res3["total"], "194,340원")
check("200만원 공제 후", res3["net"], "1,805,660원")
check("200만원 실효 부담률", res3["rate"], "9.7%")
check("200만원 국민연금", res3["pension"], "95,000원")
check("200만원 건강보험", res3["health"], "71,900원")
check("200만원 장기요양", res3["ltc"], "9,440원")
check("200만원 고용보험", res3["employ"], "18,000원")
check("부담 합계 행", res3["deduction"], "194,340원")
check("공제 후 행", res3["net_row"], "1,805,660원")
check("계산 조건 문구", res3["basis"], "월 보수 2,000,000원 · 국민연금·건강보험 가입 · 고용보험 포함 · 국민연금 기준소득월액 2,000,000원")
check("200만원 안내 문구 없음", res3["notes"], 0)
check("20만원 국민연금 하한", res3["low_pension"], "19,470원")
check("20만원 건강보험 하한", res3["low_health"], "10,080원")
check("20만원 하한 안내 2건", res3["low_notes"], 2)
check("20만원 하한 안내 문구", "기준소득월액 하한" in res3["low_note0"], True)
check("1,000만원 국민연금 상한", res3["high_pension"], "313,020원")
check("빈 입력 합계", res3["empty_total"], "0원")
check("빈 입력 실효", res3["empty_rate"], "0%")
check("빈 입력 안내", "월 보수를 입력하면" in res3["empty_basis"], True)
check("미가입 국민연금 0원", res3["uninsured_pension"], "0원")
check("미가입 건강보험 0원", res3["uninsured_health"], "0원")
check("미가입 고용보험 유지", res3["uninsured_employ"], "18,000원")
check("미가입 안내 1건", res3["uninsured_notes"], 1)
check("initInsurance 예외 없음", res3["init_ok"], True)

print("== toejikgeum.html 요소 연결 ==")
SEVERANCE_SCENARIO = r"""
var OUT = {};
var doc = window.document;
g('sev-wage').value = '200000';
g('sev-workdays').value = '60';
g('sev-service').value = '400';
g('sev-wagetotal').value = '';
g('sev-period').value = '';
g('sev-under15').checked = false;
IldangApp.renderSeverance(doc);
OUT.amount = txt('sev-amount');
OUT.average = txt('sev-average');
OUT.applied = txt('sev-applied');
OUT.service = txt('sev-service-text');
OUT.total = txt('sev-wagetotal-out');
OUT.note = txt('sev-applied-note');
OUT.status = txt('sev-status');
OUT.notes = g('sev-notes').children.length;

// 1년 미만
g('sev-service').value = '300';
IldangApp.renderSeverance(doc);
OUT.short_amount = txt('sev-amount');
OUT.short_status = txt('sev-status');

// 주 15시간 미만
g('sev-service').value = '400';
g('sev-under15').checked = true;
IldangApp.renderSeverance(doc);
OUT.under15_amount = txt('sev-amount');
OUT.under15_status = txt('sev-status');

// 3개월 임금총액 직접입력 + 총일수 91일
g('sev-under15').checked = false;
g('sev-wagetotal').value = '19000000';
g('sev-period').value = '91';
IldangApp.renderSeverance(doc);
OUT.custom_amount = txt('sev-amount');
OUT.custom_average = txt('sev-average');
OUT.custom_applied = txt('sev-applied');
OUT.custom_note = txt('sev-applied-note');
OUT.custom_notes = g('sev-notes').children.length;

// 빈 입력
g('sev-wage').value = '';
g('sev-service').value = '';
g('sev-wagetotal').value = '';
g('sev-period').value = '';
IldangApp.renderSeverance(doc);
OUT.empty_amount = txt('sev-amount');
OUT.empty_status = txt('sev-status');

IldangApp.initSeverance(doc);
OUT.init_ok = true;
"""
res4 = run(toejikgeum_html, ids_of(toejikgeum_html), [], SEVERANCE_SCENARIO)
check("400일 퇴직금", res4["amount"], "6,575,342원")
check("1일 평균임금", res4["average"], "130,434원")
check("적용 1일 임금", res4["applied"], "200,000원")
check("재직 표기", res4["service"], "1년 35일")
check("3개월 임금총액", res4["total"], "12,000,000원")
check("적용 기준 문구(통상임금)", "통상임금 적용" in res4["note"], True)
check("지급 대상 안내", "지급 대상입니다" in res4["status"], True)
check("안내 문구 2건", res4["notes"], 2)
check("1년 미만 금액 0원", res4["short_amount"], "0원")
check("1년 미만 안내", "1년 미만" in res4["short_status"], True)
check("15시간 미만 금액 0원", res4["under15_amount"], "0원")
check("15시간 미만 안내", "15시간 미만" in res4["under15_status"], True)
check("직접입력 91일 퇴직금", res4["custom_amount"], "6,864,361원")
check("직접입력 평균임금", res4["custom_average"], "208,791원")
check("직접입력 적용 임금", res4["custom_applied"], "208,791원")
check("적용 기준 문구(평균임금)", "평균임금 적용" in res4["custom_note"], True)
check("직접입력 안내 1건", res4["custom_notes"], 1)
check("빈 입력 금액 0원", res4["empty_amount"], "0원")
check("빈 입력 안내", "일당을 입력하면" in res4["empty_status"], True)
check("initSeverance 예외 없음", res4["init_ok"], True)

print("== 계산 과정 보기(화면) ==")
STEPS_SCENARIO = r"""
var OUT = {};
var doc = window.document;
g('day-wage').value = '200000';
g('days').value = '5';
g('check-employ').checked = true;
g('check-pension').checked = false;
radio('income-type', 'employee');
radio('pay-mode', 'lump');
IldangApp.renderIndex(doc);
var list = g('calc-steps-list');
OUT.count = list.children.length;
OUT.first = list.children.length ? String(list.children[0].textContent) : '';
OUT.last = list.children.length ? String(list.children[list.children.length - 1].textContent) : '';

g('day-wage').value = '150000';
IldangApp.renderIndex(doc);
OUT.count2 = list.children.length;
OUT.second_first = list.children.length ? String(list.children[0].textContent) : '';
"""
steps_res = run(index_html, index_ids, [], STEPS_SCENARIO)
check("계산 과정 7줄", steps_res["count"], 7)
check("계산 과정 첫 줄", steps_res["first"], "총 지급액 = 일당 200,000원 × 5일 = 1,000,000원")
check("계산 과정 마지막 줄", "983,580원" in steps_res["last"], True)
check("값을 바꾸면 과정도 바뀜", steps_res["count2"], 7)
check("15만원은 총지급 750,000원", "750,000원" in steps_res["second_first"], True)

print("== 표·메타·내부링크 ==")
check("4대보험 표 3개", insurance_html.count("<table"), 3)
check("4대보험 빠른 선택 4개", len(re.findall(r'data-ins-wage="([0-9]+)"', insurance_html)), 4)
check("index → insurance 링크", 'href="insurance.html"' in index_html, True)
check("toejik → insurance 링크", 'href="insurance.html"' in toejik_html, True)
check("insurance → index 링크", 'href="index.html"' in insurance_html, True)
check("insurance → toejik 링크", 'href="toejik.html"' in insurance_html, True)
check("index → toejikgeum 링크", 'href="toejikgeum.html"' in index_html, True)
check("toejik → toejikgeum 링크", 'href="toejikgeum.html"' in toejik_html, True)
check("insurance → toejikgeum 링크", 'href="toejikgeum.html"' in insurance_html, True)
check("toejikgeum → toejik 링크", 'href="toejik.html"' in toejikgeum_html, True)
check("toejikgeum → index 링크", 'href="index.html"' in toejikgeum_html, True)
check("계산 과정 보기 요소", 'id="calc-steps-list"' in index_html, True)
check("퇴직금 계산기 입력 4개",
      all(('id="' + i + '"') in toejikgeum_html for i in ("sev-wage", "sev-workdays", "sev-service", "sev-wagetotal")), True)

print()
if failures:
    print(f"실패 {len(failures)}건")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("전체 통과")
