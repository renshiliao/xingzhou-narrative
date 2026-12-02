# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""F1 · MCP 五口接口契约（明文+机读同源，F1 单源）。

五口 = 引擎六命令映射（六进五出，校验星件口合装 validate + star-check 两命令）：
  xzntv_gen_journal（生成自叙账 ← gen-journal）
  xzntv_gen_bio    （生成成长叙事 ← gen-bio）
  xzntv_gen_cards  （立对己卡     ← cards）
  xzntv_check      （校验星件     ← validate + star-check 二口合一）
  xzntv_version    （查版本       ← version）

契约单源：server.py 的 tools/list 与本文件同出一源，契约改一处即全改，
不许在两处各写一份（防契约漂移）。

标准引用（公开标准文本，不引他家私件）：
- 传输/报文：MCP 规范（modelcontextprotocol.io）2025-06-18 版 stdio 传输，
  newline-delimited JSON-RPC 2.0（jsonrpc.org）。
- 入参形状：JSON Schema（json-schema.org）公开词汇——type/required/properties/
  enum/additionalProperties。

契约纪律：
- 入参出参一律纯文本 JSON（白箱可读）；
- 领域拒绝（轴件/星件 E01–E09 校验不过）是正常出参（status=rejected），
  不是传输错误；传输/协议错（未知工具、未知方法、坏报文、入参不合 schema）
  才走 JSON-RPC error；
- 生成出参全文原样回传（text=生成件全文），同输入+同 now ⇒ 逐字节可复跑。
"""

CONTRACT_VERSION = "1.0.0"

# ---- 公共入参件（JSON Schema 片段）----
PATH = {"type": "string", "minLength": 1}
NOW_DOC = "生成时刻（ISO 8601，机钟注入）；缺省取系统时钟。同输入+同 now ⇒ 逐字节一致"
NAME_DOC = "轴件名（落进凭证锚 file:<名>#L行号）；缺省=轴文件名"
OUT_DOC = "可选落盘路径；给了就同时写文件（等价 CLI --out），不给只回传全文"

STAR_OPT = {
    "star_path": dict(PATH, description="星件路径 star.json（xzntv-star/1.0，见 docs/schema.md）"),
}
COMMON_OPT = {
    "name": {"type": "string", "description": NAME_DOC},
    "now": {"type": "string", "description": NOW_DOC},
    "out_path": {"type": "string", "description": OUT_DOC},
}

GEN_OUT_DOC = {
    "type": "object",
    "required": ["status", "kind", "text", "bytes", "lines", "now", "wrote"],
    "properties": {
        "status": {"type": "string", "enum": ["ok", "rejected"]},
        "kind": {"type": "string", "description": "自叙账 | 成长叙事 | 对己卡组；rejected=预期生成件名"},
        "text": {"type": "string", "description": "生成件全文；rejected=空串（未产出）"},
        "bytes": {"type": "integer", "description": "UTF-8 字节数；rejected=0"},
        "lines": {"type": "integer", "description": "换行数；rejected=0"},
        "now": {"type": "string", "description": "实际使用的生成时刻；rejected=空串（生成未启动）"},
        "wrote": {"type": ["string", "null"], "description": "落盘路径；未落盘/rejected=null"},
        "拦因码": {"type": "array", "items": {"type": "string"},
                   "description": "rejected 时给：E01–E09（loader 错误码）"},
        "detail": {"type": "string", "description": "rejected 时的实情描述"},
    },
}

CHECK_OUT_DOC = {
    "type": "object",
    "required": ["status", "mode", "verdict", "report"],
    "properties": {
        "status": {"type": "string", "enum": ["ok", "rejected"]},
        "mode": {"type": "string", "enum": ["轴件校验", "星检"]},
        "verdict": {"type": "string", "enum": ["PASS", "WARN", "过", "不过", ""],
                   "description": "轴件校验取 engine.validate() 结构化 verdict（PASS|WARN，不全文反查）；星检=过|不过；rejected=空串"},
        "report": {"type": "string", "description": "校验/星检报告全文（星检理由栏引星文原句，禁转述）；rejected=空串"},
    },
}

VERSION_OUT_DOC = {
    "type": "object",
    "required": ["status", "xzntv", "xzntv_mcp", "contract", "protocol"],
    "properties": {
        "status": {"type": "string", "enum": ["ok"]},
        "xzntv": {"type": "string", "description": "引擎版本"},
        "xzntv_mcp": {"type": "string", "description": "插座版本"},
        "contract": {"type": "string", "description": "契约版本"},
        "protocol": {"type": "string", "description": "MCP 协议版本"},
    },
}

# ---- 五口契约（单源）----
CONTRACTS = {
    "xzntv_gen_journal": {
        "中文名": "生成自叙账（gen-journal）",
        "description": "轴件进→自叙账出：按时间标注分组，每组一篇（做了/学了/选了/未达/明日改 五节）。"
                       "查表/规则/模板机械生成，零模型调用；查不出写「未采到」，禁编。",
        "入参": {
            "type": "object", "required": ["axis_path"], "additionalProperties": False,
            "properties": dict({
                "axis_path": dict(PATH, description="轴件路径（JSONL 推荐 / CSV 兼容，按内容嗅探）"),
            }, **STAR_OPT, **COMMON_OPT),
        },
        "出参": GEN_OUT_DOC,
        "错误口径": "轴件/星件校验不过=正常出参 status=rejected + E 码；传输/协议错才用 JSON-RPC error。",
    },
    "xzntv_gen_bio": {
        "中文名": "生成成长叙事（gen-bio）",
        "description": "星+轴合读→成长叙事：弧线分段+收束判定，引文带星件行号锚，不转述星意。",
        "入参": {
            "type": "object", "required": ["axis_path", "star_path"], "additionalProperties": False,
            "properties": dict({
                "axis_path": dict(PATH, description="轴件路径"),
                "star_path": dict(PATH, description="星件路径（必填：成长叙事须星轴合读）"),
                "nature": {"type": "string", "description": "样本性质标注（如 致敬/研究用途）；可空"},
            }, **COMMON_OPT),
        },
        "出参": GEN_OUT_DOC,
        "错误口径": "同上；缺 star_path 属入参不合 schema（-32602），不是领域拒绝。",
    },
    "xzntv_gen_cards": {
        "中文名": "立对己卡（cards）",
        "description": "星+轴进→对己卡组出（JSON）：标签级凭证锚 file:<名>#L行号，"
                       "卡身结构（卡级五件+标签集）为公开 schema 形制，账字段由引擎机管。",
        "入参": {
            "type": "object", "required": ["axis_path", "star_path"], "additionalProperties": False,
            "properties": dict({
                "axis_path": dict(PATH, description="轴件路径"),
                "star_path": dict(PATH, description="星件路径"),
            }, **COMMON_OPT),
        },
        "出参": GEN_OUT_DOC,
        "错误口径": "同上。",
    },
    "xzntv_check": {
        "中文名": "校验星件（validate + star-check 二口合一）",
        "description": "mode=轴件校验：轴件体检（T号唯一/证据级分布/凭证缺失/双轨可推导），出校验报告。"
                       "mode=星检：动作对底线/星文逐条匹配，理由栏引星文原句，禁转述星意。"
                       "六命令五口映射：此口合装 CLI 的 validate 与 star-check 两条命令。",
        "入参": {
            "type": "object", "required": ["mode"], "additionalProperties": False,
            "properties": {
                "mode": {"type": "string", "enum": ["轴件校验", "星检"],
                         "description": "轴件校验=validate（需 axis_path）；星检=star-check（需 star_path+action）"},
                "axis_path": dict(PATH, description="轴件路径（mode=轴件校验 必填）"),
                "star_path": dict(PATH, description="星件路径（mode=星检 必填）"),
                "action": {"type": "string", "minLength": 1,
                           "description": "待检动作一句话（mode=星检 必填）"},
            },
        },
        "出参": CHECK_OUT_DOC,
        "错误口径": "校验不过（WARN/不过）也是正常出参——判词在 verdict/report 里；"
                    "mode 与必填件不匹配=入参不合 schema（-32602）。",
    },
    "xzntv_version": {
        "中文名": "查版本（version）",
        "description": "回引擎/插座/契约/协议四个版本号。空入参。",
        "入参": {"type": "object", "additionalProperties": False, "properties": {}},
        "出参": VERSION_OUT_DOC,
        "错误口径": "无领域拒绝面。",
    },
}

# 逐口运行时必填（JSON Schema required 的机读副本，server 校验用）
REQUIRED = {name: list(c["入参"].get("required", [])) for name, c in CONTRACTS.items()}


def rejection_result(tool_name, args, code, detail):
    """领域拒绝回执：契约必填位全部显式占位，空值语义见出参 schema。"""
    if tool_name in ("xzntv_gen_journal", "xzntv_gen_bio", "xzntv_gen_cards"):
        kind = {
            "xzntv_gen_journal": "自叙账",
            "xzntv_gen_bio": "成长叙事",
            "xzntv_gen_cards": "对己卡组",
        }[tool_name]
        result = {"status": "rejected", "kind": kind, "text": "", "bytes": 0,
                  "lines": 0, "now": "", "wrote": None}
    elif tool_name == "xzntv_check":
        result = {"status": "rejected", "mode": args.get("mode", ""), "verdict": "",
                  "report": ""}
    else:
        result = {"status": "rejected"}
    result["拦因码"] = [code]
    result["detail"] = detail
    return result


def tool_descriptors():
    """tools/list 用：MCP 工具描述子列表（与契约同源）。"""
    out = []
    for name, c in CONTRACTS.items():
        out.append({
            "name": name,
            "description": "【%s】%s" % (c["中文名"], c["description"]),
            "inputSchema": c["入参"],
        })
    return out


def check_args(name, args):
    """入参合 schema 体检：返回 None=过，否则返回拦因说明（server 转 -32602）。"""
    c = CONTRACTS.get(name)
    if c is None:
        return "未知工具: %r" % name
    props = c["入参"].get("properties", {})
    if not isinstance(args, dict):
        return "arguments 须为对象"
    for k in args:
        if k not in props:
            return "未知入参 %r（本口入参=%s）" % (k, "/".join(sorted(props)) or "（无）")
        want = props[k].get("type")
        v = args[k]
        if want == "string" and not isinstance(v, str):
            return "入参 %r 须为字符串，实收 %s" % (k, type(v).__name__)
    for k in REQUIRED.get(name, []):
        if k not in args or args[k] == "":
            return "缺必填入参 %r" % k
    # 校验星件口的条件必填（mode 决定必填件，schema 平面表达不了，运行时钉）
    if name == "xzntv_check":
        mode = args.get("mode")
        if mode == "轴件校验" and not args.get("axis_path"):
            return "mode=轴件校验 需要 axis_path"
        if mode == "星检" and (not args.get("star_path") or not args.get("action")):
            return "mode=星检 需要 star_path 与 action"
    return None
