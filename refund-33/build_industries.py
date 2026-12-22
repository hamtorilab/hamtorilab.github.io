#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""3.3% 환급 계산기 — 업종별 정적 페이지 25종 생성 스크립트.

- 입력: refund-33/index.html(허브, CSS·계산 엔진·공통 레이아웃) + industry_content.py(업종별 문안)
- 출력: refund-33/<slug>/index.html (25개), 허브의 '업종별 바로 계산하기' 목록, sitemap.xml 업종 URL
- 수치는 index.html의 RC.INDUSTRIES·RC.simulate를 quickjs로 실행해 페이지 예시와 일치시킨다.
"""
import html
import json
import math
import pathlib
import re

import quickjs

from industry_content import INDUSTRIES as CONTENT

BASE = "https://hamtorilab.github.io"
HUB_URL = BASE + "/refund-33/"
ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
HUB = ROOT / "index.html"
SITEMAP = REPO / "sitemap.xml"
TODAY = "2026-12-20"
MAN = 10000

GROUP_EMOJI = {
    "IT·디자인": "💻",
    "배달·라이더": "🛵",
    "강사·학원": "📚",
    "콘텐츠·창작": "🎬",
    "자문·일반 자유직업": "🧭",
}
POPULAR = ["sw", "quick", "teacher", "creator"]


def esc(s):
    return html.escape(str(s), quote=True)


def round1(x):
    return math.floor(x * 10 + 0.5) / 10


def fmt_man1(won):
    v = round1(won / MAN)
    s = f"{v:,.1f}"
    if s.endswith(".0"):
        s = s[:-2]
    return s + "만 원"


def fmt_won(won):
    return f"{int(round(won)):,}원"


def load_rc(tpl):
    m = re.search(r"/\* @calc-core-start \*/(.*?)/\* @calc-core-end \*/", tpl, re.S)
    if not m:
        raise SystemExit("calc-core block not found in index.html")
    ctx = quickjs.Context()
    ctx.eval(m.group(1))
    inds = json.loads(ctx.eval("JSON.stringify(RC.INDUSTRIES)"))
    return ctx, inds


def simulate(ctx, key, monthly_man):
    js = (
        "JSON.stringify(RC.simulate({mode:'solo', income:%d, industry:%s, started:'new'}))"
        % (monthly_man * 12 * MAN, json.dumps(key))
    )
    return json.loads(ctx.eval(js))


def f1(x):
    return f"{float(x):.1f}"


def rate_badge(ind):
    if ind["injeok"] and ind["over"] is not None:
        return f'{f1(ind["basic"])}%/{f1(ind["over"])}%'
    return f'{f1(ind["basic"])}%'


def chip(ind, content):
    return (
        f'<a href="{HUB_URL}{content["slug"]}/"><b>{esc(content["short"])}</b>'
        f'<span>{ind["code"]} · {rate_badge(ind)}</span></a>'
    )


def related_keys(ind, all_inds):
    same = [x["key"] for x in all_inds if x["group"] == ind["group"] and x["key"] != ind["key"]]
    extra = [k for k in POPULAR if k != ind["key"] and k not in same]
    return (same + extra)[:5]


def build_prose(c, ind, s, all_inds):
    code = ind["code"]
    basic, over, base = ind["basic"], ind["over"], ind["base"]
    injeok = ind["injeok"]
    prev_limit, year_limit = ind["prevLimit"], ind["yearLimit"]
    if injeok:
        cat = "인적용역(940***)"
        rate_cell = f'<b>{f1(basic)}%</b>'
        if over is not None:
            rate_cell += f' (수입 4,000만 원 초과분은 {f1(over)}%)'
    else:
        cat = "전문서비스업" if prev_limit == 2400 else "정보통신·운수업"
        rate_cell = f'<b>{f1(basic)}%</b> (수입금액 전체 적용·초과율 없음)'

    # 사업소득금액·경비 설명(초과율 반영 여부)
    if injeok and over is not None and s["income"] > 4000 * MAN:
        rate_desc = f"4,000만 원×{f1(basic)}% + 초과분×{f1(over)}%"
    elif injeok:
        rate_desc = f"단순경비율 {f1(basic)}%"
    else:
        rate_desc = f"단순경비율 {f1(basic)}% 전체 적용"

    diff = s["diff"]
    if abs(diff) <= 0.5:
        verdict = f"기납부 3.3%({fmt_won(s['withheld'])})와 차액 없음"
    elif diff > 0:
        verdict = f"기납부 3.3%({fmt_won(s['withheld'])})와 비교하면 <b>약 {fmt_won(diff)} 환급 예상</b>"
    else:
        verdict = f"기납부 3.3%({fmt_won(s['withheld'])})와 비교하면 <b>약 {fmt_won(-diff)} 추가납부 예상</b>"

    income_man = c["preset"] * 12
    example = (
        f"필요경비 <b>{fmt_won(s['expense'])}</b>({rate_desc}) → 사업소득금액 {fmt_won(s['biz'])} → 기본공제 150만 원 → "
        f"과세표준 {fmt_won(s['taxable'])} → 산출세액 {fmt_won(s['tax'])} → 표준세액공제 {fmt_won(s['credit'])} → "
        f"소득세 {fmt_won(s['decision'])} + 지방소득세 {fmt_won(s['localTax'])} = 총 납부세액 <b>{fmt_won(s['totalTax'])}</b>. "
        f"{verdict}."
    )

    faqs = list(c["faqs"])
    faqs.append((
        f"{c['short']} 단순경비율은 누가 쓸 수 있나요?",
        f"올해(2026년) 새로 시작했거나 직전 연도(2025년) 수입금액이 {prev_limit:,}만 원 미만이고, "
        f"올해 수입금액이 {year_limit:,}만 원 미만일 때 단순경비율을 쓸 수 있어요. 기준금액과 같으면 대상이 아니에요. "
        "계속사업자는 계산기의 '사업 시작 시기'를 '작년에도 사업을 했어요'로 바꾸고 직전 연도 수입을 넣으면 대상 여부를 바로 확인할 수 있어요.",
    ))
    faqs.append((
        f"{c['short']} 2026년 귀속 단순경비율은 왜 2025년 귀속 값인가요?",
        "국세청은 종합소득세 신고기간이 시작되기 1개월 전까지 그해 귀속 경비율을 고시해요(소득세법 시행령 제145조 제3항). "
        "2026년 귀속 경비율은 2027년 3월경 고시 예정이라, 2026-12-20 현재 최신 확정 고시인 2025년 귀속 경비율"
        "(국세청고시 제2026-14호, 2026-03-30 시행)로 계산했어요. 새 고시가 나오면 비율이 조금 달라질 수 있어요.",
    ))

    caution_html = ""
    marks = ["①", "②", "③"]
    for i, (title, body) in enumerate(c["cautions"]):
        caution_html += f'\n      <li><span class="ck">{marks[i]}</span><span><b>{title}</b> — {body}</span></li>'
    caution_html += (
        '\n      <li><span class="ck">④</span><span><b>신고 기한</b> — 2026년 귀속 종합소득세는 '
        '<b>2027년 5월 1일 ~ 5월 31일(월)</b>에 홈택스·손택스에서 신고·납부해요. 성실신고확인대상자는 6월 30일까지예요.</span></li>'
        '\n      <li class="warn-li"><span class="ck">⑤</span><span><b>이 계산기가 반영하지 않은 것</b> — '
        '자녀세액공제·연금계좌 세액공제, 기장세액공제, 세액감면(창업 등), 가산세, 건강보험료 추가 부담, 지방소득세 10원 미만 절사. '
        '실제 세액은 홈택스 신고 결과가 기준이에요.</span></li>'
    )

    faq_html = ""
    for q, a in faqs:
        faq_html += (
            f'\n    <details class="faq">\n      <summary>{q}</summary>'
            f'\n      <div class="a">{a}</div>\n    </details>'
        )

    by_key = {x["key"]: x for x in all_inds}
    rel = ""
    for k in related_keys(ind, all_inds):
        rel += "\n        " + chip(by_key[k], next(cc for cc in CONTENT if cc["key"] == k))

    prose = f'''  <!-- @prose-start -->
  <div class="card prose">
    <h2>🐹 {c["short"]} 3.3% 세금 환급, 핵심부터</h2>
    <p>{c["intro"][0]}</p>
    <p>{c["intro"][1]}</p>
    <div class="info">
      <b>예시 — 월 {c["preset"]}만 원(연 {income_man:,}만 원) {c["short"]}({code})</b>: {example}
    </div>

    <h3>{c["short"]} 단순경비율·기준 한눈에 보기</h3>
    <div class="tablewrap">
      <table>
        <tbody>
          <tr><th>업종코드</th><td><b>{code}</b> · {esc(c["csv_name"])}</td></tr>
          <tr><th>분류</th><td>{ind["group"]} · {cat}</td></tr>
          <tr><th>단순경비율</th><td>{rate_cell}</td></tr>
          <tr><th>기준경비율</th><td>{f1(base)}% (참고)</td></tr>
          <tr><th>대상 기준</th><td>직전 연도 <b>{prev_limit:,}만 원</b> 미만 &amp; 올해 <b>{year_limit:,}만 원</b> 미만 (신규 사업자는 올해 기준만)</td></tr>
        </tbody>
      </table>
    </div>
    <p class="note">단순경비율·기준경비율은 국세청고시 제2026-14호 「2025년 귀속 경비율 고시」 별표 기준이에요.
      인적용역(940***)만 수입 4,000만 원 초과분에 초과율을 적용하고(고시 제4조), 그 밖의 업종은 기본율을 수입금액 전체에 곱해요.
      <b>2026년 귀속 경비율은 2027년 3월경 고시 예정</b>이라 새 고시가 나오면 비율이 달라질 수 있어요.</p>

    <h3>{c["short"]} 신고할 때 주의할 점</h3>
    <ul class="checklist">{caution_html}
    </ul>

    <h3>{c["short"]} 자주 묻는 질문</h3>{faq_html}

    <h3>같은 분야 다른 업종 계산기</h3>
    <div class="indlinks">{rel}
    </div>
    <p class="note"><a href="{HUB_URL}#industries">전체 25개 업종 목록 보기</a> · <a href="{HUB_URL}">프리랜서·N잡 3.3% 환급 계산기 처음으로</a></p>

    <h3>같이 보면 좋은 글</h3>
    <ul class="links">
      <li><a href="{HUB_URL}">프리랜서·N잡 3.3% 세금 환급 계산기 — 전체 25개 업종·직장인 N잡 모드 <span class="arrow">→</span></a></li>
      <li><a href="https://euding.tistory.com/33" target="_blank" rel="noopener">2026년 귀속 연말정산 부양가족 인적공제 — 기본공제 150만 원·추가공제 4종 <span class="arrow">→</span></a></li>
      <li><a href="https://euding.tistory.com/29" target="_blank" rel="noopener">연금저축·IRP 세액공제 — 한도와 공제율 정리 <span class="arrow">→</span></a></li>
      <li><a href="https://euding.tistory.com/18" target="_blank" rel="noopener">2026년 귀속 월세 세액공제 — 총급여 8,000만 원·공제율 15%/17% 정리 <span class="arrow">→</span></a></li>
      <li><a href="{BASE}/year-end/">2026 연말정산 3종 환급 시뮬레이터 — 의료비·신용카드·청약 한 번에 계산 <span class="arrow">→</span></a></li>
      <li><a href="{BASE}/dependent/">맞벌이 부양가족 인적공제 몰아주기 계산기 <span class="arrow">→</span></a></li>
    </ul>
  </div>
  <!-- @prose-end -->'''
    return prose, faqs


def build_ld(c, ind, page_url, title, desc, faqs):
    feature_list = [
        f'{c["short"]}(업종코드 {ind["code"]}) 단순경비율 {rate_badge(ind)} 기본 선택',
        "월·연 수입 입력 시 기납부 3.3%(소득세 3% + 지방소득세 0.3%) 자동 계산",
        "2026년 귀속 종합소득세 세율(6~45%) 구간별 산출세액 계산",
        "기본공제·부양가족·국민연금·노란우산공제·표준세액공제 반영",
        "직장인 N잡(급여 + 부업) 합산 과세 추가 세금 시뮬레이션",
    ]
    webapp = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": f'{c["short"]} 3.3% 세금 환급 계산기',
        "url": page_url,
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Web",
        "inLanguage": "ko-KR",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
        "description": desc,
        "featureList": feature_list,
    }
    faqpage = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)},
            }
            for q, a in faqs
        ],
    }
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "햄토리 알뜰 계산기", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "3.3% 세금 환급 계산기", "item": HUB_URL},
            {"@type": "ListItem", "position": 3, "name": c["short"], "item": page_url},
        ],
    }
    blocks = []
    for obj in (webapp, faqpage, crumbs):
        blocks.append('<script type="application/ld+json">\n' + json.dumps(obj, ensure_ascii=False, indent=2) + "\n</script>")
    return "<!-- @ld-start -->\n" + "\n".join(blocks) + "\n<!-- @ld-end -->"


def build_page(tpl, ctx, c, ind, s, all_inds):
    code = ind["code"]
    basic, over, base = ind["basic"], ind["over"], ind["base"]
    injeok = ind["injeok"]
    page_url = f'{HUB_URL}{c["slug"]}/'
    preset = c["preset"]
    annual = preset * 12
    diff = s["diff"]
    diff_txt = (
        f"약 {fmt_man1(diff)} 환급" if diff > 0.5
        else (f"약 {fmt_man1(-diff)} 추가납부" if diff < -0.5 else "차액 없음")
    )
    over_phrase = f"(4,000만 원 초과분 {f1(over)}%)" if (injeok and over is not None) else "(수입 전체 적용)"
    title = f'{c["short"]} 3.3% 세금 환급 계산기 | 단순경비율 {f1(basic)}% (업종 {code})'
    desc = (
        f'{c["short"]}(업종코드 {code}) 3.3% 원천징수 수입의 종합소득세 환급액을 바로 계산하세요. '
        f'단순경비율 {f1(basic)}%{over_phrase}로 필요경비를 인정받고, 월 {preset}만 원이면 {diff_txt} 예상. 2026년 귀속 세율 6~45% 반영.'
    )
    og_title = f'{c["short"]} 3.3% 세금 환급 계산기 — 단순경비율 {f1(basic)}%'
    og_desc = f'{c["short"]}({code}) 3.3% 원천징수, 단순경비율 {f1(basic)}%로 예상 환급액을 바로 계산하세요. 월 {preset}만 원이면 {diff_txt} 예상.'

    prose, faqs = build_prose(c, ind, s, all_inds)
    page = tpl

    # ---- head meta ----
    page = re.sub(r"<title>.*?</title>", lambda _m: f"<title>{esc(title)}</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content="[^"]*">',
                  lambda _m: f'<meta name="description" content="{esc(desc)}">', page, count=1)
    page = re.sub(r'<link rel="canonical" href="[^"]*">',
                  lambda _m: f'<link rel="canonical" href="{page_url}">', page, count=1)
    page = re.sub(r'<meta property="og:title" content="[^"]*">',
                  lambda _m: f'<meta property="og:title" content="{esc(og_title)}">', page, count=1)
    page = re.sub(r'<meta property="og:description" content="[^"]*">',
                  lambda _m: f'<meta property="og:description" content="{esc(og_desc)}">', page, count=1)
    page = re.sub(r'<meta property="og:url" content="[^"]*">',
                  lambda _m: f'<meta property="og:url" content="{page_url}">', page, count=1)

    # ---- hero ----
    pill_over = f' · 초과 {f1(over)}%' if (injeok and over is not None) else ""
    hero = f'''<header class="hero">
    <span class="eyebrow">{c["eyebrow"]}</span>
    <h1>{esc(c["short"])} 3.3%,<br><span class="accent">얼마나 돌려받을까?</span></h1>
    <p class="lede">{c["lede"]}</p>
    <div class="meta-row">
      <span class="pill">업종코드 {code}</span>
      <span class="pill">단순경비율 {f1(basic)}%{pill_over}</span>
      <span class="pill">기준경비율 {f1(base)}%(참고)</span>
      <span class="pill">{TODAY} 기준</span>
    </div>
  </header>'''
    page = re.sub(r'<header class="hero">.*?</header>', lambda _m: hero, page, count=1, flags=re.S)

    # ---- breadcrumb (toolnav 뒤) ----
    crumb = f'''
  <nav class="crumb" aria-label="현재 위치">
    <a href="{HUB_URL}">← 3.3% 환급 계산기</a><span>›</span><span>{esc(c["short"])}</span>
  </nav>'''
    m = re.search(r'(<nav class="toolnav"[^>]*>.*?</nav>)', page, re.S)
    if not m:
        raise SystemExit("toolnav not found")
    page = page[:m.end()] + crumb + page[m.end():]

    # ---- 기본값: 수입·업종 ----
    page = re.sub(r'(<input id="incomeInput"[^>]*\bvalue=")\d+(")',
                  lambda _m: f'{_m.group(1)}{preset}{_m.group(2)}', page, count=1)
    old_sel = 'sel.value = "sw";'
    if old_sel not in page:
        raise SystemExit("default industry line not found")
    page = page.replace(old_sel, f'sel.value = {json.dumps(c["key"])};', 1)

    preset_note = (
        f'\n    <p class="note" id="presetNote" style="margin-top:8px">이 페이지는 <b>{esc(c["short"])}({code})</b> '
        f'대표 월 수입 <b>{preset}만 원</b>(연 {annual:,}만 원)을 기본값으로 넣어 두었어요. '
        f'내 수입으로 바꾸면 환급액이 바로 다시 계산돼요.</p>'
    )
    readout_tag = '<div class="readout" id="incomeReadout"></div>'
    if readout_tag not in page:
        raise SystemExit("incomeReadout not found")
    page = page.replace(readout_tag, readout_tag + preset_note, 1)

    # ---- prose / JSON-LD ----
    page = re.sub(r"<!-- @prose-start -->.*?<!-- @prose-end -->", lambda _m: prose, page, count=1, flags=re.S)
    ld = build_ld(c, ind, page_url, title, desc, faqs)
    page = re.sub(r"<!-- @ld-start -->.*?<!-- @ld-end -->", lambda _m: ld, page, count=1, flags=re.S)

    # ---- footer ----
    rate_note = f'{f1(basic)}%' + (f' (초과분 {f1(over)}%)' if (injeok and over is not None) else '')
    page = page.replace(
        "  </footer>",
        f'    <p>업종별 페이지: {esc(c["short"])} · 업종코드 {code} · 단순경비율 {rate_note} (국세청고시 제2026-14호, 2025년 귀속 경비율)</p>\n  </footer>',
        1,
    )
    return page


def build_hub_list(all_inds):
    content_by_key = {c["key"]: c for c in CONTENT}
    groups = []
    for ind in all_inds:
        if ind["group"] not in groups:
            groups.append(ind["group"])
    groups_html = ""
    for g in groups:
        links = "\n        ".join(chip(ind, content_by_key[ind["key"]]) for ind in all_inds if ind["group"] == g)
        groups_html += (
            f'\n    <div class="indgroup">\n      <div class="igt">{GROUP_EMOJI.get(g, "")} {g}</div>'
            f'\n      <div class="indlinks">\n        {links}\n      </div>\n    </div>'
        )
    return f'''<!-- @hub-industries-start -->
  <div class="card" id="industries">
    <h2><span class="num">25</span>업종별 바로 계산하기 <span class="unit">업종코드·단순경비율 반영</span></h2>
    <p class="note" style="margin:-4px 0 14px">내 업종을 고르면 해당 업종코드·단순경비율·대표 수입 예시가 기본으로 세팅된 전용 계산기 페이지가 열려요. 카드의 숫자는 <b>단순경비율 기본%/초과%</b>(초과율이 없는 업종은 기본%만)예요.</p>
    <div class="indgrid">{groups_html}
    </div>
  </div>
  <!-- @hub-industries-end -->'''


def update_sitemap(all_inds):
    content_by_key = {c["key"]: c for c in CONTENT}
    xml = SITEMAP.read_text(encoding="utf-8")
    blocks = re.findall(r"  <url>.*?</url>\n", xml, re.S)
    keep = []
    for b in blocks:
        loc = re.search(r"<loc>(.*?)</loc>", b).group(1)
        # 업종별 페이지 블록은 다시 생성하므로 제거
        if re.match(re.escape(HUB_URL) + r"[a-z-]+/$", loc):
            continue
        keep.append(b)
    industry_blocks = []
    for ind in all_inds:
        c = content_by_key[ind["key"]]
        industry_blocks.append(
            "  <url>\n"
            f"    <loc>{HUB_URL}{c['slug']}/</loc>\n"
            f"    <lastmod>{TODAY}</lastmod>\n"
            "    <changefreq>monthly</changefreq>\n"
            "    <priority>0.8</priority>\n"
            "  </url>\n"
        )
    out = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(keep)
        + "".join(industry_blocks)
        + "</urlset>\n"
    )
    SITEMAP.write_text(out, encoding="utf-8")
    return len(industry_blocks)


def main():
    tpl = HUB.read_text(encoding="utf-8")
    ctx, all_inds = load_rc(tpl)
    rc_by_key = {i["key"]: i for i in all_inds}
    c_by_key = {c["key"]: c for c in CONTENT}

    assert len(all_inds) == 25, len(all_inds)
    assert len(CONTENT) == 25, len(CONTENT)
    assert set(rc_by_key) == set(c_by_key), (set(rc_by_key) ^ set(c_by_key))
    slugs = [c["slug"] for c in CONTENT]
    assert len(set(slugs)) == 25, "duplicate slug"

    # 1) 허브의 업종 목록 갱신
    hub_list = build_hub_list(all_inds)
    tpl2 = re.sub(r"<!-- @hub-industries-start -->.*?<!-- @hub-industries-end -->",
                  lambda _m: hub_list, tpl, count=1, flags=re.S)
    if tpl2 == tpl and "id=\"industries\"" not in tpl:
        raise SystemExit("hub industries placeholder not found")
    HUB.write_text(tpl2, encoding="utf-8")
    tpl = tpl2

    # 2) 업종별 페이지 25개 생성
    for ind in all_inds:
        c = c_by_key[ind["key"]]
        s = simulate(ctx, ind["key"], c["preset"])
        page = build_page(tpl, ctx, c, ind, s, all_inds)
        out_dir = ROOT / c["slug"]
        out_dir.mkdir(exist_ok=True)
        (out_dir / "index.html").write_text(page, encoding="utf-8")
        print(f'{c["slug"]:22s} {ind["code"]} {c["short"]} — 월 {c["preset"]}만 원 → '
              f'{"환급" if s["diff"] > 0 else "추납"} {fmt_won(abs(s["diff"]))}')

    # 3) sitemap.xml 업종 URL 25개 동기화
    n = update_sitemap(all_inds)
    print(f"\n25 pages built, sitemap industry URLs: {n}")


if __name__ == "__main__":
    main()
