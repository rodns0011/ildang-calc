/*!
 * 일당계산소 — 화면 연결 스크립트 (자체 작성)
 * calc.js 의 계산 함수를 화면 요소에 연결합니다.
 * renderIndex / renderToejik 는 요소 집합(document 같은 객체)을 받아 동작하므로
 * 브라우저 없이도 같은 로직을 검증할 수 있습니다.
 */
(function (root) {
  'use strict';

  var Calc = root.IldangCalc;
  if (!Calc) return;

  function setText(el, text) {
    if (el) el.textContent = text;
  }

  function addClass(el, name) {
    if (el && el.classList && el.classList.add) el.classList.add(name);
  }

  function removeClass(el, name) {
    if (el && el.classList && el.classList.remove) el.classList.remove(name);
  }

  function toggleClass(el, name, on) {
    if (on) addClass(el, name); else removeClass(el, name);
  }

  function checkedValue(doc, name, fallback) {
    var el = doc.querySelector ? doc.querySelector('input[name="' + name + '"]:checked') : null;
    return el && el.value ? el.value : fallback;
  }

  function isChecked(el) {
    return !!(el && el.checked);
  }

  function won(prefix) {
    return function (n) { return prefix + Calc.formatWon(n) + '원'; };
  }

  /* 마지막 계산 결과 — 결과 복사에 사용 */
  var lastResult = null;
  var lastOpts = { employmentInsurance: true, pensionHealth: false };
  /* 마지막 퇴직공제금 결과 — 결과 복사·공유에 사용 */
  var lastToejik = null;
  /* 마지막 퇴직금 결과 — 결과 복사·공유에 사용 */
  var lastSeverance = null;
  /* 마지막 4대보험 결과 — 결과 복사·공유에 사용 */
  var lastInsurance = null;

  /* 현재 입력 상태 — 공유 링크에 실어 보낸다 */
  function currentOpts(doc) {
    return {
      employmentInsurance: isChecked(doc.getElementById('check-employ')),
      pensionHealth: isChecked(doc.getElementById('check-pension'))
    };
  }

  /* 주소창의 ?w=..&d=.. 를 읽어 입력값으로 되돌린다 (공유받은 링크) */
  function applyUrlParams(doc) {
    var loc = root.location;
    var parsed = Calc.parseParams(loc && loc.search ? loc.search : '');
    if (!parsed) return null;

    var wage = doc.getElementById('day-wage');
    var days = doc.getElementById('days');
    if (wage) wage.value = String(parsed.dayWage);
    if (days) days.value = String(parsed.days);

    var employ = doc.getElementById('check-employ');
    var pension = doc.getElementById('check-pension');
    if (employ) employ.checked = parsed.employmentInsurance;
    if (pension) pension.checked = parsed.pensionHealth;

    var payRadio = doc.querySelector ? doc.querySelector('input[name="pay-mode"][value="' + parsed.payMode + '"]') : null;
    if (payRadio) payRadio.checked = true;
    var typeRadio = doc.querySelector ? doc.querySelector('input[name="income-type"][value="' + parsed.incomeType + '"]') : null;
    if (typeRadio) typeRadio.checked = true;

    return parsed;
  }

  /* 주소창을 지금 계산 결과로 맞춘다 — 그 주소를 복사·공유하면 같은 결과가 열린다 */
  function syncUrl(doc, r) {
    var loc = root.location;
    var hist = root.history;
    if (!loc || !hist || !hist.replaceState || !r) return '';
    var query = Calc.resultParams(r, currentOpts(doc));
    var url = loc.pathname + (query ? '?' + query : '');
    try {
      hist.replaceState(null, '', url);
    } catch (e) {
      return '';
    }
    return url;
  }

  function shareUrl(r, opts) {
    var loc = root.location;
    if (!loc) return '';
    var origin = loc.origin || ((loc.protocol || 'https:') + '//' + (loc.host || 'rodns0011.github.io'));
    var path = loc.pathname || '/ildang-calc/';
    var query = Calc.resultParams(r, opts);
    return origin + path + (query ? '?' + query : '');
  }

  /* ── 1. 일당 실수령액 계산기 ───────────────────────────── */
  function renderIndex(doc) {
    var els = {
      dayWage: doc.getElementById('day-wage'),
      days: doc.getElementById('days'),
      employ: doc.getElementById('check-employ'),
      pension: doc.getElementById('check-pension'),
      net: doc.getElementById('result-net'),
      perDay: doc.getElementById('result-perday'),
      deductionTop: doc.getElementById('result-deduction-top'),
      vGross: doc.getElementById('v-gross'),
      vIncomeTax: doc.getElementById('v-income-tax'),
      vLocalTax: doc.getElementById('v-local-tax'),
      vEmploy: doc.getElementById('v-employ'),
      vPension: doc.getElementById('v-pension'),
      vHealth: doc.getElementById('v-health'),
      vDeduction: doc.getElementById('v-deduction'),
      vNet: doc.getElementById('v-net'),
      notes: doc.getElementById('calc-notes'),
      basis: doc.getElementById('result-basis'),
      monthly: doc.getElementById('result-monthly'),
      steps: doc.getElementById('calc-steps-list')
    };

    var incomeType = checkedValue(doc, 'income-type', 'employee');
    var payMode = checkedValue(doc, 'pay-mode', 'daily');
    var r = Calc.computePay({
      dayWage: els.dayWage ? els.dayWage.value : 0,
      days: els.days ? els.days.value : 1,
      payMode: payMode,
      incomeType: incomeType,
      employmentInsurance: isChecked(els.employ),
      pensionHealth: isChecked(els.pension)
    });

    /* 사업소득 3.3%는 근로자가 아니므로 보험 공제 항목을 잠근다 */
    var isBusiness = incomeType === 'business33';
    if (els.employ) {
      els.employ.disabled = isBusiness;
      toggleClass(els.employ.parentNode, 'is-off', isBusiness);
    }
    if (els.pension) {
      els.pension.disabled = isBusiness;
      toggleClass(els.pension.parentNode, 'is-off', isBusiness);
    }

    setText(els.net, Calc.formatWon(r.netTotal) + '원');
    setText(els.perDay, Calc.formatWon(r.netPerDay) + '원');
    setText(els.deductionTop, Calc.formatWon(r.totalDeduction) + '원');
    setText(els.vGross, Calc.formatWon(r.grossTotal) + '원');
    setText(els.vIncomeTax, Calc.formatWon(r.incomeTax) + '원');
    setText(els.vLocalTax, Calc.formatWon(r.localTax) + '원');
    setText(els.vEmploy, Calc.formatWon(r.employmentInsurance) + '원');
    setText(els.vPension, Calc.formatWon(r.nationalPension) + '원');
    setText(els.vHealth, Calc.formatWon(r.healthTotal) + '원');
    setText(els.vDeduction, Calc.formatWon(r.totalDeduction) + '원');
    setText(els.vNet, Calc.formatWon(r.netTotal) + '원');

    setText(els.basis,
      '일당 ' + Calc.formatWon(r.dayWage) + '원 × ' + r.days + '일 · ' +
      (incomeType === 'business33' ? '사업소득 3.3%' : '일용근로소득') + ' · ' +
      (payMode === 'lump' ? '한꺼번에 지급' : '매일 지급'));

    lastResult = r;
    lastOpts = currentOpts(doc);
    syncUrl(doc, r);

    /* 월 20일 환산 — 일당을 월 소득 감각으로 비교 */
    if (els.monthly) {
      if (r.dayWage > 0) {
        var m = Calc.computePay({
          dayWage: r.dayWage,
          days: 20,
          payMode: 'lump',
          incomeType: incomeType,
          employmentInsurance: isChecked(els.employ),
          pensionHealth: isChecked(els.pension)
        });
        setText(els.monthly,
          '월 20일 일하면 실수령 ' + Calc.formatWon(m.netTotal) +
          '원 (한꺼번에 지급 기준, 월 소득 ' + Calc.formatWon(m.grossTotal) + '원)');
      } else {
        setText(els.monthly, '일당을 입력하면 월 20일 기준 실수령액도 함께 계산합니다.');
      }
    }

    /* 0원 행은 흐리게 */
    dimZero(els.vIncomeTax, r.incomeTax);
    dimZero(els.vLocalTax, r.localTax);
    dimZero(els.vEmploy, r.employmentInsurance);
    dimZero(els.vPension, r.nationalPension);
    dimZero(els.vHealth, r.healthTotal);

    /* 안내 문구 */
    if (els.notes) {
      els.notes.innerHTML = '';
      for (var i = 0; i < r.notes.length; i++) {
        var li = doc.createElement('li');
        li.textContent = r.notes[i];
        if (i === 0 && r.notes[i].indexOf('소액부징수') >= 0) li.className = 'warn';
        els.notes.appendChild(li);
      }
    }

    /* 계산 과정 보기 — 같은 결과를 단계별 식으로 보여 준다 */
    if (els.steps && doc.createElement) {
      els.steps.innerHTML = '';
      var steps = Calc.explainPay(r);
      for (var s = 0; s < steps.length; s++) {
        var sli = doc.createElement('li');
        sli.textContent = steps[s];
        els.steps.appendChild(sli);
      }
    }
    return r;
  }

  /* 빠른 선택 버튼 — 일당을 한 번에 지정 */
  function applyPreset(doc, value) {
    var input = doc.getElementById('day-wage');
    if (!input) return null;
    input.value = String(value);
    return renderIndex(doc);
  }

  /* 결과 한 줄을 클립보드로 복사 — 화면의 상태 문구 요소에 결과를 쓴다 */
  function copyTextTo(doc, text, status) {
    var nav = root.navigator;
    if (nav && nav.clipboard && nav.clipboard.writeText) {
      nav.clipboard.writeText(text).then(function () {
        setText(status, '복사했습니다.');
      }, function () {
        setText(status, fallbackCopy(doc, text)
          ? '복사했습니다.'
          : '복사하지 못했습니다. 결과 문구를 직접 선택해 주세요.');
      });
    } else {
      setText(status, fallbackCopy(doc, text)
        ? '복사했습니다.'
        : '브라우저가 복사를 지원하지 않습니다. 결과 문구를 직접 선택해 주세요.');
    }
  }

  /* 결과 한 줄을 클립보드로 복사 */
  function copyResult(doc) {
    var status = doc.getElementById('copy-status');
    if (!lastResult) {
      setText(status, '먼저 일당을 입력해 주세요.');
      return '';
    }
    var text = Calc.summaryText(lastResult);
    copyTextTo(doc, text, status);
    return text;
  }

  function dimZero(valueEl, amount) {
    if (!valueEl) return;
    var row = valueEl.parentNode;
    if (!row) return;
    if (amount === 0) addClass(row, 'is-zero');
    else removeClass(row, 'is-zero');
  }

  /* 클립보드 API가 막힌 브라우저를 위한 예전식 복사 */
  function fallbackCopy(doc, text) {
    if (!doc || !doc.createElement) return false;
    var area = doc.createElement('textarea');
    if (!area) return false;
    area.value = text;
    if (area.setAttribute) area.setAttribute('readonly', '');
    if (area.style) {
      area.style.position = 'fixed';
      area.style.top = '-1000px';
      area.style.opacity = '0';
    }
    if (!doc.body || !doc.body.appendChild) return false;
    doc.body.appendChild(area);
    var ok = false;
    try {
      if (area.select) area.select();
      ok = doc.execCommand ? !!doc.execCommand('copy') : false;
    } catch (e) {
      ok = false;
    }
    if (doc.body.removeChild) doc.body.removeChild(area);
    return ok;
  }

  /* 결과 공유 — 휴대폰은 공유 시트(카카오톡 등), 지원하지 않으면 링크 복사 */
  function shareResult(doc) {
    var status = doc.getElementById('share-status');
    if (!lastResult) {
      setText(status, '먼저 일당을 입력해 주세요.');
      return '';
    }
    var url = shareUrl(lastResult, lastOpts);
    var text = Calc.summaryText(lastResult);
    var nav = root.navigator;

    if (nav && nav.share) {
      nav.share({ title: '일용직 실수령액 계산 결과', text: text, url: url }).then(function () {
        setText(status, '공유했습니다.');
      }, function () {
        /* 사용자가 공유 창을 닫은 경우는 실패로 보지 않는다 */
        setText(status, '');
      });
      return url;
    }

    if (nav && nav.clipboard && nav.clipboard.writeText) {
      nav.clipboard.writeText(text + ' ' + url).then(function () {
        setText(status, '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.');
      }, function () {
        setText(status, fallbackCopy(doc, text + ' ' + url)
          ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
          : '복사하지 못했습니다. 주소창의 링크를 직접 복사해 주세요.');
      });
      return url;
    }

    setText(status, fallbackCopy(doc, text + ' ' + url)
      ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
      : '주소창의 링크를 복사하면 같은 결과가 열립니다.');
    return url;
  }

  function initIndex(doc) {
    var ids = ['day-wage', 'days', 'check-employ', 'check-pension'];
    var watched = [];
    for (var i = 0; i < ids.length; i++) {
      var el = doc.getElementById(ids[i]);
      if (el) watched.push(el);
    }
    var radios = doc.querySelectorAll ? doc.querySelectorAll('input[name="pay-mode"], input[name="income-type"]') : [];
    for (var j = 0; j < radios.length; j++) watched.push(radios[j]);

    function update() { renderIndex(doc); }

    /* 빠른 선택 버튼 */
    var presets = doc.querySelectorAll ? doc.querySelectorAll('[data-wage]') : [];
    for (var p = 0; p < presets.length; p++) {
      (function (btn) {
        if (!btn.addEventListener) return;
        btn.addEventListener('click', function () {
          var v = btn.getAttribute ? btn.getAttribute('data-wage') : btn.dataset && btn.dataset.wage;
          applyPreset(doc, v);
        });
      })(presets[p]);
    }

    /* 결과 복사 */
    var copyBtn = doc.getElementById('copy-result');
    if (copyBtn && copyBtn.addEventListener) {
      copyBtn.addEventListener('click', function () { copyResult(doc); });
    }

    /* 결과 공유 — 링크에 입력값이 같이 실린다 */
    var shareBtn = doc.getElementById('share-result');
    if (shareBtn && shareBtn.addEventListener) {
      shareBtn.addEventListener('click', function () { shareResult(doc); });
    }

    for (var k = 0; k < watched.length; k++) {
      if (!watched[k].addEventListener) continue;
      var type = watched[k].type;
      var eventName = (type === 'checkbox' || type === 'radio') ? 'change' : 'input';
      watched[k].addEventListener(eventName, update);
      watched[k].addEventListener((eventName === 'input') ? 'change' : 'input', update);
    }
    applyUrlParams(doc);
    update();
  }

  /* ── 2. 퇴직공제금 계산기 ─────────────────────────────── */
  function toejikDaysMap(doc) {
    var m = {};
    for (var i = 0; i < Calc.TOEJIK_TIERS.length; i++) {
      var tier = Calc.TOEJIK_TIERS[i];
      var input = doc.getElementById('t-' + tier.id);
      m[tier.id] = input ? input.value : 0;
    }
    return m;
  }

  /* 현재 입력 상태 — 공유 링크에 실어 보낸다 (만 나이·퇴직 여부·이율·보관기간) */
  function currentToejikOpts(doc) {
    var ageEl = doc.getElementById('t-age');
    var stateEl = doc.getElementById('t-claim-status');
    var rateEl = doc.getElementById('t-rate');
    var monthsEl = doc.getElementById('t-months');
    return {
      age: ageEl ? ageEl.value : '',
      retired: !!(stateEl && stateEl.value === 'retired'),
      monthlyRate: rateEl ? rateEl.value : '',
      months: monthsEl ? monthsEl.value : ''
    };
  }

  /* 주소의 ?a=..&b=.. 를 입력값으로 되돌린다 (공유받은 퇴직공제금 링크) */
  function applyToejikUrlParams(doc) {
    var loc = root.location;
    var parsed = Calc.parseToejikParams(loc && loc.search ? loc.search : '');
    if (!parsed) return null;
    for (var i = 0; i < Calc.TOEJIK_TIERS.length; i++) {
      var id = Calc.TOEJIK_TIERS[i].id;
      var el = doc.getElementById('t-' + id);
      if (el) el.value = parsed.days[id] > 0 ? String(parsed.days[id]) : '';
    }
    var ageEl = doc.getElementById('t-age');
    if (ageEl) ageEl.value = parsed.age === null ? '' : String(parsed.age);
    var stateEl = doc.getElementById('t-claim-status');
    if (stateEl) stateEl.value = parsed.retired ? 'retired' : 'working';
    var rateEl = doc.getElementById('t-rate');
    if (rateEl && parsed.monthlyRate !== null) rateEl.value = String(parsed.monthlyRate);
    var monthsEl = doc.getElementById('t-months');
    if (monthsEl) monthsEl.value = parsed.months === null ? '' : String(parsed.months);
    return parsed;
  }

  /* 주소창을 지금 입력값으로 맞춘다 — 그 주소를 복사·공유하면 같은 입력이 열린다 */
  function syncToejikUrl(doc) {
    var loc = root.location;
    var hist = root.history;
    if (!loc || !hist || !hist.replaceState) return '';
    var query = Calc.toejikParams(toejikDaysMap(doc), currentToejikOpts(doc));
    var url = loc.pathname + (query ? '?' + query : '');
    try {
      hist.replaceState(null, '', url);
    } catch (e) {
      return '';
    }
    return url;
  }

  function toejikShareUrl(doc) {
    var loc = root.location;
    if (!loc) return '';
    var origin = loc.origin || ((loc.protocol || 'https:') + '//' + (loc.host || 'rodns0011.github.io'));
    var path = loc.pathname || '/ildang-calc/toejik.html';
    var query = Calc.toejikParams(toejikDaysMap(doc), currentToejikOpts(doc));
    return origin + path + (query ? '?' + query : '');
  }

  function copyToejikResult(doc) {
    var status = doc.getElementById('t-copy-status');
    if (!lastToejik) {
      setText(status, '먼저 적립일수를 입력해 주세요.');
      return '';
    }
    var text = Calc.toejikSummaryText(lastToejik.r, lastToejik.interest);
    copyTextTo(doc, text, status);
    return text;
  }

  /* 결과 공유 — 휴대폰은 공유 시트(카톡 등), 지원하지 않으면 결과와 링크를 복사 */
  function shareToejikResult(doc) {
    var status = doc.getElementById('t-share-status');
    if (!lastToejik) {
      setText(status, '먼저 적립일수를 입력해 주세요.');
      return '';
    }
    var url = toejikShareUrl(doc);
    var text = Calc.toejikSummaryText(lastToejik.r, lastToejik.interest);
    var nav = root.navigator;

    if (nav && nav.share) {
      nav.share({ title: '건설근로자 퇴직공제금 계산 결과', text: text, url: url }).then(function () {
        setText(status, '공유했습니다.');
      }, function () {
        setText(status, '');
      });
      return url;
    }

    if (nav && nav.clipboard && nav.clipboard.writeText) {
      nav.clipboard.writeText(text + ' ' + url).then(function () {
        setText(status, '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.');
      }, function () {
        setText(status, fallbackCopy(doc, text + ' ' + url)
          ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
          : '복사하지 못했습니다. 주소창의 링크를 직접 복사해 주세요.');
      });
      return url;
    }

    setText(status, fallbackCopy(doc, text + ' ' + url)
      ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
      : '주소창의 링크를 복사하면 같은 결과가 열립니다.');
    return url;
  }

  function renderToejik(doc) {
    var daysMap = toejikDaysMap(doc);
    var r = Calc.computeToejik({ days: daysMap });

    setText(doc.getElementById('t-principal'), Calc.formatWon(r.principal) + '원');
    setText(doc.getElementById('t-days'), Calc.formatWon(r.totalDays) + '일');
    setText(doc.getElementById('t-progress-label'), r.progressPercent + '%');

    var bar = doc.getElementById('t-progress');
    if (bar && bar.style) bar.style.width = r.progressPercent + '%';

    var status = doc.getElementById('t-status');
    if (status) {
      if (r.totalDays === 0) {
        status.textContent = '근무일수를 입력하면 252일 요건 충족 여부를 바로 확인합니다.';
        removeClass(status, 'ok');
      } else if (r.meets252) {
        status.textContent = '적립일수 ' + Calc.formatWon(r.totalDays) + '일로 252일 요건을 충족했습니다. 건설업에서 완전히 퇴직하거나 만 60세가 되면 신청할 수 있습니다.';
        addClass(status, 'ok');
      } else {
        status.textContent = '252일까지 ' + Calc.formatWon(r.remaining) + '일 남았습니다. 252일을 채우지 못하면 만 65세 이상이거나 사망한 경우에만 청구할 수 있습니다.';
        removeClass(status, 'ok');
      }
    }

    /* 특별퇴직공제금 (1,008일 이상부터 구간별 추가 지급) */
    var specialEl = doc.getElementById('t-special');
    if (specialEl) specialEl.textContent = Calc.formatWon(r.special.amount) + '원';
    var specialNote = doc.getElementById('t-special-note');
    if (specialNote) {
      if (r.totalDays === 0) {
        specialNote.textContent = '적립일수를 입력하면 특별퇴직공제금 구간도 함께 확인합니다.';
      } else if (r.special.amount > 0) {
        specialNote.textContent = r.special.label + ' 구간입니다' +
          (r.special.nextDays > 0 ? ' · 다음 구간까지 ' + Calc.formatWon(r.special.nextDays) + '일' : ' · 최고 구간');
      } else {
        specialNote.textContent = '4년(1,008일)까지 ' + Calc.formatWon(r.special.nextDays) + '일 남았습니다.';
      }
    }

    /* 청구 요건 판정 — 만 나이·현재 상황으로 지금 받을 수 있는지 안내 */
    var claimEl = doc.getElementById('t-claim');
    if (claimEl) {
      var ageEl = doc.getElementById('t-age');
      var stateEl = doc.getElementById('t-claim-status');
      var claim = Calc.toejikClaim({
        totalDays: r.totalDays,
        age: ageEl ? ageEl.value : '',
        retired: !!(stateEl && stateEl.value === 'retired')
      });
      claimEl.textContent = claim.text;
      if (claim.eligible === true) addClass(claimEl, 'ok');
      else removeClass(claimEl, 'ok');
    }

    /* 월복리 이자 참고 추정 — 평균 보관기간 기준 근사치 */
    var interestEl = doc.getElementById('t-interest-out');
    var rateEl = doc.getElementById('t-rate');
    var monthsEl = doc.getElementById('t-months');
    var est = Calc.toejikInterest({
      principal: r.principal,
      monthlyRate: rateEl ? rateEl.value : '',
      months: monthsEl ? monthsEl.value : ''
    });
    if (interestEl) {
      if (!est.known) {
        interestEl.textContent = r.principal > 0
          ? '평균 보관기간(개월)을 입력하면 월 기준이자율 ' + est.monthlyRate + '%(연환산 약 ' + est.annualRate + '%) 기준 참고 이자와 합계를 보여 줍니다.'
          : '적립일수와 평균 보관기간(개월)을 입력하면 월복리 이자 참고 추정액을 계산합니다.';
        removeClass(interestEl, 'ok');
      } else {
        var withSpecial = est.total + r.special.amount;
        interestEl.textContent = '참고 이자 약 ' + Calc.formatWon(est.interest) + '원 · 원금+이자 약 ' + Calc.formatWon(est.total) + '원' +
          (r.special.amount > 0 ? ' (특별퇴직공제금 포함 약 ' + Calc.formatWon(withSpecial) + '원)' : '') +
          ' — 월 ' + est.monthlyRate + '% 복리 × ' + est.months + '개월, 세전·대부금 차감 전 참고값';
        addClass(interestEl, 'ok');
      }
    }

    lastToejik = { r: r, interest: est };
    syncToejikUrl(doc);

    /* 구간별 내역 */
    var table = doc.getElementById('t-breakdown');
    if (table && doc.createElement) {
      if (table.tBodies && table.tBodies[0]) {
        table.removeChild(table.tBodies[0]);
      }
      var tbody = doc.createElement('tbody');
      for (var j = 0; j < r.rows.length; j++) {
        var row = r.rows[j];
        if (row.days === 0) continue;
        var tr = doc.createElement('tr');
        var th = doc.createElement('th');
        th.textContent = row.label;
        var tdDays = doc.createElement('td');
        tdDays.textContent = Calc.formatWon(row.days) + '일';
        var tdUnit = doc.createElement('td');
        tdUnit.textContent = Calc.formatWon(row.unit) + '원';
        var tdAmount = doc.createElement('td');
        tdAmount.textContent = Calc.formatWon(row.amount) + '원';
        tr.appendChild(th);
        tr.appendChild(tdDays);
        tr.appendChild(tdUnit);
        tr.appendChild(tdAmount);
        tbody.appendChild(tr);
      }
      if (r.rows.every(function (x) { return x.days === 0; })) {
        var tr2 = doc.createElement('tr');
        var th2 = doc.createElement('th');
        th2.textContent = '근무일수를 입력해 주세요';
        th2.colSpan = 4;
        tr2.appendChild(th2);
        tbody.appendChild(tr2);
      }
      table.appendChild(tbody);
    }
    return r;
  }

  function initToejik(doc) {
    for (var i = 0; i < Calc.TOEJIK_TIERS.length; i++) {
      var el = doc.getElementById('t-' + Calc.TOEJIK_TIERS[i].id);
      if (el && el.addEventListener) {
        el.addEventListener('input', function () { renderToejik(doc); });
        el.addEventListener('change', function () { renderToejik(doc); });
      }
    }
    var extra = ['t-age', 't-claim-status', 't-rate', 't-months'];
    for (var k = 0; k < extra.length; k++) {
      var x = doc.getElementById(extra[k]);
      if (x && x.addEventListener) {
        x.addEventListener('input', function () { renderToejik(doc); });
        x.addEventListener('change', function () { renderToejik(doc); });
      }
    }
    var copyBtn = doc.getElementById('t-copy-result');
    if (copyBtn && copyBtn.addEventListener) {
      copyBtn.addEventListener('click', function () { copyToejikResult(doc); });
    }
    var shareBtn = doc.getElementById('t-share-result');
    if (shareBtn && shareBtn.addEventListener) {
      shareBtn.addEventListener('click', function () { shareToejikResult(doc); });
    }
    applyToejikUrlParams(doc);
    renderToejik(doc);
  }

  /* ── 4. 일용직 퇴직금 계산기 ───────────────────────────── */
  /* 현재 입력 상태 — 공유 링크에 실어 보낸다 */
  function currentSeveranceOpts(doc) {
    var wageEl = doc.getElementById('sev-wage');
    var serviceEl = doc.getElementById('sev-service');
    var workDaysEl = doc.getElementById('sev-workdays');
    var totalEl = doc.getElementById('sev-wagetotal');
    var periodEl = doc.getElementById('sev-period');
    var under15El = doc.getElementById('sev-under15');
    return {
      dayWage: wageEl ? wageEl.value : '',
      serviceDays: serviceEl ? serviceEl.value : '',
      workDays3m: workDaysEl ? workDaysEl.value : '',
      wageTotal3m: totalEl ? totalEl.value : '',
      periodDays: periodEl ? periodEl.value : '92',
      under15h: isChecked(under15El)
    };
  }

  /* 주소의 ?sevw=..&sevs=.. 를 입력값으로 되돌린다 (공유받은 퇴직금 링크) */
  function applySeveranceUrlParams(doc) {
    var loc = root.location;
    var parsed = Calc.parseSeveranceParams(loc && loc.search ? loc.search : '');
    if (!parsed) return null;
    var wageEl = doc.getElementById('sev-wage');
    if (wageEl) wageEl.value = String(parsed.dayWage);
    var serviceEl = doc.getElementById('sev-service');
    if (serviceEl) serviceEl.value = String(parsed.serviceDays);
    var workDaysEl = doc.getElementById('sev-workdays');
    if (workDaysEl) workDaysEl.value = String(parsed.workDays3m);
    var totalEl = doc.getElementById('sev-wagetotal');
    if (totalEl) totalEl.value = parsed.wageTotal3m > 0 ? String(parsed.wageTotal3m) : '';
    var periodEl = doc.getElementById('sev-period');
    if (periodEl) periodEl.value = String(parsed.periodDays);
    var under15El = doc.getElementById('sev-under15');
    if (under15El) under15El.checked = parsed.under15h;
    return parsed;
  }

  /* 주소창을 지금 입력값으로 맞춘다 — 그 주소를 복사·공유하면 같은 입력이 열린다 */
  function syncSeveranceUrl(doc) {
    var loc = root.location;
    var hist = root.history;
    if (!loc || !hist || !hist.replaceState) return '';
    var query = Calc.severanceParams(currentSeveranceOpts(doc));
    var url = loc.pathname + (query ? '?' + query : '');
    try {
      hist.replaceState(null, '', url);
    } catch (e) {
      return '';
    }
    return url;
  }

  function severanceShareUrl(doc) {
    var loc = root.location;
    if (!loc) return '';
    var origin = loc.origin || ((loc.protocol || 'https:') + '//' + (loc.host || 'rodns0011.github.io'));
    var path = loc.pathname || '/ildang-calc/toejikgeum.html';
    var query = Calc.severanceParams(currentSeveranceOpts(doc));
    return origin + path + (query ? '?' + query : '');
  }

  function copySeveranceResult(doc) {
    var status = doc.getElementById('s-copy-status');
    var text = Calc.severanceSummaryText(lastSeverance);
    if (!text) {
      setText(status, '먼저 일당을 입력해 주세요.');
      return '';
    }
    copyTextTo(doc, text, status);
    return text;
  }

  /* 결과 공유 — 휴대폰은 공유 시트(카톡 등), 지원하지 않으면 결과와 링크를 복사 */
  function shareSeveranceResult(doc) {
    var status = doc.getElementById('s-share-status');
    var text = Calc.severanceSummaryText(lastSeverance);
    if (!text) {
      setText(status, '먼저 일당을 입력해 주세요.');
      return '';
    }
    var url = severanceShareUrl(doc);
    var nav = root.navigator;

    if (nav && nav.share) {
      nav.share({ title: '일용직 퇴직금 계산 결과', text: text, url: url }).then(function () {
        setText(status, '공유했습니다.');
      }, function () {
        setText(status, '');
      });
      return url;
    }

    if (nav && nav.clipboard && nav.clipboard.writeText) {
      nav.clipboard.writeText(text + ' ' + url).then(function () {
        setText(status, '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.');
      }, function () {
        setText(status, fallbackCopy(doc, text + ' ' + url)
          ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
          : '복사하지 못했습니다. 주소창의 링크를 직접 복사해 주세요.');
      });
      return url;
    }

    setText(status, fallbackCopy(doc, text + ' ' + url)
      ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
      : '주소창의 링크를 복사하면 같은 결과가 열립니다.');
    return url;
  }

  function renderSeverance(doc) {
    var dayWageEl = doc.getElementById('sev-wage');
    var workDaysEl = doc.getElementById('sev-workdays');
    var serviceEl = doc.getElementById('sev-service');
    var totalEl = doc.getElementById('sev-wagetotal');
    var periodEl = doc.getElementById('sev-period');
    var under15El = doc.getElementById('sev-under15');

    var r = Calc.computeSeverance({
      dayWage: dayWageEl ? dayWageEl.value : 0,
      workDays3m: workDaysEl ? workDaysEl.value : 60,
      serviceDays: serviceEl ? serviceEl.value : 0,
      wageTotal3m: totalEl ? totalEl.value : 0,
      periodDays: periodEl ? periodEl.value : 92,
      under15h: isChecked(under15El)
    });

    setText(doc.getElementById('sev-amount'), Calc.formatWon(r.severance) + '원');
    setText(doc.getElementById('sev-average'), Calc.formatWon(r.averageWage) + '원');
    setText(doc.getElementById('sev-applied'), Calc.formatWon(r.appliedWage) + '원');
    setText(doc.getElementById('sev-service-text'), r.serviceText);
    setText(doc.getElementById('sev-wagetotal-out'), Calc.formatWon(r.wageTotal3m) + '원');

    var status = doc.getElementById('sev-status');
    if (status) {
      if (r.dayWage <= 0) {
        status.textContent = '일당을 입력하면 예상 퇴직금을 계산합니다.';
        removeClass(status, 'ok');
      } else if (r.under15h) {
        status.textContent = '1주 소정근로시간이 15시간 미만이면 법정 퇴직금 대상이 아닙니다. 15시간 이상인 기간만 합산해 판단하세요.';
        removeClass(status, 'ok');
      } else if (!r.eligible) {
        status.textContent = '재직 ' + r.serviceText + ' — 계속근로 1년 미만이라 법정 퇴직금이 발생하지 않습니다. 1년까지 ' + Calc.formatWon(r.daysToYear) + '일 남았습니다.';
        removeClass(status, 'ok');
      } else {
        status.textContent = '지급 대상입니다. 재직 ' + r.serviceText + ' 기준 예상 퇴직금은 세전 ' + Calc.formatWon(r.severance) + '원입니다.';
        addClass(status, 'ok');
      }
    }

    var appliedNote = doc.getElementById('sev-applied-note');
    if (appliedNote) {
      appliedNote.textContent = r.dayWage > 0
        ? (r.usedStandardWage ? '통상임금 적용 — 평균임금보다 큽니다' : '평균임금 적용')
        : '—';
    }

    var notes = doc.getElementById('sev-notes');
    if (notes) {
      notes.innerHTML = '';
      for (var i = 0; i < r.notes.length; i++) {
        var li = doc.createElement('li');
        li.textContent = r.notes[i];
        notes.appendChild(li);
      }
    }
    lastSeverance = r;
    syncSeveranceUrl(doc);
    return r;
  }

  function initSeverance(doc) {
    var ids = ['sev-wage', 'sev-workdays', 'sev-service', 'sev-wagetotal', 'sev-period', 'sev-under15'];
    for (var i = 0; i < ids.length; i++) {
      var el = doc.getElementById(ids[i]);
      if (!el || !el.addEventListener) continue;
      el.addEventListener('input', function () { renderSeverance(doc); });
      el.addEventListener('change', function () { renderSeverance(doc); });
    }
    var copyBtn = doc.getElementById('s-copy-result');
    if (copyBtn && copyBtn.addEventListener) {
      copyBtn.addEventListener('click', function () { copySeveranceResult(doc); });
    }
    var shareBtn = doc.getElementById('s-share-result');
    if (shareBtn && shareBtn.addEventListener) {
      shareBtn.addEventListener('click', function () { shareSeveranceResult(doc); });
    }
    applySeveranceUrlParams(doc);
    renderSeverance(doc);
  }

  /* ── 3. 4대보험료 계산기 ───────────────────────────────── */
  /* 현재 입력 상태 — 공유 링크에 실어 보낸다 */
  function currentInsuranceOpts(doc) {
    var wageEl = doc.getElementById('ins-wage');
    var enrolledEl = doc.getElementById('ins-enrolled');
    return {
      monthlyWage: wageEl ? wageEl.value : '',
      insured: enrolledEl ? isChecked(enrolledEl) : true
    };
  }

  /* 주소의 ?insw=..&inse=0 를 입력값으로 되돌린다 (공유받은 4대보험 링크) */
  function applyInsuranceUrlParams(doc) {
    var loc = root.location;
    var parsed = Calc.parseInsuranceParams(loc && loc.search ? loc.search : '');
    if (!parsed) return null;
    var wageEl = doc.getElementById('ins-wage');
    if (wageEl) wageEl.value = String(parsed.monthlyWage);
    var enrolledEl = doc.getElementById('ins-enrolled');
    if (enrolledEl) enrolledEl.checked = parsed.insured;
    return parsed;
  }

  /* 주소창을 지금 입력값으로 맞춘다 — 그 주소를 복사·공유하면 같은 입력이 열린다 */
  function syncInsuranceUrl(doc) {
    var loc = root.location;
    var hist = root.history;
    if (!loc || !hist || !hist.replaceState) return '';
    var query = Calc.insuranceParams(currentInsuranceOpts(doc));
    var url = loc.pathname + (query ? '?' + query : '');
    try {
      hist.replaceState(null, '', url);
    } catch (e) {
      return '';
    }
    return url;
  }

  function insuranceShareUrl(doc) {
    var loc = root.location;
    if (!loc) return '';
    var origin = loc.origin || ((loc.protocol || 'https:') + '//' + (loc.host || 'rodns0011.github.io'));
    var path = loc.pathname || '/ildang-calc/insurance.html';
    var query = Calc.insuranceParams(currentInsuranceOpts(doc));
    return origin + path + (query ? '?' + query : '');
  }

  function copyInsuranceResult(doc) {
    var status = doc.getElementById('i-copy-status');
    var text = Calc.insuranceSummaryText(lastInsurance);
    if (!text) {
      setText(status, '먼저 월 보수를 입력해 주세요.');
      return '';
    }
    copyTextTo(doc, text, status);
    return text;
  }

  /* 결과 공유 — 휴대폰은 공유 시트(카톡 등), 지원하지 않으면 결과와 링크를 복사 */
  function shareInsuranceResult(doc) {
    var status = doc.getElementById('i-share-status');
    var text = Calc.insuranceSummaryText(lastInsurance);
    if (!text) {
      setText(status, '먼저 월 보수를 입력해 주세요.');
      return '';
    }
    var url = insuranceShareUrl(doc);
    var nav = root.navigator;

    if (nav && nav.share) {
      nav.share({ title: '일용직 4대보험 계산 결과', text: text, url: url }).then(function () {
        setText(status, '공유했습니다.');
      }, function () {
        setText(status, '');
      });
      return url;
    }

    if (nav && nav.clipboard && nav.clipboard.writeText) {
      nav.clipboard.writeText(text + ' ' + url).then(function () {
        setText(status, '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.');
      }, function () {
        setText(status, fallbackCopy(doc, text + ' ' + url)
          ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
          : '복사하지 못했습니다. 주소창의 링크를 직접 복사해 주세요.');
      });
      return url;
    }

    setText(status, fallbackCopy(doc, text + ' ' + url)
      ? '공유할 수 없는 브라우저라 결과와 링크를 복사했습니다.'
      : '주소창의 링크를 복사하면 같은 결과가 열립니다.');
    return url;
  }

  function renderInsurance(doc) {
    var wageEl = doc.getElementById('ins-wage');
    var enrolledEl = doc.getElementById('ins-enrolled');
    var r = Calc.computeInsurance({
      monthlyWage: wageEl ? wageEl.value : 0,
      insured: enrolledEl ? isChecked(enrolledEl) : true,
      employmentInsurance: true
    });

    setText(doc.getElementById('ins-total'), Calc.formatWon(r.totalDeduction) + '원');
    setText(doc.getElementById('ins-net'), Calc.formatWon(r.net) + '원');
    setText(doc.getElementById('ins-rate'), r.monthlyWage > 0 ? r.effectiveRate + '%' : '0%');
    setText(doc.getElementById('v-ins-pension'), Calc.formatWon(r.nationalPension) + '원');
    setText(doc.getElementById('v-ins-health'), Calc.formatWon(r.healthInsurance) + '원');
    setText(doc.getElementById('v-ins-ltc'), Calc.formatWon(r.longTermCare) + '원');
    setText(doc.getElementById('v-ins-employ'), Calc.formatWon(r.employment) + '원');
    setText(doc.getElementById('v-ins-total'), Calc.formatWon(r.totalDeduction) + '원');
    setText(doc.getElementById('v-ins-net'), Calc.formatWon(r.net) + '원');

    var basis = doc.getElementById('ins-basis');
    if (basis) {
      if (r.monthlyWage > 0) {
        basis.textContent = '월 보수 ' + Calc.formatWon(r.monthlyWage) + '원 · ' +
          (r.insured ? '국민연금·건강보험 가입' : '국민연금·건강보험 미가입') + ' · 고용보험 포함' +
          (r.insured ? ' · 국민연금 기준소득월액 ' + Calc.formatWon(r.pensionBase) + '원' : '');
      } else {
        basis.textContent = '월 보수를 입력하면 4대보험료와 공제 후 금액을 계산합니다.';
      }
    }

    dimZero(doc.getElementById('v-ins-pension'), r.nationalPension);
    dimZero(doc.getElementById('v-ins-health'), r.healthInsurance);
    dimZero(doc.getElementById('v-ins-ltc'), r.longTermCare);
    dimZero(doc.getElementById('v-ins-employ'), r.employment);

    var notes = doc.getElementById('ins-notes');
    if (notes) {
      notes.innerHTML = '';
      for (var i = 0; i < r.notes.length; i++) {
        var li = doc.createElement('li');
        li.textContent = r.notes[i];
        notes.appendChild(li);
      }
    }
    lastInsurance = r;
    syncInsuranceUrl(doc);
    return r;
  }

  function initInsurance(doc) {
    var watched = [];
    var wage = doc.getElementById('ins-wage');
    var enrolled = doc.getElementById('ins-enrolled');
    if (wage) watched.push(wage);
    if (enrolled) watched.push(enrolled);

    var presets = doc.querySelectorAll ? doc.querySelectorAll('[data-ins-wage]') : [];
    for (var p = 0; p < presets.length; p++) {
      (function (btn) {
        if (!btn.addEventListener) return;
        btn.addEventListener('click', function () {
          var v = btn.getAttribute ? btn.getAttribute('data-ins-wage') : btn.dataset && btn.dataset.insWage;
          if (wage) { wage.value = String(v); }
          renderInsurance(doc);
        });
      })(presets[p]);
    }

    for (var k = 0; k < watched.length; k++) {
      if (!watched[k].addEventListener) continue;
      var eventName = (watched[k].type === 'checkbox') ? 'change' : 'input';
      watched[k].addEventListener(eventName, function () { renderInsurance(doc); });
      watched[k].addEventListener((eventName === 'input') ? 'change' : 'input', function () { renderInsurance(doc); });
    }
    var copyBtn = doc.getElementById('i-copy-result');
    if (copyBtn && copyBtn.addEventListener) {
      copyBtn.addEventListener('click', function () { copyInsuranceResult(doc); });
    }
    var shareBtn = doc.getElementById('i-share-result');
    if (shareBtn && shareBtn.addEventListener) {
      shareBtn.addEventListener('click', function () { shareInsuranceResult(doc); });
    }
    applyInsuranceUrlParams(doc);
    renderInsurance(doc);
  }

  function init(doc) {
    doc = doc || root.document;
    if (!doc || !doc.getElementById) return;
    if (doc.getElementById('calc-index')) initIndex(doc);
    if (doc.getElementById('calc-toejik')) initToejik(doc);
    if (doc.getElementById('calc-insurance')) initInsurance(doc);
    if (doc.getElementById('calc-severance')) initSeverance(doc);
  }

  root.IldangApp = {
    renderIndex: renderIndex,
    initIndex: initIndex,
    renderToejik: renderToejik,
    initToejik: initToejik,
    renderInsurance: renderInsurance,
    initInsurance: initInsurance,
    renderSeverance: renderSeverance,
    initSeverance: initSeverance,
    applyPreset: applyPreset,
    copyResult: copyResult,
    shareResult: shareResult,
    copyToejikResult: copyToejikResult,
    shareToejikResult: shareToejikResult,
    copySeveranceResult: copySeveranceResult,
    shareSeveranceResult: shareSeveranceResult,
    copyInsuranceResult: copyInsuranceResult,
    shareInsuranceResult: shareInsuranceResult,
    applyUrlParams: applyUrlParams,
    syncUrl: syncUrl,
    applyToejikUrlParams: applyToejikUrlParams,
    syncToejikUrl: syncToejikUrl,
    applySeveranceUrlParams: applySeveranceUrlParams,
    syncSeveranceUrl: syncSeveranceUrl,
    applyInsuranceUrlParams: applyInsuranceUrlParams,
    syncInsuranceUrl: syncInsuranceUrl,
    lastResult: function () { return lastResult; },
    init: init
  };

  if (typeof document !== 'undefined' && document.addEventListener) {
    document.addEventListener('DOMContentLoaded', function () { init(document); });
  }
})(typeof window !== 'undefined' ? window : this);
