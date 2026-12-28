# -*- coding: utf-8 -*-
"""email_cards.py — 卡图交付主通道（Fung 2026-12-28 拍板「send email 算了」）

背景：WxPusher App 内嵌 WebView 既唔俾长按存嵌入 <img>，<a href>／<copy>
      按钮亦实测按唔到。最终方案：**所有卡图一律 email 附件直送**，
      手机 Gmail／邮件 App 一撳附件即存入相簿；WxPusher 只做纯文字提醒，
      唔再放任何按钮。

用法（脚本内）：
    from email_cards import send_card_set
    send_card_set("圣诞收尾 7 图", ["output/event_dec_lastweek_%d.png" % i ...],
                  body=正文, pin=置顶留言, captions=[...])

CLI：
    python email_cards.py --title "标题" --files a.png b.png [--body 文案] [--pin 置顶]
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mail_push  # noqa: E402

MAX_FILES = 8                       # 每封最多 8 张，避免单封过大断线
MAX_BYTES = 10 * 1024 * 1024        # 每封附件总量上限 10MB


def _read(path):
    p = path if os.path.isabs(path) else os.path.join(HERE, path.replace("/", os.sep))
    with open(p, "rb") as f:
        return os.path.basename(p), f.read()


def send_card_set(title, files, body="", pin="", captions=None, extra="",
                  subject_prefix="【卡图附件】"):
    """把一组卡图按 email 附件寄出（过大自动拆多封）。回 True/False。

    files: 本地相对或绝对路径列表，按发帖顺序排列。
    body : 小红书正文（可直接发帖）；会附在第一封邮件。
    pin  : 置顶留言／发帖备注；会附在第一封邮件。
    """
    if not files:
        return False
    caps = captions or [""] * len(files)
    groups = []
    cur, cur_bytes = [], 0
    for f, cap in zip(files, caps):
        try:
            name, data = _read(f)
        except Exception as e:                       # noqa: BLE001
            print("[EMAIL_CARDS] 读图失败 %s：%s" % (f, e))
            return False
        if cur and (len(cur) >= MAX_FILES or cur_bytes + len(data) > MAX_BYTES):
            groups.append(cur)
            cur, cur_bytes = [], 0
        cur.append((name, data, cap))
        cur_bytes += len(data)
    if cur:
        groups.append(cur)

    ok_all = True
    total = sum(len(g) for g in groups)
    for gi, g in enumerate(groups, 1):
        suf = "（%d／%d）" % (gi, len(groups)) if len(groups) > 1 else ""
        sub = "%s%s · %d 张原图" % (subject_prefix, title, total) + suf
        lines = [
            title + " · 原图附件，手机邮件 App 点附件即可存入相册。",
            "",
            "【图序，发帖照此顺序上传】",
        ]
        offset = sum(len(x) for x in groups[:gi - 1])
        for i, (name, _, cap) in enumerate(g, offset + 1):
            lines.append("%d. %s%s" % (i, name, (" — " + cap) if cap else ""))
        if gi == 1:
            if body:
                lines += ["", "【小红书正文】", body]
            if pin:
                lines += ["", "【置顶留言／发帖备注】", pin]
        if extra:
            lines += ["", extra]
        att = [(name, data, "image/png") for name, data, _ in g]
        ok = mail_push.send_mail(sub, "\n".join(lines), attachments=att)
        print("[EMAIL_CARDS] %s：%d 张 %s" % (title, len(att), "已寄出" if ok else "寄出失败"))
        ok_all = ok_all and ok
    return ok_all


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    def _arg(flag, default=""):
        return argv[argv.index(flag) + 1] if flag in argv and \
            argv.index(flag) + 1 < len(argv) else default

    files = []
    if "--files" in argv:
        i = argv.index("--files") + 1
        while i < len(argv) and not argv[i].startswith("--"):
            files.append(argv[i])
            i += 1
    body = _arg("--body", "")
    if body.startswith("@"):
        body = io.open(body[1:], encoding="utf-8").read().strip()
    pin = _arg("--pin", "")
    ok = send_card_set(_arg("--title", "卡图"), files, body=body, pin=pin)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
