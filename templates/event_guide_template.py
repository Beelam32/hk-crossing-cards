# -*- coding: utf-8 -*-
"""event_guide_template.py — 活动攻略卡「通用模具」（2026-12-28 Fung 拍板固化）

以后所有「活动线／节日线／地区活动攻略」卡一律套呢个模具，唔使重新设计版式。

== 版式铁律（event_guide_v2.py，唔好改细字号）==
  · 1080×1440；封面 P1 = 目录页，列晒 P2..PN 每页活动＋日期＋核心亮点
  · 内页 = 左栏 580px 大字号资料＋右栏 404px OSM 地图（序号钉＋出口图例）
  · 每项必有五要素：活动名 / 活动日期 / 几点完结 / 地铁出口 / 看点或票价
  · 标题 52–68px、活动名 30px、日期·结束·出口 24px、说明 22px（下限 20px）
  · 简体书面语，禁粤语口语；地图标签四向避让；换行避 1–2 字孤字
  · 一页多活动：顶部只有一个总标题，左栏 ①②③ 分项，右栏地图对应序号钉，
    唔需要每个活动一个封面

== 用法 ==
  1. 复制下方 DEMO_SPEC，改成自己嘅活动资料（每页 items 同 points 一一对应）
  2. 调用 build_from_spec(spec, out_prefix="output/my_event") → 自动出 P1..PN
  3. 再调用 post_package.send_post_package(...) 一封 email 整合寄出

== 现有实例 ==
  · event_dec_lastweek_card.py（圣诞收尾 7 图）
  · event_jan_card.py（1 月大件事 6 图）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from event_guide_v2 import (  # noqa: E402
    AMBER, CORAL, GOLD_C, GREEN, PURPLE, SEA,
    render_cover, render_detail,
)

ACCENTS = {
    "sea": SEA, "gold": GOLD_C, "coral": CORAL,
    "green": GREEN, "purple": PURPLE, "amber": AMBER,
}

# 字段说明（写新 spec 照抄呢个结构）：
#   slug        : 英文短名，用于输出档名前缀
#   kicker      : 封面顶部小标，例 "活动线 · 2026.12.28–2027.01.04"
#   title       : 封面大标题，\n 换行
#   subtitle    : 封面副标题
#   footer_left : 页脚左侧来源／备注
#   pages       : 内页列表，每页 dict：
#       kicker  : 页眉小标，例 "P2 · 12-30 / 1-01 · 全港首次"
#       title   : 当页主题大标题（一页多活动只写一个总标题）
#       sub     : 当页副标题
#       accent  : 强调色名（sea/gold/coral/green/purple/amber）
#       toc_name / toc_detail : 可选，封面目录用短名／亮点；缺省自动取标题与首项资料
#       items   : [(序号, 活动名, 日期, 几点完结, 地铁出口, 看点/票价), ...]
#       points  : [(地图短标签, lat, lon, 地铁出口), ...]  与 items 序号对应
DEMO_SPEC = {
    "slug": "template_demo",
    "kicker": "活动线 · 示例档期",
    "title": "活动攻略\n目录封面",
    "subtitle": "封面列出全部看点 · 后面每页左资料右地图，日期、结束时间、地铁出口一目了然",
    "footer_left": "资料来源：主办方官网／旅发局 · 地图 OSM 示意",
    "pages": [
        {
            "kicker": "P2 · 示例日期 · 示例活动",
            "title": "示例活动一\n＋示例活动二",
            "sub": "填地点、票价与交通，简体书面语",
            "accent": "sea",
            "items": [
                (1, "示例活动一", "12-30 20:00–21:00", "约 21:15 结束",
                 "港铁红磡站 D 出口步行约 8 分钟", "免费观赏，提前到场占位"),
                (2, "示例活动二", "至 1-04 11:00–21:00", "21:00 收场",
                 "铜锣湾站 E 出口步行约 3 分钟", "门票 10 元，19:00 后免费"),
            ],
            "points": [
                ("红磡新海滨", 22.29880, 114.18000, "红磡站 D 出口"),
                ("维多利亚公园", 22.28170, 114.19100, "铜锣湾站 E 出口"),
            ],
        },
    ],
}


def _accent(name):
    if isinstance(name, (tuple, list)):
        return tuple(name)
    return ACCENTS.get(name, SEA)


def validate_spec(spec):
    """检查 spec 必填项与五要素，缺漏直接抛 ValueError，避免出残卡。"""
    for key in ("slug", "title", "pages"):
        if not spec.get(key):
            raise ValueError("spec 缺必填字段：%s" % key)
    pages = spec["pages"]
    if not pages:
        raise ValueError("spec 没有内页")
    for i, pg in enumerate(pages, 2):
        for key in ("title", "items", "points"):
            if not pg.get(key):
                raise ValueError("P%d 缺字段：%s" % (i, key))
        if len(pg["items"]) != len(pg["points"]):
            raise ValueError("P%d items(%d) 与 points(%d) 数量不一致"
                             % (i, len(pg["items"]), len(pg["points"])))
        for j, item in enumerate(pg["items"], 1):
            if len(item) != 6:
                raise ValueError("P%d 第 %d 项须为 6 元组：序号/活动名/日期/结束/出口/看点" % (i, j))
            no, name, date_s, end_s, exit_s, desc = item
            if no != j or not (name and date_s and end_s and exit_s):
                raise ValueError("P%d 第 %d 项序号或五要素不完整" % (i, j))
        for lbl, la, lo, ext in pg["points"]:
            if not (-90 < la < 90 and -180 < lo < 180):
                raise ValueError("P%d 坐标超出范围：%s" % (i, lbl))
    return True


def build_from_spec(spec, out_prefix="output/event_guide", validate=True):
    """按 spec 一次生成封面＋全部内页，回传输出档名列表。"""
    if validate:
        validate_spec(spec)
    pages = spec["pages"]
    total = len(pages) + 1
    accent0 = _accent(spec.get("accent") or pages[0].get("accent"))
    footer_left = spec.get("footer_left", "")
    credit = spec.get("credit", "")

    # 目录封面：每页活动名＋日期／核心亮点
    toc = []
    for i, pg in enumerate(pages, 2):
        first = pg["items"][0]
        name = pg.get("toc_name") or pg["title"].replace("\n", "＋")
        detail = pg.get("toc_detail") or ("%s · %s" % (first[2], first[5] or pg.get("sub", "")))
        toc.append((i, name, detail))
    cover = render_cover(
        kicker=spec.get("kicker", ""),
        title=spec["title"],
        subtitle=spec.get("subtitle", ""),
        toc=toc,
        total=total,
        accent=accent0,
        footer_left=footer_left,
        credit=credit,
    )
    paths = ["%s_1.png" % out_prefix]
    cover.save(paths[0])

    for i, pg in enumerate(pages, 2):
        card = render_detail(
            kicker=pg.get("kicker", ""),
            title=pg["title"],
            sub=pg.get("sub", ""),
            pg=i,
            total=total,
            accent=_accent(pg.get("accent")),
            items=pg["items"],
            points=pg["points"],
            footer_left=footer_left,
            note=pg.get("note", ""),
        )
        p = "%s_%d.png" % (out_prefix, i)
        card.save(p)
        paths.append(p)
    print("[TEMPLATE] 已出 %d 张：%s_1..%d.png" % (len(paths), out_prefix, total))
    return paths


if __name__ == "__main__":
    # 自检：跑一遍示例 spec，唔会覆盖任何正式卡
    files = build_from_spec(DEMO_SPEC, out_prefix="output/_template_demo")
    from PIL import Image
    for p in files:
        print(" ", p, Image.open(p).size)
