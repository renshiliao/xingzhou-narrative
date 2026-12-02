# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""生成核心：星+轴 → 自叙事账 / 成长叙事 / 对己卡组（零神经：全部规则与查表）。

模板行与 src/wasm/xzntv_core.c 逐字对齐（parity 测试字节级 diff）。
红线：未达如实（未达节禁空）｜引星文原句禁转述｜一事件一指针｜时间机钟注入。
"""

import hashlib
import json
import re

from .timelayer import slot_of_text, term_of_text
from .loader import AxisError

GRIEF_KINDS = {"裂缝", "刺痛", "崩塌", "回归", "回正", "摇摆", "荣光", "坠落", "伤", "爆发"}
DECIDE_KINDS = {"决策", "复仇", "行动", "爆发", "回归", "摇摆", "回正", "转折"}
COUNTER_KINDS = {"混迹", "自大", "复仇"}
PHASE_BY_KIND = {
    "荣光": "高光", "伤": "跌落", "坠落": "跌落", "混迹": "壳期", "自大": "壳期",
    "冲突": "壳期", "义气": "壳期", "刺痛": "裂缝", "裂缝": "裂缝", "复仇": "转折",
    "行动": "转折", "爆发": "爆发", "崩塌": "碎裂", "摇摆": "回正前", "回归": "回正",
    "回正": "回正", "决策": "转折", "转折": "转折",
}
PHASE_ORDER = ["高光", "跌落", "壳期", "裂缝", "转折", "爆发", "碎裂", "回正前", "回正"]


def _validate_meta(now_iso, axis_name):
    for label, value in (("now", now_iso), ("name", axis_name)):
        if "\x00" in str(value):
            raise AxisError("E05", "%s 含 NUL 字符" % label)


class ValidationReport(str):
    """兼容旧字符串调用面的结构化校验回执。"""

    def __new__(cls, report, verdict):
        obj = str.__new__(cls, report)
        obj.report = report
        obj.verdict = verdict
        return obj

    def as_dict(self):
        return {"report": self.report, "verdict": self.verdict}


def _ids_str(ids, cap=8):
    if len(ids) <= cap:
        return "/".join(ids)
    return "/".join(ids[:cap]) + " 等%d行" % (len(ids) - cap)


def _quote(s, n=400):
    s = s if s else ""
    return s if len(s) <= n else s[:n] + "…"


# ---------------- 自叙事账（账模式）----------------

def gen_journal(events, now_iso, axis_name="axis.jsonl", star=None, axis_filename=None):
    """按时间标注分组，每组一篇自叙事账。返回 markdown 全文。"""
    _validate_meta(now_iso, axis_name)
    af = axis_filename or axis_name
    groups = {}
    order = []
    for ev in events:
        if ev.time_raw not in groups:
            groups[ev.time_raw] = []
            order.append(ev.time_raw)
        groups[ev.time_raw].append(ev)
    docs = []
    star_line = None
    if star and star.get("star"):
        e = star["star"][0]
        star_line = "> 星：%s：%s\n" % (e.get("layer", "星"), _quote(e["text"]))
    for tok in order:
        docs.append(_journal_one(tok, groups[tok], now_iso, af, star_line))
    return "\n".join(docs)


def _journal_one(daytoken, evs, now_iso, af, star_line):
    slot, slot_src = slot_of_text(daytoken)
    term, term_src, cand = term_of_text(daytoken)
    cand_s = ("；" + cand) if cand else ""
    out = []
    out.append("# 自叙事账 【%s %s·%s】（生成时刻=机钟注入：%s）\n" % (daytoken, slot, term, now_iso))
    out.append("> 双轨推导：%s → %s（%s）｜节气：%s（%s%s）\n" % (daytoken, slot, slot_src, term, term_src, cand_s))
    if star_line:
        out.append(star_line)
    out.append("> 轴源：%s（组内 %d 行）\n" % (af, len(evs)))

    out.append("\n**一、做了什么**\n")
    for i, ev in enumerate(evs, 1):
        out.append("%d. %s（%s·%s）——%s/%s，轴行 %s（file:%s#L%d）\n"
                   % (i, ev.event, ev.kind, ev.status, ev.cred or "无", ev.grade, ev.id, af, ev.line))

    out.append("\n**二、学了什么**\n")
    pick = None
    for ev in reversed(evs):
        if ev.note and ev.kind in GRIEF_KINDS:
            pick = ev
            break
    if pick is None:
        for ev in reversed(evs):
            if ev.note:
                pick = ev
                break
    if pick is None:
        out.append("- 〔未采到〕本组无备注可引（未达如实）\n")
    else:
        out.append("- %s（轴行 %s 备注原句）\n" % (pick.note, pick.id))

    out.append("\n**三、选了什么**\n")
    picks = [ev for ev in evs if ev.kind in DECIDE_KINDS][:3]
    if not picks:
        out.append("- 〔未采到〕本组无决策类事件\n")
    else:
        for ev in picks:
            out.append("- %s：%s——理由：%s\n" % (ev.id, ev.event, ev.note or "〔未采到〕"))
        last = picks[-1]
        counters = [ev for ev in evs if ev.kind in COUNTER_KINDS
                    and evs.index(ev) < evs.index(last)]
        if counters:
            c = counters[-1]
            out.append("- 弃了什么：%s·%s（轴行 %s）\n" % (c.kind, c.event, c.id))
        else:
            out.append("- 弃了什么：〔未采到〕轴上无弃项记录\n")

    n_lines, m_lines = _shortfall(evs)
    out.append("\n**四、未达（本节禁空）**\n")
    out.extend(n_lines)
    out.append("\n**五、明日改什么**\n")
    out.extend(m_lines)
    return "".join(out)


def _shortfall(evs):
    """未达节（禁空）+ 明日改什么。返回 (n_lines, m_lines)。"""
    n_lines, m_lines = [], []
    s1 = [ev.id for ev in evs if ev.status != "完成"]
    s2 = [ev.id for ev in evs if (not ev.cred) or ("无" in ev.cred)]
    s3 = [ev.id for ev in evs if ev.grade == "C"]
    s4 = [ev.id for ev in evs if not ev.note]
    seq = 0
    if s1:
        seq += 1
        n_lines.append("%d. 未完成：轴行 %s（状态≠完成）\n" % (seq, _ids_str(s1)))
        m_lines.append("%d. 销未完成：轴行 %s 跟进状态，完成才销账\n" % (seq, _ids_str(s1)))
    if s2:
        seq += 1
        n_lines.append("%d. 凭证缺失：轴行 %s（凭证出处=无/空）\n" % (seq, _ids_str(s2)))
        m_lines.append("%d. 补凭证锚：轴行 %s 补出处指针，补不上维持待验\n" % (seq, _ids_str(s2)))
    if s3:
        seq += 1
        n_lines.append("%d. 待验：轴行 %s（证据级 C，不升级来源档）\n" % (seq, _ids_str(s3)))
        m_lines.append("%d. 证据级 C 共 %d 行（%s）维持待验，新凭证到再评\n" % (seq, len(s3), _ids_str(s3)))
    if s4:
        seq += 1
        n_lines.append("%d. 旁白缺：轴行 %s（备注空缺）\n" % (seq, _ids_str(s4)))
        m_lines.append("%d. 补备注旁白：轴行 %s\n" % (seq, _ids_str(s4)))
    if not n_lines:
        n_lines.append("1. 未检出未达项：状态/凭证/证据级/备注四项校验全过（%d 行）——未达节禁空，此行为判定记录，留待复核。\n" % len(evs))
        m_lines.append("1. 复核判定记录：抽 3 行重验凭证锚（机械可复跑）\n")
    return n_lines, m_lines


# ---------------- 成长叙事（传模式）----------------

def gen_bio(events, star, linemap, now_iso, axis_name="axis.jsonl", nature=""):
    _validate_meta(now_iso, axis_name)
    af = axis_name
    out = []
    out.append("# %s·成长叙事（星轴合读·自叙事定锚）\n" % star.get("name", "无名"))
    out.append("> 生成时刻=机钟注入：%s｜轴源：%s（%d 行）\n" % (now_iso, af, len(events)))
    if nature:
        out.append("> 样本性质：%s\n" % nature)

    out.append("\n## 一、星（方向·引文不转述）\n")
    for e in star["star"]:
        ln = linemap.get(e["id"], 0)
        out.append("- %s：「%s」（%s，file:star.json#L%d）\n" % (e.get("layer", "星"), _quote(e["text"]), e["id"], ln))

    out.append("\n## 二、来路（轴·成长叙事）\n")
    runs = []
    for ev in events:
        ph = PHASE_BY_KIND.get(ev.kind, "未分类")
        if runs and runs[-1][0] == ph:
            runs[-1][1].append(ev)
        else:
            runs.append((ph, [ev]))
    for ph, evs in runs:
        out.append("### %s（%s–%s）\n" % (ph, evs[0].id, evs[-1].id))
        for ev in evs:
            out.append("- 【%s·%s】%s（%s·%s）\n" % (ev.id, ev.time_raw, ev.event, ev.kind, ev.status))
            if ev.note:
                out.append("  旁白：「%s」\n" % ev.note)
            out.append("  凭证：%s/%s｜轴行 %s（file:%s#L%d）\n" % (ev.cred or "无", ev.grade, ev.id, af, ev.line))

    out.append("\n## 三、星轴合读\n")
    for e in star["star"]:
        kws = e.get("keywords", [])
        hits = [ev.id for ev in events if any(k in ev.event or k in ev.note for k in kws)]
        out.append("- %s（%s）：关键词命中 %d/%d 行（%s）\n"
                   % (e.get("layer", "星"), e["id"], len(hits), len(events), _ids_str(hits) if hits else "无"))
    seq = "→".join(_phase_seq(events))
    out.append("- 弧线：%s\n" % seq)
    last_phase = PHASE_BY_KIND.get(events[-1].kind, "未分类") if events else "未分类"
    core = None
    for e in star["star"]:
        if e.get("layer") == "坚定层":
            core = e
            break
    if core is None:
        core = star["star"][-1]
    if last_phase in ("回正", "高光"):
        out.append("- 收束判定：收在「%s」——与坚定层同向（引文：「%s」）\n" % (last_phase, _quote(core["text"])))
    else:
        out.append("- 收束判定：收在「%s」——与坚定层未合，未达如实（引文：「%s」）\n" % (last_phase, _quote(core["text"])))

    n_lines, m_lines = _shortfall(events)
    out.append("\n## 四、未达与待验（本节禁空）\n")
    out.extend(n_lines)
    return "".join(out)


def _phase_seq(events):
    seq = []
    for ev in events:
        ph = PHASE_BY_KIND.get(ev.kind, "未分类")
        if not seq or seq[-1] != ph:
            seq.append(ph)
    return seq or ["未采到"]


# ---------------- 对己卡组（信卡 schema v1.0.0）----------------

GRADE_MAP = {"A": ("亲验", 0.8), "B": ("转述", 0.55), "C": ("待验", 0.3)}
HALF_LIFE = {"属性": 365, "置信度": 90, "来源": 180, "凭证": 180, "时间": 180}


def _tag(idx, key, value, anchor, grade, now_iso, dim="属性"):
    src, conf = GRADE_MAP.get(grade, ("待验", 0.3))
    return {
        "tag_id": "t%d" % idx,
        "维度": dim,
        "key": key,
        "值": _quote(value, 400),
        "验证": {"过规则": True, "凭证锚": anchor, "置信度": conf, "来源档": src,
                 "证据数": 1, "反例数": 0, "强制重写": False},
        "时间": {"created_at": now_iso, "last_evidence_at": now_iso,
                 "half_life_days": HALF_LIFE.get(dim, 180)},
    }


def _card(dim_name, name, tags, now_iso):
    scope = "%s（对己·自叙事样本）" % dim_name
    base = "对己卡组|%s|%s" % (name, scope)
    cid = "xc-" + hashlib.sha256(base.encode("utf-8")).hexdigest()[:12]
    chash = "h-" + hashlib.sha256(json.dumps(tags, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    return {
        "card_schema_version": "1.0.0",
        "xinka_compat": "0.3",
        "card_id": cid,
        "card_type": "对己卡组",
        "目标": {"kind": "实体", "name": name, "scope": scope},
        "标签集": tags,
        "账": {"revision": 1, "content_hash": chash, "created_at": now_iso,
               "updated_at": now_iso, "usage_count": 0, "last_usage": None, "tier": "demo"},
    }


def gen_cards(events, star, linemap, now_iso, axis_name="axis.jsonl"):
    """对己卡组（九类中轴/星上有据的维度；无据维度如实缺）。"""
    _validate_meta(now_iso, axis_name)
    af = axis_name
    name = star.get("name", "我")
    cards = []

    # 北极星卡
    tags = []
    for i, e in enumerate(star["star"], 1):
        ln = linemap.get(e["id"], 0)
        tags.append(_tag(i, e.get("layer", "星"), e["text"], "file:star.json#L%d" % ln, "A", now_iso))
    cards.append(_card("北极星卡", name, tags, now_iso))

    # 自我介绍卡：收束事件
    pick = None
    for ev in reversed(events):
        if ev.kind in ("回正", "荣光"):
            pick = ev
            break
    if pick is None and events:
        pick = events[-1]
    if pick:
        cards.append(_card("自我介绍卡", name, [
            _tag(1, "自我命名锚", "%s：%s" % (pick.kind, pick.event), "file:%s#L%d" % (af, pick.line), pick.grade, now_iso)], now_iso))

    # 做事风格卡
    acts = [ev for ev in events if ev.kind in ("行动", "爆发", "冲突", "复仇")][:3]
    if acts:
        cards.append(_card("做事风格卡", name, [
            _tag(i, "做事行迹", "%s：%s" % (ev.kind, ev.event), "file:%s#L%d" % (af, ev.line), ev.grade, now_iso)
            for i, ev in enumerate(acts, 1)], now_iso))

    # 说话风格卡：口癖
    kp = star.get("口癖", [])
    if kp:
        tags = []
        for i, q in enumerate(kp, 1):
            ln = linemap.get("txt:" + q, 0)
            tags.append(_tag(i, "口癖", q, "file:star.json#L%d" % ln, "A", now_iso))
        cards.append(_card("说话风格卡", name, tags, now_iso))

    # 做事底线卡
    dix = star.get("底线", [])
    if dix:
        tags = []
        for i, q in enumerate(dix, 1):
            ln = linemap.get("txt:" + q, 0)
            tags.append(_tag(i, "底线", q, "file:star.json#L%d" % ln, "A", now_iso))
        cards.append(_card("做事底线卡", name, tags, now_iso))

    # 能力卡：荣光事件
    wins = [ev for ev in events if ev.kind == "荣光"][:3]
    if wins:
        cards.append(_card("能力卡", name, [
            _tag(i, "实绩", ev.event, "file:%s#L%d" % (af, ev.line), ev.grade, now_iso)
            for i, ev in enumerate(wins, 1)], now_iso))

    # 关系卡
    rels = star.get("关系", [])
    if rels:
        tags = []
        for i, r in enumerate(rels, 1):
            rn = r.get("name", "")
            hits = [ev.id for ev in events if rn and (rn in ev.event or rn in ev.note)]
            tags.append(_tag(i, "关系", "%s：%s｜轴上踪迹 %d 行（%s）" % (rn, r.get("role", ""), len(hits), _ids_str(hits) if hits else "无"),
                             "file:star.json#L%d" % linemap.get("txt:" + rn, 0), "B", now_iso))
        cards.append(_card("关系卡", name, tags, now_iso))

    return cards


# ---------------- 校验 / 星检 ----------------

def validate(events, axis_name="axis"):
    a = sum(1 for ev in events if ev.grade == "A")
    b = sum(1 for ev in events if ev.grade == "B")
    c = sum(1 for ev in events if ev.grade == "C")
    miss = [ev.id for ev in events if (not ev.cred) or ("无" in ev.cred)]
    nonote = [ev.id for ev in events if not ev.note]
    slot_miss = sum(1 for ev in events if slot_of_text(ev.time_raw)[0] == "未采到")
    term_miss = sum(1 for ev in events if term_of_text(ev.time_raw)[0] == "未采到")
    st = []
    st.append("轴件校验报告：%s｜%d 行\n" % (axis_name, len(events)))
    st.append("- T号唯一：%d/%d\n" % (len(set(ev.id for ev in events)), len(events)))
    st.append("- 证据级分布：A=%d B=%d C=%d\n" % (a, b, c))
    st.append("- 凭证缺失：%d 行（%s）\n" % (len(miss), _ids_str(miss) if miss else "无"))
    st.append("- 备注空缺：%d 行（%s）\n" % (len(nonote), _ids_str(nonote) if nonote else "无"))
    st.append("- 双轨可推导：时段未采到 %d 行｜节气未采到 %d 行\n" % (slot_miss, term_miss))
    verdict = "WARN" if (miss or nonote) else "PASS"
    st.append("结论：WARN（未达项见上）\n" if verdict == "WARN" else "结论：PASS\n")
    return ValidationReport("".join(st), verdict)


def star_check(action, star):
    """星检：规则逐条匹配，理由栏引星文原句，禁转述星意。"""
    hits = []
    for e in star.get("底线", []):
        kws = [k for k in re.split(r"[，、,\s]+", e) if len(k) >= 2]
        if any(k in action for k in kws):
            hits.append(e)
    for e in star["star"]:
        for k in e.get("keywords", []):
            if k in action:
                hits.append(e["text"])
                break
    if hits:
        return "不过｜理由（星文原句）：%s｜触发条目 %d\n" % ("；".join("「%s」" % _quote(h) for h in hits), len(hits))
    return "过｜理由：动作未命中底线关键词，且不与星文冲突（触发条目 0）\n"
