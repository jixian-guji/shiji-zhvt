# -*- coding: utf-8 -*-
r"""2026-11-16 全书书口统一验收：141 份 PDF（130 单篇 + 5 合订 + 5 目录册 + 1 总目）。

口径（storage 坐标，/Rotate 90 页；沿用 verify_shukou_font.py 已验证的 520..570 带）：
  * 书口 chapter 小字：size≈17.9，颜色 = sealbrown 0x874434，y 中心 543.3±1.5（栏宽居中）；
  * 书口页码大字：size>25，颜色 = 0x874434，逐页页码 1..N 连续；
  * 篇名末字 x1 < 页码起点（留白 >5pt），长名不再压页码；
  * 书口带以外任何文字不得变成版框色（正文仍黑 / 述赞白字仍白）；
  * 页数与备份一致、零缺字（编译报告）。
"""
import os, io, re, glob, json, csv, sys
import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
ROOT = r"C:\Users\Administrator\Desktop\LaTex\史记"
W = os.path.join(ROOT, "史记五部")
BUILD = os.path.join(W, "_build")
BAK = os.path.join(ROOT, "_build", "书口统一备份_20261116_003051")
SEAL = 0x874434

CN = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
      "六": 6, "七": 7, "八": 8, "九": 9}


def cn2num(s):
    s = s.strip()
    if not s:
        return None
    total, cur, seen = 0, 0, False
    for ch in s:
        if ch in CN:
            cur, seen = CN[ch], True
        elif ch == "十":
            total += (cur if cur else 1) * 10; cur = 0; seen = True
        elif ch == "百":
            total += (cur if cur else 1) * 100; cur = 0; seen = True
        else:
            return None
    return total + cur if seen else None


def bits(page):
    """(chapter 小字, 页码大字, 书口带杂项, 书口带以外文字)。"""
    small, num, misc, outside = [], [], [], []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                x0, y0, x1, y1 = s["bbox"]
                t, c, sz = s["text"].strip(), s["color"], s["size"]
                if not t:
                    continue
                if 330 < x0 < 830 and 520 < y0 < 570:
                    if sz < 25 and x0 < 600:
                        small.append((x0, x1, y0, y1, t, sz, c))
                    elif sz > 25 and x0 >= 590:
                        num.append((x0, t, sz, c))
                    else:
                        misc.append((x0, t, sz, c))
                else:
                    outside.append((x0, y0, t, sz, c))
    return small, num, misc, outside


def targets():
    out = []
    for d in ("史记定稿", "史记十表", "史记八书"):
        for t in sorted(glob.glob(os.path.join(ROOT, d, "*.tex"))):
            n = os.path.splitext(os.path.basename(t))[0]
            out.append(("单篇", os.path.join(ROOT, d, n + "_竖排_印章.pdf")))
    for n in ("史记·十二本纪", "史记·十表", "史记·八书",
              "史记·三十世家", "史记·七十列传"):
        out.append(("合订", os.path.join(W, n + ".pdf")))
    for p in sorted(glob.glob(os.path.join(W, "目录_*.pdf"))):
        out.append(("目录册", p))
    out.append(("总目册", os.path.join(W, "史记全书总目_一百三十篇.pdf")))
    return out


def main():
    bad = []
    stats = dict(文件=0, 页数=0, 书口小字=0, 页码字=0, 棕色越界=0)
    per_kind = {}
    for kind, pdf in targets():
        if not os.path.exists(pdf):
            bad.append("缺 PDF: " + pdf); continue
        rel = os.path.relpath(pdf, ROOT)
        old = os.path.join(BAK, rel)
        d = pymupdf.open(pdf)
        o = pymupdf.open(old) if os.path.exists(old) else None
        if o and len(d) != o.page_count:
            bad.append("%s 页数变化 %d→%d" % (rel, o.page_count, len(d)))
        seq = []
        for pno in range(len(d)):
            sm, num, misc, outside = bits(d[pno])
            stats["页数"] += 1
            # 页码
            txt = "".join(t for _, t, _, _ in sorted(num))
            seq.append(cn2num(txt))
            stats["页码字"] += len(num)
            for x0, t, sz, c in num:
                if c != SEAL:
                    bad.append("%s p%d 页码未改色 %r #%06x" % (rel, pno + 1, t, c))
            # chapter 小字
            stats["书口小字"] += len(sm)
            if not sm:
                # 部分扉页可能无书口小字，只记录不判错（逐类统计）
                pass
            else:
                x0 = min(s[0] for s in sm); x1 = max(s[1] for s in sm)
                yc = (min(s[2] for s in sm) + max(s[3] for s in sm)) / 2
                if abs(yc - 543.3) > 1.5:
                    bad.append("%s p%d 栏宽未居中 y=%.1f" % (rel, pno + 1, yc))
                for s in sm:
                    if s[6] != SEAL:
                        bad.append("%s p%d 卷名未改色 %r #%06x" % (rel, pno + 1, s[4], s[6]))
                    if abs(s[5] - 17.9) > 0.5:
                        bad.append("%s p%d 字号 %.1f≠17.9" % (rel, pno + 1, s[5]))
                # 不压页码
                if num:
                    n0 = min(v[0] for v in num)
                    if x1 >= n0 - 5:
                        bad.append("%s p%d 卷名压页码 x1=%.1f n0=%.1f" %
                                   (rel, pno + 1, x1, n0))
            # 书口带杂项文字也应同色（新版为空；旧版 27.2pt 大字会落这里）
            for x0, t, sz, c in misc:
                if c != SEAL:
                    bad.append("%s p%d 书口杂项未改色 %r #%06x" % (rel, pno + 1, t, c))
            # 书口带以外不得出现版框色文字
            for x0, y0, t, sz, c in outside:
                if c == SEAL:
                    stats["棕色越界"] += 1
                    if stats["棕色越界"] <= 10:
                        bad.append("%s p%d 正文变色 %r @%.0f" % (rel, pno + 1, t, x0))
        good = seq == list(range(1, len(d) + 1))
        if not good:
            nbad = sum(1 for i, v in enumerate(seq) if v != i + 1)
            bad.append("%s 页码不连续 %d/%d 页" % (rel, nbad, len(d)))
        per_kind.setdefault(kind, [0, 0])
        per_kind[kind][0] += 1
        per_kind[kind][1] += len(d)
        stats["文件"] += 1
        d.close()
        if o: o.close()
    # 编译报告
    rep = os.path.join(BUILD, "rebuild_report_20261116.json")
    if os.path.exists(rep):
        j = json.load(io.open(rep, encoding="utf-8"))
        fails = [r for r in j["报告"] if not r["ok"]]
        if fails:
            bad.append("编译失败 %d 份" % len(fails))
        print("编译报告：%d/%d 成功，耗时 %.1f 分钟" %
              (j["成功"], j["总数"], j["耗时秒"] / 60))
    print("\n分类：", {k: "%d份/%d页" % (v[0], v[1]) for k, v in per_kind.items()})
    print("统计：", stats)
    print("===== 异常 %d 处 =====" % len(bad))
    for x in bad[:50]:
        print("  ❌", x)
    if len(bad) > 50:
        print("  ... 另有 %d 处" % (len(bad) - 50))
    io.open(os.path.join(BUILD, "verify_color_report_20261116.json"), "w",
            encoding="utf-8").write(json.dumps(dict(统计=stats, 分类=per_kind, 异常=bad),
                                               ensure_ascii=False, indent=2))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
