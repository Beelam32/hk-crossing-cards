# -*- coding: utf-8 -*-
"""post_package.py — 卡图整合包通用交付（2026-12-30 Fung 拍板三通道）

一套卡定稿后，唔使再分 email 附件／WxPusher／置顶留言多处夹：
  · email    = **原图主通道**（一封整合包：原图附件＋图序＋正文＋置顶＋留言应对）
  · WxPusher = **文案＋蓝色开图按钮**（12-07 原版极简格式：零 <img>/<copy>，
               每条 raw 先验 200 先送；兼带官方 url 字段做「查看链接」后备）
  · Telegram = **备份**（按序送原图＋文案文字；失败唔影响主交付）

通用入口 `deliver_post_package()` 一次过行齐三路；`send_post_package()`
保留做单封 email 交付（向后兼容舊 call sites）。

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
    """读出帖包目录 → (body, pin, faq_block)；pkg_dir 为空回空值。"""
    if not pkg_dir:
        return "", "", ""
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
                      dry_run=False, body=None):
    """一封 email 整合交付；回 True/False。body 可由呼叫方直接傳入。"""
    body_pkg, pin_md, faq = read_package(pkg_dir)
    body = body if body is not None else body_pkg
    pin = pin if pin is not None else pin_md
    caps = captions or [""] * len(files)
    if extra is None:
        extra = (("【留言应对（备查）】\n" + faq + "\n\n") if faq else "") + DEFAULT_EXTRA
    mail_text = build_email_text(title, files, caps, body, pin, extra)
    if pkg_dir:
        bk = os.path.join(_abs(pkg_dir), "整合邮件正文.txt")
        os.makedirs(os.path.dirname(bk), exist_ok=True)
        io.open(bk, "w", encoding="utf-8").write(mail_text)
        print("[PACKAGE] 正文备份：%s（%d 字）" % (bk, len(mail_text)))
    if dry_run:
        print("[PACKAGE] dry-run，不寄出")
        return True
    return send_card_set(title, files, body=body, pin=pin, captions=caps,
                         extra=extra, subject_prefix=subject_prefix)


def build_wx_text(title, files, body, pin, extra=None):
    """WxPusher 纯文字提醒：有文案＋置顶＋附件提示，零可按元素。"""
    lines = ["【%s】" % title, "",
             "共 %d 张原图已作为邮件附件寄出，请在邮箱点附件存入相册。" % len(files)]
    if body:
        lines += ["", "【小红书正文】", body]
    if pin:
        lines += ["", "【置顶留言】", pin]
    if extra:
        lines += ["", extra]
    return "\n".join(lines)


def _esc(s):
    return (s.replace("&", "&amp;").replace('"', "&quot;")
             .replace("<", "&lt;").replace(">", "&gt;"))


def _gallery_rel(local_path):
    """本機檔 → 圖庫 rel path（output/ 或 xhs/<key>/）。"""
    p = os.path.abspath(_abs(local_path))
    try:
        rel = os.path.relpath(p, HERE).replace(os.sep, "/")
        if rel.startswith(("output/", "xhs/")):
            return rel
    except ValueError:
        pass
    return "output/" + os.path.basename(p)


def build_wx_button_html(title, cards, body, pin, tip=None):
    """復刻 12-07 實測可按格式：零 <img>／零 <copy>，淨藍色 <a href> 掣。

    2026-12-30 Fung 實測「原版都 ok」→ 正式復活。唔好塞 <img>／<copy>／
    裝飾 div，否則 12-28 實測會「按落無反應」。
    """
    if tip is None:
        tip = ("撳藍色掣 → 開到 1080×1440 原圖 → 長按「儲存影像」；"
               "原圖亦已作為郵件附件寄出，可直接喺郵件存入相簿。")
    p = [
        '<div style="font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\','
        'sans-serif;font-size:15px;line-height:1.65;background:#0f1216;padding:14px 12px 18px;'
        'border-radius:12px;color:#e9eef5">',
        '<div style="font-size:19px;font-weight:700;line-height:1.35;color:#ffffff;'
        'margin-bottom:4px">%s</div>' % _esc(title),
        '<div style="font-size:13px;color:#9fb0c4;margin-bottom:14px">'
        '%d 张图 · 撳掣喺 Safari 開圖，長按存相簿</div>' % len(cards),
        '<div style="background:#1a2230;color:#bcd0e6;padding:10px 12px;border-radius:9px;'
        'font-size:13px;line-height:1.6;margin-bottom:14px">%s</div>' % _esc(tip),
    ]
    for i, (url, cap) in enumerate(cards, 1):
        p.append('<div style="margin:0 0 10px">'
                 '<a href="%s" style="display:inline-block;background:#2b6cb0;color:#ffffff;'
                 'padding:10px 16px;border-radius:8px;text-decoration:none;font-size:15px;'
                 'font-weight:600">撳呢度開 %d／%d · %s</a></div>'
                 % (url, i, len(cards), _esc(cap)))
    p.append('<div style="height:1px;background:#26303c;margin:16px 0 12px"></div>')
    p.append('<div style="font-size:13px;font-weight:600;color:#7fd1a8;margin-bottom:8px">'
             '发帖文案（直接 copy）</div>')
    p.append('<div style="white-space:pre-wrap;background:#161a20;color:#e9eef5;'
             'padding:14px 14px;border-radius:10px;font-size:14px;line-height:1.7">%s</div>'
             % _esc(body))
    if pin:
        p.append('<div style="white-space:pre-wrap;background:#161a20;color:#c9d4e0;'
                 'padding:12px 14px;border-radius:10px;font-size:13px;line-height:1.65;'
                 'margin-top:10px">%s</div>' % _esc(pin))
    p.append('</div>')
    html = "".join(p)
    assert "<img" not in html and "<copy" not in html and "<a href" in html
    return html


def send_wx_reminder(title, pkg_dir, files, captions=None, pin=None,
                     extra=None, dry_run=False, buttons=True, body=None):
    """WxPusher 推文案＋12-07 原版蓝色开图掣；buttons=False 退回纯文字。"""
    body_pkg, pin_md, _faq = read_package(pkg_dir)
    body = body if body is not None else body_pkg
    pin = pin if pin is not None else pin_md
    caps = captions or [""] * len(files)
    text = build_wx_text(title, files, body, pin, extra=extra)
    if dry_run:
        print("[WX] dry-run，不推送（%d 字，buttons=%s）" % (len(text), buttons))
        return True
    import wa_push
    html, link_url = None, None
    if buttons:
        import link_push
        rels = [_gallery_rel(f) for f in files]
        urls = link_push.ensure_links_batch(
            [(rel, _abs(f)) for rel, f in zip(rels, files)])
        cards = [(urls[rel], caps[i - 1] if i <= len(caps) else "")
                 for i, rel in enumerate(rels, 1)]
        html = build_wx_button_html(title, cards, body, pin)
        link_url = cards[0][0]
        print("[WX] 12-07 原版按鈕：%d 個，raw 全部驗 200，HTML %d bytes"
              % (len(cards), len(html.encode("utf-8"))))
    ok, logs = wa_push._wx_send(text, subject="【可按】" + title[:36],
                                html=html, link_url=link_url)
    for ln in (logs or "").rstrip().splitlines()[-3:]:
        print("  [WX]", str(ln)[:150])
    return bool(ok)


def backup_telegram(title, pkg_dir, files, captions=None, pin=None,
                    body=None, dry_run=False):
    """Telegram 备份：按序送原图＋文案文字。永不抛错，回 True/False/None。"""
    if dry_run:
        print("[TG] dry-run，不备份（%d 张）" % len(files))
        return True
    try:
        import time
        import telegram_push as tg
    except Exception as e:                       # noqa: BLE001
        print("[TG] 备份跳过（载入失败）：%s" % e)
        return None
    try:
        _body, pin_md, _faq = read_package(pkg_dir)
        body = body if body is not None else _body
        pin = pin if pin is not None else pin_md
        caps = captions or [""] * len(files)
        for i, f in enumerate(files, 1):
            p = _abs(f)
            cap = caps[i - 1] if i <= len(caps) else ""
            tg.send_photo(p, "【%s】%d/%d %s" % (title[:40], i, len(files), cap))
            time.sleep(0.4)
        # Telegram 单条文字上限 4096 字；过长拆开
        txt = "【%s · 文案备份】\n\n%s" % (title, body)
        if pin:
            txt += "\n\n【置顶留言】\n" + pin
        cid = tg.get_chat_id()
        for k in range(0, len(txt), 3800):
            tg._api("sendMessage", data={"chat_id": cid, "text": txt[k:k + 3800]})
            time.sleep(0.3)
        print("[TG] 备份完成：%d 张原图＋文案" % len(files))
        return True
    except Exception as e:                       # noqa: BLE001
        print("[TG] 备份失败（不影响 email 主交付）：%s" % e)
        return False


def deliver_post_package(title, pkg_dir, files, captions=None, pin=None,
                         extra=None, subject_prefix="【今日发帖整合包】",
                         dry_run=False, wx=True, telegram=True, body=None):
    """一次过行齐三通道：email 原图（主）→ WxPusher 文案＋蓝掣 → Telegram 备份。

    回 {"email": bool, "wx": bool|None, "telegram": bool|None}。
    """
    email_ok = send_post_package(title, pkg_dir, files, captions=captions,
                                 pin=pin, extra=extra,
                                 subject_prefix=subject_prefix,
                                 dry_run=dry_run, body=body)
    wx_ok = (send_wx_reminder(title, pkg_dir, files, captions=captions,
                              pin=pin, extra=extra, dry_run=dry_run, body=body)
             if wx else None)
    tg_ok = (backup_telegram(title, pkg_dir, files, captions=captions,
                             pin=pin, dry_run=dry_run, body=body)
             if telegram else None)
    res = {"email": email_ok, "wx": wx_ok, "telegram": tg_ok}
    print("[DELIVER]", title[:30], res)
    return res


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
    args = (title, os.path.join("xhs", key), files)
    kwargs = dict(extra=_arg("--extra") or None,
                  dry_run="--dry-run" in argv)
    if "--deliver" in argv:
        res = deliver_post_package(*args, **kwargs)
        return 0 if res["email"] else 1
    ok = send_post_package(*args, **kwargs)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
