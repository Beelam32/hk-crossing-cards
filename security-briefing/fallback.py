# -*- coding: utf-8 -*-
"""security-fallback.py — 每日資安簡報「官方警報備援」產生器

用途：當 WorkBuddy 人工智能排程未能執行時，直接由政府電腦保安事故協調中心
（GovCERT）官方警報頁抓取最新警示，產生與桌面簡報相容的 JSON，避免出現「資料過期」。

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

# 與目標環境基準相關的關鍵字
BASELINE = (
    "windows", "microsoft", "office", "teams", "chrome", "edge",
    "webview2", "kaspersky", "acrobat", "adobe", "pdfgear",
    ".net", "copilot", "remote desktop",
)

FIXES = [
    {
        "title": "如何手動檢查並安裝 Windows 更新",
        "steps": [
            "按 Windows 鍵 → 輸入「檢查更新」→ 按 Enter。",
            "若顯示「您已是最新狀態」，代表系統更新正常；若有可用更新，按「立即安裝」。",
            "安裝需要重新啟動的更新前，先儲存正在處理的文件，再按「立即重新啟動」。",
            "若出現「由貴機構管理更新」，記下畫面上的完整訊息並交給資訊部門，不要自行更改系統設定。",
        ],
    },
    {
        "title": "如何檢查 Google Chrome 與 Microsoft Edge 是否為最新版本",
        "steps": [
            "開啟 Google Chrome → 按右上角三個點 →「說明」→「關於 Google Chrome」，等待自動檢查完成；若出現「重新啟動以更新」，按一下該按鈕。",
            "開啟 Microsoft Edge → 按右上角三個點 →「說明與意見回饋」→「關於 Microsoft Edge」，等待檢查完成並按提示重新啟動。",
            "重新啟動後重複同一路徑，確認畫面顯示「已是最新版本」。",
            "若按鈕顯示由機構管理，請把畫面訊息交給資訊部門，不要自行下載安裝檔。",
        ],
    },
    {
        "title": "如何確認防毒軟體與防火牆仍正常運作",
        "steps": [
            "按 Windows 鍵 → 輸入「Windows 安全性」→ 按 Enter。",
            "按一下「病毒與威脅防護」，確認即時保護顯示「已開啟」，並按「快速掃描」檢查一次。",
            "按一下「防火牆與網路保護」，確認網域、私人與公用網路均顯示「已開啟」。",
            "若公司使用 Kaspersky，開啟桌面右下角的 Kaspersky 圖示，確認狀態顯示受保護；有異常即通知資訊部門。",
        ],
    },
    {
        "title": "如何核實可疑的電子郵件連結與附件",
        "steps": [
            "收到要求「立即驗證帳號」「更新的安裝檔案」或「簽署文件」的郵件時，先不要點擊連結或開啟附件。",
            "自行在瀏覽器輸入官方網址，或打開已安裝的官方應用程式查看有無正式通知。",
            "若訊息要求輸入密碼、一次性驗證碼或安裝陌生程式，直接刪除並向資訊部門通報。",
            "若已不慎輸入資料，立即更改密碼、啟用兩步驟驗證，並通知資訊部門。",
        ],
    },
]

HEALTH = [
    {"name": "Windows 更新", "value": "見桌面簡報", "status": "ok"},
    {"name": "異常重新啟動／藍屏", "value": "見桌面簡報", "status": "ok"},
    {"name": "新增軟體", "value": "見桌面簡報", "status": "ok"},
    {"name": "敏感連線埠", "value": "見桌面簡報", "status": "ok"},
    {"name": "啟動程式", "value": "見桌面簡報", "status": "ok"},
    {"name": "排程工作", "value": "見桌面簡報", "status": "ok"},
]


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
    relevant = sum(1 for x in items if relevance(x["title"]))

    news = []
    for x in items[:4]:
        rel = relevance(x["title"])
        news.append({
            "title": x["title"],
            "what": (
                "政府電腦保安事故協調中心於 %s 發布這則警報：「%s」。"
                "今日為官方警報備援模式，只擷取官方標題與原始連結，尚未經人工智能轉譯為完整白話說明。"
                % (x["date"], x["title"])
            ),
            "why": (
                "這則警報涉及本機使用的軟體，請按下方操作指引先確認更新，並留意稍後的人工智能完整版。"
                if rel else
                "這則警報主要針對伺服器、網路設備或特定廠商產品，與本機一般辦公環境沒有直接重疊，無須恐慌，亦無須自行安裝任何東西；如公司使用相關產品，把連結轉交資訊部門即可。"
            ),
            "source": x["source"],
        })

    if relevant:
        verdict = "warn"
        detail = (
            "備援模式：今日由政府電腦保安事故協調中心官方警報頁自動抓取，最新 %d 則中有 %d 則涉及本機軟體；"
            "尚未經人工智能白話轉譯，請先按下方指引確認更新，稍後完整版會自動覆蓋。"
            % (len(items), relevant)
        )
    else:
        verdict = "ok"
        detail = (
            "備援模式：今日由政府電腦保安事故協調中心官方警報頁自動抓取，最新警示與本機環境沒有直接重疊，無須恐慌；"
            "尚未經人工智能白話轉譯，稍後完整版會自動覆蓋。"
        )

    return {
        "date": today,
        "verdict": verdict,
        "verdict_detail": detail,
        "urgent": [],
        "news": news,
        "incidents": [],
        "issues": [],
        "fixes": FIXES,
        "health": HEALTH,
    }


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "security-briefing/daily-threat-data.json"
    data = build()
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("fallback written:", out, data["date"], data["verdict"], "news:", len(data["news"]))


if __name__ == "__main__":
    main()
