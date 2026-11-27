# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""装载器：星件（JSON）+ 轴件（JSONL 推荐 / CSV 兼容）→ 事件表。

错误码（stderr 输出，exit 2，不抛裸 traceback）：
  E01 空文件      E02 缺列/字段缺失    E03 证据级非法（须 A|B|C）
  E04 非 UTF-8    E05 行解析失败        E06 状态词缺失
  E07 重复 T 号   E08 星件非法          E09 文件不可读
"""

import json
import re

STATUS_VOCAB = {"完成", "进行中", "未达", "悬停", "作废", "更正"}
GRADE_VOCAB = {"A", "B", "C"}
MAX_FIELD = 4000          # 单字段长度上限（恶意输入容错）
MAX_EVENTS = 200000       # 轴行数上限
VALID_ID = re.compile(r"^[^\s,]{1,32}$")


class AxisError(Exception):
    def __init__(self, code, msg):
        super().__init__("%s %s" % (code, msg))
        self.code = code
        self.msg = msg


class Event(object):
    __slots__ = ("id", "time_raw", "kind", "event", "status", "cred", "grade", "note", "line")

    def __init__(self, id, time_raw, kind, event, status, cred, grade, note, line):
        self.id = id
        self.time_raw = time_raw
        self.kind = kind
        self.event = event
        self.status = status
        self.cred = cred
        self.grade = grade
        self.note = note
        self.line = line


def _clean(s, code, line):
    if s is None:
        s = ""
    s = s.strip().replace("\x00", "")
    if len(s) > MAX_FIELD:
        raise AxisError(code, "第%d行 字段超长(%d>%d)" % (line, len(s), MAX_FIELD))
    return s


def load_text(path):
    try:
        with open(path, "rb") as f:
            raw = f.read(40 * 1024 * 1024 + 1)
    except OSError as e:
        raise AxisError("E09", "文件不可读: %s" % e.__class__.__name__)
    if len(raw) > 40 * 1024 * 1024:
        raise AxisError("E09", "文件超 40MB 上限")
    if not raw.strip():
        raise AxisError("E01", "空文件")
    try:
        text = raw.decode("utf-8")
        return text[1:] if text.startswith("\ufeff") else text
    except UnicodeDecodeError:
        raise AxisError("E04", "非 UTF-8 编码")


def _parse_csv_line(parts, line):
    if len(parts) < 8:
        raise AxisError("E05", "第%d行 列数不足(%d<8)" % (line, len(parts)))
    eid = _clean(parts[0], "E05", line)
    if not VALID_ID.match(eid):
        raise AxisError("E05", "第%d行 T号非法" % line)
    time_raw = _clean(parts[1], "E05", line)
    kind = _clean(parts[2], "E05", line)
    grade_idx = None
    for i in range(len(parts) - 1, 3, -1):
        if parts[i].strip() in GRADE_VOCAB:
            grade_idx = i
            break
    if grade_idx is None or grade_idx < 5:
        raise AxisError("E03", "第%d行 未找到证据级(A|B|C)锚" % line)
    grade = parts[grade_idx].strip()
    note = _clean(",".join(parts[grade_idx + 1:]), "E05", line)
    mid = [p.strip() for p in parts[3:grade_idx]]
    status_idx = None
    for i, p in enumerate(mid):
        if p in STATUS_VOCAB:
            status_idx = i
            break
    if status_idx is None:
        raise AxisError("E06", "第%d行 状态词缺失(须属状态词表)" % line)
    event = _clean(",".join(mid[:status_idx]), "E05", line)
    status = mid[status_idx]
    cred = _clean(",".join(mid[status_idx + 1:]), "E05", line)
    return Event(eid, time_raw, kind, event, status, cred, grade, note, line)


def _parse_jsonl_line(text, line):
    try:
        o = json.loads(text)
    except ValueError:
        raise AxisError("E05", "第%d行 JSON 解析失败" % line)
    if not isinstance(o, dict):
        raise AxisError("E05", "第%d行 非 JSON 对象" % line)
    for k in ("id", "time", "kind", "event", "status", "cred", "grade"):
        if k not in o:
            raise AxisError("E02", "第%d行 缺字段 %s" % (line, k))
    eid = _clean(str(o["id"]), "E05", line)
    if not VALID_ID.match(eid):
        raise AxisError("E05", "第%d行 id 非法" % line)
    grade = _clean(str(o["grade"]), "E03", line)
    if grade not in GRADE_VOCAB:
        raise AxisError("E03", "第%d行 证据级非法: %s" % (line, grade))
    status = _clean(str(o["status"]), "E06", line)
    if status not in STATUS_VOCAB:
        raise AxisError("E06", "第%d行 状态词非法: %s" % (line, status))
    def _opt(k):
        v = o.get(k, "")
        return "" if v is None else str(v)
    return Event(eid, _clean(str(o["time"]), "E05", line), _clean(str(o["kind"]), "E05", line),
                 _clean(str(o["event"]), "E05", line), status,
                 _clean(_opt("cred"), "E05", line), grade,
                 _clean(_opt("note"), "E05", line), line)


def load_axis(path):
    """装载轴件 → [Event]（按文件顺序）。JSONL（.jsonl）或 CSV（.csv）。"""
    text = load_text(path)
    lines = text.splitlines()
    events = []
    first = next((ln for ln in lines if ln.strip()), "")
    fmt = "jsonl" if first.lstrip().startswith("{") else "csv"  # 按内容嗅探，扩展名不限
    seen = {}
    for i, ln in enumerate(lines, 1):
        if not ln.strip():
            continue
        if len(events) >= MAX_EVENTS:
            raise AxisError("E05", "轴行数超上限 %d" % MAX_EVENTS)
        if fmt == "jsonl":
            ev = _parse_jsonl_line(ln, i)
        else:
            if i == 1 and ln.split(",")[0].strip() in ("T号", "id", "序"):
                continue  # 表头
            ev = _parse_csv_line(ln.split(","), i)
        if ev.id in seen:
            raise AxisError("E07", "第%d行 T号重复: %s (首见第%d行)" % (i, ev.id, seen[ev.id]))
        seen[ev.id] = i
        events.append(ev)
    if not events:
        raise AxisError("E01", "无有效轴行")
    return events


def load_star(path):
    """装载星件 → dict。schema 见 docs/schema.md（xzntv-star/1.0）。"""
    text = load_text(path)
    try:
        s = json.loads(text)
    except ValueError as e:
        raise AxisError("E08", "星件 JSON 非法: %s" % e.__class__.__name__)
    if not isinstance(s, dict) or "name" not in s or "star" not in s:
        raise AxisError("E08", "星件缺 name/star 字段")
    if not isinstance(s["star"], list) or not s["star"]:
        raise AxisError("E08", "star 须为非空数组")
    # 记录每个条目原文行号（凭证锚用：file:<相对路径>#L<行>）
    lines = text.splitlines()
    linemap = {}
    for i, ln in enumerate(lines, 1):
        for key in re.findall(r'"(S\d+|P\d+|Q\d+|R\d+|G\d+)"', ln):
            linemap.setdefault(key, i)
        for kw in re.findall(r'"([^"]{2,24})"', ln):
            linemap.setdefault("txt:" + kw, i)
    for e in s["star"]:
        if not isinstance(e, dict) or "id" not in e or "text" not in e:
            raise AxisError("E08", "star 条目缺 id/text")
    return s, linemap
