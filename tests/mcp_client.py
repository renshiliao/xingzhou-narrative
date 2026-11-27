#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""独立 MCP stdio 客户端（测试件，Python 标准库自实现）。

对 server 子进程走真协议面（initialize / tools/list / tools/call / ping），
newline-delimited JSON-RPC 2.0——不是 import 插座内部函数的假测。
客户端与插座零共享代码（只共享公开协议），换任何第三方 MCP 客户端同理可插。
"""
import json
import os
import subprocess
import sys


class MCPStdioClient:
    """起一个 server 子进程，按行收发 JSON-RPC 2.0 报文。"""

    def __init__(self, server_script, env=None, python=None):
        e = dict(os.environ)
        e.update(env or {})
        self.proc = subprocess.Popen(
            [python or sys.executable, str(server_script)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=e, text=True, bufsize=1)
        self._next_id = 0
        self.transcript = []      # 走过的报文留痕（可整段落盘作实测证据）

    # ---- 报文层 ----
    def send_raw(self, text):
        """原样发一行（负例拦测用：发坏报文试解析闸）。"""
        self.transcript.append("→ " + text)
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()

    def send(self, obj):
        self.send_raw(json.dumps(obj, ensure_ascii=False))

    def recv(self):
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("server 断流；stderr=%s" % self.proc.stderr.read())
        self.transcript.append("← " + line.strip())
        return json.loads(line)

    # ---- JSON-RPC 面 ----
    def rpc(self, method, params=None):
        self._next_id += 1
        self.send({"jsonrpc": "2.0", "id": self._next_id,
                   "method": method, "params": params or {}})
        msg = self.recv()
        return msg                      # 整条回执（result 或 error 都给调方判）

    def notify(self, method, params=None):
        self.send({"jsonrpc": "2.0", "method": method, "params": params or {}})

    # ---- MCP 面 ----
    def initialize(self, client_name="xzntv-mcp-plugtest"):
        r = self.rpc("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": client_name, "version": "1.0.0"},
        })
        self.notify("notifications/initialized")
        return r

    def list_tools(self):
        return self.rpc("tools/list")

    def call_tool(self, name, arguments):
        """回整条回执，并把 content[0].text 解成 __payload__ 便于断言。"""
        msg = self.rpc("tools/call", {"name": name, "arguments": arguments})
        result = msg.get("result")
        if isinstance(result, dict) and result.get("content"):
            try:
                result["__payload__"] = json.loads(result["content"][0]["text"])
            except (ValueError, KeyError, IndexError):
                result["__payload__"] = None
        return msg

    def ping(self):
        return self.rpc("ping")

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()
        return self.proc.returncode

    def stderr_text(self):
        try:
            return self.proc.stderr.read()
        except Exception:
            return ""
