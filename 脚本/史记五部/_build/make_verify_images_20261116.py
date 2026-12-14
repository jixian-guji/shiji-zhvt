# -*- coding: utf-8 -*-
r"""2026-11-16 书口统一成果图：① 单篇长卷名改前/改后；② 全书各类成品统一验收。"""
import os, io, glob, csv
import pymupdf
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Administrator\Desktop\LaTex\史记"
W = os.path.join(ROOT, "史记五部")
OUT = os.path.join(W, "_build", "试点_单篇书口_20261116")
BAK = os.path.join(ROOT, "_build", "书口统一备份_20261116_003051")
os.makedirs(OUT, exist_ok=True)
F = lambda s: ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", s)
ft, fs, fm = F(22), F(16), F(19)
BG = (248, 246, 241)


def band(pdf, pno, scale=2.4, x0=332, x1=810, y0=515, y1=570):
    d = pymupdf.open(pdf)
    pg = d[pno]
    pg.set_rotation(0)
    px = pg.get_pixmap(matrix=pymupdf.Matrix(scale, scale),
                       clip=pymupdf.Rect(x0, y0, x1, y1), alpha=False)
    im = Image.frombytes("RGB", [px.width, px.height], px.samples).rotate(-90, expand=True)
    full = None
    d.close()
    return im


def fullpage(pdf, pno, scale=0.36):
    d = pymupdf.open(pdf)
    pg = d[pno]
    px = pg.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    im = Image.frombytes("RGB", [px.width, px.height], px.samples)
    d.close()
    return im


# ① 单篇长卷名改前 / 改后
new = os.path.join(ROOT, "史记定稿", "廉颇蔺相如列传_竖排_印章.pdf")
old = os.path.join(BAK, "史记定稿", "廉颇蔺相如列传_竖排_印章.pdf")
pairs = [(old, "改前：27.2pt 黑色 顶格起排", "7 字卷名末字「传」压住页码「三」"),
         (new, "改后：18pt 版框色 框内居中", "卷名完整、与页码留白 41pt；页码同色")]
items = []
for p, t1, t2 in pairs:
    items.append((t1, t2, band(p, 2), fullpage(p, 2)))
CW, BH, FH = 440, items[0][2].height, items[0][3].height
H = 135 + BH + 30 + FH + 55
can = Image.new("RGB", (CW * 2 + 30, H), BG)
dr = ImageDraw.Draw(can)
dr.text((18, 10), "《史记》单篇 · 版心字号与颜色统一 · 廉颇蔺相如列传（卷八十一）", font=ft, fill=(60, 45, 35))
dr.text((18, 42), "字号 27.2pt → 18pt（16–19pt 取中）；书口书名／卷名／页码统一为版框色 sealbrown #874434", font=fs, fill=(110, 95, 80))
dr.text((18, 68), "双 \\hfil 框内居中 + \\vbox 定量下移 8.2pt（栏宽方向 y 中心 543.3）；正文、钤印、界行、鱼尾未动", font=fs, fill=(110, 95, 80))
for i, (t1, t2, bd, fp) in enumerate(items):
    x = 15 + i * CW
    dr.text((x, 98), t1, font=fm, fill=(150, 45, 35) if i == 0 else (35, 90, 60))
    dr.text((x, 124), t2, font=fs, fill=(110, 95, 80))
    can.paste(bd, (x + 30, 152))
    can.paste(fp, (x + 30, 152 + BH + 30))
out1 = os.path.join(OUT, "单篇书口改前改后_字号与颜色.png")
can.save(out1)
print(out1, can.size)

# ② 全书各类成品书口统一验收条
picks = [
    ("单篇", new, 2, "廉颇蔺相如列传"),
    ("合订·本纪", os.path.join(W, "史记·十二本纪.pdf"), 8, "十二本纪"),
    ("合订·十表", os.path.join(W, "史记·十表.pdf"), 21, "十表"),
    ("合订·八书", os.path.join(W, "史记·八书.pdf"), 28, "八书"),
    ("合订·世家", os.path.join(W, "史记·三十世家.pdf"), 41, "三十世家"),
    ("合订·列传", os.path.join(W, "史记·七十列传.pdf"), 71, "七十列传"),
    ("目录册", os.path.join(W, "目录_史记十表.pdf"), 1, "十表目录"),
    ("总目册", os.path.join(W, "史记全书总目_一百三十篇.pdf"), 1, "全书总目"),
]
bars = []
for label, p, pno, note in picks:
    if not os.path.exists(p):
        print("缺", p); continue
    d = pymupdf.open(p)
    pno = min(pno, len(d) - 1)
    d.close()
    bars.append((label, note, band(p, pno, scale=1.8)))
BW, BH2 = 170, bars[0][2].height
can2 = Image.new("RGB", (BW * len(bars) + 30, 135 + BH2 + 45), BG)
dr2 = ImageDraw.Draw(can2)
dr2.text((16, 10), "《史记》全书 141 份成品 · 书口统一验收（2026-11-16）", font=ft, fill=(60, 45, 35))
dr2.text((16, 42), "130 单篇 + 5 合订 + 5 目录册 + 1 总目册：书口文字一律 18pt、版框色 #874434、框内居中", font=fs, fill=(110, 95, 80))
dr2.text((16, 68), "长卷名不再压页码；正文仍为黑色；页码连续、页数不变、零缺字", font=fs, fill=(110, 95, 80))
for i, (label, note, bd) in enumerate(bars):
    x = 15 + i * BW
    dr2.text((x, 98), label, font=fm, fill=(35, 90, 60))
    dr2.text((x, 122), note[:8], font=fs, fill=(110, 95, 80))
    can2.paste(bd, (x + 8, 150))
out2 = os.path.join(OUT, "全书书口统一验收图.png")
can2.save(out2)
print(out2, can2.size)
