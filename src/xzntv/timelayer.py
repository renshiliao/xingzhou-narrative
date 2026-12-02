# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""时间认知层：一日八段词表 + 二十四节气表（2026 实况口径）——机械查表，禁猜。

- 八段：机钟时刻查表（无缺口无重叠，24h 全覆盖）；叙事时间词另走映射表并标注映射来源。
- 节气：日期查 data/solar_terms.json（逐字出源的 2026 实况表）；查不出写「未采到」，
  候选只列不采——禁编雅称。
"""

import json
import os
import re

# 一日八段（自家作息口径，非国标；段名与时刻绑定一次定死）
SEGMENTS = [
    ("凌晨", 0, 300),      # 00:00-05:00
    ("早晨", 300, 480),    # 05:00-08:00
    ("上午", 480, 660),    # 08:00-11:00
    ("中午", 660, 780),    # 11:00-13:00
    ("下午", 780, 1020),   # 13:00-17:00
    ("傍晚", 1020, 1140),  # 17:00-19:00
    ("夜晚", 1140, 1380),  # 19:00-23:00
    ("深夜", 1380, 1440),  # 23:00-00:00
]

# 叙事时间词 → 段名（长词优先匹配；用于故事时间轴，输出标注"叙事时间词映射"）
NARRATIVE_SLOT_WORDS = [
    ("凌晨", "凌晨"), ("天亮", "早晨"), ("清早", "早晨"), ("早晨", "早晨"), ("早上", "早晨"),
    ("上午", "上午"), ("中午", "中午"), ("晌午", "中午"), ("午后", "下午"), ("下午", "下午"),
    ("傍晚", "傍晚"), ("黄昏", "傍晚"), ("入夜", "夜晚"), ("夜晚", "夜晚"), ("晚上", "夜晚"),
    ("深夜", "深夜"), ("午夜", "深夜"), ("夜", "夜晚"),
]

_TERM_CACHE = {}


def _load_terms(path=None):
    global _TERM_CACHE
    if path is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))), "data", "solar_terms.json")
    key = os.path.abspath(os.path.normpath(path))
    if key in _TERM_CACHE:
        return _TERM_CACHE[key]
    with open(path, "r", encoding="utf-8") as f:
        _TERM_CACHE[key] = json.load(f)
    return _TERM_CACHE[key]


def slot_of_clock(hour, minute):
    """机钟时刻查八段表。hour: 0-23, minute: 0-59。"""
    m = hour * 60 + minute
    for name, lo, hi in SEGMENTS:
        if lo <= m < hi:
            return name, "机钟时刻查表"
    return "未采到", "查不出"


def slot_of_text(time_raw):
    """任意时间标注 → (段名, 推导来源)。优先机钟时刻，其次叙事时间词映射，查不出=未采到。"""
    t = (time_raw or "").strip()
    m = re.search(r"(\d{1,2}):(\d{2})", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if 0 <= h <= 23 and 0 <= mi <= 59:
            name, src = slot_of_clock(h, mi)
            return name, src
    for word, seg in NARRATIVE_SLOT_WORDS:
        if word in t:
            return seg, "叙事时间词映射:" + word
    return "未采到", "查不出"


def _md_to_ord(md):
    return md[0] * 100 + md[1]


def term_of_text(time_raw):
    """任意时间标注 → (节气名, 推导来源, 候选注记)。

    - 有月日（MM-DD / X月Y日 / YYYY-MM-DD）→ 查 2026 实况表；
    - 年份闸（2026-12-02 修件三批·N-02）：显式年份必须在表采样域（2026 实况）内才可采，
      任何其他年份一律「未采到」、候选只列不采——禁拿 2026 表套他年（「查不出就写未采到、禁编」
      的实现边界；双核同修：src/wasm/xzntv_core.c term_of_text 同刀）；
    - 落在仅有 2025 行的气（大雪/冬至）→ 未采到，候选照列不采；
    - 仅月份（如「四月」）→ 月内多气歧义 → 未采到 + 候选；
    - 其余 → 未采到。
    """
    t = (time_raw or "").strip()
    terms = _load_terms()
    md = None
    year = None
    # 数字形：(?<!\d)(?:(\d{3,4})-)?(\d{1,2})-(\d{1,2})(?!\d)——年份 3-4 位可显可隐
    m = re.search(r"(?<!\d)(?:(\d{3,4})-)?(\d{1,2})-(\d{1,2})(?!\d)", t)
    if m:
        year = int(m.group(1)) if m.group(1) else None
        md = (int(m.group(2)), int(m.group(3)))
    else:
        m = re.search(r"(?<!\d)(?:(\d{3,4})年)?(\d{1,2})月(\d{1,2})日?", t)
        if m:
            year = int(m.group(1)) if m.group(1) else None
            md = (int(m.group(2)), int(m.group(3)))
    if md is not None:
        mo, dy = md
        if not (1 <= mo <= 12 and 1 <= dy <= 31):
            return "未采到", "查不出", ""
        v = mo * 100 + dy
        for e in terms["terms"]:
            lo = e["start"][0] * 100 + e["start"][1]
            hi = e["end"][0] * 100 + e["end"][1]
            in_span = (lo <= v <= hi) if lo <= hi else (v >= lo or v <= hi)
            if in_span:
                if year is not None and year != 2026:
                    return "未采到", "查不出", \
                        "候选:%s(%d年超出采样范围(表仅2026实况)，不采)" % (e["name"], year)
                if e.get("coverage") == "2026":
                    return e["name"], "日期查节气表(2026实况)", ""
                else:
                    cand = "%s(仅有%s行，不采)" % (e["name"], e.get("coverage", "?"))
                    return "未采到", "查不出", "候选:" + cand
        return "未采到", "查不出", ""
    # 仅月份 → 歧义候选
    m = re.search(r"(\d{1,2})月", t)
    if m:
        mo = int(m.group(1))
        if 1 <= mo <= 12:
            cands = []
            for e in terms["terms"]:
                s, en = e["start"], e["end"]
                if s[0] == mo or en[0] == mo:
                    cands.append(e["name"])
            if len(cands) > 1:
                return "未采到", "查不出", "候选:" + "|".join(cands) + "(月内多气，不采)"
            if len(cands) == 1:
                return "未采到", "查不出", "候选:" + cands[0] + "(月内区间未定，不采)"
    return "未采到", "查不出", ""
