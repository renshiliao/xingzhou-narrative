#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""xzntv-mcp · 星轴自叙事 MCP 插座（stdio 传输，MCP 规范 2025-06-18）。

用法（任何 MCP 客户端通用，Claude Code / Codex / 任意 agent）：
  command: python3
  args:    [<本目录>/src/xzntv_mcp/server.py]
  env:     XZNTV_SRC=<引擎 src 目录>   （缺省=包内 ../src（与本件同层的 src/））

协议面只开标准 MCP 方法（initialize / notifications/initialized /
tools/list / tools/call / ping）——禁私有接口。
五口 = 引擎六命令映射（生成自叙账/生成成长叙事/立对己卡/校验星件/查版本），
契约见 contract.py（F1 单源）；传输=stdio newline-delimited JSON-RPC 2.0。

定位：玩具级的插座，专业级的用途——星轴线是叙事生成器
（娱乐/创作/展品级），不承载理解机制；智库场景它当组建通道用（见 docs/mcp.md）。
"""
import json
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
_SRC = _HERE.parents[1]                     # <包>/src（与 xzntv_mcp/ 同层）
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


def _find_engine_src():
    """引擎定位：XZNTV_SRC 环境变量优先，缺省=包内 src/（含 xzntv/）。"""
    env = os.environ.get("XZNTV_SRC")
    if env and os.path.isdir(os.path.join(env, "xzntv")):
        return env
    if (_SRC / "xzntv").is_dir():
        return str(_SRC)
    return None


ENGINE_SRC = _find_engine_src()
if ENGINE_SRC is None:
    sys.stderr.write("XZNTV-MCP-E01 找不到引擎 xzntv（设 XZNTV_SRC=引擎src 目录，"
                     "或把本插座放进引擎包的 src/ 下）\n")
    sys.exit(3)
if ENGINE_SRC not in sys.path:
    sys.path.insert(0, ENGINE_SRC)

from xzntv.loader import AxisError                     # noqa: E402
from xzntv_mcp import __version__ as MCP_VERSION       # noqa: E402
from xzntv_mcp import contract                         # noqa: E402
from xzntv_mcp.tools import TOOL_IMPLS                 # noqa: E402

SERVER_INFO = {"name": "xzntv-mcp", "version": MCP_VERSION}
PROTOCOL_VERSION = "2025-06-18"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")


def log(msg):
    """日志只走 stderr（stdout 是协议通道，禁污染）。"""
    sys.stderr.write("[xzntv-mcp] %s\n" % msg)
    sys.stderr.flush()


class Server:
    def __init__(self):
        self.initialized = False

    # ---------- JSON-RPC 底座 ----------
    def reply(self, msg_id, result):
        self.send({"jsonrpc": "2.0", "id": msg_id, "result": result})

    def reply_error(self, msg_id, code, message):
        self.send({"jsonrpc": "2.0", "id": msg_id,
                   "error": {"code": code, "message": message}})

    def send(self, obj):
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    # ---------- 方法分派（标准面，禁私有接口） ----------
    def dispatch(self, msg):
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params") or {}
        is_notification = "id" not in msg

        if method == "initialize":
            want = params.get("protocolVersion")
            ver = want if want in SUPPORTED_PROTOCOLS else PROTOCOL_VERSION
            self.initialized = True
            self.reply(msg_id, {
                "protocolVersion": ver,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": "星轴自叙事五口：xzntv_gen_journal（生成自叙账）/"
                                "xzntv_gen_bio（生成成长叙事）/xzntv_gen_cards（立对己卡）/"
                                "xzntv_check（校验星件：mode=轴件校验|星检）/"
                                "xzntv_version（查版本）。契约见 tools/list。"
                                "生成零模型调用，同输入+同 now 逐字节可复跑；"
                                "定位=玩具级的插座，专业级的用途（详见包内 docs/mcp.md）。",
            })
        elif method == "notifications/initialized":
            self.initialized = True          # 通知，无回执
        elif method == "ping":
            self.reply(msg_id, {})
        elif method == "tools/list":
            self.reply(msg_id, {"tools": contract.tool_descriptors()})
        elif method == "tools/call":
            self.handle_tool_call(msg_id, params)
        elif is_notification:
            pass                             # 未知通知：静默忽略（协议允许）
        else:
            self.reply_error(msg_id, -32601, "Method not found: %r（本插座只开标准 MCP 面）" % method)

    def handle_tool_call(self, msg_id, params):
        name = params.get("name")
        args = params.get("arguments") or {}
        impl = TOOL_IMPLS.get(name)
        if not impl:
            self.reply_error(msg_id, -32602, "未知工具: %r（五口=%s）"
                             % (name, "/".join(TOOL_IMPLS)))
            return
        bad = contract.check_args(name, args)
        if bad:
            self.reply_error(msg_id, -32602, "入参不合契约: %s" % bad)
            return
        try:
            result = impl[1](args)
            self.reply(msg_id, {"content": [{"type": "text",
                                             "text": json.dumps(result, ensure_ascii=False)}],
                                "structuredContent": result,
                                "isError": False})
        except AxisError as e:               # 领域拒绝（E01–E09）=正常出参，不是传输错
            result = contract.rejection_result(name, args, e.code, e.msg)
            self.reply(msg_id, {"content": [{"type": "text",
                                             "text": json.dumps(result, ensure_ascii=False)}],
                                "structuredContent": result,
                                "isError": False})
        except Exception as e:               # 未预期内错：如实报，不吞
            self.reply(msg_id, {"content": [{"type": "text",
                                             "text": json.dumps(
                                                 {"error": type(e).__name__, "detail": str(e)},
                                                 ensure_ascii=False)}],
                                "isError": True})

    # ---------- 主循环（newline-delimited JSON-RPC，stdio） ----------
    def serve_forever(self):
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                self.reply_error(None, -32700, "Parse error")
                continue
            if not isinstance(msg, dict):
                self.reply_error(None, -32600, "Invalid Request: message must be an object")
                continue
            try:
                self.dispatch(msg)
            except Exception as e:
                msg_id = msg.get("id") if isinstance(msg, dict) else None
                log("dispatch 异常: %r" % e)
                if msg_id is not None:
                    self.reply_error(msg_id, -32603, "Internal error: %s" % e)


def main():
    log("serverInfo=%s@%s protocol=%s engine=%s tools=%s"
        % (SERVER_INFO["name"], MCP_VERSION, PROTOCOL_VERSION, ENGINE_SRC,
           "/".join(TOOL_IMPLS)))
    Server().serve_forever()


if __name__ == "__main__":
    main()
