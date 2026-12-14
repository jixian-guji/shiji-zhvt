# -*- coding: utf-8 -*-
r"""逐篇验收五部合订本「书口篇名 + 扉页大题」是否与本篇一致。

背景：整部合订本只有一份导言，若不在每篇扉页前显式重设
\l__zhvt_chapter_title_tl / \l__zhvt_title_display_tl，
篇名会慢一篇（书口）、甚至恒为首篇名（扉页大字）。

口径：
  * 期望篇名取单篇 .tex 里第一个 \juan{篇名}{卷名} 的第一参数（＝单篇定稿）；
  * 书口栏篇名按单篇 PDF 第 2 页的实印值比对（长篇名在书口栏会被裁，
    这是单篇定稿既有口径，不算缺陷）；
  * 扉页大字应与期望篇名逐字相同（大字不受书口框限制）。
  * 目录页书口保持 2 字短部名。
"""
import os
import re
import sys
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
BUILD = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(BUILD)
DEST = os.path.dirname(OUT)
sys.path.insert(0, BUILD)
import gen_wubu as W
import gen_hebu as H

rows = W.collect()


def shukou(page):
    """书口栏 storage y 520..570、x 400..560 的篇名文字。"""
    a = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                r = s["bbox"]
                t = s["text"].strip()
                if 520 < r[1] < 570 and 400 < r[0] < 560 and t:
                    a.append((r[0], t))
    return "".join(t for _, t in sorted(a))


def bigtitle(page):
    """扉页大字（>50pt）。"""
    return "".join(s["text"].strip()
                   for b in page.get_text("dict")["blocks"]
                   for l in b.get("lines", [])
                   for s in l.get("spans", [])
                   if s["size"] > 50).strip()


def juan_name(r):
    p = os.path.join(DEST, r["folder"], r["name"] + ".tex")
    t = open(p, encoding="utf-8", errors="replace").read()
    m = re.search(r"\\juan\{([^}]*)\}\{", t[t.index(r"\maketitle"):])
    return m.group(1) if m else r["name"]


def main():
    total = bad = 0
    for c in W.CATS[:5]:
        g = [r for r in rows if c["a"] <= r["v"] <= c["b"]]
        cat = pymupdf.open(os.path.join(OUT, "目录_" + c["title"] + ".pdf"))
        catpages = cat.page_count
        d = pymupdf.open(os.path.join(OUT, c["pdf"]))
        short = c["shukou"].replace("目录", "")
        print("\n=== %s  %d 页 / 目录 %d 页 / %d 篇 ===" % (
            c["pdf"], d.page_count, catpages, len(g)))
        print("  目录页 p1 书口=%r（应为部名 %r）" % (shukou(d[0]), short))
        if shukou(d[0]) != short:
            bad += 1
        p = catpages + 1
        for r in g:
            total += 1
            exp = juan_name(r)
            src = pymupdf.open(r["src"])
            exp_sk = shukou(src[1]) if src.page_count > 1 else exp
            npage = src.page_count
            got_sk = shukou(d[p - 1])
            got_big = bigtitle(d[p - 1])
            ok = (got_big == exp and got_sk == exp_sk)
            if not ok:
                bad += 1
                print("  ❌ 卷%-3d %-12s 扉页p%-4d 书口=%r(期望%r) 大字=%r(期望%r)" % (
                    r["v"], r["name"], p, got_sk, exp_sk, got_big, exp))
            p += npage
        print("  末篇止页 p%d / 全册 %d 页 %s" % (
            p - 1, d.page_count, "✅" if p - 1 == d.page_count else "❌"))
        if p - 1 != d.page_count:
            bad += 1
        # 页码连续
        vals, n = H.page_numbers(os.path.join(OUT, c["pdf"]))
        seq = [v[1] for v in vals]
        good = seq == list(range(1, n + 1))
        print("  书口页码 1..%d 连续：%s" % (n, "✅" if good else "❌"))
        if not good:
            bad += 1
    print("\n===== 共核 %d 篇，异常 %d 处 =====" % (total, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
