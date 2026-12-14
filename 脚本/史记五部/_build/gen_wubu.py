# -*- coding: utf-8 -*-
r"""《史记》全书五部汇总：部目录册 + 合订 PDF + 一百三十篇全书总目。

- 单篇 PDF 全部保留原处（史记定稿／史记十表／史记八书），本脚本只读不改。
- 目录册版式复用 史记定稿/五帝本纪.tex 的母本导言（字体／版框／界行／书口鱼尾／钤印），
  条目手写进 contents_*.tex，绕过 \@starttoc 第二遍清空 .toc 的陷阱。
- ★ 间隔按各部最长篇名重算：短篇名部用 7 字位 / 前导 3.5em / 间隔 1.5em
  （与已出《史记总目》同式，3.5+7+1.5+6=18 字位）；
  十表与全书总目最长篇名 10 字，改 10 字位 / 2em / 1em（2+10+1+6=19 字位），
  否则一条目录会被扯成上下两截、卷次贴住地脚。

用法：
    python gen_wubu.py --catalog   # 只生成 6 份目录册 PDF
    python gen_wubu.py --bind      # 生成 5 部合订 PDF + 总表 + 总览（含 --catalog）

⚠ 2026-11-15 起合订本已改为「整部单 document 重编」（gen_hebu.py），
  本脚本 --bind 仍是旧版 insert_pdf 页面合并，会覆盖掉现行合订本，勿整体重跑；
  仅需重编目录册时用 --catalog。

★ 2026-11-16 书口统一：母本 史记定稿/五帝本纪.tex 的 chapter/page number
  已改为 18pt 框内居中 + \color{sealbrown}（与版框同色 HTML 874434），
  本脚本取 head[:maketitle] 会自动继承，无需改此处逻辑。
"""
import os
import re
import sys
import glob
import csv
import json
import shutil
import subprocess
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
DEST = r"C:\Users\Administrator\Desktop\LaTex\史记"
OUT = os.path.join(DEST, "史记五部")
BUILD = os.path.join(OUT, "_build")
TPLDIR = os.path.join(DEST, "史记定稿")
XELATEX = r"C:\texlive\2026\bin\windows\xelatex.exe"
if not os.path.exists(XELATEX):
    XELATEX = "xelatex"
os.makedirs(BUILD, exist_ok=True)
for f in ("zhvt-classic.cls", "yshs.png"):
    shutil.copy2(os.path.join(TPLDIR, f), os.path.join(BUILD, f))

D = {'零': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
     '六': 6, '七': 7, '八': 8, '九': 9}


def cn(s):
    s = s.strip()
    if '百' in s:
        h, t = s.split('百', 1)
        n = D.get(h, 1) * 100
        t = t.lstrip('零')
        if t:
            n += cn(t) if ('十' in t or len(t) > 1) else D.get(t, 0)
        return n
    if '十' in s:
        a, b = s.split('十', 1)
        return (D.get(a, 1) if a else 1) * 10 + (D.get(b, 0) if b else 0)
    return D.get(s, 0)


# ---------------------------------------------------------------- 篇目
def collect():
    rows = []
    for d in ("史记定稿", "史记十表", "史记八书"):
        for f in glob.glob(os.path.join(DEST, d, "*.tex")):
            t = open(f, encoding="utf-8", errors="ignore").read()
            m = re.search(r"\\juan\{[^}]*\}\{卷([^}~]+)~", t)
            if not m:
                continue
            name = os.path.basename(f)[:-4]
            pdf = os.path.join(DEST, d, name + "_竖排_印章.pdf")
            if not os.path.isfile(pdf):
                raise FileNotFoundError(pdf)
            rows.append(dict(v=cn(m.group(1)), vc=m.group(1), name=name,
                             src=pdf, folder=d))
    rows.sort(key=lambda x: x["v"])
    assert len(rows) == 130, "篇数不是 130：%d" % len(rows)
    assert [r["v"] for r in rows] == list(range(1, 131)), "卷号不连续"
    return rows


# 五部 + 全书总目。width/lead/gap 见文件头说明。
CATS = [
    dict(key="bj", job="ml_bj", title="史记十二本纪", shukou="本纪目录",
         head="史记十二本纪目录", cat="本纪　凡十二篇", a=1, b=12,
         width=7, lead="3.5em", gap="1.5em",
         note="凡十二篇　卷一至卷十二",
         pdf="史记·十二本纪.pdf", num="十二"),
    dict(key="sb", job="ml_sb", title="史记十表", shukou="十表目录",
         head="史记十表目录", cat="十表　凡十篇", a=13, b=22,
         width=10, lead="2em", gap="1em",
         note="凡十篇　卷十三至卷二十二",
         pdf="史记·十表.pdf", num="十"),
    dict(key="bs", job="ml_bs", title="史记八书", shukou="八书目录",
         head="史记八书目录", cat="八书　凡八篇", a=23, b=30,
         width=7, lead="3.5em", gap="1.5em",
         note="凡八篇　卷二十三至卷三十",
         pdf="史记·八书.pdf", num="八"),
    dict(key="sj", job="ml_sj", title="史记三十世家", shukou="世家目录",
         head="史记三十世家目录", cat="世家　凡三十篇", a=31, b=60,
         width=7, lead="3.5em", gap="1.5em",
         note="凡三十篇　卷三十一至卷六十",
         pdf="史记·三十世家.pdf", num="三十"),
    dict(key="lz", job="ml_lz", title="史记七十列传", shukou="列传目录",
         head="史记七十列传目录", cat="列传　凡七十篇", a=61, b=130,
         width=7, lead="3.5em", gap="1.5em",
         note="凡七十篇　卷六十一至卷一百三十",
         pdf="史记·七十列传.pdf", num="七十"),
    dict(key="all", job="ml_all", title="史记全书总目", shukou="史记总目",
         head="史记全书总目", cat="本纪　凡十二篇", a=1, b=130,
         width=10, lead="2em", gap="1em",
         note="凡一百三十篇　五部俱备",
         pdf="史记全书总目_一百三十篇.pdf", num="一百三十"),
]

# 全书总目按五部分段，各段前置类目标题
SECTIONS = [(1, 12, "本纪　凡十二篇"), (13, 22, "十表　凡十篇"),
            (23, 30, "八书　凡八篇"), (31, 60, "世家　凡三十篇"),
            (61, 130, "列传　凡七十篇")]


# ---------------------------------------------------------------- 目录册
def catalog_lines(c, rows):
    g = [r for r in rows if c["a"] <= r["v"] <= c["b"]]
    lines = []
    if c["key"] == "all":
        for a, b, label in SECTIONS:
            lines.append(r"\par\hspace{%s}%s" % (c["lead"], label))
            for r in g:
                if a <= r["v"] <= b:
                    nm = r["name"] + "　" * (c["width"] - len(r["name"]))
                    lines.append(r"\par\hspace{%s}%s\hspace{%s}卷%s" %
                                 (c["lead"], nm, c["gap"], r["vc"]))
    else:
        lines.append(r"\par\hspace{%s}%s" % (c["lead"], c["cat"]))
        for r in g:
            nm = r["name"] + "　" * (c["width"] - len(r["name"]))
            lines.append(r"\par\hspace{%s}%s\hspace{%s}卷%s" %
                         (c["lead"], nm, c["gap"], r["vc"]))
    lines.append(r"\par\hspace{%s}%s" % (c["lead"], c["note"]))
    return lines, g


def make_catalog(c, rows):
    lines, g = catalog_lines(c, rows)
    cf = "contents_%s.tex" % c["key"]
    open(os.path.join(BUILD, cf), "w", encoding="utf-8", newline="").write(
        "\n".join(lines) + "\n")

    base = open(os.path.join(TPLDIR, "五帝本纪.tex"), encoding="utf-8").read()
    head = base[:base.index(r"\maketitle")]
    head = head.replace(r"\title{史记}[五帝本纪]",
                        r"\title{史记}[" + c["shukou"] + "]")
    head = head.replace("% 单篇，无多卷目录，不渲染目录页",
                        "% 五部汇总：手写目录条目，见 " + cf)
    inject = r"""
\ExplSyntaxOn
\tl_set:Nn \l__zhvt_chapter_title_tl { %s }
\ExplSyntaxOff
\RenewDocumentCommand \tableofcontents { }
  {
    \clearpage
    %s
    \input { %s }
    \clearpage
  }
""" % (c["title"], c["head"], cf)
    assert head.count(r"\begin{document}") == 1
    head = head.replace(r"\begin{document}",
                        inject + "\n" + r"\begin{document}", 1)
    tail = r"""
\gridall
\tableofcontents
\end{document}
"""
    tex = c["job"] + ".tex"
    open(os.path.join(BUILD, tex), "w", encoding="utf-8", newline="").write(
        head + tail)

    ok = True
    for k in (1, 2):
        p = subprocess.run([XELATEX, "-jobname", c["job"],
                            "-interaction=nonstopmode", "-halt-on-error", tex],
                           cwd=BUILD, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        if p.returncode != 0:
            ok = False
            break
        lt = open(os.path.join(BUILD, c["job"] + ".log"), encoding="utf-8",
                  errors="ignore").read()
        if "Rerun" not in lt and "may have changed" not in lt:
            break
    log = open(os.path.join(BUILD, c["job"] + ".log"), encoding="utf-8",
               errors="ignore").read() if os.path.exists(
                   os.path.join(BUILD, c["job"] + ".log")) else ""
    missing = len(re.findall(r"Missing character", log))
    src = os.path.join(BUILD, c["job"] + ".pdf")
    n = pymupdf.open(src).page_count if os.path.exists(src) else 0
    dst = os.path.join(OUT, ("目录_" + c["title"] + ".pdf")
                       if c["key"] != "all" else c["pdf"])
    if ok and n:
        shutil.copy2(src, dst)
    print("  目录 %-10s %2d列→%d页 零缺字:%s 编译:%s  %s" % (
        c["title"], len(lines) + 1, n, missing == 0, ok,
        os.path.basename(dst)), flush=True)
    return dict(key=c["key"], title=c["title"], cols=len(lines) + 1,
                pages=n, missing=missing, ok=ok, src=dst, group=g)


# ---------------------------------------------------------------- 合订
def bind(c, cinfo, rows):
    doc = pymupdf.open()
    doc.insert_pdf(pymupdf.open(cinfo["src"]))
    per = []
    for r in cinfo["group"]:
        s = pymupdf.open(r["src"])
        n = s.page_count
        doc.insert_pdf(s)
        per.append((r["name"], n))
        s.close()
    dst = os.path.join(OUT, c["pdf"])
    doc.save(dst, deflate=True)
    got = doc.page_count
    doc.close()
    chk = pymupdf.open(dst)
    rots = set(p.rotation for p in chk)
    want = cinfo["pages"] + sum(n for _, n in per)
    # 抽样：合订本目录末页 + 第一篇首页 + 最后一篇末页 仍可提取文字
    first = chk[cinfo["pages"]].get_text().replace("\n", "")[:24]
    last = chk[-1].get_text().replace("\n", "")[-24:]
    chk.close()
    print("  合订 %-10s %3d页 (目录%d + 单篇%d) 旋转%s 一致:%s" % (
        c["title"], got, cinfo["pages"], sum(n for _, n in per),
        rots, got == want), flush=True)
    return dict(部=c["title"], 部目录页=cinfo["pages"], 篇数=len(per),
                单篇合计页=sum(n for _, n in per), 合订总页=got,
                页码校验=(got == want), 旋转=sorted(rots),
                首篇首页文字=first, 末篇末页文字=last,
                文件=os.path.basename(dst), 字节=os.path.getsize(dst))


# ---------------------------------------------------------------- 总表 / 总览
def summary(rows, binds):
    with open(os.path.join(OUT, "史记全书篇目总表.csv"), "w",
              encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["部", "卷次", "卷次中文", "篇名", "单篇PDF页数",
                    "单篇PDF", "所在文件夹"])
        for r in rows:
            part = ("十二本纪" if r["v"] <= 12 else "十表" if r["v"] <= 22
                    else "八书" if r["v"] <= 30 else "三十世家"
                    if r["v"] <= 60 else "七十列传")
            w.writerow([part, r["v"], "卷" + r["vc"], r["name"],
                        pymupdf.open(r["src"]).page_count,
                        os.path.basename(r["src"]), r["folder"]])
    json.dump(binds, open(os.path.join(BUILD, "_bind_report.json"), "w",
                          encoding="utf-8"), ensure_ascii=False, indent=1)

    # 五部书影总览：每格放该部目录首页
    FONT = r"C:\Windows\Fonts\simhei.ttf"
    BROWN, PAPER = (0.529, 0.267, 0.204), (0.984, 0.973, 0.941)
    d = pymupdf.open()
    pg = d.new_page(width=1680, height=470)
    pg.draw_rect(pg.rect, color=None, fill=PAPER)
    pg.insert_font(fontname="sh", fontfile=FONT)
    pg.insert_text((60, 58), "史记　五部汇总", fontname="sh", fontsize=30,
                   color=BROWN)
    pg.insert_text((62, 88), "凡一百三十篇　卷一至卷一百三十　部各冠目录　单篇仍旧并存",
                   fontname="sh", fontsize=13, color=(0.42, 0.38, 0.32))
    W, H, GAP = 300, 225, 18
    for i, c in enumerate(CATS[:5]):
        x, y = 60 + i * (W + GAP), 118
        catpdf = os.path.join(BUILD, c["job"] + ".pdf")
        if not os.path.exists(catpdf):
            catpdf = os.path.join(OUT, "目录_" + c["title"] + ".pdf")
        src = pymupdf.open(catpdf)
        pix = src[0].get_pixmap(alpha=False)
        pg.insert_image(pymupdf.Rect(x, y, x + W, y + H),
                        stream=pix.tobytes("png"))
        pg.draw_rect(pymupdf.Rect(x, y, x + W, y + H), color=BROWN, width=1)
        b = [x for x in binds if x["部"] == c["title"]][0]
        pg.insert_text((x + 2, y + H + 22),
                       "%s　%s篇　%s页" % (c["title"], b["篇数"], b["合订总页"]),
                       fontname="sh", fontsize=12, color=(0.2, 0.18, 0.15))
        src.close()
    pg.draw_line(pymupdf.Point(60, 420), pymupdf.Point(1620, 420),
                 color=BROWN, width=0.8)
    pg.insert_text((60, 440), "小布丁制　·　版心／鱼尾／钤印／述赞与单篇同式　·　原单篇作品全部保留",
                   fontname="sh", fontsize=11, color=(0.5, 0.46, 0.4))
    p = pg.get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2), alpha=False)
    p.save(os.path.join(OUT, "史记五部书影总览.png"))
    print("  总览 史记五部书影总览.png %dx%d" % (p.width, p.height), flush=True)


def main():
    args = sys.argv[1:]
    rows = collect()
    print("== 篇目核查 == 130 篇 / 卷 1～130 连续无缺无重\n", flush=True)
    infos = {}
    for c in CATS:
        infos[c["key"]] = make_catalog(c, rows)
    bad = [k for k, v in infos.items() if not (v["ok"] and v["missing"] == 0)]
    print("目录编译：", "6/6 通过、零缺字 ✅" if not bad else "❌ " + str(bad),
          flush=True)
    if bad:
        return
    if "--catalog" in args and "--bind" not in args:
        return
    print("\n== 合订五部 ==", flush=True)
    binds = [bind(c, infos[c["key"]], rows) for c in CATS[:5]]
    print("\n== 汇总表 / 总览 ==", flush=True)
    summary(rows, binds)
    print("\n总页", sum(b["合订总页"] for b in binds),
          "总字节", sum(b["字节"] for b in binds), flush=True)
    print("校验全过：", all(b["页码校验"] for b in binds), flush=True)


if __name__ == "__main__":
    main()
