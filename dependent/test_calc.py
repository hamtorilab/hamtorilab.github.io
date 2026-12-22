#!/usr/bin/env python3
"""맞벌이·부양가족 인적공제 계산 로직 검증 — index.html의 calc-core 블록을 quickjs로 실행."""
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
eq("근로소득공제 3,000만", DC.earnedDeduction(3000*MAN), 750*MAN + 1500*MAN*0.15);
eq("근로소득공제 4,000만", DC.earnedDeduction(4000*MAN), 750*MAN + 2500*MAN*0.15);
eq("근로소득공제 8,500만", DC.earnedDeduction(8500*MAN), 1200*MAN + 4000*MAN*0.05);
eq("근로소득공제 상한 2,000만", DC.earnedDeduction(40000*MAN), 2000*MAN);

// 2) 산출세액·구간
eq("산출세액 1,400만", DC.taxOf(1400*MAN), 84*MAN);
eq("산출세액 5,000만", DC.taxOf(5000*MAN), 624*MAN);
eq("산출세액 8,800만", DC.taxOf(8800*MAN), 1536*MAN);
eq("산출세액 1.5억", DC.taxOf(15000*MAN), 3706*MAN);
eq("한계세율 6% 구간", DC.bracketRate(1400*MAN), 0.06, 0);
eq("한계세율 15% 구간", DC.bracketRate(1401*MAN), 0.15, 0);
eq("한계세율 24% 구간", DC.bracketRate(6000*MAN), 0.24, 0);
eq("한계세율 35% 구간", DC.bracketRate(8801*MAN), 0.35, 0);
eq("한계세율 38% 구간", DC.bracketRate(20000*MAN), 0.38, 0);
eq("한계세율 40% 구간", DC.bracketRate(40000*MAN), 0.40, 0);
eq("한계세율 42% 구간", DC.bracketRate(70000*MAN), 0.42, 0);
eq("한계세율 45% 구간", DC.bracketRate(100001*MAN), 0.45, 0);

// 3) 과세표준 추정 (부양가족 공제 전: 근로소득공제 + 4대보험 9% + 본인 기본공제 150만)
eq("추정 과세표준 8,500만", DC.estimateTaxable(8500*MAN), 6185*MAN, 2);
eq("추정 과세표준 4,000만", DC.estimateTaxable(4000*MAN), 2365*MAN, 2);
eq("추정 과세표준 0", DC.estimateTaxable(0), 0);

// 4) 지방소득세 포함 한계세율 절세액 — 150만 원 / 250만 원 (블로그 표와 대조)
eq("150만@6% = 9.9만", DC.saving(1400*MAN, 150*MAN), 99000, 2);
eq("150만@15% = 24.75만", DC.saving(5000*MAN, 150*MAN), 247500, 2);
eq("150만@24% = 39.6만", DC.saving(8800*MAN, 150*MAN), 396000, 2);
eq("150만@35% = 57.75만", DC.saving(15000*MAN, 150*MAN), 577500, 2);
eq("150만@38% = 62.7만", DC.saving(30000*MAN, 150*MAN), 627000, 2);
eq("150만@40% = 66만", DC.saving(50000*MAN, 150*MAN), 660000, 2);
eq("150만@42% = 69.3만", DC.saving(100000*MAN, 150*MAN), 693000, 2);
eq("150만@45% = 74.25만", DC.saving(105000*MAN, 150*MAN), 742500, 2);
eq("250만@24% = 66만", DC.saving(8800*MAN, 250*MAN), 660000, 2);
eq("250만@6% = 16.5만", DC.saving(1400*MAN, 250*MAN), 165000, 2);

// 5) 구간 경계를 넘으면 아래 구간 세율이 적용
eq("경계 넘는 400만@과표5,100만", DC.saving(5100*MAN, 400*MAN), 69*MAN*1.1, 2);
// 6) 산출세액 0원 한도 (공제 초과분 소멸)
eq("과표 100만에 300만 공제", DC.saving(100*MAN, 300*MAN), 6*MAN*1.1, 2);
eq("과표 0", DC.saving(0, 400*MAN), 0);

// 7) 부양가족 항목 구성
var items = DC.dependentItems({parent60:1, parent70:1, children:2, disabled:1});
eq("항목 수 4명", items.length, 4, 0);
eq("장애인은 첫 항목에 +200만", items[0].amount, 350*MAN);
eq("70세 부모 250만", items[1].amount, 250*MAN);
eq("자녀 150만", items[2].amount, 150*MAN);
eq("합계 900만", DC.itemsTotal(items), 900*MAN);
items = DC.dependentItems({children:1, disabled:3});
eq("장애인은 부양가족 수를 넘지 않음", DC.itemsTotal(items), 350*MAN);

// 8) 부녀자·한부모 공제
eq("부녀자 50만", DC.personalCredit("female"), 50*MAN);
eq("한부모 100만", DC.personalCredit("single"), 100*MAN);
eq("없음 0", DC.personalCredit("none"), 0);
eq("총급여 4,000만 부녀자 가능(근로소득금액 2,875만)", DC.personalEligible("female", "salary", 4000*MAN, 0), true, 0);
eq("총급여 4,500만 부녀자 불가(근로소득금액 3,300만)", DC.personalEligible("female", "salary", 4500*MAN, 0), false, 0);
eq("구간 15% 이하 선택 시 가능", DC.personalEligible("female", "bracket", 0, 1), true, 0);
eq("구간 24% 선택 시 불가", DC.personalEligible("single", "bracket", 0, 2), false, 0);

// 9) 구간 직접 선택 대표 과세표준
var sp = DC.resolveSpouse({mode:"bracket", bracket:2});
eq("24% 구간 대표 과세표준 8,800만", sp.taxable, 8800*MAN, 0);
eq("45% 구간 대표 과세표준 10억 500만", DC.resolveSpouse({mode:"bracket", bracket:7}).taxable, 105000*MAN, 0);
eq("구간 24% 한계세율", sp.rate, 0.24, 0);

// 10) 자녀세액공제 (2026년 귀속 9세 이상 기준)
eq("자녀세액공제 1명", DC.childTaxCredit(1), 25*MAN);
eq("자녀세액공제 2명", DC.childTaxCredit(2), 55*MAN);
eq("자녀세액공제 3명", DC.childTaxCredit(3), 95*MAN);
eq("자녀세액공제 4명", DC.childTaxCredit(4), 135*MAN);
eq("자녀세액공제 0명", DC.childTaxCredit(0), 0);

// 11) 기본 시나리오: A 8,500만(24%) · B 4,000만(15%) · 70세 부모 1 · 자녀 1
var s = DC.simulate({
  a: {mode:"salary", salary:8500*MAN, personal:"none"},
  b: {mode:"salary", salary:4000*MAN, personal:"none"},
  parent70: 1, children: 1
});
eq("A 과표 6,185만", s.A.taxable, 6185*MAN, 2);
eq("B 과표 2,365만", s.B.taxable, 2365*MAN, 2);
eq("A 한계세율 24%", s.A.rate, 0.24, 0);
eq("B 한계세율 15%", s.B.rate, 0.15, 0);
eq("부양가족 공제 400만", s.itemsTotal, 400*MAN);
eq("A에게 몰아주기 105.6만", s.allToA.total, 1056000, 2);
eq("B에게 몰아주기 66만", s.allToB.total, 660000, 2);
eq("나눌 때(최적) = 최댓값", s.split.total, Math.max(s.allToA.total, s.allToB.total), 2);
eq("최대 차이 39.6만", s.diff, 396000, 2);
eq("승자 A", s.bestWho, "A");
eq("A 몰아주기 승", s.winA, true, 0);
eq("B 몰아주기 패", s.winB, false, 0);

// 12) 반대: A 4,000만 · B 8,500만 → B 승
var s2 = DC.simulate({
  a: {mode:"salary", salary:4000*MAN, personal:"none"},
  b: {mode:"salary", salary:8500*MAN, personal:"none"},
  parent70: 1, children: 1
});
eq("승자 B", s2.bestWho, "B");
eq("B에게 몰아주기 105.6만", s2.allToB.total, 1056000, 2);
eq("차이 39.6만", s2.diff, 396000, 2);

// 13) 같은 세율: A 4,000만 · B 4,000만 · 70세 부모 1 → 차이 0
var s3 = DC.simulate({
  a: {mode:"salary", salary:4000*MAN, personal:"none"},
  b: {mode:"salary", salary:4000*MAN, personal:"none"},
  parent70: 1
});
eq("같은 세율 차이 0", s3.diff, 0, 2);
eq("같은 세율 승자 same", s3.bestWho, "same");
eq("같은 세율 A 합계 = 250만×15%×1.1", s3.allToA.total, 250*MAN*0.15*1.1, 2);
eq("같은 세율 B 합계 = 250만×15%×1.1", s3.allToB.total, 250*MAN*0.15*1.1, 2);

// 14) 구간 직접 선택: A 24% · B 15% · 70세 부모 1(250만)
var s4 = DC.simulate({
  a: {mode:"bracket", bracket:2, personal:"none"},
  b: {mode:"bracket", bracket:1, personal:"none"},
  parent70: 1
});
eq("구간 A 24% 절세 66만", s4.allToA.saveA, 660000, 2);
eq("구간 B 15% 절세 41.25만", s4.allToB.saveB, 412500, 2);
eq("구간 선택 승자 A", s4.bestWho, "A");
eq("구간 선택 차이 24.75만", s4.diff, 247500, 2);

// 15) 본인 추가공제(부녀자) — A 4,000만 여성
var s5 = DC.simulate({
  a: {mode:"salary", salary:4000*MAN, personal:"female"},
  b: {mode:"salary", salary:4000*MAN, personal:"none"},
  children: 1
});
eq("부녀자 공제 적용", s5.A.personal, 50*MAN);
eq("부녀자 공제 반영(자녀150+부녀자50만, 15%)", s5.allToA.saveA, (150+50)*MAN*0.15*1.1, 2);
// A 8,500만은 종합소득금액 3,000만 초과 → 부녀자 공제 미적용
var s6 = DC.simulate({
  a: {mode:"salary", salary:8500*MAN, personal:"female"},
  b: {mode:"salary", salary:4000*MAN, personal:"none"},
  parent70: 1
});
eq("고소득 부녀자 공제 미적용", s6.A.personal, 0);
eq("미적용 금액 기록", s6.A.personalDropped, 50*MAN);

// 16) 장애인 부모(70세 이상): 150+100+200 = 450만
var s7 = DC.simulate({
  a: {mode:"salary", salary:8500*MAN, personal:"none"},
  b: {mode:"salary", salary:4000*MAN, personal:"none"},
  parent70: 1, disabled: 1
});
eq("장애인 70세 부모 450만", s7.itemsTotal, 450*MAN);
eq("450만×24%×1.1 = 118.8만", s7.allToA.saveA, 450*MAN*0.24*1.1, 2);

// 17) 부양가족 0명 → 모두 0, bestWho none
var s8 = DC.simulate({
  a: {mode:"salary", salary:8500*MAN, personal:"none"},
  b: {mode:"salary", salary:4000*MAN, personal:"none"}
});
eq("부양가족 0명 차이 0", s8.diff, 0, 2);
eq("부양가족 0명 bestWho none", s8.bestWho, "none");

// 18) 과세표준보다 공제가 크면 산출세액 한도
var s9 = DC.simulate({
  a: {mode:"salary", salary:2000*MAN, personal:"none"}, // 과표 845만
  b: {mode:"salary", salary:4000*MAN, personal:"none"},
  parent70: 1, children: 5, disabled: 4  // 250 + 750 + 800 = 1,800만
});
eq("과표 초과 시 A 절세 = 산출세액×1.1", s9.allToA.saveA, DC.taxOf(845*MAN)*1.1, 2);
eq("한도 걸림 표시", s9.capped, true, 0);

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
