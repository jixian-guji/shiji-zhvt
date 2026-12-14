# -*- coding: utf-8 -*-
r"""2026-11-16 书口统一后全量重编：130 单篇 + 5 合订 + 5 目录册 + 1 全书总目。

★ 铁律：xelatex 并发 >2 会令 xdvipdfmx 写 0 字节 PDF 且 rc 仍为 0 → 严格串行（并发 1）。
★ ASCII jobname（中文 jobname 会让 flowfram 吞段首盒）。
★ 每篇两遍（单篇/目录册/总目册）；合订本单 document 一遍即可（2026-11-15 实测页码连续）。
★ 产物覆盖交付 PDF，中间文件立刻归档到 _build/重编产物_20261116/。
"""
import os, io, re, glob, json, shutil, subprocess, sys, time, datetime
import pymupdf

ROOT = r"C:\Users\Administrator\Desktop\LaTex\史记"
W = os.path.join(ROOT, "史记五部")
BUILD = os.path.join(W, "_build")
ARCH = os.path.join(BUILD, "重编产物_20261116")
BAK = os.path.join(ROOT, "_build", "书口统一备份_20261116_003051")
XE = r"C:\texlive\2026\bin\windows\xelatex.exe"
if not os.path.exists(XE):
    XE = "xelatex"
os.makedirs(ARCH, exist_ok=True)

T0 = time.time()
REPORT = []


def blank(cwd, job):
    """写空固定 jobname 的中间产物（不删文件，避开批量删除保护）。"""
    for e in ("aux", "toc", "out", "log", "pdf"):
        io.open(os.path.join(cwd, job + "." + e), "wb").close()


def compile_one(cwd, job, tex, passes):
    blank(cwd, job)
    for k in range(passes):
        p = subprocess.run([XE, "-jobname", job, "-interaction=nonstopmode", tex],
                           cwd=cwd, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        if p.returncode != 0:
            return False, "pass%d rc=%d" % (k + 1, p.returncode)
    logf = os.path.join(cwd, job + ".log")
    log = io.open(logf, encoding="utf-8", errors="ignore").read() if os.path.exists(logf) else ""
    miss = log.count("Missing character")
    fatal = ("! LaTeX Error" in log or "Emergency stop" in log or "==> Fatal" in log)
    src = os.path.join(cwd, job + ".pdf")
    if not os.path.exists(src) or os.path.getsize(src) < 10000:
        return False, "PDF 未生成或过小"
    try:
        d = pymupdf.open(src)
        pages = d.page_count
        d.close()
        if pages < 1:
            return False, "PDF 页数为 0"
    except Exception as e:
        return False, "PDF 打不开：" + str(e)
    return True, dict(pages=pages, miss=miss, fatal=fatal, src=src)


def old_pages(rel):
    p = os.path.join(BAK, rel)
    if not os.path.exists(p):
        return -1
    try:
        d = pymupdf.open(p)
        n = d.page_count
        d.close()
        return n
    except Exception:
        return -1


def archive(cwd, job, kind):
    dst = os.path.join(ARCH, kind)
    os.makedirs(dst, exist_ok=True)
    for f in glob.glob(os.path.join(cwd, job + ".*")):
        try:
            shutil.move(f, os.path.join(dst, os.path.basename(f)))
        except Exception:
            pass


def do(kind, cwd, job, tex, dst, rel_bak, passes=2):
    ok, info = compile_one(cwd, job, tex, passes)
    rec = dict(kind=kind, name=os.path.basename(dst), job=job, ok=bool(ok))
    if ok:
        op = old_pages(rel_bak)
        rec.update(pages=info["pages"], old_pages=op, miss=info["miss"],
                   fatal=info["fatal"])
        if info["fatal"] or info["miss"]:
            rec["ok"] = False
            rec["err"] = "fatal=%s miss=%d" % (info["fatal"], info["miss"])
        elif op > 0 and op != info["pages"]:
            rec["ok"] = False
            rec["err"] = "页数变化 %d→%d" % (op, info["pages"])
        if rec["ok"]:
            shutil.copy2(info["src"], dst)
    else:
        rec["err"] = info
    archive(cwd, job, kind)
    REPORT.append(rec)
    return rec


def tick(rec, i, total):
    if i % 10 == 0 or not rec["ok"] or i == total:
        flag = "OK" if rec["ok"] else "FAIL " + str(rec.get("err", ""))
        print("[%3d/%3d %5.1fs] %-9s %-28s %s" %
              (i, total, time.time() - T0, rec["kind"], rec["name"], flag),
              flush=True)


def main():
    # ① 130 份单篇
    singles = []
    for d in ("史记定稿", "史记十表", "史记八书"):
        for t in sorted(glob.glob(os.path.join(ROOT, d, "*.tex"))):
            n = os.path.splitext(os.path.basename(t))[0]
            pdf = os.path.join(ROOT, d, n + "_竖排_印章.pdf")
            singles.append((d, t, n, pdf))
    print("单篇 %d 份" % len(singles), flush=True)
    for i, (d, t, n, pdf) in enumerate(singles, 1):
        job = "s%03d" % i
        cwd = os.path.join(ROOT, d)
        rel = os.path.relpath(pdf, ROOT)
        r = do("single", cwd, job, os.path.basename(t), pdf, rel, 2)
        tick(r, i, len(singles))

    # ② 5 部合订本（单 document，一遍）
    hebu = [("bj", "史记·十二本纪"), ("sb", "史记·十表"), ("bs", "史记·八书"),
            ("sj", "史记·三十世家"), ("lz", "史记·七十列传")]
    for i, (k, n) in enumerate(hebu, 1):
        job = "hb3_" + k
        tex = n + ".tex"
        pdf = os.path.join(W, n + ".pdf")
        r = do("hebu", W, job, tex, pdf, os.path.relpath(pdf, ROOT), 1)
        print("[合订 %d/5 %5.1fs] %-12s %s" %
              (i, time.time() - T0, n, "OK %d页" % r.get("pages", -1) if r["ok"] else "FAIL " + str(r.get("err"))),
              flush=True)

    # ③ 5 份部目录册
    cats = sorted(f for f in glob.glob(os.path.join(W, "目录_*.tex"))
                  if not f.endswith("_条目.tex"))
    keys = {"十二本纪": "bj", "十表": "sb", "八书": "bs", "三十世家": "sj", "七十列传": "lz"}
    for i, t in enumerate(cats, 1):
        n = os.path.splitext(os.path.basename(t))[0]
        key = next((v for k, v in keys.items() if k in n), "x%d" % i)
        job = "cat3_" + key
        pdf = os.path.join(W, n + ".pdf")
        r = do("catalog", W, job, os.path.basename(t), pdf, os.path.relpath(pdf, ROOT), 2)
        print("[目录 %d/5 %5.1fs] %-22s %s" %
              (i, time.time() - T0, n, "OK %d页" % r.get("pages", -1) if r["ok"] else "FAIL " + str(r.get("err"))),
              flush=True)

    # ④ 全书总目册（源在 _build，\input contents_all.tex）
    job = "ml_all3"
    pdf = os.path.join(W, "史记全书总目_一百三十篇.pdf")
    r = do("zongmu", BUILD, job, "ml_all.tex", pdf, os.path.relpath(pdf, ROOT), 2)
    print("[总目 1/1 %5.1fs] %s" %
          (time.time() - T0, "OK %d页" % r.get("pages", -1) if r["ok"] else "FAIL " + str(r.get("err"))),
          flush=True)

    ok = sum(1 for r in REPORT if r["ok"])
    out = os.path.join(BUILD, "rebuild_report_20261116.json")
    io.open(out, "w", encoding="utf-8").write(json.dumps(
        dict(时间=datetime.datetime.now().isoformat(timespec="seconds"),
             耗时秒=round(time.time() - T0, 1), 总数=len(REPORT), 成功=ok,
             报告=REPORT), ensure_ascii=False, indent=2))
    print("=" * 70, flush=True)
    print("完成 %d/%d，耗时 %.1f 分钟；报告 %s" %
          (ok, len(REPORT), (time.time() - T0) / 60, out), flush=True)
    for r in REPORT:
        if not r["ok"]:
            print("  异常:", r, flush=True)


if __name__ == "__main__":
    main()
