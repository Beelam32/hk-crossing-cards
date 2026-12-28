# -*- coding: utf-8 -*-
"""event_guide_v2.py — 活动攻略卡大字号「左资料右地图」模板（2026-12-28 Fung 拍板）

Fung 反馈旧卡：「字太细、资讯量不够；封面列晒之后几张图会提及的资料，
之后每一页左资料右地图，活动资料、地铁出口、活动日期、几点完结先清晰。」

版面（1080×1440）：
  · 封面：目录页，列出后续每一页的活动名 + 日期 + 核心亮点
  · 内页：左栏 580px 大字号资料（活动名 30 / 日期·结束·出口 25 / 亮点 23）
          右栏 404px OSM 地图（自动缩放 + 序号钉）+ 图例（地点 + 出口）
  · 全部简体书面语，禁止粤语口语；卡面字号下限 20px，不再用 fit 压到 18px 以下。
"""
import math
import os

from PIL import Image, ImageDraw

from _brand import sign
from _map_proto import build_basemap, darken, gps2px
from sc_winterfest_card import (
    W, H, BG, PANEL, PANEL2, WHITE, MUTED, SOFT, LINE, f, fit, rounded,
)

HERE = os.path.dirname(os.path.abspath(__file__))
M = 40
CW = W - 2 * M
LEFT_W = 580
GAP = 18
RIGHT_X = M + LEFT_W + GAP
RIGHT_W = W - M - RIGHT_X

SEA = (94, 200, 250)
GOLD_C = (245, 196, 102)
CORAL = (245, 138, 124)
GREEN = (108, 212, 146)
PURPLE = (184, 158, 250)
AMBER = (246, 178, 78)
SERIES = "events"
NOW = "2026-12-28"

MAP_Y = 292
MAP_H = 600
LEGEND_Y = MAP_Y + MAP_H + 16
LEGEND_H = 1332 - LEGEND_Y


def wrap(d, text, sz, maxw, bold=False):
    """按像素宽度换行，并避免最后一行剩 1–2 个孤字。"""
    ft = f(sz, bold)
    out = []
    for para in text.split("\n"):
        lines, cur = [], ""
        for ch in para:
            if d.textlength(cur + ch, font=ft) <= maxw:
                cur += ch
            else:
                if cur:
                    lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
        while len(lines) >= 2 and len(lines[-1]) <= 2 and len(lines[-2]) > 4:
            lines[-1] = lines[-2][-1] + lines[-1]
            lines[-2] = lines[-2][:-1]
        out.extend(lines)
    return out


def _txt(d, x, y, text, sz, col, bold=False, maxw=None, lh=None):
    """写一行或多行文字，回传结束 y。"""
    ft = f(sz, bold)
    lh = lh or int(sz * 1.42)
    lines = wrap(d, text, sz, maxw, bold) if maxw else [text]
    for ln in lines:
        d.text((x, y), ln, font=ft, fill=col)
        y += lh
    return y


def _footer(d, pg, total, left):
    d.line([(M, 1342), (W - M, 1342)], fill=LINE, width=1)
    sg = sign(extra="出卡 " + NOW + " · " + str(pg) + "/" + str(total), series=SERIES)
    d.text((W - M, 1376), sg, font=f(16), fill=(148, 158, 176), anchor="rs")
    d.text((M, 1376), left, font=f(16), fill=(148, 158, 176))


def _header(d, kicker, title, sub, pg, total, accent):
    d.text((M, 28), kicker, font=f(23, True), fill=accent)
    d.text((W - M, 28), "%d / %d" % (pg, total), font=f(23, True),
           fill=(210, 218, 232), anchor="ra")
    ty = 66
    for ln in title.split("\n"):
        d.text((M, ty), ln, font=fit(d, ln, 52, CW, bold=True, floor=42),
               fill=GOLD_C)
        ty += 60
    if sub:
        _txt(d, M, ty + 2, sub, 24, WHITE, maxw=CW, lh=32)
    d.line([(M, 274), (W - M, 274)], fill=LINE, width=2)


def _pick_zoom(lats, lons, bw, bh, pad=0.28):
    if len(lats) <= 1:
        return 14                      # 单点固定中距，避免放到过近失去街区参照
    la0, la1 = min(lats), max(lats)
    lo0, lo1 = min(lons), max(lons)
    la_pad = (la1 - la0) * pad + 0.0005
    lo_pad = (lo1 - lo0) * pad + 0.0008
    la0 -= la_pad; la1 += la_pad
    lo0 -= lo_pad; lo1 += lo_pad
    for z in range(16, 11, -1):
        n = 2 ** z
        w = (lo1 - lo0) / 360.0 * n * 256
        # Web Mercator y 距离
        def my(la):
            r = math.radians(la)
            return (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n * 256
        h = abs(my(la0) - my(la1))
        if w <= bw and h <= bh:
            return z
    return 11


def _nudge(pts, min_d=48, max_iter=60):
    for _ in range(max_iter):
        moved = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                ax, ay = pts[i]; bx, by = pts[j]
                dx, dy = bx - ax, by - ay
                dist = math.hypot(dx, dy)
                if 0.01 < dist < min_d:
                    push = (min_d - dist) / 2
                    ux, uy = dx / dist, dy / dist
                    pts[i] = (ax - ux * push, ay - uy * push)
                    pts[j] = (bx + ux * push, by + uy * push)
                    moved = True
                elif dist <= 0.01:
                    pts[j] = (bx + 4, by - 4)
                    moved = True
        if not moved:
            break
    return pts


def _map_panel(points, accent):
    """points: [(label, lat, lon, exit)]；回传 (Image, [(px,py)])。"""
    lats = [p[1] for p in points]
    lons = [p[2] for p in points]
    z = _pick_zoom(lats, lons, RIGHT_W, MAP_H)
    clat, clon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    base, (otx, oty) = build_basemap(clat, clon, z, RIGHT_W, MAP_H)
    base = darken(base, 0.62, (12, 24, 42))
    d = ImageDraw.Draw(base)
    raw = [gps2px(la, lo, z, otx, oty, RIGHT_W, MAP_H) for _, la, lo, _ in points]
    pts = _nudge(raw, min_d=64)
    boxes = []

    def overlap(a, b):
        return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])

    for i, ((lbl, _, _, _), (x, y)) in enumerate(zip(points, pts), 1):
        x = max(30, min(RIGHT_W - 30, x))
        y = max(36, min(MAP_H - 36, y))
        r = 19
        d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3],
                  fill=(10, 18, 30), outline=accent, width=2)
        d.ellipse([x - r, y - r, x + r, y + r], fill=accent)
        d.text((x, y - 1), str(i), font=f(20, True), fill=(12, 22, 36), anchor="mm")
        short = lbl[:12]
        tw = d.textlength(short, font=f(18, True))
        bw, bh = tw + 12, 28
        # 标签四向候选，避开已画标签与边界
        cands = [
            (x - bw / 2, y + r + 6),
            (x - bw / 2, y - r - bh - 6),
            (x + r + 6, y - bh / 2),
            (x - r - bw - 6, y - bh / 2),
            (x - bw / 2, y + r + 38),
            (x - bw / 2, y - r - bh - 38),
        ]
        best = None
        for cx, cy in cands:
            bx0 = max(6, min(RIGHT_W - bw - 6, cx))
            by0 = max(48, min(MAP_H - bh - 6, cy))
            box = [bx0, by0, bx0 + bw, by0 + bh]
            hits = sum(1 for b in boxes if overlap(box, b))
            if hits == 0:
                best = box
                break
            if best is None or hits < best[0]:
                best = (hits, box)
        box = best[1] if isinstance(best, tuple) else best
        boxes.append(box)
        rounded(d, box, 6, (12, 20, 32))
        d.text((box[0] + 6, box[1] + 3), short, font=f(18, True), fill=WHITE)
    # 角标「地图仅示意位置」
    rounded(d, [10, 10, 168, 40], 6, (12, 20, 32))
    d.text((18, 16), "位置示意 · OSM", font=f(16), fill=(198, 212, 230))
    return base, pts


def _legend(d, points, accent):
    rounded(d, [RIGHT_X, LEGEND_Y, W - M, LEGEND_Y + LEGEND_H], 14, PANEL)
    d.rectangle([RIGHT_X, LEGEND_Y, RIGHT_X + 5, LEGEND_Y + LEGEND_H], fill=accent)
    d.text((RIGHT_X + 20, LEGEND_Y + 14), "地图点位与地铁出口",
           font=f(24, True), fill=accent)
    yy = LEGEND_Y + 56
    for i, (lbl, _, _, ext) in enumerate(points, 1):
        d.ellipse([RIGHT_X + 20, yy + 3, RIGHT_X + 52, yy + 35], fill=accent)
        d.text((RIGHT_X + 36, yy + 18), str(i), font=f(19, True),
               fill=(12, 22, 36), anchor="mm")
        y2 = _txt(d, RIGHT_X + 62, yy, lbl, 22, WHITE, bold=True,
                  maxw=RIGHT_W - 82, lh=28)
        _txt(d, RIGHT_X + 62, y2 + 2, ext, 20, GREEN, maxw=RIGHT_W - 82, lh=27)
        yy = y2 + 27 + 22
        if yy > LEGEND_Y + LEGEND_H - 30:
            break


def render_cover(kicker, title, subtitle, toc, total, accent, footer_left, credit=""):
    """toc: [(页码, 活动名, 日期/亮点)]，封面列晒后续每页资料。"""
    card = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    d.rectangle([0, 0, W, 12], fill=accent)
    d.text((M, 40), kicker, font=f(24, True), fill=accent)
    d.text((W - M, 40), "1 / %d" % total, font=f(24, True),
           fill=(210, 218, 232), anchor="ra")
    ty = 84
    for ln in title.split("\n"):
        d.text((M, ty), ln, font=fit(d, ln, 68, CW, bold=True, floor=52),
               fill=GOLD_C)
        ty += 74
    _txt(d, M, 240, subtitle, 27, WHITE, maxw=CW, lh=35)
    d.line([(M, 324), (W - M, 324)], fill=LINE, width=2)

    d.text((M, 340), "本组共 %d 页 · 后面每页看什么" % total,
           font=f(26, True), fill=SEA)
    row_top = 392
    avail = 1308 - row_top
    row_h = avail / max(1, len(toc))
    for i, (pg, name, detail) in enumerate(toc):
        y = row_top + i * row_h
        if i % 2 == 0:
            rounded(d, [M, y, W - M, y + row_h - 10], 12, PANEL)
        rounded(d, [M + 14, y + 14, M + 96, y + 66], 10, accent)
        d.text((M + 55, y + 40), "P%d" % pg, font=f(24, True),
               fill=(12, 22, 36), anchor="mm")
        _txt(d, M + 114, y + 10, name, 30, GOLD_C, bold=True,
             maxw=CW - 130, lh=36)
        _txt(d, M + 114, y + 50, detail, 23, SOFT, maxw=CW - 130, lh=30)
    if credit:
        d.text((M, 1320), credit, font=f(17), fill=MUTED)
    _footer(d, 1, total, footer_left)
    return card


def render_detail(kicker, title, sub, pg, total, accent, items, points,
                  footer_left, note=""):
    """items: [(序号, 活动名, 日期, 结束时间, 地铁出口, 亮点/票价)]
    每项至少五要素：活动、日期、几点完结、地铁出口、看点。
    """
    card = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)
    d.rectangle([0, 0, W, 12], fill=accent)
    _header(d, kicker, title, sub, pg, total, accent)

    # 左栏资料
    rounded(d, [M, MAP_Y, M + LEFT_W, 1332], 14, PANEL)
    n = max(1, len(items))
    slot = (1332 - MAP_Y - 10) / n
    for idx, item in enumerate(items):
        no, name, date_s, end_s, exit_s, desc = item
        y = MAP_Y + 16 + idx * slot
        # 序号 + 活动名
        rounded(d, [M + 16, y, M + 62, y + 42], 10, accent)
        d.text((M + 39, y + 21), str(no), font=f(22, True),
               fill=(12, 22, 36), anchor="mm")
        _txt(d, M + 74, y - 2, name, 30, GOLD_C, bold=True,
             maxw=LEFT_W - 92, lh=37)
        y += 46
        y = _txt(d, M + 18, y, "日期：" + date_s, 24, WHITE,
                 maxw=LEFT_W - 36, lh=32)
        y = _txt(d, M + 18, y + 4, "结束：" + end_s, 24, CORAL,
                 maxw=LEFT_W - 36, lh=32)
        y = _txt(d, M + 18, y + 4, "出口：" + exit_s, 24, GREEN,
                 maxw=LEFT_W - 36, lh=32)
        if desc:
            _txt(d, M + 18, y + 6, desc, 22, SOFT,
                 maxw=LEFT_W - 36, lh=30)
        if idx < n - 1:
            sep = MAP_Y + (idx + 1) * slot - 6
            d.line([(M + 18, sep), (M + LEFT_W - 18, sep)], fill=LINE, width=1)

    # 右栏地图 + 图例
    base, _ = _map_panel(points, accent)
    rounded(d, [RIGHT_X, MAP_Y, W - M, MAP_Y + MAP_H], 14, PANEL2)
    card.paste(base, (RIGHT_X + 4, MAP_Y + 4))
    d = ImageDraw.Draw(card)
    _legend(d, points, accent)

    _footer(d, pg, total, footer_left)
    return card
