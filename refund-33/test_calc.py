#!/usr/bin/env python3
"""프리랜서·N잡 3.3% 세금 환급 계산 로직 검증 — index.html의 calc-core 블록을 quickjs로 실행."""
import json
import re
import pathlib
import quickjs

html = pathlib.Path(__file__).with_name("index.html").read_text(encoding="utf-8")
m = re.search(r"/\* @calc-core-start \*/(.*?)/\* @calc-core-end \*/", html, re.S)
if not m:
    raise SystemExit("calc-core block not found")

TESTS = r"""
var out = [];
function eq(name, got, want, tol) {
  tol = (tol === undefined) ? 1 : tol;
  var ok = (typeof got === "number" && typeof want === "number")
    ? Math.abs(got - want) <= tol
    : got === want;
  out.push({name: name, ok: !!ok, got: got, want: want});
}
var MAN = 10000;

// 1) 종합소득세 기본세율 (소득세법 제55조, 2026년 귀속 8구간 6~45%)
eq("산출세액 1,400만", DC_tax(1400*MAN), 84*MAN);
eq("산출세액 5,000만", DC_tax(5000*MAN), 624*MAN);
eq("산출세액 8,800만", DC_tax(8800*MAN), 1536*MAN);
eq("산출세액 1.5억", DC_tax(15000*MAN), 3706*MAN);
eq("산출세액 3억", DC_tax(30000*MAN), 9406*MAN);
eq("산출세액 5억", DC_tax(50000*MAN), 17406*MAN);
eq("산출세액 10억", DC_tax(100000*MAN), 38406*MAN);
eq("산출세액 10억 초과", DC_tax(100001*MAN), 100001*MAN*0.45 - 6594*MAN);
eq("한계세율 6%", RC.bracketRate(1400*MAN), 0.06, 0);
eq("한계세율 15%", RC.bracketRate(1401*MAN), 0.15, 0);
eq("한계세율 24%", RC.bracketRate(6000*MAN), 0.24, 0);
eq("한계세율 35%", RC.bracketRate(8801*MAN), 0.35, 0);
eq("한계세율 38%", RC.bracketRate(20000*MAN), 0.38, 0);
eq("한계세율 40%", RC.bracketRate(40000*MAN), 0.40, 0);
eq("한계세율 42%", RC.bracketRate(70000*MAN), 0.42, 0);
eq("한계세율 45%", RC.bracketRate(100001*MAN), 0.45, 0);
eq("누진공제 15% 구간 126만", RC.bracketDeduct(5000*MAN), 126*MAN);
eq("누진공제 45% 구간 6,594만", RC.bracketDeduct(100001*MAN), 6594*MAN);
eq("누진공제 6% 구간 0", RC.bracketDeduct(1000*MAN), 0);

// 2) 단순경비율 (2025년 귀속 고시 · 국세청고시 제2026-14호)
var sw = RC.getIndustry("sw");       // 소프트웨어 프리랜서 64.4 / 50.2
var quick = RC.getIndustry("quick"); // 퀵서비스 배달원 79.4 / 71.2
var teacher = RC.getIndustry("teacher"); // 학원강사 61.7 / 46.4
var visual = RC.getIndustry("visual");   // 시각 디자인업 78.8 (평균율, 초과율 없음)
var program = RC.getIndustry("program"); // 컴퓨터 프로그래밍 75.2
eq("업종 기본 데이터 sw", sw.code + "/" + sw.basic + "/" + sw.over + "/" + sw.injeok, "940926/64.4/50.2/true");
eq("업종 기본 데이터 quick", quick.code + "/" + quick.basic + "/" + quick.over, "940918/79.4/71.2");
eq("업종 기본 데이터 teacher", teacher.code + "/" + teacher.basic + "/" + teacher.over, "940903/61.7/46.4");
eq("업종 기본 데이터 visual", visual.code + "/" + visual.basic + "/" + visual.over + "/" + visual.injeok, "749910/78.8/null/false");
eq("업종 수 25개", RC.INDUSTRIES.length, 25, 0);
eq("모르는 키는 sw로", RC.getIndustry("nope").key, "sw");

eq("sw 3,000만 경비 = 64.4%", RC.expenseOf(3000*MAN, sw), 1932*MAN, 1);
eq("sw 4,000만 경비 = 64.4%", RC.expenseOf(4000*MAN, sw), 2576*MAN, 1);
eq("sw 5,000만 경비 = 4천×64.4% + 1천×50.2%", RC.expenseOf(5000*MAN, sw), 3078*MAN, 1);
eq("sw 5,000만 소득금액 = 1,922만", RC.bizIncomeOf(5000*MAN, sw), 1922*MAN, 1);
eq("sw 1억 경비 = 2,576만 + 6천×50.2%", RC.expenseOf(10000*MAN, sw), 2576*MAN + 6000*MAN*0.502, 1);
eq("quick 3,000만 경비 = 2,382만", RC.expenseOf(3000*MAN, quick), 2382*MAN, 1);
eq("quick 3,000만 소득 = 618만", RC.bizIncomeOf(3000*MAN, quick), 618*MAN, 1);
eq("teacher 3,600만 경비 = 61.7%", RC.expenseOf(3600*MAN, teacher), 3600*MAN*0.617, 1);
eq("visual 5,000만은 초과율 없이 78.8% 전체", RC.expenseOf(5000*MAN, visual), 5000*MAN*0.788, 1);
eq("program 1억은 초과율 없이 75.2% 전체", RC.expenseOf(10000*MAN, program), 10000*MAN*0.752, 1);
eq("수입 0 경비 0", RC.expenseOf(0, sw), 0);

// 3) 근로소득공제 (소득세법 제47조)
eq("근로소득공제 1,500만", RC.earnedDeduction(1500*MAN), 350*MAN + 1000*MAN*0.4, 1);
eq("근로소득공제 6,000만", RC.earnedDeduction(6000*MAN), 1200*MAN + 1500*MAN*0.05, 1);
eq("근로소득공제 상한 2,000만", RC.earnedDeduction(40000*MAN), 2000*MAN);
eq("근로소득금액 6,000만", RC.earnedIncomeOf(6000*MAN), 4725*MAN, 1);

// 4) 노란우산공제 한도 (사업소득금액 기준 600/500/400/200만)
eq("노란우산 한도 4,000만 = 600만", RC.yellowLimit(4000*MAN), 600*MAN);
eq("노란우산 한도 4,000만+1 = 500만", RC.yellowLimit(4000*MAN + 1), 500*MAN);
eq("노란우산 한도 6,000만 = 500만", RC.yellowLimit(6000*MAN), 500*MAN);
eq("노란우산 한도 6,000만+1 = 400만", RC.yellowLimit(6000*MAN + 1), 400*MAN);
eq("노란우산 한도 1억 = 400만", RC.yellowLimit(10000*MAN), 400*MAN);
eq("노란우산 한도 1억+1 = 200만", RC.yellowLimit(10000*MAN + 1), 200*MAN);

// 5) 프리랜서 단독 — 기본 시나리오: 월 300만(연 3,600만) · sw · 신규
var s = RC.simulate({mode:"solo", income:3000*MAN, industry:"sw", started:"new"});
eq("기납부 3.3% = 99만", s.withheld, 990000, 1);
eq("기납부 소득세 3% = 90만", s.withheldIncome, 900000, 1);
eq("기납부 지방소득세 0.3% = 9만", s.withheldLocal, 90000, 1);
eq("필요경비 1,932만", s.expense, 1932*MAN, 1);
eq("사업소득금액 1,068만", s.biz, 1068*MAN, 1);
eq("기본공제 150만", s.basicDed, 150*MAN);
eq("과세표준 918만", s.taxable, 918*MAN, 1);
eq("산출세액 55만 800", s.tax, 550800, 1);
eq("표준세액공제 7만", s.credit, 70000);
eq("결정세액 48만 800", s.decision, 480800, 1);
eq("지방소득세 4만 8,080", s.localTax, 48080, 1);
eq("총 납부세액 52만 8,880", s.totalTax, 528880, 1);
eq("환급액 46만 1,120", s.diff, 461120, 1);
eq("환급 여부 true", s.refund, true, 0);
eq("단순경비율 대상 true", s.eligible, true, 0);
eq("세율 6%", s.rate, 0.06, 0);

// 6) 연 5,000만 sw — 4,000만 초과분 초과율 50.2% 반영
var s2 = RC.simulate({mode:"solo", income:5000*MAN, industry:"sw"});
eq("5,000만 경비 3,078만", s2.expense, 3078*MAN, 1);
eq("5,000만 소득 1,922만", s2.biz, 1922*MAN, 1);
eq("5,000만 과표 1,772만", s2.taxable, 1772*MAN, 1);
eq("5,000만 산출세액 139.8만(15% - 126만)", s2.tax, 1398000, 1);
eq("5,000만 결정세액 132.8만", s2.decision, 1328000, 1);
eq("5,000만 총세금 146.08만", s2.totalTax, 1460800, 1);
eq("5,000만 환급 18.92만", s2.diff, 189200, 1);
eq("5,000만 세율 15%", s2.rate, 0.15, 0);

// 7) 소득공제 반영: 6,000만 sw · 부양가족 1명 · 국민연금 120만 · 노란우산 600만(한도 600만)
var s3 = RC.simulate({mode:"solo", income:6000*MAN, industry:"sw", dependents:1, pension:120*MAN, yellow:600*MAN});
eq("6,000만 소득 2,420만", s3.biz, 2420*MAN, 1);
eq("소득공제 합계 1,020만", s3.totalDed, 1020*MAN, 1);
eq("노란우산 한도 내 600만", s3.yellowDed, 600*MAN);
eq("과세표준 1,400만", s3.taxable, 1400*MAN, 1);
eq("산출세액 84만", s3.tax, 840000, 1);
eq("총세금 84.7만", s3.totalTax, 847000, 1);
eq("환급 113.3만", s3.diff, 1133000, 1);
eq("6,000만 단순경비율 대상 true(7,500만 미만)", s3.eligible, true, 0);

// 8) 노란우산 한도 초과: 1억 sw — 소득금액 4,412만(4,000만 초과) → 한도 500만
var s4 = RC.simulate({mode:"solo", income:10000*MAN, industry:"sw", yellow:600*MAN});
eq("1억 소득 4,412만", s4.biz, 4412*MAN, 1);
eq("한도 500만 적용", s4.yellowDed, 500*MAN);
eq("과표 4,262만", s4.taxable, 4412*MAN - 650*MAN, 1);
eq("산출세액 438.3만", s4.tax, 4383000, 1);
eq("총세금 474.43만", s4.totalTax, 4744300, 1);
eq("추가납부 144.43만", s4.diff, -1444300, 1);
eq("환급 여부 false", s4.refund, false, 0);
eq("1억은 단순경비율 대상 아님(yearOk false)", s4.yearOk, false, 0);
eq("1억 eligible false", s4.eligible, false, 0);

// 9) 추가납부: 8,000만 teacher(61.7/46.4)
var s5 = RC.simulate({mode:"solo", income:8000*MAN, industry:"teacher"});
eq("8,000만 teacher 경비 4,324만", s5.expense, 4324*MAN, 1);
eq("8,000만 teacher 소득 3,676만", s5.biz, 3676*MAN, 1);
eq("8,000만 teacher 산출세액 402.9만", s5.tax, 4029000, 1);
eq("8,000만 teacher 총세금 435.49만", s5.totalTax, 4354900, 1);
eq("8,000만 teacher 추가납부 171.49만", s5.diff, -1714900, 1);
eq("teacher 8,000만 eligible false", s5.eligible, false, 0);

// 10) 과세표준 0원 — 기납부 전액 환급
var s6 = RC.simulate({mode:"solo", income:300*MAN, industry:"sw"});
eq("300만 소득 106.8만", s6.biz, 1068000, 1);
eq("300만 과표 0", s6.taxable, 0, 1);
eq("300만 산출세액 0", s6.tax, 0);
eq("300만 세액공제 0", s6.credit, 0);
eq("300만 총세금 0", s6.totalTax, 0);
eq("300만 전액 환급 9.9만", s6.diff, 99000, 1);

// 11) 산출세액 < 표준세액공제 7만 → 공제는 산출세액 한도
var s7 = RC.simulate({mode:"solo", income:500*MAN, industry:"sw"});
eq("500만 과표 28만", s7.taxable, 280000, 1);
eq("500만 산출세액 1.68만", s7.tax, 16800, 1);
eq("500만 세액공제 = 산출세액", s7.credit, 16800, 1);
eq("500만 결정세액 0", s7.decision, 0);
eq("500만 환급 16.5만", s7.diff, 165000, 1);

// 12) 표준세액공제 미적용
var s8 = RC.simulate({mode:"solo", income:3000*MAN, industry:"sw", useStandard:false});
eq("표준세액공제 미적용 시 세액공제 0", s8.credit, 0);
eq("표준세액공제 미적용 결정세액 55.08만", s8.decision, 550800, 1);
eq("표준세액공제 미적용 총세금 60.588만", s8.totalTax, 605880, 1);
eq("표준세액공제 미적용 환급 38.412만", s8.diff, 384120, 1);

// 13) 배달 라이더: 3,000만 quick — 경비율 높아 환급 큼
var s9 = RC.simulate({mode:"solo", income:3000*MAN, industry:"quick"});
eq("quick 3,000만 소득 618만", s9.biz, 618*MAN, 1);
eq("quick 3,000만 과표 468만", s9.taxable, 468*MAN, 1);
eq("quick 3,000만 총세금 23.188만", s9.totalTax, 231880, 1);
eq("quick 3,000만 환급 75.812만", s9.diff, 758120, 1);

// 14) 단순경비율 대상 판정 (신규/계속, 업종별 기준)
eq("신규 sw 5,000만 → 대상", RC.simulate({mode:"solo", income:5000*MAN, industry:"sw", started:"new"}).eligible, true, 0);
eq("신규 sw 7,500만 → 기준과 같아 대상 아님", RC.simulate({mode:"solo", income:7500*MAN, industry:"sw", started:"new"}).yearOk, false, 0);
eq("계속 sw 직전 3,600만 → 대상 아님", RC.simulate({mode:"solo", income:3000*MAN, industry:"sw", started:"cont", prevIncome:3600*MAN}).prevOk, false, 0);
eq("계속 sw 직전 3,599만 → 대상", RC.simulate({mode:"solo", income:3000*MAN, industry:"sw", started:"cont", prevIncome:3599*MAN}).eligible, true, 0);
eq("계속 visual 직전 2,400만 → 대상 아님(전문서비스 2,400만 기준)", RC.simulate({mode:"solo", income:3000*MAN, industry:"visual", started:"cont", prevIncome:2400*MAN}).prevOk, false, 0);
eq("계속 visual 직전 2,399만 → 대상", RC.simulate({mode:"solo", income:3000*MAN, industry:"visual", started:"cont", prevIncome:2399*MAN}).eligible, true, 0);
eq("신규 program 1억 → 대상(정보통신 올해 1억 5,000만 미만)", RC.simulate({mode:"solo", income:10000*MAN, industry:"program", started:"new"}).eligible, true, 0);
eq("신규 program 1억 5,000만 → 대상 아님", RC.simulate({mode:"solo", income:15000*MAN, industry:"program", started:"new"}).yearOk, false, 0);
eq("신규 teacher 7,500만 → 대상 아님", RC.simulate({mode:"solo", income:7500*MAN, industry:"teacher", started:"new"}).eligible, false, 0);

// 15) 직장인 N잡 — 급여 6,000만 + 부업 연 2,400만 sw
var n1 = RC.simulate({mode:"side", salary:6000*MAN, income:2400*MAN, industry:"sw"});
eq("N잡 근로소득공제 1,275만", n1.earnedDed, 1275*MAN, 1);
eq("N잡 근로소득금액 4,725만", n1.earnedIncome, 4725*MAN, 1);
eq("N잡 사업소득금액 854.4만", n1.biz, 8544000, 1);
eq("N잡 합산 소득금액 55,794만... 5,579.4만", n1.grossIncome, 55794*MAN/10, 1);
eq("N잡 합산 과세표준 5,429.4만", n1.taxable, 54294*MAN/10, 1);
eq("N잡 급여만 과세표준 4,575만", n1.taxableSalaryOnly, 4575*MAN, 1);
eq("N잡 급여만 산출세액 560.25만", n1.taxSalaryOnly, 5602500, 1);
eq("N잡 합산 산출세액 727.056만", n1.tax, 7270560, 1);
eq("N잡 부업이 늘린 소득세 166.806만", n1.extraTax, 1668060, 1);
eq("N잡 지방소득세 16.6806만", n1.localTax, 166806, 1);
eq("N잡 부업 추가 세금 183.4866만", n1.totalTax, 1834866, 1);
eq("N잡 기납부 3.3% 79.2만", n1.withheld, 792000, 1);
eq("N잡 추가납부 104.2866만", n1.diff, -1042866, 1);
eq("N잡 세율 24%", n1.rate, 0.24, 0);
eq("N잡에서도 소득공제 입력은 무시(기본공제 150만만)", RC.simulate({mode:"side", salary:6000*MAN, income:2400*MAN, industry:"sw", dependents:3, pension:100*MAN}).totalDed, 150*MAN);

// 16) 직장인 N잡 — 급여 1,500만 + 부업 1,200만 → 환급
var n2 = RC.simulate({mode:"side", salary:1500*MAN, income:1200*MAN, industry:"sw"});
eq("N잡2 근로소득금액 750만", n2.earnedIncome, 750*MAN, 1);
eq("N잡2 합산 과표 1,027.2만", n2.taxable, 10272*MAN/10, 1);
eq("N잡2 급여만 과표 600만", n2.taxableSalaryOnly, 600*MAN, 1);
eq("N잡2 추가 소득세 25.632만", n2.extraTax, 256320, 1);
eq("N잡2 부업 추가 세금 28.1952만", n2.totalTax, 281952, 1);
eq("N잡2 환급 11.4048만", n2.diff, 114048, 1);
eq("N잡2 refund true", n2.refund, true, 0);

// 17) 입력값 보정
var z = RC.simulate({mode:"solo", income:-500, industry:"sw", dependents:99});
eq("음수 수입 0", z.income, 0, 0);
eq("부양가족 6명 상한", z.dependents, 6, 0);
eq("문자열 수입도 숫자로", RC.simulate({mode:"solo", income:"30000000", industry:"sw"}).income, 30000000, 1);
eq("수입 0이면 환급 0", z.diff, 0);
eq("useStandard 문자열 false", RC.simulate({mode:"solo", income:3000*MAN, industry:"sw", useStandard:"false"}).credit, 0);

JSON.stringify(out);
"""

# convenience: alias for taxOf (test snippet uses DC_tax for readability)
prefix = "\nvar DC_tax = function (t) { return RC.taxOf(t); };\n"

ctx = quickjs.Context()
ctx.eval(m.group(1))
ctx.eval(prefix)
results = json.loads(ctx.eval(TESTS))
fails = [r for r in results if not r["ok"]]
for r in results:
    if not r["ok"]:
        print(f"FAIL {r['name']}: got {r['got']} / want {r['want']}")
print(f"\n{len(results) - len(fails)} passed, {len(fails)} failed")
raise SystemExit(1 if fails else 0)
