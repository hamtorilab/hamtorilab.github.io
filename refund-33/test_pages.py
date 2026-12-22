#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""업종별 정적 페이지 25종 + 허브 + sitemap 검증.

- HTML 태그 균형, 메타(title/description/canonical/h1) 고유성
- 업종 프리셋(수입 기본값·업종 선택) 일치
- JSON-LD 파싱·FAQ(화면 FAQ와 일치)·Breadcrumb
- 내부 링크(허브·관련 업종·계산기) 실제 파일 존재
- 허브의 '업종별 바로 계산하기' 25개 링크, sitemap.xml 25개 업종 URL
"""
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

import quickjs

from industry_content import INDUSTRIES as CONTENT

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
HUB = ROOT / "index.html"
SITEMAP = REPO / "sitemap.xml"
BASE = "https://hamtorilab.github.io"
HUB_URL = BASE + "/refund-33/"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
OPTIONAL_CLOSE = {"p", "li", "option", "tr", "td", "th", "thead", "tbody"}


class Doc(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.ids = []
        self.anchors = []
        self.metas = {}
        self.links = []
        self.ld_scripts = []
        self.in_ld = False
        self.ld_buf = []
        self.in_title = False
        self.title = ""
        self.h1 = []
        self.in_h1 = False
        self.h1_buf = []
        self.summaries = []
        self.in_summary = False
        self.sum_buf = []
        self.h2s = []
        self.in_h2 = False
        self.h2_buf = []
        self.html_lang = None
        self.text_parts = []
        self.in_script_or_style = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "html":
            self.html_lang = a.get("lang")
        if tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.metas[key] = a.get("content", "")
        if tag == "link":
            self.links.append(a)
        if tag == "a" and "href" in a:
            self.anchors.append((a["href"], a.get("target", ""), a.get("rel", "")))
        if tag == "script":
            self.in_script_or_style += 1
            if a.get("type") == "application/ld+json":
                self.in_ld = True
                self.ld_buf = []
        if tag == "style":
            self.in_script_or_style += 1
        if tag == "title":
            self.in_title = True
            self.title_buf = []
        if tag == "h1":
            self.in_h1 = True
            self.h1_buf = []
        if tag == "h2":
            self.in_h2 = True
            self.h2_buf = []
        if tag == "summary":
            self.in_summary = True
            self.sum_buf = []
        if tag in VOID:
            return
        if tag in OPTIONAL_CLOSE and self.stack and self.stack[-1] == tag:
            self.stack.pop()
        self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "meta":
            key = a.get("name") or a.get("property")
            if key:
                self.metas[key] = a.get("content", "")

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script_or_style = max(0, self.in_script_or_style - 1)
            if self.in_ld:
                self.ld_scripts.append("".join(self.ld_buf))
                self.in_ld = False
        if tag == "style":
            self.in_script_or_style = max(0, self.in_script_or_style - 1)
        if tag == "title":
            self.in_title = False
            self.title = "".join(self.title_buf).strip()
        if tag == "h1":
            self.in_h1 = False
            self.h1.append("".join(self.h1_buf).strip())
        if tag == "h2":
            self.in_h2 = False
            self.h2s.append("".join(self.h2_buf).strip())
        if tag == "summary":
            self.in_summary = False
            self.summaries.append("".join(self.sum_buf).strip())
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"stray </{tag}>")
            return
        if self.stack[-1] == tag:
            self.stack.pop()
        else:
            # 옵션 태그 생략 관용
            if tag in OPTIONAL_CLOSE and tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.errors.append(f"unclosed <{self.stack.pop()}> before </{tag}>")
                if self.stack:
                    self.stack.pop()
            else:
                self.errors.append(f"mismatch </{tag}> (open: <{self.stack[-1]}>)")
                if tag in self.stack:
                    while self.stack and self.stack[-1] != tag:
                        self.stack.pop()
                    if self.stack:
                        self.stack.pop()

    def handle_data(self, data):
        if self.in_ld:
            self.ld_buf.append(data)
        if self.in_title:
            self.title_buf.append(data)
        if self.in_h1:
            self.h1_buf.append(data)
        if self.in_h2:
            self.h2_buf.append(data)
        if self.in_summary:
            self.sum_buf.append(data)
        if not self.in_script_or_style:
            self.text_parts.append(data)

    def close(self):
        super().close()
        for t in self.stack:
            self.errors.append(f"unclosed <{t}>")


def parse(path):
    d = Doc()
    d.feed(path.read_text(encoding="utf-8"))
    d.close()
    return d


def local_path(href):
    """BASE로 시작하는 내부 URL → (로컬 파일 경로, 앵커) 또는 None"""
    if not href.startswith(BASE):
        return None
    rest = href[len(BASE):]
    anchor = ""
    if "#" in rest:
        rest, anchor = rest.split("#", 1)
    rest = rest.lstrip("/")
    p = REPO / rest
    if rest == "" or rest.endswith("/"):
        p = p / "index.html"
    return p, anchor


def main():
    fails = []
    # 1) RC 업종 데이터·콘텐츠 일치
    hub_doc = parse(HUB)
    hub_html = HUB.read_text(encoding="utf-8")
    core = re.search(r"/\* @calc-core-start \*/(.*?)/\* @calc-core-end \*/", hub_html, re.S).group(1)
    ctx = quickjs.Context()
    ctx.eval(core)
    rc = json.loads(ctx.eval("JSON.stringify(RC.INDUSTRIES)"))
    if len(rc) != 25:
        fails.append(f"RC industries != 25 ({len(rc)})")
    rc_by_key = {i["key"]: i for i in rc}
    c_by_key = {c["key"]: c for c in CONTENT}
    if set(rc_by_key) != set(c_by_key):
        fails.append(f"industry keys differ: {set(rc_by_key) ^ set(c_by_key)}")

    docs = {}
    titles, descs, h1s = {}, {}, {}
    expected_urls = set()

    # 2) 업종별 페이지
    for c in CONTENT:
        ind = rc_by_key.get(c["key"])
        if not ind:
            continue
        slug = c["slug"]
        f = ROOT / slug / "index.html"
        page_url = f"{HUB_URL}{slug}/"
        expected_urls.add(page_url)
        if not f.exists():
            fails.append(f"{slug}: index.html missing")
            continue
        d = parse(f)
        docs[slug] = d
        raw = f.read_text(encoding="utf-8")
        tag = f"{slug}"

        if d.errors:
            fails.append(f"{tag}: HTML errors {d.errors[:5]}")
        dup_ids = {x for x in d.ids if d.ids.count(x) > 1}
        if dup_ids:
            fails.append(f"{tag}: duplicate ids {sorted(dup_ids)}")
        if d.html_lang != "ko":
            fails.append(f"{tag}: html lang={d.html_lang}")
        if "description" not in d.metas or ind["code"] not in d.metas.get("description", ""):
            fails.append(f"{tag}: meta description missing/code absent")
        if d.metas.get("robots") != "index,follow,max-image-preview:large":
            fails.append(f"{tag}: robots meta")
        can = [l.get("href") for l in d.links if l.get("rel") == "canonical"]
        if can != [page_url]:
            fails.append(f"{tag}: canonical {can} != {page_url}")
        if d.metas.get("og:url") != page_url:
            fails.append(f"{tag}: og:url {d.metas.get('og:url')}")
        if not d.title or c["short"] not in d.title or ind["code"] not in d.title:
            fails.append(f"{tag}: title invalid: {d.title!r}")
        if len(d.h1) != 1 or c["short"] not in d.h1[0]:
            fails.append(f"{tag}: h1 count/name {d.h1}")
        # h1 텍스트는 <br>/accent 포함 → 공백 정리해 비교
        h1_norm = " ".join((d.h1[0] if d.h1 else "").split())

        # 고유성
        for bucket, val in ((titles, d.title), (descs, d.metas.get("description", "")), (h1s, h1_norm)):
            if val in bucket.values():
                fails.append(f"{tag}: duplicate meta/h1 value {val[:40]!r} (also {bucket})")
            bucket[slug] = val

        # 프리셋: 수입 기본값 · 업종 선택
        m = re.search(r'<input id="incomeInput"[^>]*value="(\d+)"', raw)
        if not m or int(m.group(1)) != c["preset"]:
            fails.append(f"{tag}: incomeInput preset {m.group(1) if m else None} != {c['preset']}")
        if f'sel.value = "{c["key"]}";' not in raw:
            fails.append(f"{tag}: industry default select not set to {c['key']}")

        # 업종 수치·문안
        if f'단순경비율 {ind["basic"]:.1f}%' not in raw:
            fails.append(f"{tag}: basic rate {ind['basic']} text missing")
        if ind["injeok"] and ind["over"] is not None and f'{ind["over"]:.1f}%' not in raw:
            fails.append(f"{tag}: over rate {ind['over']} text missing")
        if f'{ind["code"]}' not in raw:
            fails.append(f"{tag}: code missing")
        cta = raw.count("euding.tistory.com")
        if cta < 2:
            fails.append(f"{tag}: tistory CTA count {cta}")
        if "<!-- @prose-start -->" not in raw or "<!-- @ld-start -->" not in raw:
            fails.append(f"{tag}: marker comments missing")
        if "@hub-industries-start" in raw.split("<div class=\"card\" id=\"industries\">")[0]:
            pass

        # 허브 링크(빵부호 + 같은 분야 업종)
        hrefs = [h for h, _, _ in d.anchors]
        if HUB_URL not in hrefs:
            fails.append(f"{tag}: hub link missing")
        rel_links = [h for h in hrefs if h.startswith(HUB_URL) and h != HUB_URL and "#" not in h]
        rel_slugs = {h[len(HUB_URL):].strip("/") for h in rel_links}
        same_group = [x for x in rc if x["group"] == ind["group"] and x["key"] != ind["key"]]
        if len(rel_slugs & {c_by_key[x["key"]]["slug"] for x in same_group}) < min(3, len(same_group)):
            fails.append(f"{tag}: related industry links insufficient {sorted(rel_slugs)}")
        if slug in rel_slugs - {slug}:
            pass

        # JSON-LD
        if len(d.ld_scripts) < 3:
            fails.append(f"{tag}: ld+json count {len(d.ld_scripts)}")
        objs = []
        for i, s in enumerate(d.ld_scripts):
            try:
                objs.append(json.loads(s))
            except Exception as e:
                fails.append(f"{tag}: ld+json #{i} parse error {e}")
        types = [o.get("@type") for o in objs if isinstance(o, dict)]
        if "WebApplication" not in types or "FAQPage" not in types or "BreadcrumbList" not in types:
            fails.append(f"{tag}: ld types {types}")
        for o in objs:
            if not isinstance(o, dict):
                continue
            if o.get("@type") == "WebApplication":
                if o.get("url") != page_url or c["short"] not in o.get("name", ""):
                    fails.append(f"{tag}: WebApplication url/name mismatch")
            if o.get("@type") == "BreadcrumbList":
                items = o.get("itemListElement", [])
                if len(items) != 3 or items[-1].get("item") != page_url or items[-1].get("name") != c["short"]:
                    fails.append(f"{tag}: BreadcrumbList mismatch")
                if items[1].get("item") != HUB_URL:
                    fails.append(f"{tag}: BreadcrumbList hub mismatch")
            if o.get("@type") == "FAQPage":
                qs = [q.get("name") for q in o.get("mainEntity", [])]
                if qs != d.summaries:
                    fails.append(f"{tag}: FAQ LD vs visible mismatch ({len(qs)} vs {len(d.summaries)})")
                if len(qs) < 5:
                    fails.append(f"{tag}: FAQ count {len(qs)} < 5")
                # FAQ 답변 고유성(공통 2개 제외 3개 이상 고유)
                texts = [q["acceptedAnswer"]["text"] for q in o.get("mainEntity", [])]
                if len(set(texts)) < 5:
                    fails.append(f"{tag}: duplicate FAQ answers within page")

        # 본문 고유성: 업종별 고유 문장 확인
        if c["short"] not in "".join(d.text_parts):
            fails.append(f"{tag}: short name not in visible text")

    # 3) 페이지 간 FAQ 질문 고유성 (25페이지 × 5문항 = 125개 모두 고유)
    all_faq_q = {}
    for slug, d in docs.items():
        if len(set(d.summaries)) != len(d.summaries):
            fails.append(f"{slug}: duplicate FAQ question within page")
        for q in d.summaries:
            all_faq_q.setdefault(q, []).append(slug)
    repeated = {q: p for q, p in all_faq_q.items() if len(p) > 1}
    for q, pages in repeated.items():
        fails.append(f"FAQ question repeated across {len(pages)} pages: {q} {pages[:4]}")
    total_q = sum(len(d.summaries) for d in docs.values())
    print(f"FAQ questions total: {total_q}, unique: {len(all_faq_q)}")

    # 4) 허브: 업종별 바로 계산하기 25개
    hub_d = hub_doc
    if hub_d.errors:
        fails.append(f"hub: HTML errors {hub_d.errors[:5]}")
    hub_text = hub_html
    if 'id="industries"' not in hub_text:
        fails.append("hub: industries section missing")
    hub_links = {h[len(HUB_URL):].strip("/") for h, _, _ in hub_d.anchors if h.startswith(HUB_URL) and "#" not in h}
    for c in CONTENT:
        if c["slug"] not in hub_links:
            fails.append(f"hub: industry link missing {c['slug']}")
    hub_sec = hub_text.split('id="industries"')[1].split("<!-- @hub-industries-end -->")[0]
    for ind in rc:
        if f'{ind["code"]}' not in hub_sec:
            fails.append(f"hub: code {ind['code']} missing in industries section")

    # 5) 내부 링크(모든 페이지 + 허브) 실제 파일 존재
    for label, d in list(docs.items()) + [("hub", hub_d)]:
        for href, target, rel in d.anchors:
            lp = local_path(href)
            if lp is None:
                if href.startswith("http://"):
                    fails.append(f"{label}: insecure link {href}")
                continue
            p, anchor = lp
            if not p.exists():
                fails.append(f"{label}: broken internal link {href} -> {p}")
                continue
            if anchor:
                target_doc = d if href.startswith("#") else (docs.get(p.parent.name) if p.name == "index.html" and p.parent.parent == ROOT else parse(p))
                if target_doc is None:
                    target_doc = parse(p)
                if anchor not in target_doc.ids:
                    fails.append(f"{label}: missing anchor #{anchor} in {href}")

    # 6) sitemap.xml
    tree = ET.parse(SITEMAP)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text.strip() for e in tree.getroot().findall("s:url/s:loc", ns)]
    if len(locs) != len(set(locs)):
        fails.append("sitemap: duplicate locs")
    for u in expected_urls:
        if u not in locs:
            fails.append(f"sitemap: missing {u}")
    for u in locs:
        if u.startswith(BASE):
            rest = u[len(BASE):].lstrip("/")
            p = REPO / rest
            if rest == "" or rest.endswith("/"):
                p = p / "index.html"
            if not p.exists():
                fails.append(f"sitemap: loc without file {u}")
        else:
            fails.append(f"sitemap: unexpected loc {u}")
    ind_locs = [u for u in locs if u.startswith(HUB_URL) and u != HUB_URL]
    if len(ind_locs) != 25:
        fails.append(f"sitemap: industry url count {len(ind_locs)} != 25")

    print(f"pages checked: {len(docs)} / 25, sitemap urls: {len(locs)} (industry {len(ind_locs)})")
    if fails:
        print(f"\nFAIL ({len(fails)}):")
        for x in fails:
            print(" -", x)
        return 1
    print("ALL PAGE CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
