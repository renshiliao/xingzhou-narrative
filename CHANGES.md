# 变更记（CHANGES）—— xingzhou-narrative（星轴自叙事引擎）

> AGPL §5(a)(b)(c) 留痕件。本仓为首发新增件，无上游基线可 diff；
> 每源文件头另有「改动标注（AGPL §5(a)(b)）」一行，逐件留痕。

## v0.1.2（2026-11-27）

- README／docs/mcp.md 用法收束两层：**玩具层＝剧情推演**、**专业层＝先贤馆智库**
  （早前三条用法归并两层），新增信卡库对照与沉淀口径分家段；尾端警告逐字未动。

## v0.1.1（2026-11-27）

- 新增 MCP 插座 `src/xzntv_mcp/`（server/contract/tools/\_\_init\_\_ 四件）：
  stdio JSON-RPC 2.0 五工具口，纯标准库；
- 新增 MCP 独立客户端与真插实测件（`tests/mcp_client.py`、`tests/run_plugtest.py`）；
- 新增 `docs/mcp.md`（说明书：人读版＋文书版＋安装令）；
- README 文书化改写：用法两层收束、贞观朝堂例句、安装前置；尾端警告逐字未动。

## v0.1.0（2026-11-27）

- 首发：引擎 `src/xzntv/`（CLI 六命令）、WASM 内核 `src/wasm/`（与 CLI 字节级同核）、
  样本包 `samples/`（5 样本）、文档 `docs/`、压测件 `tools/`、测试 `tests/`。

## 署名口径（2026-11-27）

- 版权人署名定案：任世燎（个人名）；逐件源头 Copyright 行与 COPYRIGHT.md/NOTICE 同口径。
