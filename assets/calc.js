/*!
 * 일당계산소 — 계산 엔진
 * 작성: 일당계산소 (자체 작성, 외부 라이브러리 없음)
 * 기준일: 2026-12-05
 *
 * 계산 근거
 *  - 소득세법 제47조 제2항: 일용근로자 근로소득공제 1일 150,000원
 *  - 소득세법 제129조 제1항 제4호: 일용근로자 원천징수세율 6%
 *  - 소득세법 제59조 제2항: 일용근로자 근로소득세액공제 산출세액의 55%
 *  - 소득세법 제86조 제1호: 원천징수세액 1,000원 미만 소액부징수
 *  - 지방세법 제103조의13: 지방소득세 = 소득세의 10%
 *  - 국세청 원천세과-240(2012.5.2.): 일괄지급 시 일별 세액을 계산해 합산
 *  - 국세청 법인46013-343(1997.2.1.): 소액부징수는 지급 시점의 세액 합계 기준
 *  - 고용보험법: 일용근로자도 적용, 근로자 부담 실업급여 0.9%(2022.7.1.~)
 *  - 2026년 보험료율: 국민연금 9.5%(근로자 4.75%), 건강보험 7.19%(근로자 3.595%),
 *    장기요양 0.9448%(건강보험료의 13.14%)
 *  - 건설근로자공제회: 퇴직공제부금 일액 6,500원 → 8,700원(2026.4.1. 이후 입찰공고)
 *  - 근로자퇴직급여 보장법 §4① 단서: 계속근로 1년 미만·4주 평균 1주 15시간 미만은 퇴직급여제도 설정 제외
 *  - 같은 법 §8①: 계속근로기간 1년에 대하여 30일분 이상의 평균임금
 *  - 같은 법 §9①: 지급사유 발생일부터 14일 이내 지급 / §10: 3년 시효
 *  - 근로기준법 §2①6호: 평균임금 = 산정사유 전 3개월 임금총액 ÷ 그 기간 총일수
 *  - 근로기준법 §2②: 그 금액이 통상임금보다 적으면 통상임금을 평균임금으로 본다
 *  - 퇴직금 = 1일 평균임금(또는 1일 통상임금) × 30일 × (재직일수 ÷ 365)
 */
(function (root) {
  'use strict';

  var RATES = {
    baseDate: '2026-12-08',
    taxYear: 2026,
    dailyDeduction: 150000,     // 소득세법 §47② 일용근로자 1일 근로소득공제
    smallAmountLimit: 1000,     // 소득세법 §86① 소액부징수 기준
    pensionFloorMonthly: 410000, // 국민연금 기준소득월액 하한(2026.7.1.~2027.6.30.)
    /* 4대보험(사업장가입자 근로자 부담) — 2026년 요율
     *  국민연금 9.5%(근로자 4.75%): 국민연금법 부칙(법률 제20903호)
     *  건강보험 7.19%(근로자 3.595%): 국민건강보험법 시행령 §44, 보건복지부 2025.8.28. 결정
     *  장기요양 0.9448%(건강보험료의 13.14%): 노인장기요양보험법 시행령 §4
     *  고용보험 실업급여 1.8%(근로자 0.9%): 보험료징수법 시행령 §12
     *  건강보험 보수월액 하한 280,667원(월 보험료 20,160원), 상한 127,725,731원
     *  출처: 4대사회보험 정보연계센터 2026년 기준 고시 */
    healthFloorMonthly: 280667,
    healthCeilingMonthly: 127725731,
    pensionCeilingMonthly: 6590000,
    insuranceBaseDate: '2026-12-08'
  };

  /* 퇴직공제 적립분(퇴직공제금 산정 대상). 부가금은 제외.
   * 1998~2006 / 2007 / 2008~2017 / 2018~2020.5.26 / 2020.5.27~2026.3.31 / 2026.4.1.~
   * 출처: 건설산업연구원 건설정책리뷰 2021-04, 고용노동부·국토교통부 2026.3.30. 발표 */
  var TOEJIK_TIERS = [
    { id: 'after2026', label: '2026년 4월 1일 이후 발주·입찰공고', unit: 8200, total: 8700, note: '부가금 500원 포함 총 8,700원' },
    { id: 'from2020', label: '2020년 5월 27일 ~ 2026년 3월 31일', unit: 6200, total: 6500, note: '부가금 300원 포함 총 6,500원' },
    { id: 'from2018', label: '2018년 ~ 2020년 5월 26일', unit: 4800, total: 5000, note: '부가금 200원 포함 총 5,000원' },
    { id: 'from2008', label: '2008년 ~ 2017년', unit: 4000, total: 4000, note: '2012년 4월부터 부가금 200원 별도' },
    { id: 'y2007', label: '2007년', unit: 3000, total: 3100, note: '부가금 100원 포함 총 3,100원' },
    { id: 'from1998', label: '1998년 ~ 2006년', unit: 2000, total: 2100, note: '부가금 100원 포함 총 2,100원' }
  ];

  /* 특별퇴직공제금 — 적립일수 구간별 추가 지급 (건설근로자공제회, 2026-09-30 4년 구간 신설)
   * 1년 = 252일 환산(시행규칙 제18조). 퇴직공제금을 청구하면 별도 신청 없이 함께 지급된다. */
  var TOEJIK_SPECIAL = [
    { minDays: 1008, amount: 100000, label: '4년 이상 7년 미만' },
    { minDays: 1764, amount: 300000, label: '7년 이상 10년 미만' },
    { minDays: 2520, amount: 500000, label: '10년 이상 15년 미만' },
    { minDays: 3780, amount: 1000000, label: '15년 이상' }
  ];

  function specialToejik(totalDays) {
    var d = Math.max(0, Math.floor(num(totalDays, 0)));
    var cur = null;
    var next = null;
    for (var i = 0; i < TOEJIK_SPECIAL.length; i++) {
      if (d >= TOEJIK_SPECIAL[i].minDays) cur = TOEJIK_SPECIAL[i];
      else if (!next) next = TOEJIK_SPECIAL[i];
    }
    return {
      amount: cur ? cur.amount : 0,
      label: cur ? cur.label : '',
      nextDays: next ? next.minDays - d : 0,
      nextAmount: next ? next.amount : 0
    };
  }

  function num(value, fallback) {
    if (value === null || value === undefined) return fallback;
    var cleaned = String(value).replace(/[^0-9.\-]/g, '');
    var n = parseFloat(cleaned);
    if (!isFinite(n)) return fallback;
    return n;
  }

  function clampInt(value, min, max, fallback) {
    var n = Math.floor(num(value, fallback));
    if (!isFinite(n)) return fallback;
    if (n < min) return min;
    if (n > max) return max;
    return n;
  }

  function floorTo(value, unit) {
    var u = unit || 1;
    return Math.floor(value / u) * u;
  }

  /* 정수 비율 계산: 소수점 오차 없이 원 단위 미만을 버린다 */
  function rate(amount, numerator, denominator) {
    return Math.floor((amount * numerator) / denominator);
  }

  /* 일용근로소득: 하루치 소득세(원 단위 절사, 10원 단수는 지급 단위에서 처리)
   * (일당 - 150,000) × 6% × (1 - 55%) = (일당 - 150,000) × 2.7% */
  function incomeTaxPerDay(dayWage) {
    var base = Math.max(0, dayWage - RATES.dailyDeduction);
    return rate(base, 27, 1000);
  }

  /* 일용직 급여 계산
   * opts = { dayWage, days, payMode:'daily'|'lump', incomeType:'employee'|'business33',
   *          employmentInsurance:boolean, pensionHealth:boolean } */
  function computePay(opts) {
    var o = opts || {};
    var dayWage = Math.max(0, Math.floor(num(o.dayWage, 0)));
    var days = clampInt(o.days, 1, 31, 1);
    var payMode = o.payMode === 'lump' ? 'lump' : 'daily';
    var incomeType = o.incomeType === 'business33' ? 'business33' : 'employee';
    var withEmployment = o.employmentInsurance !== false;
    var withPensionHealth = !!o.pensionHealth && incomeType === 'employee';

    var grossPerDay = dayWage;
    var grossTotal = dayWage * days;

    var result = {
      dayWage: dayWage,
      days: days,
      grossPerDay: grossPerDay,
      grossTotal: grossTotal,
      incomeTax: 0,
      localTax: 0,
      employmentInsurance: 0,
      nationalPension: 0,
      healthInsurance: 0,
      longTermCare: 0,
      totalDeduction: 0,
      netTotal: 0,
      netPerDay: 0,
      perDayTax: 0,
      incomeType: incomeType,
      payMode: payMode,
      pensionBase: 0,
      pensionFloorApplied: false,
      notes: []
    };

    if (incomeType === 'business33') {
      /* 사업소득 3.3% (소득세 3% + 지방소득세 0.3%) — 소액부징수 없음 */
      result.incomeTax = floorTo(rate(grossTotal, 3, 100), 10);
      result.localTax = floorTo(rate(result.incomeTax, 1, 10), 10);
      result.perDayTax = floorTo(rate(result.incomeTax, 1, days), 1);
      result.notes.push('사업소득(3.3%)은 소액부징수 규정이 적용되지 않아 일당이 낮아도 소득세가 원천징수됩니다. 다음 해 5월 종합소득세 신고에서 정산합니다.');
      result.notes.push('사업소득으로 신고되면 근로자가 아니어서 이 계산기에서는 고용보험·퇴직공제를 반영하지 않습니다. 실제 계약 형태가 다르면 사업장에 소득 구분을 확인해 주세요.');
    } else {
      var perDay = incomeTaxPerDay(dayWage);
      result.perDayTax = perDay;

      if (payMode === 'daily') {
        /* 매일 지급: 지급 건마다 10원 단수 처리 후 소액부징수 판정 */
        var perPayment = floorTo(perDay, 10);
        if (perPayment < RATES.smallAmountLimit) perPayment = 0;
        result.incomeTax = perPayment * days;
        result.localTax = perPayment > 0 ? floorTo(rate(perPayment, 1, 10), 10) * days : 0;

        if (perDay > 0 && perPayment === 0) {
          result.notes.push('일당 ' + formatWon(dayWage) + '원의 하루치 소득세는 ' + formatWon(perDay) +
            '원으로 1,000원 미만이어서 소액부징수(소득세법 제86조)로 원천징수되지 않습니다.');
        }
      } else {
        /* 일괄 지급: 일별 세액을 계산해 합산한 뒤 10원 단수 처리, 합계로 소액부징수 판정 */
        var sum = floorTo(perDay * days, 10);
        if (sum < RATES.smallAmountLimit) sum = 0;
        result.incomeTax = sum;
        result.localTax = sum > 0 ? floorTo(rate(sum, 1, 10), 10) : 0;

        if (perDay > 0 && perDay < RATES.smallAmountLimit && result.incomeTax > 0) {
          result.notes.push('하루치 소득세는 ' + formatWon(perDay) + '원이지만 ' + days +
            '일분을 한꺼번에 지급하면 합계 ' + formatWon(result.incomeTax) +
            '원이 되어 소득세가 원천징수됩니다(지급 시점 합계 기준).');
        }
        if (perDay > 0 && result.incomeTax === 0) {
          result.notes.push(days + '일분을 합쳐도 소득세 합계가 1,000원 미만이라 소액부징수로 원천징수되지 않습니다.');
        }
      }
    }

    if (withEmployment && incomeType === 'employee') {
      result.employmentInsurance = rate(grossTotal, 9, 1000);
    }

    if (withPensionHealth) {
      var monthly = grossTotal; /* 한 사업장에서 이번 달 받는 보수로 보는 단순 가정 */
      var base = Math.max(floorTo(monthly, 1000), RATES.pensionFloorMonthly);
      result.pensionBase = base;
      result.pensionFloorApplied = base > floorTo(monthly, 1000);
      result.nationalPension = floorTo(rate(base, 475, 10000), 10);
      result.healthInsurance = rate(monthly, 3595, 100000);
      result.longTermCare = rate(result.healthInsurance, 1314, 10000);
      result.notes.push('국민연금·건강보험은 1개월 이상 근로하면서 월 8일 이상(또는 월 60시간 이상) 일할 때 가입 대상입니다. 위 금액은 이번 달 보수 전액을 기준으로 한 추정치이며, 실제 고지는 사업장 신고 내용에 따릅니다.');
      if (result.pensionFloorApplied) {
        result.notes.push('이번 달 보수가 국민연금 기준소득월액 하한(41만 원)보다 낮아 하한을 적용했습니다.');
      }
    }

    result.totalDeduction = result.incomeTax + result.localTax + result.employmentInsurance +
      result.nationalPension + result.healthInsurance + result.longTermCare;
    result.netTotal = Math.max(0, grossTotal - result.totalDeduction);
    result.netPerDay = days > 0 ? Math.floor(result.netTotal / days) : 0;
    result.healthTotal = result.healthInsurance + result.longTermCare;
    return result;
  }

  /* 4대보험료(사업장가입자 근로자 부담) — 2026년 요율
   * opts = { monthlyWage, insured:boolean(국민연금·건강보험 가입), employmentInsurance:boolean }
   *  - 국민연금: 기준소득월액(천원 미만 절사, 41만~659만원) × 4.75%, 10원 미만 절사
   *  - 건강보험: 보수월액(하한 280,667원·상한 127,725,731원) × 3.595%, 10원 미만 절사
   *  - 장기요양: 건강보험료 × 13.14%(=0.9448%/7.19%), 10원 미만 절사
   *  - 고용보험: 보수월액 × 0.9%, 10원 미만 절사 (일용근로자도 하루만 일해도 적용)
   */
  function computeInsurance(opts) {
    var o = opts || {};
    var monthly = Math.max(0, Math.floor(num(o.monthlyWage, 0)));
    var insured = o.insured !== false;
    var withEmployment = o.employmentInsurance !== false;
    var r = {
      monthlyWage: monthly,
      insured: insured,
      employmentInsurance: false,
      pensionBase: 0,
      pensionFloorApplied: false,
      pensionCeilingApplied: false,
      nationalPension: 0,
      healthBase: 0,
      healthFloorApplied: false,
      healthInsurance: 0,
      longTermCare: 0,
      employment: 0,
      totalDeduction: 0,
      net: 0,
      effectiveRate: 0,
      notes: []
    };
    if (monthly <= 0) return r;

    if (withEmployment) {
      r.employmentInsurance = true;
      r.employment = floorTo(rate(monthly, 9, 1000), 10);
    }

    if (insured) {
      var base = floorTo(monthly, 1000);
      if (base < RATES.pensionFloorMonthly) {
        base = RATES.pensionFloorMonthly;
        r.pensionFloorApplied = true;
      }
      if (base > RATES.pensionCeilingMonthly) {
        base = RATES.pensionCeilingMonthly;
        r.pensionCeilingApplied = true;
      }
      r.pensionBase = base;
      r.nationalPension = floorTo(rate(base, 475, 10000), 10);

      var hbase = monthly;
      if (hbase < RATES.healthFloorMonthly) {
        hbase = RATES.healthFloorMonthly;
        r.healthFloorApplied = true;
      }
      if (hbase > RATES.healthCeilingMonthly) hbase = RATES.healthCeilingMonthly;
      r.healthBase = hbase;
      r.healthInsurance = floorTo(rate(hbase, 3595, 100000), 10);
      r.longTermCare = floorTo(rate(r.healthInsurance, 1314, 10000), 10);

      if (r.pensionFloorApplied) {
        r.notes.push('월 보수가 국민연금 기준소득월액 하한(41만 원)보다 낮아 하한을 적용했습니다. 2026.7.1.~2027.6.30. 기준입니다.');
      }
      if (r.pensionCeilingApplied) {
        r.notes.push('월 보수가 국민연금 기준소득월액 상한(659만 원)을 넘어 상한을 적용했습니다.');
      }
      if (r.healthFloorApplied) {
        r.notes.push('월 보수가 건강보험 보수월액 하한(280,667원)보다 낮아 하한을 적용했습니다. 이때 월 보험료는 근로자 10,080원입니다.');
      }
    } else {
      r.notes.push('국민연금·건강보험에 가입되지 않은 경우로 계산했습니다. 월 8일 이상 근무 등 가입 요건을 채우면 가입 대상이 될 수 있습니다.');
    }

    r.totalDeduction = r.nationalPension + r.healthInsurance + r.longTermCare + r.employment;
    r.net = Math.max(0, monthly - r.totalDeduction);
    r.effectiveRate = monthly > 0 ? Math.round((r.totalDeduction / monthly) * 1000) / 10 : 0;
    return r;
  }

  /* 4대보험 계산 결과 한 줄 요약 */
  function insuranceSummaryText(r) {
    if (!r || !r.monthlyWage) return '';
    return '월 보수 ' + formatWon(r.monthlyWage) + '원 · ' +
      (r.insured ? '국민연금·건강보험 가입' : '국민연금·건강보험 미가입') +
      (r.employmentInsurance ? ' · 고용보험 포함' : '') +
      ' → 근로자 부담 ' + formatWon(r.totalDeduction) + '원 (공제 후 ' +
      formatWon(r.net) + '원, 실효 ' + r.effectiveRate + '%)';
  }

  /* 4대보험 결과를 링크로 공유하기 위한 주소 파라미터
   * (?insw=2000000&inse=0) — 월 보수는 항상, 국민연금·건강보험 가입 해제(inse=0)는 체크를 풀었을 때만 싣는다.
   *  insw 월 보수(세전) · inse 국민연금·건강보험 미가입(기본 가입) */
  function insuranceParams(opts) {
    var o = opts || {};
    var parts = ['insw=' + clampInt(o.monthlyWage, 0, 100000000, 0)];
    if (o.insured === false) parts.push('inse=0');
    return parts.join('&');
  }

  /* 공유받은 4대보험 링크의 파라미터를 입력값으로 되돌린다. 월 보수가 없으면 null */
  function parseInsuranceParams(search) {
    var q = String(search || '');
    var at = q.indexOf('?');
    if (at >= 0) q = q.slice(at + 1);
    at = q.indexOf('#');
    if (at >= 0) q = q.slice(0, at);
    if (!q) return null;

    var map = {};
    var pairs = q.split('&');
    for (var i = 0; i < pairs.length; i++) {
      if (!pairs[i]) continue;
      var eq = pairs[i].indexOf('=');
      if (eq < 0) continue;
      map[decodeURIComponent(pairs[i].slice(0, eq))] = decodeURIComponent(pairs[i].slice(eq + 1));
    }

    if (map.insw === undefined || map.insw === '') return null;
    var wage = num(map.insw, NaN);
    if (isNaN(wage) || wage < 0) return null;

    return {
      monthlyWage: clampInt(wage, 0, 100000000, 0),
      insured: map.inse !== '0'
    };
  }

  /* 일용직·일급제 퇴직금 (2026년 기준)
   * opts = { dayWage, workDays3m, periodDays(89~92), serviceDays, wageTotal3m, under15h }
   *  - dayWage: 1일 통상임금(일급제라면 일당)
   *  - 평균임금 = 3개월 임금총액 ÷ 3개월 총일수(월력상 89~92일, 기본 92일)
   *  - 3개월 임금총액: 직접 입력이 있으면 그 값, 없으면 일당 × 3개월 근무일수
   *  - 적용 1일 임금 = max(평균임금, 1일 통상임금) — 근로기준법 §2②
   *  - 퇴직금 = 적용 1일 임금 × 30 × 재직일수 ÷ 365 (1원 미만 절사)
   *  - 지급 대상: 재직일수 365일 이상이고 4주 평균 1주 소정근로시간이 15시간 이상
   */
  function computeSeverance(opts) {
    var o = opts || {};
    var dayWage = clampInt(o.dayWage, 0, 10000000, 0);
    var workDays = clampInt(o.workDays3m, 0, 92, 60);
    var periodDays = clampInt(o.periodDays, 89, 92, 92);
    var serviceDays = clampInt(o.serviceDays, 0, 36500, 0);
    var under15h = !!o.under15h;
    var customTotal = Math.max(0, Math.floor(num(o.wageTotal3m, 0)));
    var usedCustomTotal = customTotal > 0;
    var wageTotal = usedCustomTotal ? customTotal : dayWage * workDays;

    var averageWage = periodDays > 0 ? Math.floor(wageTotal / periodDays) : 0;
    var appliedWage = Math.max(averageWage, dayWage);
    var usedStandardWage = dayWage > averageWage;
    var eligible = serviceDays >= 365 && !under15h && dayWage > 0;
    var severance = eligible ? Math.floor((appliedWage * 30 * serviceDays) / 365) : 0;

    var years = Math.floor(serviceDays / 365);
    var restDays = serviceDays % 365;
    var serviceText = years > 0
      ? years + '년' + (restDays > 0 ? ' ' + formatWon(restDays) + '일' : '')
      : formatWon(restDays) + '일';

    var r = {
      dayWage: dayWage,
      workDays3m: workDays,
      periodDays: periodDays,
      serviceDays: serviceDays,
      wageTotal3m: wageTotal,
      usedCustomTotal: usedCustomTotal,
      averageWage: averageWage,
      appliedWage: appliedWage,
      usedStandardWage: usedStandardWage,
      under15h: under15h,
      eligible: eligible,
      severance: severance,
      daysToYear: serviceDays < 365 ? 365 - serviceDays : 0,
      serviceText: serviceText,
      notes: []
    };

    if (under15h) {
      r.notes.push('4주간을 평균해 1주 소정근로시간이 15시간 미만이면 법정 퇴직금 대상이 아닙니다(근로자퇴직급여 보장법 제4조 제1항 단서).');
    }
    if (dayWage <= 0) {
      r.notes.push('일당을 입력하면 퇴직금을 계산합니다.');
    } else if (serviceDays < 365) {
      r.notes.push('계속근로기간이 1년 미만이라 법정 퇴직금은 발생하지 않습니다. 1년까지 ' + formatWon(r.daysToYear) + '일 남았습니다(근로관계가 끊기지 않고 이어질 때).');
    }
    if (eligible && usedStandardWage) {
      r.notes.push('평균임금 ' + formatWon(averageWage) + '원이 1일 통상임금 ' + formatWon(dayWage) +
        '원보다 적어 통상임금을 기준으로 계산했습니다(근로기준법 제2조 제2항). 일급제로 주 5일 일하면 이 경우가 흔합니다.');
    }
    if (eligible && !usedCustomTotal && workDays > 0) {
      r.notes.push('3개월 임금총액은 일당 × 근무일수로 계산했습니다. 주휴수당·연장수당·상여금을 받았다면 3개월 임금총액을 직접 넣어 주세요.');
    }
    if (usedCustomTotal) {
      r.notes.push('최근 3개월 임금총액을 직접 입력한 값으로 계산했습니다(3개월 총일수 ' + periodDays + '일).');
    }

    return r;
  }

  /* 퇴직금 계산 결과 한 줄 요약 */
  function severanceSummaryText(r) {
    if (!r || !r.dayWage) return '';
    if (!r.eligible) return '일당 ' + formatWon(r.dayWage) + '원 · 재직 ' + r.serviceText + ' → 지급 대상 요건 미충족';
    return '일당 ' + formatWon(r.dayWage) + '원 · 재직 ' + r.serviceText +
      ' → 예상 퇴직금 ' + formatWon(r.severance) + '원 (적용 1일 임금 ' + formatWon(r.appliedWage) + '원)';
  }

  /* 퇴직금 결과를 링크로 공유하기 위한 주소 파라미터
   * (?sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91&sevu=1) — 빈값·기본값(총일수 92일)은 뺀다.
   *  sevw 일당 · sevs 계속근로일수 · sevd 최근 3개월 근무일수 · sevt 3개월 임금총액(선택)
   *  sevp 3개월 총일수(89~92, 기본 92) · sevu 최근 4주 평균 주 15시간 미만 기간 있음 */
  function severanceParams(opts) {
    var o = opts || {};
    var parts = [
      'sevw=' + clampInt(o.dayWage, 0, 10000000, 0),
      'sevs=' + clampInt(o.serviceDays, 0, 36500, 0),
      'sevd=' + clampInt(o.workDays3m, 0, 92, 60)
    ];
    var total = Math.max(0, Math.floor(num(o.wageTotal3m, 0)));
    if (total > 0) parts.push('sevt=' + total);
    var period = clampInt(o.periodDays, 89, 92, 92);
    if (period !== 92) parts.push('sevp=' + period);
    if (o.under15h) parts.push('sevu=1');
    return parts.join('&');
  }

  /* 공유받은 퇴직금 링크의 파라미터를 입력값으로 되돌린다. 해당 항목이 없으면 null */
  function parseSeveranceParams(search) {
    var q = String(search || '');
    var at = q.indexOf('?');
    if (at >= 0) q = q.slice(at + 1);
    at = q.indexOf('#');
    if (at >= 0) q = q.slice(0, at);
    if (!q) return null;

    var map = {};
    var pairs = q.split('&');
    for (var i = 0; i < pairs.length; i++) {
      if (!pairs[i]) continue;
      var eq = pairs[i].indexOf('=');
      if (eq < 0) continue;
      map[decodeURIComponent(pairs[i].slice(0, eq))] = decodeURIComponent(pairs[i].slice(eq + 1));
    }

    var keys = ['sevw', 'sevs', 'sevd', 'sevt', 'sevp', 'sevu'];
    var found = false;
    for (var k = 0; k < keys.length; k++) {
      if (map[keys[k]] !== undefined) { found = true; break; }
    }
    if (!found) return null;

    return {
      dayWage: clampInt(map.sevw === undefined ? 0 : map.sevw, 0, 10000000, 0),
      serviceDays: clampInt(map.sevs === undefined ? 0 : map.sevs, 0, 36500, 0),
      workDays3m: clampInt(map.sevd === undefined ? 60 : map.sevd, 0, 92, 60),
      wageTotal3m: Math.max(0, Math.floor(num(map.sevt === undefined ? 0 : map.sevt, 0))),
      periodDays: clampInt(map.sevp === undefined ? 92 : map.sevp, 89, 92, 92),
      under15h: map.sevu === '1'
    };
  }

  /* 계산 과정 보기 — 화면 결과를 단계별 식으로 풀어 쓴다 */
  function explainPay(r) {
    if (!r) return [];
    var n = formatWon;
    var steps = [];
    steps.push('총 지급액 = 일당 ' + n(r.dayWage) + '원 × ' + r.days + '일 = ' + n(r.grossTotal) + '원');

    if (r.incomeType === 'business33') {
      steps.push('사업소득 원천징수 3% = ' + n(r.grossTotal) + '원 × 3% = ' + n(r.incomeTax) + '원 (10원 미만 절사)');
      steps.push('지방소득세 0.3% = 소득세의 10% = ' + n(r.localTax) + '원 (10원 미만 절사)');
      steps.push('사업소득은 소액부징수 규정이 없어 일당이 낮아도 원천징수됩니다.');
    } else {
      var taxable = Math.max(0, r.dayWage - RATES.dailyDeduction);
      steps.push('하루 과세 대상 = 일당 ' + n(r.dayWage) + '원 − 근로소득공제 ' + n(RATES.dailyDeduction) + '원 = ' + n(taxable) + '원');
      if (taxable > 0) {
        steps.push('하루 소득세 = ' + n(taxable) + '원 × 6% × (1 − 55%) ≈ ' + n(r.perDayTax) + '원 (실효 2.7%)');
      } else {
        steps.push('과세 대상이 0원이라 소득세·지방소득세가 발생하지 않습니다.');
      }
      if (r.payMode === 'daily') {
        var perPayment = floorTo(r.perDayTax, 10);
        steps.push('매일 지급: 하루 세액 10원 미만 절사 ' + n(perPayment) + '원 → ' +
          (perPayment < RATES.smallAmountLimit
            ? '1,000원 미만이라 소액부징수로 0원'
            : '1,000원 이상이라 원천징수') +
          ' → 소득세 합계 ' + n(r.incomeTax) + '원');
      } else {
        var sum = floorTo(r.perDayTax * r.days, 10);
        steps.push('한꺼번에 지급: ' + n(r.perDayTax) + '원 × ' + r.days + '일 = ' + n(sum) +
          '원 → ' + (sum < RATES.smallAmountLimit
            ? '1,000원 미만이라 소액부징수로 0원'
            : '1,000원 이상이라 원천징수') +
          ' → 소득세 합계 ' + n(r.incomeTax) + '원');
      }
      steps.push('지방소득세 = 소득세의 10% = ' + n(r.localTax) + '원 (10원 미만 절사)');
    }

    if (r.employmentInsurance > 0) {
      steps.push('고용보험 0.9% = ' + n(r.grossTotal) + '원 × 0.9% = ' + n(r.employmentInsurance) + '원');
    }
    if (r.nationalPension > 0) {
      steps.push('국민연금 4.75% = 기준소득월액 ' + n(r.pensionBase) + '원 기준 ' + n(r.nationalPension) + '원');
    }
    if (r.healthTotal > 0) {
      steps.push('건강보험 3.595% + 장기요양(건강보험료의 13.14%) = ' + n(r.healthTotal) + '원');
    }
    steps.push('실수령액 = ' + n(r.grossTotal) + '원 − 공제 합계 ' + n(r.totalDeduction) + '원 = ' + n(r.netTotal) + '원');
    return steps;
  }

  /* 퇴직공제금 적립 원금
   * opts = { days: { after2026: n, from2020: n, ... } } */
  function computeToejik(opts) {
    var o = opts || {};
    var daysMap = o.days || {};
    var totalDays = 0;
    var principal = 0;
    var rows = TOEJIK_TIERS.map(function (tier) {
      var d = clampInt(daysMap[tier.id], 0, 100000, 0);
      var amount = d * tier.unit;
      totalDays += d;
      principal += amount;
      return { id: tier.id, label: tier.label, unit: tier.unit, days: d, amount: amount };
    });
    return {
      rows: rows,
      totalDays: totalDays,
      principal: principal,
      meets252: totalDays >= 252,
      remaining: totalDays >= 252 ? 0 : 252 - totalDays,
      progressPercent: Math.min(100, Math.round((totalDays / 252) * 1000) / 10),
      special: specialToejik(totalDays)
    };
  }

  /* 청구 요건 판정 (건설근로자법 제14조 제1항)
   * opts = { totalDays: n, age: n | '' , retired: bool }
   *  - 적립일수 252일 이상: 건설업에서 퇴직하거나 만 60세에 이름 → 청구 가능 (제1호)
   *  - 적립일수 252일 미만: 만 65세 이상 → 청구 가능 (제2호)
   *  - 사망은 적립일수·나이와 관계없이 유족이 청구 (제3호) — 화면 안내 문구로 표시 */
  function toejikClaim(opts) {
    var o = opts || {};
    var totalDays = clampInt(o.totalDays, 0, 1000000, 0);
    var ageRaw = o.age;
    var age = (ageRaw === '' || ageRaw === null || ageRaw === undefined) ? null : num(ageRaw, NaN);
    if (age !== null && (isNaN(age) || age < 0 || age > 120)) age = null;
    if (age === null) {
      return {
        known: false,
        eligible: null,
        text: totalDays > 0
          ? '만 나이를 입력하면 지금 청구할 수 있는지 판정합니다.'
          : '시기별 적립일수와 만 나이를 입력하면 지금 청구할 수 있는지 판정합니다.'
      };
    }
    age = Math.floor(age);
    var retired = !!o.retired;
    if (totalDays >= 252) {
      if (retired) {
        return { known: true, eligible: true,
          text: '지금 청구할 수 있어요 — 적립일수 252일 이상이고 건설업에서 퇴직했기 때문입니다(건설근로자법 제14조 제1항 제1호). 퇴직 사유를 증명하는 서류가 필요합니다.' };
      }
      if (age >= 60) {
        return { known: true, eligible: true,
          text: '지금 청구할 수 있어요 — 적립일수 252일 이상이고 만 60세에 이르렀기 때문입니다(건설근로자법 제14조 제1항 제1호).' };
      }
      return { known: true, eligible: false,
        text: '아직 청구 대상이 아니에요 — 252일 요건은 채웠지만, 건설업에서 퇴직하거나 만 60세(현재 ' + age + '세, ' + (60 - age) + '년 후)가 되어야 청구할 수 있습니다(건설근로자법 제14조 제1항 제1호). 적립일수가 252일 이상이면 일을 계속해도 만 60세에 청구할 수 있습니다.' };
    }
    if (age >= 65) {
      return { known: true, eligible: true,
        text: '지금 청구할 수 있어요 — 적립일수는 252일 미만이지만 만 65세 이상이기 때문입니다(건설근로자법 제14조 제1항 제2호).' };
    }
    var remain = 252 - totalDays;
    if (age >= 60) {
      return { known: true, eligible: false,
        text: '아직 청구 대상이 아니에요 — 252일까지 ' + formatWon(remain) + '일이 부족합니다. 만 60세 이상이어도 적립일수가 252일 이상이어야 청구할 수 있으므로, 252일을 채우거나 만 65세(' + (65 - age) + '년 후)가 되어야 합니다.' };
    }
    return { known: true, eligible: false,
      text: '아직 청구 대상이 아니에요 — 252일까지 ' + formatWon(remain) + '일이 부족합니다. 일을 더 해 252일을 채우면 건설업에서 퇴직할 때 청구할 수 있고, 지금 청구하려면 만 65세(' + (65 - age) + '년 후)가 되어야 합니다.' };
  }

  /* 월복리 이자 참고 추정 (건설근로자법 시행령 제14조 제2항)
   * 2025년도 월 기준이자율 0.38%(연환산 약 4.63%) — 2026년도 이율 고시 전까지 적용.
   * 납부일별 이율이 다르므로 평균 보관기간 기준 참고용 근사치만 계산한다. */
  var TOEJIK_MONTHLY_RATE = 0.38;

  function toejikInterest(opts) {
    var o = opts || {};
    var principal = Math.max(0, Math.floor(num(o.principal, 0)));
    var rateRaw = (o.monthlyRate === '' || o.monthlyRate === null || o.monthlyRate === undefined)
      ? TOEJIK_MONTHLY_RATE : num(o.monthlyRate, TOEJIK_MONTHLY_RATE);
    if (!isFinite(rateRaw) || rateRaw < 0 || rateRaw > 5) rateRaw = TOEJIK_MONTHLY_RATE;
    var monthsRaw = (o.months === '' || o.months === null || o.months === undefined)
      ? null : num(o.months, NaN);
    if (monthsRaw !== null && (!isFinite(monthsRaw) || monthsRaw < 0 || monthsRaw > 600)) monthsRaw = null;
    if (principal <= 0 || monthsRaw === null) {
      return {
        known: false,
        principal: principal,
        monthlyRate: rateRaw,
        months: monthsRaw,
        interest: 0,
        total: principal,
        annualRate: Math.round((Math.pow(1 + rateRaw / 100, 12) - 1) * 10000) / 100
      };
    }
    var months = Math.floor(monthsRaw);
    var r = rateRaw / 100;
    var factor = Math.pow(1 + r, months);
    var interest = Math.floor(principal * (factor - 1));
    return {
      known: true,
      principal: principal,
      monthlyRate: rateRaw,
      months: months,
      interest: interest,
      total: principal + interest,
      annualRate: Math.round((Math.pow(1 + r, 12) - 1) * 10000) / 100
    };
  }

  /* 퇴직공제금 결과 한 줄 요약 — 결과 복사·공유용 */
  function toejikSummaryText(r, interest) {
    if (!r) return '';
    var text = '퇴직공제금 예상 원금 ' + formatWon(r.principal) + '원 (적립 ' + formatWon(r.totalDays) + '일';
    if (r.totalDays >= 252) text += ' · 252일 요건 충족';
    else if (r.totalDays > 0) text += ' · 252일까지 ' + formatWon(r.remaining) + '일 남음';
    text += ')';
    if (r.special && r.special.amount > 0) {
      text += ' · 특별퇴직공제금 ' + formatWon(r.special.amount) + '원';
    }
    if (interest && interest.known) {
      text += ' · 참고 이자 약 ' + formatWon(interest.interest) + '원 (월 ' + interest.monthlyRate + '% × ' + interest.months + '개월)';
    }
    return text;
  }

  /* 퇴직공제금 결과를 링크로 공유하기 위한 주소 파라미터
   * (?a=152&b=100&age=45&st=1&rt=0.38&mo=24) — 0이거나 비어 있는 항목은 뺀다.
   *  a 2026.4.1. 이후 · b 2020.5.27.~2026.3.31. · c 2018~2020.5.26. · f 2008~2017 · y 2007 · o 1998~2006 */
  var TOEJIK_PARAM_KEYS = { after2026: 'a', from2020: 'b', from2018: 'c', from2008: 'f', y2007: 'y', from1998: 'o' };

  function toejikParams(days, opts) {
    var d = days || {};
    var o = opts || {};
    var parts = [];
    for (var i = 0; i < TOEJIK_TIERS.length; i++) {
      var id = TOEJIK_TIERS[i].id;
      var nDays = clampInt(d[id], 0, 100000, 0);
      if (nDays > 0) parts.push(TOEJIK_PARAM_KEYS[id] + '=' + nDays);
    }
    var ageRaw = o.age;
    if (!(ageRaw === '' || ageRaw === null || ageRaw === undefined)) {
      var age = num(ageRaw, NaN);
      if (isFinite(age) && age >= 0 && age <= 120) parts.push('age=' + Math.floor(age));
    }
    if (o.retired) parts.push('st=1');
    var rateRaw = o.monthlyRate;
    if (!(rateRaw === '' || rateRaw === null || rateRaw === undefined)) {
      var rt = num(rateRaw, NaN);
      if (isFinite(rt) && rt >= 0 && rt <= 5 && rt !== TOEJIK_MONTHLY_RATE) parts.push('rt=' + rt);
    }
    var monthsRaw = o.months;
    if (!(monthsRaw === '' || monthsRaw === null || monthsRaw === undefined)) {
      var mo = num(monthsRaw, NaN);
      if (isFinite(mo) && mo >= 0 && mo <= 600) parts.push('mo=' + Math.floor(mo));
    }
    return parts.join('&');
  }

  /* 공유받은 퇴직공제금 링크의 파라미터를 입력값으로 되돌린다. 해당 항목이 없으면 null */
  function parseToejikParams(search) {
    var q = String(search || '');
    var at = q.indexOf('?');
    if (at >= 0) q = q.slice(at + 1);
    at = q.indexOf('#');
    if (at >= 0) q = q.slice(0, at);
    if (!q) return null;

    var map = {};
    var pairs = q.split('&');
    for (var i = 0; i < pairs.length; i++) {
      if (!pairs[i]) continue;
      var eq = pairs[i].indexOf('=');
      if (eq < 0) continue;
      map[decodeURIComponent(pairs[i].slice(0, eq))] = decodeURIComponent(pairs[i].slice(eq + 1));
    }

    var keys = ['a', 'b', 'c', 'f', 'y', 'o', 'age', 'st', 'rt', 'mo'];
    var found = false;
    for (var k = 0; k < keys.length; k++) {
      if (map[keys[k]] !== undefined) { found = true; break; }
    }
    if (!found) return null;

    var days = {};
    for (var j = 0; j < TOEJIK_TIERS.length; j++) {
      var tier = TOEJIK_TIERS[j];
      var raw = map[TOEJIK_PARAM_KEYS[tier.id]];
      days[tier.id] = clampInt(raw === undefined ? 0 : raw, 0, 100000, 0);
    }
    var ageVal = null;
    if (map.age !== undefined) {
      var a = num(map.age, NaN);
      if (isFinite(a) && a >= 0 && a <= 120) ageVal = Math.floor(a);
    }
    var rateVal = (map.rt === undefined) ? null : num(map.rt, NaN);
    if (rateVal !== null && (!isFinite(rateVal) || rateVal < 0 || rateVal > 5)) rateVal = null;
    var monthsVal = null;
    if (map.mo !== undefined) {
      var mo = num(map.mo, NaN);
      if (isFinite(mo) && mo >= 0 && mo <= 600) monthsVal = Math.floor(mo);
    }
    return {
      days: days,
      age: ageVal,
      retired: map.st === '1',
      monthlyRate: rateVal,
      months: monthsVal
    };
  }

  /* 계산 결과 한 줄 요약 — 결과 복사·공유용 */
  function summaryText(r) {
    if (!r) return '';
    var mode = r.incomeType === 'business33' ? '사업소득 3.3%' : '일용근로소득';
    var pay = r.payMode === 'lump' ? '한꺼번에 지급' : '매일 지급';
    return '일당 ' + formatWon(r.dayWage) + '원 × ' + r.days + '일 · ' + mode + ' · ' + pay +
      ' → 실수령 ' + formatWon(r.netTotal) + '원 (공제 ' + formatWon(r.totalDeduction) + '원)';
  }

  /* 결과를 링크로 공유하기 위한 주소 파라미터 (?w=200000&d=5&p=lump&t=employee&e=1&n=0) */
  function resultParams(r, opts) {
    if (!r) return '';
    var o = opts || {};
    var employ = (o.employmentInsurance === undefined) ? true : !!o.employmentInsurance;
    var pension = !!o.pensionHealth;
    var parts = [
      'w=' + clampInt(r.dayWage, 0, 10000000, 0),
      'd=' + clampInt(r.days, 1, 31, 1),
      'p=' + (r.payMode === 'lump' ? 'lump' : 'daily'),
      't=' + (r.incomeType === 'business33' ? 'business33' : 'employee'),
      'e=' + (employ ? 1 : 0),
      'n=' + (pension ? 1 : 0)
    ];
    return parts.join('&');
  }

  /* 공유받은 링크의 파라미터를 입력값으로 되돌린다. 일당이 없으면 null */
  function parseParams(search) {
    var q = String(search || '');
    var at = q.indexOf('?');
    if (at >= 0) q = q.slice(at + 1);
    at = q.indexOf('#');
    if (at >= 0) q = q.slice(0, at);
    if (!q) return null;

    var map = {};
    var pairs = q.split('&');
    for (var i = 0; i < pairs.length; i++) {
      if (!pairs[i]) continue;
      var eq = pairs[i].indexOf('=');
      if (eq < 0) continue;
      var key = decodeURIComponent(pairs[i].slice(0, eq));
      var val = decodeURIComponent(pairs[i].slice(eq + 1));
      map[key] = val;
    }

    if (map.w === undefined || map.w === '') return null;
    var wage = num(map.w, NaN);
    if (isNaN(wage) || wage < 0) return null;

    return {
      dayWage: clampInt(wage, 0, 10000000, 0),
      days: clampInt(map.d, 1, 31, 1),
      payMode: map.p === 'lump' ? 'lump' : 'daily',
      incomeType: map.t === 'business33' ? 'business33' : 'employee',
      employmentInsurance: map.e !== '0',
      pensionHealth: map.n === '1'
    };
  }

  /* 천 단위 구분 (Intl 없이) */
  function formatWon(value) {
    var n = Math.round(num(value, 0));
    var neg = n < 0;
    var s = String(Math.abs(n));
    var out = '';
    var count = 0;
    for (var i = s.length - 1; i >= 0; i--) {
      out = s.charAt(i) + out;
      count++;
      if (count % 3 === 0 && i > 0) out = ',' + out;
    }
    return (neg ? '-' : '') + out;
  }

  root.IldangCalc = {
    RATES: RATES,
    TOEJIK_TIERS: TOEJIK_TIERS,
    TOEJIK_SPECIAL: TOEJIK_SPECIAL,
    TOEJIK_MONTHLY_RATE: TOEJIK_MONTHLY_RATE,
    num: num,
    clampInt: clampInt,
    floorTo: floorTo,
    incomeTaxPerDay: incomeTaxPerDay,
    computePay: computePay,
    computeInsurance: computeInsurance,
    insuranceSummaryText: insuranceSummaryText,
    insuranceParams: insuranceParams,
    parseInsuranceParams: parseInsuranceParams,
    computeSeverance: computeSeverance,
    severanceSummaryText: severanceSummaryText,
    severanceParams: severanceParams,
    parseSeveranceParams: parseSeveranceParams,
    explainPay: explainPay,
    computeToejik: computeToejik,
    toejikClaim: toejikClaim,
    toejikInterest: toejikInterest,
    toejikSummaryText: toejikSummaryText,
    toejikParams: toejikParams,
    parseToejikParams: parseToejikParams,
    specialToejik: specialToejik,
    summaryText: summaryText,
    resultParams: resultParams,
    parseParams: parseParams,
    formatWon: formatWon
  };
})(typeof window !== 'undefined' ? window : this);
