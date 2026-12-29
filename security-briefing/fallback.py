# -*- coding: utf-8 -*-
"""security-fallback.py — 每日資安新聞「官方警報備援」產生器

用途：當人工智能排程未能執行時，直接由政府電腦保安事故協調中心
（GovCERT）官方警報頁抓取最新消息，產生只含「每日資安新聞」的 JSON。

只使用 Python 標準庫，無需額外套件或密鑰。
用法：python security-fallback.py [輸出路徑]
"""
import datetime as dt
import html
import json
import re
import sys
import urllib.request

GOVCERT_URL = "https://www.govcert.gov.hk/tc/alerts.php"
GOVCERT_BASE = "https://www.govcert.gov.hk/tc/"
HKT = dt.timezone(dt.timedelta(hours=8))

# 與目標環境基準相關的關鍵字（只用於判斷是否涉及本機軟體）
BASELINE = (
    "windows", "microsoft", "office", "teams", "chrome", "edge",
    "webview2", "kaspersky", "acrobat", "adobe", "pdfgear",
    ".net", "copilot", "remote desktop",
)


def fetch_govcert():
    req = urllib.request.Request(GOVCERT_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        page = resp.read().decode("utf-8", "replace")
    pattern = re.compile(
        r'<div class="view-row">\s*<div class="view-col-1">\s*'
        r'<span[^>]*>\s*(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日.*?</span>\s*'
        r'<a href="(alerts_detail\.php\?id=\d+)">(.*?)</a>',
        re.S,
    )
    items = []
    for m in pattern.finditer(page):
        y, mo, d, link, title = m.groups()
        title = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
        items.append({
            "date": "%s-%02d-%02d" % (y, int(mo), int(d)),
            "title": title,
            "source": GOVCERT_BASE + link,
        })
    if not items:
        raise RuntimeError("GovCERT 警報頁沒有解析到任何項目，請檢查頁面結構")
    return items


def relevance(title):
    low = title.lower()
    return any(k in low for k in BASELINE)


def build():
    items = fetch_govcert()[:5]
    today = dt.datetime.now(HKT).strftime("%Y-%m-%d")

    news = []
    for x in items:
        rel = relevance(x["title"])
        news.append({
            "title": x["title"],
            "what": (
                "政府電腦保安事故協調中心於 %s 發布這則警報：「%s」。"
                % (x["date"], x["title"])
            ),
            "why": (
                "這則警報涉及本機使用的軟體，請留意官方更新安排；如公司統一管理更新，交給資訊部門處理即可。"
                if rel else
                "這則警報主要針對伺服器、網路設備或特定廠商產品，與一般辦公環境沒有直接重疊，知悉即可，無須恐慌。"
            ),
            "source": x["source"],
        })

    return {"date": today, "news": news}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "security-briefing/daily-threat-data.json"
    data = build()
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("fallback written:", out, data["date"], "news:", len(data["news"]))


if __name__ == "__main__":
    main()
