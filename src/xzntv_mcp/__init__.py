# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""xzntv_mcp —— 星轴自叙事 MCP 插座（标准 MCP Server，stdio JSON-RPC 2.0）。

把引擎六命令映射成五个工具口，任何 MCP 客户端可插（Claude Code / Codex / 任意 agent）。
纯 Python 标准库，零第三方；协议面只开标准 MCP 方法，禁私有接口。
"""

__version__ = "0.1.0"
