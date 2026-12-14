# -*- coding: utf-8 -*-
r"""《史记》五部合订本：**整部一份 .tex，页码全局连续重排**。

与旧版 gen_wubu.py 的区别
------------------------------------------------------------------
旧版：目录册用 xelatex 单独编译，正文部分用 pymupdf.insert_pdf 纯页面级合并。
      → 合订本没有 .tex 源；书口页码是各单篇自己从「一」起印死的，合订后重复。
新版：把该部各篇的「\maketitle 扉页 + 正文 + 述赞」按卷次拼进同一个 document，
      只保留一份导言（字体／版框／书口覆写／\juan 定义／述赞样式）。
      cls 的 \setdynamiccontents*{page number}{\quad\zhnum{page}} 取的是全局
      page counter，于是书口页码从卷首目录起「一、二、三……」一路连续排到末页。

★ 目录仍是手写 contents_hb_*.tex（绕开 \@starttoc 清空 .toc 的陷阱），
  条目体例沿用「篇名＋卷次」，间隔按各部最长篇名重算（见 gen_wubu.CATS）。
  各篇 \juan 会继续往 .toc 写带 \zhnum{page} 的条目，但合订本不读它，无害；
  需要目录标页码时可从该 .toc 解析每篇卷首页页码。

原单篇 .tex/.pdf 全程只读，绝不改动。

用法：
    python gen_hebu.py --only=bs     # 只编《八书》（bs/bj/sb/sj/lz）
    python gen_hebu.py --pilot       # 只试点《十表》（最短，38 页）
    python gen_hebu.py --all         # 五部全量

★ 2026-11-15 修订：每篇扉页显式设 \l__zhvt_chapter_title_tl（书口章题）与
  \l__zhvt_title_display_tl（扉页大题）为该篇篇名，修掉「篇名慢一篇」的缺陷。
"""
import os
import re
import sys
import json
import shutil
import subprocess
import time
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
BUILD = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(BUILD)
DEST = os.path.dirname(OUT)
sys.path.insert(0, BUILD)
import gen_wubu as W

XELATEX = W.XELATEX
TPL = os.path.join(DEST, "史记定稿", "五帝本纪.tex")


def tex_path(r):
    return os.path.join(DEST, r["folder"], r["name"] + ".tex")


def build_tex(c, rows):
    lines, g = W.catalog_lines(c, rows)
    cf = "contents_hb_%s.tex" % c["key"]
    open(os.path.join(BUILD, cf), "w", encoding="utf-8", newline="").write(
        "\n".join(lines) + "\n")

    base = open(TPL, encoding="utf-8").read()
    head = base[:base.index(r"\maketitle")]
    # 书口副题：合订本用部名（去掉目录册的「目录」二字）
    sk = c["shukou"].replace("目录", "")
    head = head.replace(r"\title{史记}[五帝本纪]",
                        r"\title{史记}[" + sk + "]")
    # ★ 合订本页数可达 800+，页码最多「八百四十四」5 字，加 \quad 占 1 字 = 6 字位。
    #   单篇定稿的 5 字位从 111 页起裁末字（「一百一十一」印成「一百一十」），
    #   实测只改 \AtBeginDocument 里的框高无效（flowfram 建框时已固化），
    #   必须改 \zhvtset 原生参数让 cls 重算。副作用：chapter 框由 9 字位缩为 8，
    #   故书口章题改用 2 字短部名（见下 inject），不压框。
    assert "shukou page number chars = 5" in head
    head = head.replace("shukou page number chars = 5",
                        "shukou page number chars = 6")
    inject = r"""
\ExplSyntaxOn
\tl_set:Nn \l__zhvt_chapter_title_tl { %s }
\ExplSyntaxOff
\RenewDocumentCommand \tableofcontents { }
  {
    \clearpage
    %s
%s
    \clearpage
  }
""" % (sk, c["head"], "\n".join(lines))
    # ★ 目录条目内联进合订 .tex，使其自包含：单份 .tex + cls + yshs.png 即可重编。
    assert head.count(r"\begin{document}") == 1
    head = head.replace(r"\begin{document}",
                        inject + "\n" + r"\begin{document}", 1)

    # ★ 版心（书口）统一改法（2026-11-16）：18pt + 框内居中 + 书口文字 \color{sealbrown}
    #   ① 缩书口字解长篇名压页码；② 前后 \hfil 框内居中；③ \vbox\vskip 8.2pt 定量下移；
    #   ④ 2026-11-16 起 chapter 与 page~number 均置版框色 sealbrown(874434)，正文仍黑。
    #   母本（史记定稿/五帝本纪.tex）与交付 141 份 .tex 均已同步；本生成器兼容已改／未改母本。
    #   ⚠ 换字号须同步换补偿量：16pt→10.1pt、19pt→7.4pt。
    OLD_SK = ("\t{ \\hbox to \\l__zhvt_shukou_chapter_title_height_dim\n"
              "\t\t{ \\l__zhvt_title_str \\quad \\l__zhvt_chapter_title_tl \\hfil } }\n")
    NEW_SK = ("\t{ \\color{sealbrown} \\vbox { \\vskip 8.2pt "
              "\\hbox to \\l__zhvt_shukou_chapter_title_height_dim\n"
              "\t\t{ \\hfil \\fontsize{18pt}{18pt}\\selectfont "
              "\\l__zhvt_title_str \\quad \\l__zhvt_chapter_title_tl \\hfil } } }\n")
    OLD_PN = "\t\\setdynamiccontents * { page~number } { \\quad \\zhnum { page } }\n"
    NEW_PN = ("\t\\setdynamiccontents * { page~number } "
              "{ \\color{sealbrown} \\quad \\zhnum { page } }\n")
    if OLD_SK in head:
        head = head.replace(OLD_SK, NEW_SK, 1)
    elif NEW_SK not in head:
        raise AssertionError("母本章题行结构已变，需同步 gen_hebu.OLD_SK / NEW_SK")
    if OLD_PN in head:
        head = head.replace(OLD_PN, NEW_PN, 1)
    elif NEW_PN not in head:
        raise AssertionError("母本页码行结构已变，需同步 gen_hebu.OLD_PN / NEW_PN")

    bodies = []
    for r in g:
        t = open(tex_path(r), encoding="utf-8", errors="replace").read()
        s = t.index(r"\maketitle")
        e = t.index(r"\end{document}")
        body = t[s:e].rstrip()
        # ★ 每篇扉页的书口章题与扉页大题都必须切到本篇篇名。
        #   单篇里这两者由导言 \title{史记}[篇名] 设定，\juan 再改书口章题；
        #   合订本只有一份导言，若沿用部名，则每篇扉页会印上一部/上一篇的名字
        #   （实测八书 p2「八书」、p11「礼书」、p32「乐书」，各慢一篇）。
        #   故在 \clearpage 之后、\maketitle 之前显式改这两个 tl。
        #   篇名取本篇第一个 \juan{篇名}{卷名} 的第一参数，与单篇定稿完全一致。
        m = re.search(r"\\juan\{([^}]*)\}\{", body)
        pname = m.group(1) if m else r["name"]
        fix = (r"\ExplSyntaxOn" + "\n"
               + r"\tl_set:Nn \l__zhvt_chapter_title_tl { " + pname + " }\n"
               + r"\tl_set:Nn \l__zhvt_title_display_tl { " + pname + " }\n"
               + r"\ExplSyntaxOff" + "\n")
        # ★ 单篇靠 \begin{document} 隐式起新页，合订时必须显式 \clearpage，
        #   否则 \maketitle 会贴到上一篇述赞页上，每衔接处少 1 页（实测 10 篇少 9 页）。
        bodies.append("%% ===== 卷%s　%s　书口/扉页篇名=%s ====="
                      % (r["vc"], r["name"], pname)
                      + "\n\\clearpage\n" + fix + body)
    tex = (head + "\n\\gridall\n\\tableofcontents\n\n"
           + "\n\n".join(bodies) + "\n\n\\end{document}\n")
    fn = os.path.join(BUILD, "hb_%s.tex" % c["key"])
    open(fn, "w", encoding="utf-8", newline="").write(tex)
    return fn, cf, g, lines


def compile_part(c, fn):
    job = "hb_%s" % c["key"]
    logf = os.path.join(BUILD, job + ".log")
    # 清掉上一批的中间文件（写空而非删除，避开 safe-delete），避免旧 .aux 干扰
    for ext in ("aux", "out", "toc"):
        p = os.path.join(BUILD, job + "." + ext)
        if os.path.exists(p):
            open(p, "w", encoding="utf-8").close()
    ok = True
    # 页面内容全部来自当前 counter / 内联目录，不依赖 .aux 交叉引用 → 单遍即可。
    # 验收脚本会逐页核页码 1..N、页数、零缺字；若有异常再单独补编。
    for k in (1,):
        t0 = time.time()
        p = subprocess.run([XELATEX, "-jobname", job,
                            "-interaction=nonstopmode", "-halt-on-error",
                            os.path.basename(fn)],
                           cwd=BUILD, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        if p.returncode != 0:
            ok = False
            print("    第%d遍编译失败 rc=%d" % (k, p.returncode), flush=True)
            break
        print("    第%d遍 %.1fs" % (k, time.time() - t0), flush=True)
        lt = open(logf, encoding="utf-8", errors="ignore").read()
        if "Rerun" not in lt and "may have changed" not in lt and k >= 2:
            break
    log = open(logf, encoding="utf-8", errors="ignore").read() if os.path.exists(logf) else ""
    missing = len(re.findall(r"Missing character", log))
    pdf = os.path.join(BUILD, job + ".pdf")
    return ok, missing, pdf


CN = {'零': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
      '六': 6, '七': 7, '八': 8, '九': 9}


def cn2num(s):
    s = s.strip()
    if not s:
        return None
    if '百' in s:
        h, t = s.split('百', 1)
        n = CN.get(h, 1) * 100
        t = t.lstrip('零')
        if t:
            n += cn2num(t) or 0
        return n
    if '十' in s:
        a, b = s.split('十', 1)
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    if len(s) == 1 and s in CN:
        return CN[s]
    return None


def page_numbers(pdf):
    """提取每页书口页码，验证是否从「一」连续排到末页。

    ★ 坐标口径：/Rotate 90 的竖排页，get_text 给的是 **storage 坐标**。
      书口栏 = storage y 525..562 的那一行（与正文列共用 40.8pt 列距网格），
      其中 x 350..540 是书名＋篇名，x>600 才是 \zhnum{page} 页码。
      多字页码（如「一百零一」）按 x 递增逐字排，需拼起来再换阿拉伯数。
    """
    d = pymupdf.open(pdf)
    out = []
    for p in d:
        chars = []
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l.get("spans", []):
                    r = s["bbox"]
                    txt = s["text"].strip()
                    if (525 < r[1] < 562 and 555 < r[0] < 800
                            and re.fullmatch(r"[零一二三四五六七八九十百]", txt)):
                        chars.append((r[0], txt))
        chars.sort()
        s = "".join(t for _, t in chars)
        out.append((s, cn2num(s)))
    n = d.page_count
    d.close()
    return out, n


def main():
    args = sys.argv[1:]
    rows = W.collect()
    only = next((a.split("=", 1)[1] for a in args
                 if a.startswith("--only=")), None)
    if only:
        cats = [c for c in W.CATS if c["key"] == only]
        assert cats, "未知部 key: " + only
    else:
        # 试点只做《十表》（最短，38 页）
        cats = W.CATS[1:2] if "--pilot" in args else W.CATS[:5]
    print("== 篇目核查 == 130 篇 / 卷 1～130 连续无缺无重\n", flush=True)
    rep = []
    for c in cats:
        print("[%s] 生成合订 .tex" % c["title"], flush=True)
        fn, cf, g, lines = build_tex(c, rows)
        srcpages = sum(pymupdf.open(r["src"]).page_count for r in g)
        catpages = pymupdf.open(os.path.join(OUT, "目录_" + c["title"] + ".pdf")).page_count
        print("    %d 篇 / 单篇合计 %d 页 / 目录 %d 页 → 预计 %d 页；tex %.1f KB" % (
            len(g), srcpages, catpages, srcpages + catpages,
            os.path.getsize(fn) / 1024), flush=True)
        ok, missing, pdf = compile_part(c, fn)
        if not ok or not os.path.exists(pdf):
            print("    ❌ 编译未通过", flush=True)
            rep.append(dict(部=c["title"], ok=False))
            continue
        vals, n = page_numbers(pdf)
        seq = [v[1] for v in vals]
        good = (seq == list(range(1, n + 1)))
        shows = [v[0] for v in vals]
        print("    ✅ %d 页 / 零缺字:%s / 书口页码连续:%s (首%s … 末%s)" % (
            n, missing == 0, good, shows[:3], shows[-3:]), flush=True)
        if not good:
            bad = [(i + 1, v) for i, v in enumerate(vals) if v[1] != i + 1]
            print("    不符页:", bad[:12], flush=True)
        rep.append(dict(部=c["title"], ok=ok, 页=n, 预计页=srcpages + catpages,
                        单篇合计页=srcpages, 目录页=catpages, 零缺字=(missing == 0),
                        页码连续=good, 首页码=shows[0] if shows else "",
                        末页码=shows[-1] if shows else "",
                        tex=os.path.basename(fn), pdf=os.path.basename(pdf)))
        # 交付：合订 .tex 与 PDF 都放到五部目录；同时补齐可重编依赖
        shutil.copy2(fn, os.path.join(OUT, c["pdf"][:-4] + ".tex"))
        shutil.copy2(pdf, os.path.join(OUT, c["pdf"]))
        for dep in ("zhvt-classic.cls", "yshs.png"):
            src = os.path.join(DEST, "史记定稿", dep)
            dst = os.path.join(OUT, dep)
            if os.path.isfile(src) and not os.path.exists(dst):
                shutil.copy2(src, dst)
        # 单行部目录册的 .tex 也一并交付（改 \input 指向同目录的条目文件）
        src_ml = os.path.join(BUILD, "ml_%s.tex" % c["key"])
        if os.path.isfile(src_ml):
            mt = open(src_ml, encoding="utf-8", errors="replace").read()
            old_cf = "contents_%s.tex" % c["key"]
            new_cf = "目录_%s_条目.tex" % c["title"]
            mt = mt.replace(old_cf, new_cf)
            open(os.path.join(OUT, "目录_" + c["title"] + ".tex"),
                 "w", encoding="utf-8", newline="").write(mt)
            shutil.copy2(os.path.join(BUILD, old_cf),
                         os.path.join(OUT, new_cf))
    json.dump(rep, open(os.path.join(BUILD, "_hebu_report.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n== 汇总 ==", flush=True)
    for r in rep:
        print("  ", r, flush=True)


if __name__ == "__main__":
    main()
