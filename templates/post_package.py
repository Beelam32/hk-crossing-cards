# -*- coding: utf-8 -*-
"""post_package.py — 「一封 email 整合包」通用交付（2026-12-28 Fung 拍板固化）

一套卡定稿后，唔使再分 email 附件／WxPusher／置顶留言多处夹：
一封 email 齐晒 原图附件＋图序＋小红书正文＋置顶留言＋留言应对＋后续排期。

用法（Python）：
    from post_package import send_post_package
    send_post_package(
        title="圣诞收尾·七天全攻略",
        pkg_dir="xhs/event_dec_lastweek_v1",   # 内有 文案.txt、出帖包.md
        files=["output/event_dec_lastweek_%d.png" % i for i in range(1, 8)],
        captions=["目录封面", "5000 架无人机", ...],
        extra="【发帖提醒】今日 12-28 出...",
    )

CLI：
    python post_package.py --key event_dec_lastweek_v1 --title "圣诞收尾·七天全攻略" \
        --files output/event_dec_lastweek_1.png ... [--dry-run]
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from email_cards import send_card_set  # noqa: E402

DEFAULT_EXTRA = """【发帖提醒】
· 按附件 ①→N 顺序上传，直接复制上面正文与置顶留言即可，无需再翻其他邮件或推送。
· 142 活动总表：https://beelam32.github.io/hk-crossing-cards/events.html
· 存图中心（备用）：https://beelam32.github.io/hk-crossing-cards/save.html"""


def _abs(p):
    return p if os.path.isabs(p) else os.path.join(HERE, p.replace("/", os.sep))


def _section(md, heading):
    """抓出帖包.md 中 `## 二、置顶留言` 等小节内容，至下一个 `## ` 为止。"""
    m = re.search(r"^##\s*" + re.escape(heading) + r"[^\n]*\n(.*?)(?=^##\s|\Z)",
                  md, re.S | re.M)
    return m.group(1).strip() if m else ""


def read_package(pkg_dir):
    """读出帖包目录 → (body, pin, faq_block)。"""
    d = _abs(pkg_dir)
    body_p = os.path.join(d, "文案.txt")
    md_p = os.path.join(d, "出帖包.md")
    body = io.open(body_p, encoding="utf-8").read().strip() if os.path.isfile(body_p) else ""
    md = io.open(md_p, encoding="utf-8").read() if os.path.isfile(md_p) else ""
    pin_raw = _section(md, "二、置顶留言")
    # 置顶留言通常包在「」内
    q = re.search(r"「(.+?)」", pin_raw, re.S)
    pin = q.group(1).strip() if q else pin_raw.replace(">", "").strip()
    faq = _section(md, "三、留言应对")
    return body, pin, faq


def build_email_text(title, files, captions, body, pin, extra):
    """组出整合邮件正文（同时用作本地备份档）。"""
    lines = [title + " · 原图附件，手机邮件 App 点附件即可存入相册。", "",
             "【图序，发帖照此顺序上传】"]
    for i, f in enumerate(files, 1):
        cap = captions[i - 1] if i <= len(captions) else ""
        lines.append("%d. %s%s" % (i, os.path.basename(f), (" — " + cap) if cap else ""))
    if body:
        lines += ["", "【小红书正文】", body]
    if pin:
        lines += ["", "【置顶留言／发帖备注】", pin]
    if extra:
        lines += ["", extra]
    return "\n".join(lines)


def send_post_package(title, pkg_dir, files, captions=None, pin=None,
                      extra=None, subject_prefix="【今日发帖整合包】",
                      dry_run=False):
    """一封 email 整合交付；回 True/False。"""
    body, pin_md, faq = read_package(pkg_dir)
    pin = pin if pin is not None else pin_md
    caps = captions or [""] * len(files)
    if extra is None:
        extra = (("【留言应对（备查）】\n" + faq + "\n\n") if faq else "") + DEFAULT_EXTRA
    mail_text = build_email_text(title, files, caps, body, pin, extra)
    # 本地备份整合内容，方便日后翻查
    bk = os.path.join(_abs(pkg_dir), "整合邮件正文.txt")
    os.makedirs(os.path.dirname(bk), exist_ok=True)
    io.open(bk, "w", encoding="utf-8").write(mail_text)
    print("[PACKAGE] 正文备份：%s（%d 字）" % (bk, len(mail_text)))
    if dry_run:
        print("[PACKAGE] dry-run，不寄出")
        return True
    return send_card_set(title, files, body=body, pin=pin, captions=caps,
                         extra=extra, subject_prefix=subject_prefix)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    def _arg(flag, default=""):
        return argv[argv.index(flag) + 1] if flag in argv and \
            argv.index(flag) + 1 < len(argv) else default

    key = _arg("--key")
    if not key:
        print("用法：python post_package.py --key <xhs/下的目录名> --files <图1> <图2> ...")
        return 2
    files = []
    if "--files" in argv:
        i = argv.index("--files") + 1
        while i < len(argv) and not argv[i].startswith("--"):
            files.append(argv[i])
            i += 1
    title = _arg("--title", key)
    ok = send_post_package(title, os.path.join("xhs", key), files,
                           extra=_arg("--extra") or None,
                           dry_run="--dry-run" in argv)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
