#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""morning_push.py — 07:10 一次過推「CCTV 卡 ＋ 天氣卡 ＋ 兩份文案」俾 Fung。

2026-11-02 Fung 拍板：
  · 每日只推**一次**（以前係 3 次：快拍 + CCTV 卡 + 天氣卡）
  · 兩張卡＋文案放埋喺同一則 WxPusher 訊息（HTML 嵌圖）
  · 高峰快拍全部取消，只留 07:10 晨卡

前提：cctv_card_sc.py --push / weather_card_sc.py --push 已經跑過，
      output/_morning_links.json 有 cctv / weather 兩個 jsDelivr link。

用法：
  python morning_push.py            # 等 07:10 HKT 才推（未到就 sleep）
  python morning_push.py --now      # 即刻推（測試／補跑）
  python morning_push.py --force    # 今日已推過都再推一次
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

HKT = timezone(timedelta(hours=8))
NOW = datetime.now(HKT)
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
TARGET_H, TARGET_M = 7, 10


def _today():
    return NOW.strftime("%Y%m%d")


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    except Exception:
        return ""


def _esc(s):
    """文案入 HTML 前轉義（`&` `<` `>` 會爆版）。"""
    return (str(s or "").replace("&", "&amp;")
            .replace("<", "&lt;").replace(">", "&gt;"))


REPO_PRIVATE = "Beelam32/hk-crossing-daily-card"


def _with_soup(body, block):
    """把湯水段落插喺 hashtag 之前（標籤照舊排最後，方便直接複製去發帖）"""
    if not block:
        return body
    lines = (body or "").rstrip("\n").split("\n")
    i = len(lines)
    while i > 0 and (lines[i - 1].strip().startswith("#")
                     or not lines[i - 1].strip()):
        i -= 1
    head = lines[:i]
    tail = lines[i:]
    while head and not head[-1].strip():
        head.pop()
    sep = [""] if not tail or tail[0].strip() else []
    return "\n".join(head + [""] + [block] + sep + tail)


def _pushed_on_remote(ymd):
    """跨 run 去重：main 分支有今日 stamp = 已經推過。

    2026-11-02 出事：cron 遲到 + 手動補跑，同一日跑咗 3 個 run，
    每個 run 都係乾淨 checkout（本地 stamp 唔會帶過去）→ 每個 run 都推一次。
    所以一定要查遠端 stamp，否則 Fung 手機會收到幾條重複。
    """
    import urllib.request

    from wa_push import token
    url = ("https://api.github.com/repos/%s/contents/output/_morning_pushed_%s.txt"
           % (REPO_PRIVATE, ymd))
    try:
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + token(),
            "Accept": "application/vnd.github+json",
            "User-Agent": "wb"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:                       # 404／無網／無 token → 當未推（寧願多推一次都好過唔推）
        return False


def _wait_until_target(now_flag):
    """未到 07:10 HKT 就等到 07:10（雲端 cron 07:05 出卡，等幾分鐘再推）。

    2026-12-02 修：GitHub cron 曾延誤 ~8 小時，凌晨 00:01 補跑，
    舊碼 `min(wait,600)` 把「距 07:10 仲有 7 粒鐘」cap 成 10 分鐘 →
    00:12 就推咗（Fung 發覺）。加「太早就唔推」guard：距目標 >1 小時
    一律唔推，留返朝早 06:50–08:47 嗰 6 轉正規 run 處理。
    回 True＝可以推；False＝太早，main 直接收工（唔寫 stamp）。
    """
    if now_flag:
        print("[push] --now：即刻推")
        return True
    now = datetime.now(HKT)
    target = now.replace(hour=TARGET_H, minute=TARGET_M, second=0, microsecond=0)
    wait = (target - now).total_seconds()
    if wait <= 0:
        print("[push] 已過 07:10（%s），即刻推" % now.strftime("%H:%M"))
        return True
    if wait > 3600:                # 距離 07:10 超過 1 小時 = 凌晨補跑，唔好推
        print("[push] 而家 %s，距 07:10 仲有 %.1f 小時——凌晨補跑唔推，留返朝早正規 run"
              % (now.strftime("%H:%M"), wait / 3600))
        return False
    wait = min(wait, 600)          # 最多等 10 分鐘，避免 run 超時
    print("[push] 等到 07:10 再推（%.0f 秒）" % wait)
    time.sleep(wait)
    return True


def main():
    now_flag = "--now" in sys.argv
    force = "--force" in sys.argv

    ymd = _today()
    stamp = os.path.join(OUT, "_morning_pushed_%s.txt" % ymd)
    if os.path.exists(stamp) and not force:
        print("[push] 今日已推過（%s，本機 stamp），跳過。要重推加 --force" % ymd)
        return 0
    if not force and _pushed_on_remote(ymd):
        print("[push] 今日已推過（%s，雲端已有 stamp）——同一日第二個 run 唔再推" % ymd)
        with open(stamp, "w", encoding="utf-8") as fh:      # 補寫本機 stamp
            fh.write("skipped: remote stamp exists")
        return 0

    links = {}
    try:
        with open(os.path.join(OUT, "_morning_links.json"), encoding="utf-8") as fh:
            links = json.load(fh)
    except Exception:
        links = {}

    if links.get("date") and links.get("date") != ymd:
        print("[push] links 係 %s 嘅（今日 %s），唔用舊卡" % (links.get("date"), ymd))
        links = {}
    cctv_link = links.get("cctv", "")
    wx_link = links.get("weather", "")
    soup_link = links.get("soup", "")
    # 2026-11-10：天气转折卡（独立发布，只有检测到转折嗰日先有）
    turn_link = links.get("turn", "") if links.get("turn_date") == ymd else ""
    # 2026-11-11：双11海報（singles_day_card.py 登記；只有当日有）
    singles_link = links.get("singles", "") if links.get("singles_date") == ymd else ""
    # 2026-11-24：冷空氣報到卡兩張（cold_surge_card.py 登記；只有当日有）
    cold1_link = links.get("cold1", "") if links.get("cold_date") == ymd else ""
    cold2_link = links.get("cold2", "") if links.get("cold_date") == ymd else ""
    # 2026-11-05 降級修：天氣卡係主角，CCTV 卡出唔到（runner 被 i口岸封）
    # 唔好連坐成條推送都唔出。
    if not wx_link:
        print("[push] 連天氣卡 link 都冇（cctv=%r weather=%r），唔推——先跑兩隻卡腳本 --push"
              % (cctv_link, wx_link))
        return 1
    if not cctv_link:
        # 2026-11-05 Fung 拍板：CCTV 卡退役，淨推天氣卡係常態唔係警告
        print("[info] CCTV 卡已退役，今次只推天氣卡")

    copy_cctv = _read(os.path.join(OUT, "copy_cctv_%s.txt" % ymd))
    copy_wx = _read(os.path.join(OUT, "copy_weather_%s.txt" % ymd))

    # 2026-11-02 Fung：兩張卡嘅資料**合併**成一個標題＋一組標籤＋一份正文
    # （以前兩份文案各自帶標題／hashtag，同一則訊息會出現兩套）
    import morning_copy
    merged = morning_copy.build(ymd, OUT)
    title = merged["title"]
    subject = merged["subject"]
    text = merged["body"]
    if not copy_cctv or not copy_wx:
        print("[warn] 缺一份卡文案（cctv=%s weather=%s），合併文案照出"
              % (bool(copy_cctv), bool(copy_wx)))
    print("[copy] 標題：%s" % title)
    print("[copy] 標籤：%s" % " ".join(merged["tags"]))

    # 合併文案存檔：本機 07:10 交付嗰陣直接由 repo 攞呢份（唔好再用兩份舊文案）
    # 2026-11-09 修：存檔要喺插咗湯水段之後寫（見下面），否則 copy 漏湯水。
    cpy_merged = os.path.join(OUT, "copy_morning_%s.txt" % ymd)

    # HTML 版：兩張卡嵌圖，文案只出**一次**（合併版放在兩圖下面）
    # 2026-11-02 二修：Fung 見到「黑底黑字乜都睇唔到」→ 之前寫死深色字
    #   color:#1a1a1a，WxPusher App 深色模式就變隱形。改**底色＋字色成對**落：
    #   深色底 #161a20 ＋ 淺色字 #e9eef5；就算客戶端忽略我嘅 background，
    #   淺色字喺深色容器上都照讀到（反過來黑字就死）。
    # 2026-11-05：缺 CCTV 卡時淨嵌天氣卡，唔好出空 src 爛圖
    img_tags = ""
    if cctv_link:
        img_tags += ('<img src="%s" style="width:100%%;border-radius:10px;display:block;'
                     'margin:0 0 10px" alt="口岸实况">' % cctv_link)
    if wx_link:
        img_tags += ('<img src="%s" style="width:100%%;border-radius:10px;display:block;'
                     'margin:0 0 10px" alt="香港天气">' % wx_link)
    # 双11海報緊跟晨卡（接棍設計：支棍由卡①伸入卡②，兩張要相鄰）
    if singles_link:
        img_tags += ('<img src="%s" style="width:100%%;border-radius:10px;display:block;'
                     'margin:0 0 10px" alt="双11特备">' % singles_link)
    # 冷空氣報到卡兩張緊跟晨卡（① 降温预告 ② 保暖行动）
    for _c in cold1_link, cold2_link:
        if _c:
            img_tags += ('<img src="%s" style="width:100%%;border-radius:10px;display:block;'
                         'margin:0 0 10px" alt="冷空气报到">' % _c)
    if turn_link:
        img_tags += ('<img src="%s" style="width:100%%;border-radius:10px;display:block;'
                     'margin:0 0 10px" alt="天气转折">' % turn_link)
    if soup_link:
        img_tags += ('<img src="%s" style="width:100%%;border-radius:10px;display:block;'
                     'margin:0 0 10px" alt="今日汤水">' % soup_link)
    # 2026-11-09 Fung：湯水要喺推送入面睇得到份量＋做法（唔使開圖都讀到）；
    # 同日加「功效」一句——平價有營養就係湯水卡嘅賣點。
    soup_txt = ""
    if links.get("soup_name"):
        _fx = links.get("soup_effect") or ""
        soup_txt = ("【今日汤水】%s（%s · %s）\n功效：%s\n材料：%s\n做法：%s"
                    % (links.get("soup_name", ""),
                       links.get("soup_serves", ""),
                       links.get("soup_time", ""),
                       _fx,
                       links.get("soup_items", ""),
                       links.get("soup_steps", "")))
    turn_txt = ""
    if turn_link and links.get("turn_line"):
        turn_txt = "【天气转折】" + links["turn_line"]
    cold_txt = ""
    if cold1_link and links.get("cold_line"):
        cold_txt = "【冷空气报到】" + links["cold_line"]
    body = _with_soup(merged["body"], cold_txt)
    body = _with_soup(body, turn_txt)
    body = _with_soup(body, soup_txt)
    # 2026-12-06 Fung：WxPusher App 唔俾長按存圖 → 純文字版一定要附直鏈，
    # 撳落用 Safari/Chrome 開→長按存相簿。字數唔多，放正文後面。
    _links_txt = ""
    if wx_link:
        _links_txt += "【天氣卡直鏈（浏览器开→长按存图）】%s\n" % wx_link
    if cctv_link:
        _links_txt += "【口岸卡直鏈】%s\n" % cctv_link
    text = body + "\n" + _links_txt if _links_txt else body

    # 存檔（插好湯水段嘅版本）——遲過 body 計好先寫
    with open(cpy_merged, "w", encoding="utf-8") as fh:
        fh.write(body + "\n")
    print("[copy] 合併文案已存：%s" % cpy_merged)
    if soup_txt:
        subject = subject + "＋汤水"
    if turn_txt:
        subject = subject + "＋转折"
    if cold_txt:
        subject = subject + "＋降温"

    html = (
        '<div style="font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\','
        '\'Microsoft YaHei\',sans-serif;font-size:15px">'
        '%s'
        '<div style="background:#161a20;color:#e9eef5;padding:12px 14px;'
        'border-radius:10px;font-size:15px;line-height:1.75;white-space:pre-wrap">%s</div>'
        '</div>'
    ) % (img_tags, _esc(body))

    if not _wait_until_target(now_flag):
        return 0

    from wa_push import push
    rid, concl, logs = push(text, subject=subject, html=html)
    ok = "wxpusher → OK" in (logs or "") or concl == "success"
    print("[push] 一次過推兩卡＋兩文案：%s" % ("OK" if ok else "未確認"))
    if ok:
        with open(stamp, "w", encoding="utf-8") as fh:
            fh.write(datetime.now(HKT).strftime("%Y-%m-%d %H:%M:%S"))
        print("[push] 已記錄：%s" % stamp)
        # 訂閱者廣播（2026-11-11）：主交付 OK 先會行。內部有三道閘＋默認關閉
        # （WX_BROADCAST=1 且 WECOM_WEBHOOK 才發）——preview／失敗都推唔出去。
        try:
            from broadcast_sub import maybe_broadcast
            maybe_broadcast(links=links, ymd=ymd)
        except Exception as e:                                # noqa: BLE001
            print("[broadcast] 跳過（唔好拖垮主交付）：%s" % e)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
