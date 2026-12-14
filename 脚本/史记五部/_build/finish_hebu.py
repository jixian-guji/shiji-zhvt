# -*- coding: utf-8 -*-
r"""五部合订本收尾：验收 + 篇目总表补「合订本页码范围」+ 重出总览。

依赖 gen_hebu.py --all 先跑完（产出 hb_<key>.pdf/.aux 与 _hebu_report.json）。
原单篇 PDF 全程只读，另按迁移备份清单逐文件 MD5 复核未被改动。
"""
import os
import re
import sys
import csv
import json
import hashlib
import shutil
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
BUILD = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(BUILD)
DEST = os.path.dirname(OUT)
sys.path.insert(0, BUILD)
import gen_wubu as W
import gen_hebu as H

BK = r"C:\Users\Administrator\WorkBuddy\2026-09-26-14-58-21\_移动前备份_20261114_113749"
BKJSON = os.path.join(BK, "_源文件清单.json")


def aux_pages(key):
    """从 hb_<key>.aux 解析每卷 \juan 页的中文页码（连续重排后的页码）。"""
    f = os.path.join(BUILD, "hb_%s.aux" % key)
    out = {}
    for line in open(f, encoding="utf-8", errors="replace"):
        m = re.search(r"\\@writefile\{toc\}\{\\par.*?卷([^~\\]+)~.*?\\hspace\s*\{4em\}([^}]*)\}", line)
        if m:
            n = H.cn2num(m.group(2).strip())
            if n:
                out[W.cn(m.group(1))] = (n, m.group(2).strip())
    return out


def main():
    rep = json.load(open(os.path.join(BUILD, "_hebu_report.json"),
                         encoding="utf-8"))
    R = {r["部"]: r for r in rep}
    rows = W.collect()
    print("== 五部合订验收 ==")
    for c in W.CATS[:5]:
        r = R.get(c["title"], {})
        print("  %-10s %4s页 预计%4s 零缺字:%s 页码连续:%s %s…%s" % (
            c["title"], r.get("页"), r.get("预计页"), r.get("零缺字"),
            r.get("页码连续"), r.get("首页码"), r.get("末页码")))

    # ---- 篇目总表：补合订本页码范围 ----
    print("\n== 篇目总表补全 ==")
    hdr = ["部", "卷次", "卷次中文", "篇名", "单篇PDF页数",
           "单篇PDF", "所在文件夹", "合订本", "合订本部目录页数",
           "合订本起页", "合订本止页", "合订本页码范围", "合订本卷首页中文",
           "合订本总页", "合订本PDF"]
    outrows = []
    for c in W.CATS[:5]:
        _, g = W.catalog_lines(c, rows)
        ap = aux_pages(c["key"])
        r = R[c["title"]]
        total = r["页"]
        catn = r["目录页"]
        # \juan 页 = 卷名页；其前一页是该篇 \maketitle 扉页 → 篇起页
        starts = {}
        for x in g:
            if x["v"] in ap:
                starts[x["v"]] = ap[x["v"]][0] - 1
        vs = sorted(starts)
        ends = {}
        for i, v in enumerate(vs):
            # ⚠ vs 是「卷号」列表，止页须取下一篇的「起页」减 1；
            #   旧代码写成 vs[i+1]-1（下一个卷号），算出「2–1」这类倒挂范围。
            ends[v] = (starts[vs[i + 1]] - 1) if i + 1 < len(vs) else total
        for x in g:
            v = x["v"]
            s, e = starts.get(v), ends.get(v)
            rng = ("%d–%d" % (s, e)) if s and e else ""
            outrows.append([
                c["title"], v, "卷" + x["vc"], x["name"],
                pymupdf.open(x["src"]).page_count,
                os.path.basename(x["src"]), x["folder"],
                c["title"], catn, s or "", e or "", rng,
                ap.get(v, ("", ""))[1], total, c["pdf"]])
        print("  %-10s 解析到 %2d/%2d 篇卷首页码；起页 %s…%s" % (
            c["title"], len(starts), len(g),
            [starts[v] for v in vs[:3]], [starts[v] for v in vs[-3:]]))
    tmp = os.path.join(BUILD, "_tmp_total.csv")
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(hdr)
        w.writerows(outrows)
    target = os.path.join(OUT, "史记全书篇目总表.csv")
    try:
        os.replace(tmp, target)
        total_csv = os.path.basename(target)
    except PermissionError:
        total_csv = "史记全书篇目总表_合订页码.csv"
        shutil.copy2(tmp, os.path.join(OUT, total_csv))
        print("  ⚠ 原总表被外部程序占用，另存为 " + total_csv)
    print("  总表 %d 行 × %d 列 → %s" % (len(outrows), len(hdr), total_csv))

    # ---- 单篇 PDF 完整性 ----
    print("\n== 原单篇 PDF 完整性 ==")
    s = json.load(open(BKJSON, encoding="utf-8"))
    bad, cnt = [], 0
    for d, files in s.items():
        for rel, (n, md) in files.items():
            if not rel.endswith(".pdf"):
                continue
            cnt += 1
            p = os.path.join(DEST, d, rel)
            if not os.path.isfile(p):
                bad.append("缺失 " + p)
                continue
            b = open(p, "rb").read()
            if len(b) != n or hashlib.md5(b).hexdigest() != md:
                bad.append("被改动 " + p)
    print("  核对 %d 份单篇 PDF：%s" % (
        cnt, "全部未改动 ✅" if not bad else "❌ " + str(bad[:5])))

    # ---- 重出五部总览（缩略图改用新合订本第 1 页目录页）----
    FONT = r"C:\Windows\Fonts\simhei.ttf"
    BROWN, PAPER = (0.529, 0.267, 0.204), (0.984, 0.973, 0.941)
    d = pymupdf.open()
    pg = d.new_page(width=1680, height=470)
    pg.draw_rect(pg.rect, color=None, fill=PAPER)
    pg.insert_font(fontname="sh", fontfile=FONT)
    pg.insert_text((60, 58), "史记　五部汇总", fontname="sh",
                   fontsize=30, color=BROWN)
    pg.insert_text((62, 88),
                   "凡一百三十篇　部各冠目录　书口页码通部连续重排　原单篇仍旧并存",
                   fontname="sh", fontsize=13, color=(0.42, 0.38, 0.32))
    Wc, Hc, GAP = 300, 225, 18
    for i, c in enumerate(W.CATS[:5]):
        x, y = 60 + i * (Wc + GAP), 118
        src = pymupdf.open(os.path.join(OUT, c["pdf"]))
        pix = src[0].get_pixmap(alpha=False)
        pg.insert_image(pymupdf.Rect(x, y, x + Wc, y + Hc),
                        stream=pix.tobytes("png"))
        pg.draw_rect(pymupdf.Rect(x, y, x + Wc, y + Hc),
                     color=BROWN, width=1)
        r = R[c["title"]]
        pg.insert_text((x + 2, y + Hc + 22),
                       "%s　%s篇　%s页　一至%s" % (
                           c["title"], len(W.catalog_lines(c, rows)[1]),
                           r["页"], r["末页码"]),
                       fontname="sh", fontsize=11, color=(0.2, 0.18, 0.15))
        src.close()
    pg.draw_line(pymupdf.Point(60, 420), pymupdf.Point(1620, 420),
                 color=BROWN, width=0.8)
    pg.insert_text((60, 440),
                   "小布丁制　·　每部一份可重编 .tex　·　版心／鱼尾／钤印／述赞与单篇同式",
                   fontname="sh", fontsize=11, color=(0.5, 0.46, 0.4))
    p = pg.get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2), alpha=False)
    ov_tmp = os.path.join(BUILD, "_tmp_overview.png")
    p.save(ov_tmp)
    try:
        os.replace(ov_tmp, os.path.join(OUT, "史记五部书影总览.png"))
        ov_name = "史记五部书影总览.png"
    except PermissionError:
        ov_name = "史记五部书影总览_合订页码.png"
        shutil.copy2(ov_tmp, os.path.join(OUT, ov_name))
        print("  ⚠ 原总览被占用，另存为 " + ov_name)
    print("\n  总览 → %s %dx%d" % (ov_name, p.width, p.height))

    # ---- 最终验收汇总 ----
    print("\n== 最终汇总 ==")
    allok = all(r.get("ok") and r.get("零缺字") and r.get("页码连续")
                and r.get("页") == r.get("预计页") for r in rep)
    print("  五部 %d 部，合计 %d 页，全部通过: %s" % (
        len(rep), sum(r.get("页", 0) for r in rep), "✅" if allok else "❌"))
    print("  单篇 PDF 未改动:", not bad)
    json.dump(dict(合订验收=rep, 总表行数=len(outrows), 单篇PDF未改动=(not bad),
                   单篇PDF核对数=cnt),
              open(os.path.join(BUILD, "_final_report.json"), "w",
                   encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
