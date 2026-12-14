# -*- coding: utf-8 -*-
r"""五部合订本「版心字号 18pt + 框内居中」全量验收（2026-11-15）。

口径（storage 坐标，/Rotate 90 页）：
  * 书口 chapter 小字 size < 25；字身盒 y 中心应 = 543.3（栏中心 544.2，偏 0.9pt）；
  * 字串 x 中心应稳定在 451.2（前后 \hfil 居中，不随篇名字数漂移）；
  * 小字最右 x1 < 568.2（框末），页码大字起点 >= 590 → 不压页码；
  * 每篇书口文字 = 「史记」+ 该篇 \juan 第一参数（长名不再被裁）；
  * 页码 1..N 连续、页数与备份一致、零缺字；
  * 抽样页屏蔽显示方向书口栏（像素 x 520..575）后，与备份 PDF 像素差 = 0。

用法：python verify_shukou_font.py            # 验收 hb2_*.pdf（未覆盖交付版）
      python verify_shukou_font.py --final   # 验收已覆盖的交付版 PDF
"""
import os
import re
import sys
import csv
import io
import numpy as np
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(OUT, "_build")
BAK = os.path.join(BUILD, "版心字号备份_20261115_203253")
FINAL = "--final" in sys.argv

CATS = [("bj", "史记·十二本纪", "史记十二本纪"),
        ("sb", "史记·十表", "史记十表"),
        ("bs", "史记·八书", "史记八书"),
        ("sj", "史记·三十世家", "史记三十世家"),
        ("lz", "史记·七十列传", "史记七十列传")]

CN = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
      "六": 6, "七": 7, "八": 8, "九": 9}


def cn2num(s):
    s = s.strip()
    if not s:
        return None
    total, cur, seen = 0, 0, False
    for ch in s:
        if ch in CN:
            cur = CN[ch]; seen = True
        elif ch == "十":
            total += (cur if cur else 1) * 10; cur = 0; seen = True
        elif ch == "百":
            total += (cur if cur else 1) * 100; cur = 0; seen = True
        else:
            return None
    return total + cur if seen else None


def shukou_bits(page):
    """返回 (chapter 小字 list, 页码大字 list)。storage y 520..570。"""
    small, num = [], []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                x0, y0, x1, y1 = s["bbox"]
                t = s["text"].strip()
                if not t or not (330 < x0 < 810 and 520 < y0 < 570):
                    continue
                if s["size"] < 25 and x0 < 570:
                    small.append((x0, x1, y0, y1, t, s["size"]))
                if s["size"] > 25 and x0 >= 590:
                    num.append((x0, t))
    return small, num


def page_no(page):
    _, num = shukou_bits(page)
    txt = "".join(t for _, t in sorted(num))
    return cn2num(txt), txt


def expected_names(tex_path):
    """按卷次顺序取合订 tex 里每篇的「书口/扉页篇名=XXX」。"""
    t = io.open(tex_path, encoding="utf-8", errors="replace").read()
    return re.findall(r"书口/扉页篇名=([^\s=]+)", t)


def main():
    rows = list(csv.DictReader(io.open(
        os.path.join(OUT, "史记全书篇目总表_合订页码.csv"), encoding="utf-8-sig")))
    total_pages = 0
    total_juan = 0
    bad = []

    for key, stem, bu in CATS:
        pdf = os.path.join(OUT, (stem + ".pdf") if FINAL else ("hb2_" + key + ".pdf"))
        old = os.path.join(BAK, stem + ".pdf")
        tex = os.path.join(OUT, stem + ".tex")
        if not os.path.exists(pdf):
            print("❌ 缺 PDF:", pdf); bad.append(pdf); continue
        d = pymupdf.open(pdf); o = pymupdf.open(old)
        names = expected_names(tex)
        rs = [r for r in rows if r["部"] == bu]
        print("\n=== %s  新 %d 页 / 旧 %d 页 / %d 篇 / 篇名清单 %d 项 ===" %
              (stem, len(d), len(o), len(rs), len(names)))
        if len(d) != len(o):
            bad.append("%s 页数变化 %d→%d" % (stem, len(o), len(d)))
        if len(names) != len(rs):
            bad.append("%s 篇名清单 %d ≠ 篇数 %d" % (stem, len(names), len(rs)))

        # 逐页几何 + 页码
        seq = []
        for pno in range(len(d)):
            sm, _ = shukou_bits(d[pno])
            v, raw = page_no(d[pno])
            seq.append(v)
            if not sm:
                bad.append("%s p%d 无书口小字" % (stem, pno + 1)); continue
            x0 = min(s[0] for s in sm); x1 = max(s[1] for s in sm)
            y0 = min(s[2] for s in sm); y1 = max(s[3] for s in sm)
            xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
            if abs(yc - 543.3) > 1.5:
                bad.append("%s p%d 栏宽未居中 y=%.1f" % (stem, pno + 1, yc))
            if abs(xc - 451.2) > 2.0:
                bad.append("%s p%d 字串中心漂 x=%.1f" % (stem, pno + 1, xc))
            if x1 >= 568.2:
                bad.append("%s p%d 篇名越框 x1=%.1f" % (stem, pno + 1, x1))
            if any(abs(s[5] - 17.9) > 0.5 for s in sm):
                bad.append("%s p%d 字号异常" % (stem, pno + 1))
        good_seq = seq == list(range(1, len(d) + 1))
        if not good_seq:
            bad.append("%s 页码不连续（异常 %d 页）" %
                       (stem, sum(1 for i, v in enumerate(seq) if v != i + 1)))

        # 逐篇：书口文字 = 史记 + 篇名
        for i, r in enumerate(rs):
            if i >= len(names):
                break
            pno = int(r["合订本起页"]) - 1
            if pno >= len(d):
                bad.append("%s 卷%s 起页越界" % (stem, r["卷次"])); continue
            sm, _ = shukou_bits(d[pno])
            got = "".join(s[4] for s in sorted(sm))
            exp = "史记" + names[i]
            total_juan += 1
            if got != exp:
                bad.append("%s 卷%s p%d 书口=%r 期望=%r" %
                           (stem, r["卷次"], pno + 1, got, exp))

        # 抽样像素 diff（屏蔽显示方向书口栏 = 像素 x 520..575）
        for pno in sorted(set([1, min(5, len(d) - 1), len(d) // 2, len(d) - 1])):
            if pno >= len(o):
                continue
            a = d[pno].get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
            b = o[pno].get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
            A = np.frombuffer(a.samples, dtype=np.uint8).reshape(a.height, a.width, 3).astype(int)
            B = np.frombuffer(b.samples, dtype=np.uint8).reshape(b.height, b.width, 3).astype(int)
            A[:, 520:575, :] = 0
            B[:, 520:575, :] = 0
            n = int((np.abs(A - B).max(axis=2) > 8).sum())
            if n:
                bad.append("%s p%d 书口以外差异像素 %d" % (stem, pno + 1, n))

        # 零缺字（编译 log 已归档到 _build/重编产物_20261115/）
        log = next((p for p in (
            os.path.join(OUT, "hb2_" + key + ".log"),
            os.path.join(BUILD, "重编产物_20261115", "hb2_" + key + ".log"),
        ) if os.path.exists(p)), None)
        if log:
            miss = len(re.findall("Missing character",
                                  io.open(log, encoding="utf-8", errors="ignore").read()))
            if miss:
                bad.append("%s 缺字 %d 处" % (stem, miss))
        sm0, _ = shukou_bits(d[min(2, len(d) - 1)])
        yc = (min(s[2] for s in sm0) + max(s[3] for s in sm0)) / 2 if sm0 else -1
        print("  页码 1..%d %s ｜ 抽样页 y中心 %.1f ｜ 书口文字样例 %r" %
              (len(d), "✅" if good_seq else "❌", yc,
               "".join(s[4] for s in sorted(sm0))))
        total_pages += len(d)
        d.close(); o.close()

    print("\n===== 合计 %d 页 / %d 篇；异常 %d 处 =====" %
          (total_pages, total_juan, len(bad)))
    for x in bad[:40]:
        print("  ❌", x)
    if len(bad) > 40:
        print("  ... 另有 %d 处" % (len(bad) - 40))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
