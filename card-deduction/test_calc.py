#!/usr/bin/env python3
"""신용카드·체크카드 연말정산 공제 황금비율 계산 로직 검증 — index.html의 calc-core 블록을 quickjs로 실행."""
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

// 1) 근로소득공제 (소득세법 제47조)
eq("근로소득공제 3,000만", CD.earnedDeduction(3000*MAN), 750*MAN + 1500*MAN*0.15);
eq("근로소득공제 5,000만", CD.earnedDeduction(5000*MAN), 1200*MAN + 500*MAN*0.05);
eq("근로소득공제 6,800만", CD.earnedDeduction(6800*MAN), 1200*MAN + 2300*MAN*0.05);
eq("근로소득공제 2억", CD.earnedDeduction(20000*MAN), 1475*MAN + 10000*MAN*0.02);
eq("근로소득공제 상한 2,000만", CD.earnedDeduction(40000*MAN), 2000*MAN);

// 2) 산출세액·구간
eq("산출세액 1,400만", CD.taxOf(1400*MAN), 84*MAN);
eq("산출세액 5,000만", CD.taxOf(5000*MAN), 624*MAN);
eq("산출세액 8,800만", CD.taxOf(8800*MAN), 1536*MAN);
eq("한계세율 15% 구간", CD.bracketOf(3000*MAN).rate, 0.15, 0);
eq("한계세율 24% 구간", CD.bracketOf(6000*MAN).rate, 0.24, 0);

// 3) 2026년 기본 한도 (자녀 수별)
eq("기본한도 5,000·자녀0", CD.baseLimitFor(5000*MAN, 0), 300*MAN);
eq("기본한도 5,000·자녀1", CD.baseLimitFor(5000*MAN, 1), 350*MAN);
eq("기본한도 5,000·자녀2", CD.baseLimitFor(5000*MAN, 2), 400*MAN);
eq("기본한도 7,000·자녀0 (이하)", CD.baseLimitFor(7000*MAN, 0), 300*MAN);
eq("기본한도 7,001·자녀0", CD.baseLimitFor(7001*MAN, 0), 250*MAN);
eq("기본한도 7,001·자녀1", CD.baseLimitFor(7001*MAN, 1), 275*MAN);
eq("기본한도 7,001·자녀2", CD.baseLimitFor(7001*MAN, 2), 300*MAN);

// 4) 국세청 2026년 귀속 사례: 총급여 6,800만, 사용 4,300만
//    신용 3,000(대중교통 200 별도) · 체크·현금 700 · 전통시장 300 · 문화 100
var o = {salary:6800*MAN, credit:3000*MAN, debit:700*MAN, market:300*MAN, transit:200*MAN, culture:100*MAN};
var c0 = CD.cardDeduction({salary:o.salary, children:0, credit:o.credit, debit:o.debit, market:o.market, transit:o.transit, culture:o.culture});
eq("NTS 사례 문턱 1,700만", c0.threshold, 1700*MAN, 2);
eq("NTS 사례 사용액 합계 4,300만", c0.total, 4300*MAN, 2);
eq("NTS 사례 공제가능 635만", c0.rawDeduction, 635*MAN, 2);
eq("NTS 사례 자녀0 공제 530만", c0.deduction, 530*MAN, 2);
eq("NTS 사례 자녀0 추가공제 230만", c0.extraDeduction, 230*MAN, 2);
var c1 = CD.cardDeduction({salary:o.salary, children:1, credit:o.credit, debit:o.debit, market:o.market, transit:o.transit, culture:o.culture});
eq("NTS 사례 자녀1 공제 580만", c1.deduction, 580*MAN, 2);
var c2 = CD.cardDeduction({salary:o.salary, children:2, credit:o.credit, debit:o.debit, market:o.market, transit:o.transit, culture:o.culture});
eq("NTS 사례 자녀2 공제 630만", c2.deduction, 630*MAN, 2);

// 5) 문턱(최저사용금액)은 낮은 공제율 칸부터 차감
var c5 = CD.cardDeduction({salary:5000*MAN, children:0, credit:1400*MAN, debit:500*MAN, market:100*MAN, transit:60*MAN, culture:30*MAN});
eq("문턱 1,250만", c5.threshold, 1250*MAN, 2);
eq("신용카드 문턱 차감 후 150만", c5.used.credit, 150*MAN, 2);
eq("신용카드 공제 22.5만", c5.parts.credit, 22.5*MAN, 2);
eq("체크·현금 공제 150만", c5.parts.debit, 150*MAN, 2);
eq("문화비 공제 9만", c5.parts.culture, 9*MAN, 2);
eq("전통시장 공제 40만", c5.parts.market, 40*MAN, 2);
eq("대중교통 공제 24만", c5.parts.transit, 24*MAN, 2);
eq("한도 전 공제 245.5만", c5.rawDeduction, 245.5*MAN, 2);
eq("기본 한도 300만", c5.baseLimit, 300*MAN, 2);
eq("최종 공제 245.5만", c5.deduction, 245.5*MAN, 2);
eq("남은 기본 한도 54.5만", c5.baseRoom, 54.5*MAN, 2);
eq("전략 코드 base", c5.advice.code, "base");
eq("전략: 남은 182만원 체크", c5.advice.text.indexOf("182만 원") >= 0, true, 0);

// 6) 문턱 미달 → 공제 0 + 남은 문턱 안내
var c6 = CD.cardDeduction({salary:5000*MAN, children:0, credit:800*MAN, debit:0, market:0, transit:0, culture:0});
eq("문턱 미달 공제 0", c6.deduction, 0);
eq("문턱 미달 코드 below", c6.advice.code, "below");
eq("문턱 미달: 450만원 남음", c6.advice.text.indexOf("450만 원") >= 0, true, 0);

// 7) 기본 한도 소진 후 추가 한도 여유 → 전통시장·대중교통 안내
var c7 = CD.cardDeduction({salary:7000*MAN, children:0, credit:0, debit:3000*MAN, market:300*MAN, transit:100*MAN, culture:0});
eq("7천 사례 한도 전 535만", c7.rawDeduction, 535*MAN, 2);
eq("7천 사례 기본 공제 300만", c7.baseDeduction, 300*MAN, 2);
eq("7천 사례 추가 공제 160만", c7.extraDeduction, 160*MAN, 2);
eq("7천 사례 최종 460만", c7.deduction, 460*MAN, 2);
eq("추가 한도 여유 140만", c7.extraRoom, 140*MAN, 2);
eq("전략 코드 extra", c7.advice.code, "extra");
eq("전략: 추가 한도 350만원", c7.advice.text.indexOf("350만 원") >= 0, true, 0);

// 8) 7천 초과자는 추가 한도 200만 + 문화비는 신용카드로 재분류
var c8 = CD.cardDeduction({salary:8000*MAN, children:0, credit:2500*MAN, debit:0, market:0, transit:0, culture:100*MAN});
eq("7천 초과 문화비 재분류", c8.cultureReclassified, true, 0);
eq("7천 초과 문화 사용분 0", c8.used.culture, 0);
eq("7천 초과 크레딧 합산 2,600만", c8.total, 2600*MAN, 2);
eq("7천 초과 기본 한도 250만", c8.baseLimit, 250*MAN, 2);
eq("7천 초과 추가 한도 200만", c8.extraCap, 200*MAN, 2);
eq("7천 초과 공제 90만", c8.deduction, 90*MAN, 2);

// 9) 7천 초과 + 추가 한도 200만 상한 확인
var c9 = CD.cardDeduction({salary:8000*MAN, children:0, credit:0, debit:4000*MAN, market:1000*MAN, transit:300*MAN, culture:0});
// total 5,300, 문턱 2,000 → 체크 2,000×30%=600, 시장 1,000×40%=400, 교통 300×40%=120 → raw 1,120
// 기본 250 + 추가 min(870, 520, 200) = 450
eq("7천 초과 raw 1,120만", c9.rawDeduction, 1120*MAN, 2);
eq("7천 초과 추가 상한 200만", c9.extraDeduction, 200*MAN, 2);
eq("7천 초과 최종 450만", c9.deduction, 450*MAN, 2);
eq("7천 초과 한도 소진 코드 full", c9.advice.code, "full");

// 10) 한도 전액 소진 → full
var c10 = CD.cardDeduction({salary:5000*MAN, children:2, credit:0, debit:5000*MAN, market:500*MAN, transit:200*MAN, culture:200*MAN});
// total 5,900, 문턱 1,250 → 체크 3,750×0.3=1,125, 시장 200, 교통 80, 문화 60 → raw 1,465
// 기본 400 + 추가 min(1,065, 340, 300) = 700
eq("자녀2 최종 700만", c10.deduction, 700*MAN, 2);
eq("자녀2 full 코드", c10.advice.code, "full");

// 11) 급여 0 → 안전
var c11 = CD.cardDeduction({salary:0, children:0, credit:100*MAN, debit:0, market:0, transit:0, culture:0});
eq("급여 0 공제 0", c11.deduction, 0);
eq("급여 0 코드 input", c11.advice.code, "input");

// 12) 예상 절세액 (지방소득세 포함) — 과세표준 직접 입력
var s = CD.simulate({salary:5000*MAN, children:0, credit:1400*MAN, debit:500*MAN, market:100*MAN, transit:60*MAN, culture:30*MAN, taxableInput:6000*MAN});
eq("과세표준 직접 입력 우선", s.taxable, 6000*MAN, 2);
eq("24% 구간", s.bracket.rate, 0.24, 0);
var wantAfter = CD.taxOf(6000*MAN - 245.5*MAN);
eq("절세액 = (세전-세후)×1.1", s.saving, (CD.taxOf(6000*MAN) - wantAfter) * 1.1, 2);
eq("공제 후 과세표준", s.taxableAfter, 6000*MAN - 245.5*MAN, 2);

// 13) 과세표준 자동 추정 + 절세액 0 이상
var s13 = CD.simulate({salary:5000*MAN, children:0, credit:1400*MAN, debit:500*MAN, market:100*MAN, transit:60*MAN, culture:30*MAN});
eq("자동 추정 과세표준 3,175만", s13.taxable, 3175*MAN, 2);
eq("자동 추정 한계세율 15%", s13.bracket.rate, 0.15, 0);
eq("절세액 > 0", s13.saving > 0, true, 0);
var s14 = CD.simulate({salary:0, credit:0, debit:0, market:0, transit:0, culture:0});
eq("빈 입력 절세액 0", s14.saving, 0, 2);

JSON.stringify(out);
"""

ctx = quickjs.Context()
ctx.eval(m.group(1))
results = json.loads(ctx.eval(TESTS))
fails = [r for r in results if not r["ok"]]
for r in results:
    if not r["ok"]:
        print(f"FAIL {r['name']}: got {r['got']} / want {r['want']}")
print(f"\n{len(results) - len(fails)} passed, {len(fails)} failed")
raise SystemExit(1 if fails else 0)
