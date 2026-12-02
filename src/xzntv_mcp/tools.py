# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""五口工具实现：引擎六命令映射（六进五出），引擎直调零子进程。

实现纪律：
- 与 CLI 同判据同函数（gen_journal/gen_bio/gen_cards/validate/star_check 直调），
  插座不自造第二套生成逻辑；同输入+同 now ⇒ 与 CLI 逐字节一致；
- 领域拒绝（AxisError E01–E09）抛给 server 转正常出参 status=rejected；
- 落盘走 out_path（可选），不给就只回传全文——不落盘不越权。
"""
import datetime
import json
import os

from xzntv import __version__ as XZNTV_VERSION
from xzntv.engine import gen_bio, gen_cards, gen_journal, star_check, validate
from xzntv.loader import load_axis, load_star

from xzntv_mcp import __version__ as XZNTV_MCP_VERSION
from xzntv_mcp.contract import CONTRACT_VERSION


def _now(args):
    return args.get("now") or datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _name(args):
    return args.get("name") or os.path.basename(args["axis_path"])


def _load(args):
    evs = load_axis(args["axis_path"])
    star, linemap = (None, {})
    if args.get("star_path"):
        star, linemap = load_star(args["star_path"])
    return evs, star, linemap


def _gen_out(kind, text, now, name, out_path):
    wrote = None
    if out_path:
        d = os.path.dirname(os.path.abspath(out_path))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
        wrote = out_path
    raw = text.encode("utf-8")
    return {"status": "ok", "kind": kind, "name": name, "now": now,
            "text": text, "bytes": len(raw), "lines": text.count("\n"), "wrote": wrote}


def gen_journal_tool(args):
    """生成自叙账 ← gen-journal。"""
    evs, star, _ = _load(args)
    now, name = _now(args), _name(args)
    return _gen_out("自叙账", gen_journal(evs, now, axis_name=name, star=star),
                    now, name, args.get("out_path"))


def gen_bio_tool(args):
    """生成成长叙事 ← gen-bio。"""
    evs, star, linemap = _load(args)
    if star is None:
        raise ValueError("gen-bio 需要 star_path")   # schema 已拦，此处兜底
    now, name = _now(args), _name(args)
    text = gen_bio(evs, star, linemap, now, axis_name=name, nature=args.get("nature") or "")
    return _gen_out("成长叙事", text, now, name, args.get("out_path"))


def gen_cards_tool(args):
    """立对己卡 ← cards。"""
    evs, star, linemap = _load(args)
    if star is None:
        raise ValueError("cards 需要 star_path")     # schema 已拦，此处兜底
    now, name = _now(args), _name(args)
    text = json.dumps(gen_cards(evs, star, linemap, now, axis_name=name),
                      ensure_ascii=False, indent=1) + "\n"
    return _gen_out("对己卡组", text, now, name, args.get("out_path"))


def check_tool(args):
    """校验星件 ← validate + star-check（二口合一）。"""
    mode = args["mode"]
    if mode == "轴件校验":
        evs = load_axis(args["axis_path"])
        checked = validate(evs, os.path.basename(args["axis_path"]))
        report = checked.report
        verdict = checked.verdict
    else:  # 星检
        star, _ = load_star(args["star_path"])
        report = star_check(args["action"], star)
        verdict = "不过" if report.startswith("不过") else "过"
    return {"status": "ok", "mode": mode, "verdict": verdict, "report": report}


def version_tool(args):
    """查版本 ← version。"""
    return {"status": "ok", "xzntv": XZNTV_VERSION, "xzntv_mcp": XZNTV_MCP_VERSION,
            "contract": CONTRACT_VERSION, "protocol": "2025-06-18"}


# ---- 五口注册表（name → (中文名, 实现)）----
TOOL_IMPLS = {
    "xzntv_gen_journal": ("生成自叙账", gen_journal_tool),
    "xzntv_gen_bio": ("生成成长叙事", gen_bio_tool),
    "xzntv_gen_cards": ("立对己卡", gen_cards_tool),
    "xzntv_check": ("校验星件", check_tool),
    "xzntv_version": ("查版本", version_tool),
}
