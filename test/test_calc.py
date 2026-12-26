#!/usr/bin/env python3
"""일당계산소 계산 엔진 검증 (QuickJS로 calc.js 실행).

브라우저 없이 JS 문법과 계산 결과를 검사합니다.
실행: python3 sites/niche-calc-01/test/test_calc.py
"""
import json
import pathlib
import sys

import quickjs

BASE = pathlib.Path(__file__).resolve().parent.parent
src = (BASE / "assets" / "calc.js").read_text(encoding="utf-8")

ctx = quickjs.Context()
ctx.eval("var window = globalThis;")
ctx.eval(src)  # 문법 오류가 있으면 여기서 예외

failures = []
def check(name, cond, detail=""):
    if cond:
        print(f"  PASS  {name}")
    else:
        failures.append(f"{name} :: {detail}")
        print(f"  FAIL  {name} :: {detail}")

def pay(**kw):
    return json.loads(ctx.eval(
        "JSON.stringify(IldangCalc.computePay(" + json.dumps(kw) + "))"))

print("== 일용근로소득 (소득세법 §47②·§129①·§59②·§86, 지방세법 §103의13) ==")
r = pay(dayWage=200000, days=5, payMode="lump", incomeType="employee", employmentInsurance=True)
check("20만원 x 5일 일괄: 소득세 6,750원 (국세청 예시)", r["incomeTax"] == 6750, r["incomeTax"])
check("20만원 x 5일 일괄: 지방소득세 670원", r["localTax"] == 670, r["localTax"])
check("20만원 x 5일 일괄: 고용보험 9,000원", r["employmentInsurance"] == 9000, r["employmentInsurance"])
check("20만원 x 5일 일괄: 실수령 983,580원", r["netTotal"] == 983580, r["netTotal"])

r = pay(dayWage=200000, days=5, payMode="daily", incomeType="employee", employmentInsurance=True)
check("20만원 매일 지급: 소득세 6,750원", r["incomeTax"] == 6750, r["incomeTax"])
check("20만원 매일 지급: 지방소득세 650원 (135→130 x 5)", r["localTax"] == 650, r["localTax"])
check("20만원 매일 지급: 실수령 983,600원", r["netTotal"] == 983600, r["netTotal"])

r = pay(dayWage=150000, days=10, payMode="lump", incomeType="employee", employmentInsurance=False)
check("15만원: 세금 0원 (전액 공제)", r["incomeTax"] == 0 and r["localTax"] == 0, (r["incomeTax"], r["localTax"]))
check("15만원: 실수령 = 총지급", r["netTotal"] == 1500000, r["netTotal"])

r = pay(dayWage=187000, days=1, payMode="daily", incomeType="employee", employmentInsurance=False)
check("18만7천원 하루: 소득세 0원 (999원→소액부징수)", r["incomeTax"] == 0, r["incomeTax"])

r = pay(dayWage=187000, days=20, payMode="lump", incomeType="employee", employmentInsurance=False)
check("18만7천원 20일 일괄: 소득세 19,980원 (합계 기준)", r["incomeTax"] == 19980, r["incomeTax"])
check("18만7천원 20일 일괄: 지방소득세 1,990원", r["localTax"] == 1990, r["localTax"])

r = pay(dayWage=187038, days=1, payMode="daily", incomeType="employee", employmentInsurance=False)
check("18만7,038원: 소득세 1,000원 (경계 바로 위)", r["incomeTax"] == 1000, r["incomeTax"])

r = pay(dayWage=300000, days=20, payMode="lump", incomeType="employee", employmentInsurance=True)
check("30만원 20일 일괄: 소득세 81,000원", r["incomeTax"] == 81000, r["incomeTax"])
check("30만원 20일 일괄: 실수령 5,856,900원", r["netTotal"] == 5856900, r["netTotal"])

print("== 사업소득 3.3% ==")
r = pay(dayWage=200000, days=1, payMode="daily", incomeType="business33", employmentInsurance=False)
check("20만원 3.3%: 6,600원 (6,000+600)", r["incomeTax"] + r["localTax"] == 6600, (r["incomeTax"], r["localTax"]))
r = pay(dayWage=100000, days=3, payMode="lump", incomeType="business33", employmentInsurance=False)
check("10만원 x 3일 3.3%: 9,900원 (소액부징수 없음)", r["incomeTax"] + r["localTax"] == 9900, r["incomeTax"] + r["localTax"])

print("== 2026년 4대보험 ==")
r = pay(dayWage=200000, days=20, payMode="lump", incomeType="employee",
        employmentInsurance=True, pensionHealth=True)
check("월 400만원: 국민연금 190,000원 (4.75%)", r["nationalPension"] == 190000, r["nationalPension"])
check("월 400만원: 건강보험 143,800원 (3.595%)", r["healthInsurance"] == 143800, r["healthInsurance"])
check("월 400만원: 장기요양 18,895원 (건보료의 13.14%)", r["longTermCare"] == 18895, r["longTermCare"])
r = pay(dayWage=50000, days=8, payMode="lump", incomeType="employee",
        employmentInsurance=False, pensionHealth=True)
check("월 40만원: 국민연금 하한 41만원 적용 19,470원", r["nationalPension"] == 19470, r["nationalPension"])
check("월 40만원: 하한 적용 표시", r["pensionFloorApplied"] is True, r["pensionFloorApplied"])

print("== 입력 검증 ==")
r = pay(dayWage="", days="", payMode="daily", incomeType="employee", employmentInsurance=True)
check("빈 입력: 0원·1일로 처리", r["grossTotal"] == 0 and r["netTotal"] == 0, (r["grossTotal"], r["netTotal"]))
r = pay(dayWage=200000, days=99, payMode="daily", incomeType="employee", employmentInsurance=True)
check("근무일수 31일 상한", r["days"] == 31, r["days"])
r = pay(dayWage=-50000, days=3, payMode="daily", incomeType="employee", employmentInsurance=True)
check("음수 일당 0 처리", r["grossTotal"] == 0, r["grossTotal"])

print("== 4대보험료 계산기 (2026년 요율) ==")
def ins(**kw):
    return json.loads(ctx.eval(
        "JSON.stringify(IldangCalc.computeInsurance(" + json.dumps(kw) + "))"))

r = ins(monthlyWage=2000000)
check("월 200만원: 국민연금 95,000원 (4.75%)", r["nationalPension"] == 95000, r["nationalPension"])
check("월 200만원: 건강보험 71,900원 (3.595%)", r["healthInsurance"] == 71900, r["healthInsurance"])
check("월 200만원: 장기요양 9,440원 (건강보험료의 13.14%, 10원 절사)", r["longTermCare"] == 9440, r["longTermCare"])
check("월 200만원: 고용보험 18,000원 (0.9%)", r["employment"] == 18000, r["employment"])
check("월 200만원: 합계 194,340원", r["totalDeduction"] == 194340, r["totalDeduction"])
check("월 200만원: 공제 후 1,805,660원", r["net"] == 1805660, r["net"])
check("월 200만원: 실효 부담률 9.7%", r["effectiveRate"] == 9.7, r["effectiveRate"])
check("월 200만원: 기준소득월액 2,000,000원", r["pensionBase"] == 2000000, r["pensionBase"])

r = ins(monthlyWage=4000000)
check("월 400만원: 국민연금 190,000원", r["nationalPension"] == 190000, r["nationalPension"])
check("월 400만원: 건강보험 143,800원", r["healthInsurance"] == 143800, r["healthInsurance"])
check("월 400만원: 장기요양 18,890원", r["longTermCare"] == 18890, r["longTermCare"])

r = ins(monthlyWage=200000)
check("월 20만원: 국민연금 하한 41만원 → 19,470원", r["nationalPension"] == 19470, r["nationalPension"])
check("월 20만원: 건강보험 하한 280,667원 → 10,080원", r["healthInsurance"] == 10080, r["healthInsurance"])
check("월 20만원: 하한 적용 표시", r["pensionFloorApplied"] is True and r["healthFloorApplied"] is True, (r["pensionFloorApplied"], r["healthFloorApplied"]))

r = ins(monthlyWage=10000000)
check("월 1,000만원: 국민연금 상한 659만원 → 313,020원", r["nationalPension"] == 313020, r["nationalPension"])
check("월 1,000만원: 상한 적용 표시", r["pensionCeilingApplied"] is True, r["pensionCeilingApplied"])

r = ins(monthlyWage=2000000, insured=False)
check("미가입: 고용보험만 18,000원", r["totalDeduction"] == 18000, r["totalDeduction"])
check("미가입: 국민연금·건강보험 0원", r["nationalPension"] == 0 and r["healthInsurance"] == 0, (r["nationalPension"], r["healthInsurance"]))
check("미가입: 안내 문구", "가입되지 않은" in r["notes"][0], r["notes"])

r = ins(monthlyWage=0)
check("월 보수 0원: 전액 0원", r["totalDeduction"] == 0 and r["net"] == 0, (r["totalDeduction"], r["net"]))
check("월 보수 0원: 실효 0%", r["effectiveRate"] == 0, r["effectiveRate"])

r = ins(monthlyWage=2000000)
s = ctx.eval("IldangCalc.insuranceSummaryText(" + json.dumps(r) + ")")
check("4대보험 요약 문구", s == "월 보수 2,000,000원 · 국민연금·건강보험 가입 · 고용보험 포함 → 근로자 부담 194,340원 (공제 후 1,805,660원, 실효 9.7%)", s)
check("빈 결과 요약", ctx.eval("IldangCalc.insuranceSummaryText(null)") == "", ctx.eval("IldangCalc.insuranceSummaryText(null)"))

print("== 퇴직공제금 적립 ==")
toe = json.loads(ctx.eval(
    'JSON.stringify(IldangCalc.computeToejik({"days":{"after2026":152,"from2020":100}}))'))
check("8,200x152 + 6,200x100 = 1,866,400원", toe["principal"] == 1866400, toe["principal"])
check("적립일수 252일", toe["totalDays"] == 252, toe["totalDays"])
check("252일 요건 충족", toe["meets252"] is True, toe["meets252"])
toe = json.loads(ctx.eval('JSON.stringify(IldangCalc.computeToejik({"days":{"from2020":252}}))'))
check("6,200x252 = 1,562,400원", toe["principal"] == 1562400, toe["principal"])
toe = json.loads(ctx.eval('JSON.stringify(IldangCalc.computeToejik({"days":{"after2026":100}}))'))
check("100일: 미충족, 152일 남음", toe["meets252"] is False and toe["remaining"] == 152, (toe["meets252"], toe["remaining"]))

print("== 특별퇴직공제금 (2026-09-30 4년 구간 신설) ==")
spt = json.loads(ctx.eval('JSON.stringify(IldangCalc.specialToejik(1007))'))
check("1,007일: 0원·1일 남음", spt["amount"] == 0 and spt["nextDays"] == 1, spt)
spt = json.loads(ctx.eval('JSON.stringify(IldangCalc.specialToejik(1008))'))
check("1,008일: 10만 원", spt["amount"] == 100000, spt)
spt = json.loads(ctx.eval('JSON.stringify(IldangCalc.specialToejik(1764))'))
check("1,764일: 30만 원", spt["amount"] == 300000, spt)
spt = json.loads(ctx.eval('JSON.stringify(IldangCalc.specialToejik(2520))'))
check("2,520일: 50만 원", spt["amount"] == 500000, spt)
spt = json.loads(ctx.eval('JSON.stringify(IldangCalc.specialToejik(3780))'))
check("3,780일: 100만 원", spt["amount"] == 1000000, spt)
toe = json.loads(ctx.eval('JSON.stringify(IldangCalc.computeToejik({"days":{"after2026":1008}}))'))
check("computeToejik special 포함(1,008일 10만 원)", toe["special"]["amount"] == 100000, toe["special"])

print("== 퇴직공제금 청구 요건 판정 (건설근로자법 제14조 제1항) ==")
def claim(**kw):
    return json.loads(ctx.eval("JSON.stringify(IldangCalc.toejikClaim(" + json.dumps(kw) + "))"))
c = claim(totalDays=252, age=45, retired=False)
check("252일·45세·재직: 아직 대상 아님(만 60세 안내)", c["known"] is True and c["eligible"] is False and "만 60세" in c["text"] and "15년 후" in c["text"], c)
c = claim(totalDays=252, age=45, retired=True)
check("252일·45세·퇴직: 청구 가능(제1호)", c["eligible"] is True and "제14조 제1항 제1호" in c["text"], c)
c = claim(totalDays=252, age=60, retired=False)
check("252일·60세·재직: 청구 가능(제1호)", c["eligible"] is True, c)
c = claim(totalDays=251, age=59, retired=True)
check("251일·59세·퇴직: 1일 부족으로 아직 대상 아님", c["eligible"] is False and "252일까지 1일" in c["text"], c)
c = claim(totalDays=100, age=61, retired=False)
check("100일·61세: 만 60세여도 252일 미만이면 대상 아님(65세 안내)", c["eligible"] is False and "65세" in c["text"], c)
c = claim(totalDays=100, age=65, retired=False)
check("100일·65세: 청구 가능(제2호)", c["eligible"] is True and "제14조 제1항 제2호" in c["text"], c)
c = claim(totalDays=0, age=70, retired=False)
check("적립 0일·70세: 청구 가능(제2호)", c["eligible"] is True, c)
c = claim(totalDays=100, age="", retired=False)
check("나이 미입력: 판정 보류", c["known"] is False and c["eligible"] is None and "만 나이를 입력하면" in c["text"], c)
c = claim(totalDays=100, age=30, retired=False)
check("100일·30세: 152일 부족·만 65세(35년 후) 안내", c["eligible"] is False and "152일" in c["text"] and "35년 후" in c["text"], c)

print("== 금액 표기 ==")
check("formatWon(1234567)", ctx.eval("IldangCalc.formatWon(1234567)") == "1,234,567", ctx.eval("IldangCalc.formatWon(1234567)"))
check("formatWon(999)", ctx.eval("IldangCalc.formatWon(999)") == "999", ctx.eval("IldangCalc.formatWon(999)"))
check("formatWon(0)", ctx.eval("IldangCalc.formatWon(0)") == "0", ctx.eval("IldangCalc.formatWon(0)"))

print("== 결과 요약 문구 ==")
r = pay(dayWage=200000, days=5, payMode="lump", incomeType="employee", employmentInsurance=True)
s = ctx.eval("IldangCalc.summaryText(" + json.dumps(r) + ")")
check("복사용 요약 문구", s == "일당 200,000원 × 5일 · 일용근로소득 · 한꺼번에 지급 → 실수령 983,580원 (공제 16,420원)", s)
r = pay(dayWage=200000, days=1, payMode="daily", incomeType="business33", employmentInsurance=False)
s = ctx.eval("IldangCalc.summaryText(" + json.dumps(r) + ")")
check("사업소득 요약 문구", s == "일당 200,000원 × 1일 · 사업소득 3.3% · 매일 지급 → 실수령 193,400원 (공제 6,600원)", s)
check("빈 결과 요약", ctx.eval("IldangCalc.summaryText(null)") == "", ctx.eval("IldangCalc.summaryText(null)"))

print("== 월 20일 환산 ==")
r = pay(dayWage=200000, days=20, payMode="lump", incomeType="employee", employmentInsurance=True)
check("20일 일괄 실수령 3,934,300원", r["netTotal"] == 3934300, r["netTotal"])
r = pay(dayWage=150000, days=20, payMode="lump", incomeType="employee", employmentInsurance=True)
check("15만원 20일 실수령 2,973,000원", r["netTotal"] == 2973000, r["netTotal"])

print("== 공유 링크 파라미터 ==")
r = pay(dayWage=200000, days=5, payMode="lump", incomeType="employee", employmentInsurance=True)
q = ctx.eval("IldangCalc.resultParams(" + json.dumps(r) + ", {employmentInsurance:true, pensionHealth:false})")
check("파라미터 문자열", q == "w=200000&d=5&p=lump&t=employee&e=1&n=0", q)
r2 = pay(dayWage=180000, days=3, payMode="daily", incomeType="business33", employmentInsurance=False)
q2 = ctx.eval("IldangCalc.resultParams(" + json.dumps(r2) + ", {employmentInsurance:false, pensionHealth:true})")
check("사업소득 파라미터", q2 == "w=180000&d=3&p=daily&t=business33&e=0&n=1", q2)
check("빈 결과 파라미터", ctx.eval("IldangCalc.resultParams(null)") == "", ctx.eval("IldangCalc.resultParams(null)"))

p1 = json.loads(ctx.eval("JSON.stringify(IldangCalc.parseParams('?w=200000&d=5&p=lump&t=employee&e=1&n=0'))"))
check("파라미터 되읽기(일당)", p1["dayWage"] == 200000, p1)
check("파라미터 되읽기(일수)", p1["days"] == 5, p1)
check("파라미터 되읽기(지급 방식)", p1["payMode"] == "lump", p1)
check("파라미터 되읽기(소득 구분)", p1["incomeType"] == "employee", p1)
check("파라미터 되읽기(고용보험)", p1["employmentInsurance"] is True, p1)
check("파라미터 되읽기(국민연금)", p1["pensionHealth"] is False, p1)

p2 = json.loads(ctx.eval("JSON.stringify(IldangCalc.parseParams('https://rodns0011.github.io/ildang-calc/?w=150000&d=20&t=business33&n=1'))"))
check("주소 전체에서 읽기", p2["dayWage"] == 150000 and p2["days"] == 20, p2)
check("주소 전체 — 소득 구분", p2["incomeType"] == "business33", p2)
check("주소 전체 — 국민연금 켜짐", p2["pensionHealth"] is True, p2)
check("주소 전체 — 고용보험 기본 켜짐", p2["employmentInsurance"] is True, p2)
check("주소 전체 — 기본 지급 방식", p2["payMode"] == "daily", p2)

check("파라미터 없음 → null", ctx.eval("String(IldangCalc.parseParams(''))") == "null", ctx.eval("String(IldangCalc.parseParams(''))"))
check("일당 없는 주소 → null", ctx.eval("String(IldangCalc.parseParams('?d=5'))") == "null", ctx.eval("String(IldangCalc.parseParams('?d=5'))"))
check("숫자 아닌 일당 → null", ctx.eval("String(IldangCalc.parseParams('?w=abc'))") == "null", ctx.eval("String(IldangCalc.parseParams('?w=abc'))"))
check("음수 일당 → null", ctx.eval("String(IldangCalc.parseParams('?w=-1000'))") == "null", ctx.eval("String(IldangCalc.parseParams('?w=-1000'))"))
p3 = json.loads(ctx.eval("JSON.stringify(IldangCalc.parseParams('?w=99999999&d=99&p=x&t=y'))"))
check("범위 밖 일당 보정(1,000만원)", p3["dayWage"] == 10000000, p3)
check("범위 밖 일수 보정(31일)", p3["days"] == 31, p3)
check("알 수 없는 지급 방식 → 매일", p3["payMode"] == "daily", p3)
check("알 수 없는 소득 구분 → 일용", p3["incomeType"] == "employee", p3)

print("== 일용직 퇴직금 (근로자퇴직급여법 §4·§8, 근로기준법 §2) ==")

def sev(**kw):
    return json.loads(ctx.eval(
        "JSON.stringify(IldangCalc.computeSeverance(" + json.dumps(kw) + "))"))

# 1년 이상 + 통상임금이 더 큰 경우 (일급제·주 5일에서 흔함)
r = sev(dayWage=200000, workDays3m=60, serviceDays=365)
check("20만원·60일/92일·1년: 평균임금 130,434원", r["averageWage"] == 130434, r["averageWage"])
check("평균임금 < 통상임금이면 통상임금 적용", r["usedStandardWage"] is True, r)
check("적용 1일 임금 200,000원", r["appliedWage"] == 200000, r["appliedWage"])
check("1년 퇴직금 6,000,000원", r["severance"] == 6000000, r["severance"])
check("지급 대상", r["eligible"] is True, r)
check("재직 표기 1년", r["serviceText"] == "1년", r["serviceText"])

r = sev(dayWage=200000, workDays3m=60, serviceDays=400)
check("400일은 1년 35일로 표기", r["serviceText"] == "1년 35일", r["serviceText"])
check("400일 퇴직금 6,575,342원", r["severance"] == 6575342, r["severance"])

r = sev(dayWage=150000, workDays3m=66, serviceDays=730)
check("15만원·66일·2년: 평균임금 107,608원", r["averageWage"] == 107608, r["averageWage"])
check("15만원·2년 퇴직금 9,000,000원(통상임금)", r["severance"] == 9000000, r["severance"])

# 3개월 임금총액을 직접 넣으면 평균임금이 더 커질 수 있다
r = sev(dayWage=200000, workDays3m=60, serviceDays=400, wageTotal3m=19000000)
check("임금총액 직접입력: 평균임금 206,521원", r["averageWage"] == 206521, r["averageWage"])
check("평균임금이 더 크면 평균임금 적용", r["usedStandardWage"] is False, r["usedStandardWage"])
check("임금총액 직접입력 퇴직금 6,789,731원", r["severance"] == 6789731, r["severance"])
check("직접입력 안내 문구", any("직접 입력" in n for n in r["notes"]), r["notes"])

# 요건 미충족
r = sev(dayWage=200000, workDays3m=60, serviceDays=364)
check("364일은 대상 아님", r["eligible"] is False, r)
check("364일 퇴직금 0원", r["severance"] == 0, r["severance"])
check("1년까지 1일 남음", r["daysToYear"] == 1, r["daysToYear"])

r = sev(dayWage=200000, workDays3m=60, serviceDays=400, under15h=True)
check("주 15시간 미만이면 대상 아님", r["eligible"] is False and r["severance"] == 0, r)
check("15시간 미만 안내", any("15시간" in n for n in r["notes"]), r["notes"])

r = sev(dayWage=200000, workDays3m=60, serviceDays=400, periodDays=89)
check("3개월 총일수 89일 반영", r["averageWage"] == 134831, r["averageWage"])
check("총일수 범위 밖은 92일로 보정", sev(dayWage=200000, workDays3m=60, serviceDays=365, periodDays=120)["periodDays"] == 92, True)

r = sev(dayWage=0, serviceDays=400)
check("일당 0원이면 0원", r["severance"] == 0 and r["eligible"] is False, r)

check("퇴직금 요약 문구",
      ctx.eval("IldangCalc.severanceSummaryText(IldangCalc.computeSeverance({dayWage:200000,workDays3m:60,serviceDays:365}))") ==
      "일당 200,000원 · 재직 1년 → 예상 퇴직금 6,000,000원 (적용 1일 임금 200,000원)",
      ctx.eval("IldangCalc.severanceSummaryText(IldangCalc.computeSeverance({dayWage:200000,workDays3m:60,serviceDays:365}))"))

print("== 계산 과정 보기 (explainPay) ==")
steps = json.loads(ctx.eval("JSON.stringify(IldangCalc.explainPay(IldangCalc.computePay({dayWage:200000,days:5,payMode:'lump',incomeType:'employee',employmentInsurance:true})))"))
check("일괄지급 7단계", len(steps) == 7, len(steps))
check("1단계 총지급액", steps[0] == "총 지급액 = 일당 200,000원 × 5일 = 1,000,000원", steps[0])
check("2단계 과세 대상", "50,000원" in steps[1], steps[1])
check("3단계 하루 세액 1,350원", "1,350원" in steps[2], steps[2])
check("4단계 일괄 합계 6,750원", "6,750원" in steps[3], steps[3])
check("마지막 단계 실수령 983,580원", "983,580원" in steps[-1], steps[-1])

steps = json.loads(ctx.eval("JSON.stringify(IldangCalc.explainPay(IldangCalc.computePay({dayWage:187037,days:1,payMode:'daily',incomeType:'employee',employmentInsurance:false})))"))
check("소액부징수 단계에 0원 판정", any("소액부징수로 0원" in s for s in steps), steps)

steps = json.loads(ctx.eval("JSON.stringify(IldangCalc.explainPay(IldangCalc.computePay({dayWage:200000,days:1,payMode:'daily',incomeType:'business33'})))"))
check("3.3% 단계 5개", len(steps) == 5, len(steps))
check("3.3% 소득세 6,000원", "6,000원" in steps[1], steps[1])
check("계산 과정 없는 입력은 빈 목록", json.loads(ctx.eval("JSON.stringify(IldangCalc.explainPay(null))")) == [], True)

print("== 퇴직공제금 월복리 이자 참고 추정 (시행령 제14조 제2항) ==")
def ti(**kw):
    return json.loads(ctx.eval(f"JSON.stringify(IldangCalc.toejikInterest({json.dumps(kw)}))"))

r = ti(principal=2066400, monthlyRate=0.38, months=12)
check("원금 2,066,400·월 0.38%·12개월 이자 96,222원", r["known"] is True and r["interest"] == 96222, r)
check("연환산 약 4.66%", r["annualRate"] == 4.66, r["annualRate"])
check("원금+이자 합계 2,162,622원", r["total"] == 2162622, r["total"])
r0 = ti(principal=2066400, monthlyRate=0.38, months="")
check("보관기간 비우면 known=False·이자 0원", r0["known"] is False and r0["interest"] == 0, r0)
rdef = ti(principal=1000000, months=0)
check("기본 월이율 0.38%·0개월 이자 0원", rdef["monthlyRate"] == 0.38 and rdef["interest"] == 0, rdef)
rneg = ti(principal=1000000, monthlyRate=-1, months=12)
check("음수 이율은 기본값 0.38% 보정", rneg["monthlyRate"] == 0.38 and rneg["interest"] == 46565, rneg)

print("== 퇴직공제금 결과 복사·공유 (요약 문장·링크 파라미터) ==")
def js(expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))

s1 = ctx.eval("IldangCalc.toejikSummaryText(IldangCalc.computeToejik({days:{after2026:152, from2020:100}}))")
check("요약: 252일 충족", s1 == "퇴직공제금 예상 원금 1,866,400원 (적립 252일 · 252일 요건 충족)", s1)
s2 = ctx.eval("IldangCalc.toejikSummaryText(IldangCalc.computeToejik({days:{after2026:1008}}))")
check("요약: 1,008일 + 특별퇴직공제금", s2 == "퇴직공제금 예상 원금 8,265,600원 (적립 1,008일 · 252일 요건 충족) · 특별퇴직공제금 100,000원", s2)
s3 = ctx.eval("IldangCalc.toejikSummaryText(IldangCalc.computeToejik({days:{after2026:100}}))")
check("요약: 252일 미달", s3 == "퇴직공제금 예상 원금 820,000원 (적립 100일 · 252일까지 152일 남음)", s3)
s4 = ctx.eval("IldangCalc.toejikSummaryText(IldangCalc.computeToejik({days:{after2026:252}}), IldangCalc.toejikInterest({principal:2066400, monthlyRate:0.38, months:12}))")
check("요약: 참고 이자 포함", s4 == "퇴직공제금 예상 원금 2,066,400원 (적립 252일 · 252일 요건 충족) · 참고 이자 약 96,222원 (월 0.38% × 12개월)", s4)
check("요약: 빈 결과는 빈 문장", ctx.eval("IldangCalc.toejikSummaryText(null)") == "", True)

p1 = ctx.eval("IldangCalc.toejikParams({after2026:'152', from2020:'100'}, {age:'45', retired:true, monthlyRate:'0.38', months:'24'})")
check("파라미터: 기본 이율은 생략", p1 == "a=152&b=100&age=45&st=1&mo=24", p1)
check("파라미터: 0·빈값 생략", ctx.eval("IldangCalc.toejikParams({}, {})") == "", ctx.eval("IldangCalc.toejikParams({}, {})"))
p2 = ctx.eval("IldangCalc.toejikParams({from2008:'10'}, {age:'', retired:false, monthlyRate:'0.5', months:''})")
check("파라미터: 바꾼 이율·오래된 시기 포함", p2 == "f=10&rt=0.5", p2)
pr = js("IldangCalc.parseToejikParams('?a=152&b=100&age=45&st=1&mo=24')")
check("파싱: 시기별 일수", pr["days"]["after2026"] == 152 and pr["days"]["from2020"] == 100, pr)
check("파싱: 빈 시기 0", pr["days"]["from1998"] == 0 and pr["days"]["y2007"] == 0, pr)
check("파싱: 만 나이·퇴직", pr["age"] == 45 and pr["retired"] is True, pr)
check("파싱: 이율 미지정 null·보관기간 24", pr["monthlyRate"] is None and pr["months"] == 24, pr)
check("파싱: 다른 계산기 파라미터는 null", ctx.eval("IldangCalc.parseToejikParams('?w=200000&d=5') === null"), True)
check("파싱: 빈 주소는 null", ctx.eval("IldangCalc.parseToejikParams('') === null"), True)
pr2 = js("IldangCalc.parseToejikParams('?' + IldangCalc.toejikParams({after2026:'152', y2007:'3'}, {age:'61', retired:true, monthlyRate:'0.5', months:'10'}))")
check("파라미터 왕복: 일수", pr2["days"]["after2026"] == 152 and pr2["days"]["y2007"] == 3, pr2)
check("파라미터 왕복: 나이·퇴직·이율·개월", pr2["age"] == 61 and pr2["retired"] is True and pr2["monthlyRate"] == 0.5 and pr2["months"] == 10, pr2)

print("== 퇴직금 결과 복사·공유 (요약 문장·링크 파라미터) ==")
ss1 = ctx.eval("IldangCalc.severanceSummaryText(IldangCalc.computeSeverance({dayWage:200000, serviceDays:400, workDays3m:60, periodDays:92}))")
check("요약: 지급 대상", ss1 == "일당 200,000원 · 재직 1년 35일 → 예상 퇴직금 6,575,342원 (적용 1일 임금 200,000원)", ss1)
ss2 = ctx.eval("IldangCalc.severanceSummaryText(IldangCalc.computeSeverance({dayWage:200000, serviceDays:400, workDays3m:60, wageTotal3m:19000000, periodDays:91}))")
check("요약: 임금총액 직접입력", ss2 == "일당 200,000원 · 재직 1년 35일 → 예상 퇴직금 6,864,361원 (적용 1일 임금 208,791원)", ss2)
ss3 = ctx.eval("IldangCalc.severanceSummaryText(IldangCalc.computeSeverance({dayWage:200000, serviceDays:300, workDays3m:60}))")
check("요약: 1년 미만", ss3 == "일당 200,000원 · 재직 300일 → 지급 대상 요건 미충족", ss3)
ss4 = ctx.eval("IldangCalc.severanceSummaryText(IldangCalc.computeSeverance({dayWage:200000, serviceDays:400, workDays3m:60, under15h:true}))")
check("요약: 15시간 미만", ss4 == "일당 200,000원 · 재직 1년 35일 → 지급 대상 요건 미충족", ss4)
check("요약: 빈 결과는 빈 문장", ctx.eval("IldangCalc.severanceSummaryText(null)") == "", True)

sp1 = ctx.eval("IldangCalc.severanceParams({dayWage:'200000', serviceDays:'400', workDays3m:'60', wageTotal3m:'', periodDays:'92', under15h:false})")
check("파라미터: 기본값은 생략", sp1 == "sevw=200000&sevs=400&sevd=60", sp1)
sp2 = ctx.eval("IldangCalc.severanceParams({dayWage:200000, serviceDays:400, workDays3m:60, wageTotal3m:19000000, periodDays:91, under15h:true})")
check("파라미터: 직접입력·총일수·15시간", sp2 == "sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91&sevu=1", sp2)
sp3 = ctx.eval("IldangCalc.severanceParams({})")
check("파라미터: 빈 입력에도 기본 틀", sp3 == "sevw=0&sevs=0&sevd=60", sp3)
spr = js("IldangCalc.parseSeveranceParams('?sevw=200000&sevs=400&sevd=60&sevt=19000000&sevp=91&sevu=1')")
check("파싱: 일당·재직·근무일수", spr["dayWage"] == 200000 and spr["serviceDays"] == 400 and spr["workDays3m"] == 60, spr)
check("파싱: 임금총액·총일수·15시간", spr["wageTotal3m"] == 19000000 and spr["periodDays"] == 91 and spr["under15h"] is True, spr)
spr0 = js("IldangCalc.parseSeveranceParams('?sevw=200000&sevs=400&sevd=60')")
check("파싱: 선택 항목 없으면 기본값", spr0["wageTotal3m"] == 0 and spr0["periodDays"] == 92 and spr0["under15h"] is False, spr0)
check("파싱: 다른 계산기 파라미터는 null", ctx.eval("IldangCalc.parseSeveranceParams('?w=200000&d=5') === null"), True)
check("파싱: 퇴직공제금 파라미터도 null", ctx.eval("IldangCalc.parseSeveranceParams('?a=152&b=100') === null"), True)
check("파싱: 빈 주소는 null", ctx.eval("IldangCalc.parseSeveranceParams('') === null"), True)
spr2 = js("IldangCalc.parseSeveranceParams('?' + IldangCalc.severanceParams({dayWage:180000, serviceDays:730, workDays3m:65, wageTotal3m:12000000, periodDays:90, under15h:true}))")
check("파라미터 왕복: 일당·재직·근무일수", spr2["dayWage"] == 180000 and spr2["serviceDays"] == 730 and spr2["workDays3m"] == 65, spr2)
check("파라미터 왕복: 임금총액·총일수·15시간", spr2["wageTotal3m"] == 12000000 and spr2["periodDays"] == 90 and spr2["under15h"] is True, spr2)

print("== 4대보험 결과 복사·공유 (요약 문장·링크 파라미터) ==")
is1 = ctx.eval("IldangCalc.insuranceSummaryText(IldangCalc.computeInsurance({monthlyWage:2000000, insured:true, employmentInsurance:true}))")
check("요약: 가입 200만원", is1 == "월 보수 2,000,000원 · 국민연금·건강보험 가입 · 고용보험 포함 → 근로자 부담 194,340원 (공제 후 1,805,660원, 실효 9.7%)", is1)
is2 = ctx.eval("IldangCalc.insuranceSummaryText(IldangCalc.computeInsurance({monthlyWage:2000000, insured:false, employmentInsurance:true}))")
check("요약: 미가입 200만원", is2 == "월 보수 2,000,000원 · 국민연금·건강보험 미가입 · 고용보험 포함 → 근로자 부담 18,000원 (공제 후 1,982,000원, 실효 0.9%)", is2)
check("요약: 빈 결과는 빈 문장", ctx.eval("IldangCalc.insuranceSummaryText(null)") == "", True)
check("요약: 월 보수 0원은 빈 문장", ctx.eval("IldangCalc.insuranceSummaryText(IldangCalc.computeInsurance({monthlyWage:0}))") == "", True)

ip1 = ctx.eval("IldangCalc.insuranceParams({monthlyWage:'2000000', insured:true})")
check("파라미터: 가입은 월 보수만", ip1 == "insw=2000000", ip1)
ip2 = ctx.eval("IldangCalc.insuranceParams({monthlyWage:3000000, insured:false})")
check("파라미터: 미가입은 inse=0", ip2 == "insw=3000000&inse=0", ip2)
check("파라미터: 빈 입력은 insw=0", ctx.eval("IldangCalc.insuranceParams({})") == "insw=0", ctx.eval("IldangCalc.insuranceParams({})"))
ipr = js("IldangCalc.parseInsuranceParams('?insw=2000000&inse=0')")
check("파싱: 월 보수·미가입", ipr["monthlyWage"] == 2000000 and ipr["insured"] is False, ipr)
ipr2 = js("IldangCalc.parseInsuranceParams('?insw=2500000')")
check("파싱: inse 없으면 가입", ipr2["monthlyWage"] == 2500000 and ipr2["insured"] is True, ipr2)
check("파싱: 범위 밖 월 보수는 상한 보정", js("IldangCalc.parseInsuranceParams('?insw=999999999')")["monthlyWage"] == 100000000, True)
check("파싱: 다른 계산기 파라미터는 null", ctx.eval("IldangCalc.parseInsuranceParams('?w=200000&d=5') === null"), True)
check("파싱: 퇴직금 파라미터도 null", ctx.eval("IldangCalc.parseInsuranceParams('?sevw=200000&sevs=400') === null"), True)
check("파싱: 빈 주소는 null", ctx.eval("IldangCalc.parseInsuranceParams('') === null"), True)
ipr3 = js("IldangCalc.parseInsuranceParams('?' + IldangCalc.insuranceParams({monthlyWage:4200000, insured:false}))")
check("파라미터 왕복: 월 보수·미가입", ipr3["monthlyWage"] == 4200000 and ipr3["insured"] is False, ipr3)
ipr4 = js("IldangCalc.parseInsuranceParams('?' + IldangCalc.insuranceParams({monthlyWage:1800000, insured:true}))")
check("파라미터 왕복: 가입 유지", ipr4["monthlyWage"] == 1800000 and ipr4["insured"] is True, ipr4)

print()
if failures:
    print(f"실패 {len(failures)}건")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("전체 통과")
