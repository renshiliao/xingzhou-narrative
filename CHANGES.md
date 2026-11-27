# 变更记（CHANGES）—— xingzhou-narrative（星轴自叙事引擎）

> AGPL §5(a)(b)(c) 留痕件。本仓为首发新增件，无上游基线可 diff；
> 每源文件头另有「改动标注（AGPL §5(a)(b)）」一行，逐件留痕。

## 2026-11-27 · 文案改写（改写令：去锋芒，换哲学描述）

- README／docs/mcp.md／samples/README.md 文案改写：旧宣言锋芒撤下，换星轴哲学
  描述（轴=过去·来路，星=未来·方向；带着来路走向方向，这就是完整的自我）；
  样本说明补「读法：来路与方向」一节。技术件（引擎/样本/压测）零改动，
  尾端警告逐字未动；交付包 v0.1.2 冻结件不重打。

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
