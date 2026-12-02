#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""真插实测：独立 MCP 客户端对插座真调五口 + 负例拦测（全部走 stdio 真协议面）。

用法：
  python3 tests/run_plugtest.py [--root 包根] [--server server.py] [--engine 引擎src]
                                [--samples 样本目录] [--transcript 报文留痕.txt]

缺省 root=本脚本上两级（即包内）；server/engine/samples 随 root 推。
判据：正例≥4 口真调（本件五口全调，含黄金件字节级比对）+ 负例逐条拦住，
全过才算过——0 FAIL 退出码 0，否则 1。
"""
import argparse
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from mcp_client import MCPStdioClient                      # noqa: E402
from xzntv_mcp import contract                              # noqa: E402

NOW = "2026-11-27T02:50:49+08:00"                          # 黄金件机钟（包内定版时刻）
NAME = "axis.jsonl"
FIVE = ["xzntv_gen_journal", "xzntv_gen_bio", "xzntv_gen_cards", "xzntv_check", "xzntv_version"]

NPASS = NFAIL = 0
POS = NEG = 0


def check(name, cond, detail=""):
    global NPASS, NFAIL
    if cond:
        NPASS += 1
        print("PASS " + name)
    else:
        NFAIL += 1
        print("FAIL " + name + (" ｜ " + str(detail)[:200] if detail else ""))


def payload(msg):
    r = msg.get("result") or {}
    return r.get("__payload__")


def main():
    global POS, NEG
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(HERE))
    ap.add_argument("--server")
    ap.add_argument("--engine")
    ap.add_argument("--samples")
    ap.add_argument("--transcript")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    server = a.server or os.path.join(root, "src", "xzntv_mcp", "server.py")
    engine = a.engine or os.path.join(root, "src")
    samples = a.samples or os.path.join(root, "samples")
    s1 = os.path.join(samples, "01-三井寿")
    axis = os.path.join(s1, "axis.jsonl")
    star = os.path.join(s1, "star.json")
    print("== 真插实测 == root=%s" % root)
    print("server=%s" % server)
    tmp = tempfile.mkdtemp(prefix="xzntv-plugtest-")

    def corpus(name, data):
        p = os.path.join(tmp, name)
        with open(p, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return p

    bad_grade = corpus("bad_grade.jsonl",
                       '{"id":"T1","time":"2020-01-01","kind":"事","event":"e",'
                       '"status":"完成","cred":"c","grade":"D","note":"n"}\n')
    dup_id = corpus("dup_id.jsonl",
                    '{"id":"T1","time":"2020-01-01","kind":"事","event":"e1",'
                    '"status":"完成","cred":"c","grade":"A","note":"n"}\n'
                    '{"id":"T1","time":"2020-01-02","kind":"事","event":"e2",'
                    '"status":"完成","cred":"c","grade":"A","note":"n"}\n')
    long_field = corpus("long_field.jsonl",
                        '{"id":"T1","time":"2020-01-01","kind":"事","event":"%s",'
                        '"status":"完成","cred":"c","grade":"A","note":"n"}\n' % ("x" * 5000))
    empty_axis = corpus("empty.jsonl", "   \n \n")
    bad_utf8 = corpus("bad_utf8.jsonl", b'{"id":"T1" \xff\xfe garbage')
    bad_star = corpus("bad_star.json", '{"name":"x"}\n')

    c = MCPStdioClient(server, env={"XZNTV_SRC": engine})
    try:
        # ---------- 正例 ----------
        print("-- 正例（真调五口）--")
        r = c.initialize()
        res = r.get("result") or {}
        POS += 1
        check("P1 initialize 握手（协议 2025-06-18 / serverInfo / tools 能力）",
              res.get("protocolVersion") == "2025-06-18"
              and (res.get("serverInfo") or {}).get("name") == "xzntv-mcp"
              and "tools" in (res.get("capabilities") or {}), r)

        r = c.list_tools()
        tools = (r.get("result") or {}).get("tools") or []
        names = [t.get("name") for t in tools]
        POS += 1
        check("P2 tools/list 五口齐且 schema 在位",
              sorted(names) == sorted(FIVE)
              and all(t.get("inputSchema", {}).get("type") == "object" for t in tools), names)

        r = c.call_tool("xzntv_version", {})
        p = payload(r)
        POS += 1
        check("P3 查版本：四版本号齐（xzntv/xzntv_mcp/contract/protocol）",
              r.get("result", {}).get("isError") is False and p and p.get("status") == "ok"
              and p.get("contract") == "1.0.0" and p.get("protocol") == "2025-06-18"
              and re.match(r"^\d+\.\d+\.\d+$", p.get("xzntv", ""))
              and re.match(r"^\d+\.\d+\.\d+$", p.get("xzntv_mcp", "")), p)

        golden_j = open(os.path.join(s1, "自叙事账.md"), "rb").read()
        r = c.call_tool("xzntv_gen_journal",
                        {"axis_path": axis, "star_path": star, "name": NAME, "now": NOW})
        p = payload(r)
        POS += 1
        check("P4 生成自叙账：与包内黄金件字节级一致（452 行）",
              p and p.get("status") == "ok" and p.get("kind") == "自叙账"
              and p.get("text", "").encode("utf-8") == golden_j
              and p.get("lines") == 452, (p or {}).get("lines"))

        golden = open(os.path.join(s1, "成长叙事.md"), "rb").read()
        r = c.call_tool("xzntv_gen_bio",
                        {"axis_path": axis, "star_path": star, "name": NAME, "now": NOW})
        p = payload(r)
        POS += 1
        check("P5 生成成长叙事：与包内黄金件字节级一致（148 行）",
              p and p.get("status") == "ok" and p.get("kind") == "成长叙事"
              and p.get("text", "").encode("utf-8") == golden
              and p.get("lines") == 148, (p or {}).get("lines"))

        golden = open(os.path.join(s1, "cards-对己卡组.json"), "rb").read()
        r = c.call_tool("xzntv_gen_cards",
                        {"axis_path": axis, "star_path": star, "name": NAME, "now": NOW})
        p = payload(r)
        POS += 1
        check("P6 立对己卡：与包内黄金件字节级一致（556 行）",
              p and p.get("status") == "ok" and p.get("kind") == "对己卡组"
              and p.get("text", "").encode("utf-8") == golden
              and p.get("lines") == 556, (p or {}).get("lines"))

        r = c.call_tool("xzntv_check", {"mode": "轴件校验", "axis_path": axis})
        p = payload(r)
        POS += 1
        check("P7 校验星件·轴件校验（validate 同判据）",
              p and p.get("status") == "ok" and p.get("mode") == "轴件校验"
              and p.get("verdict") in ("PASS", "WARN")
              and (p.get("report") or "").startswith("轴件校验报告"), p)

        r = c.call_tool("xzntv_check", {"mode": "星检", "star_path": star,
                                        "action": "把这个角色的成长过程做成成长叙事"})
        p = payload(r)
        POS += 1
        check("P8 校验星件·星检（理由栏引星文原句）",
              p and p.get("status") == "ok" and p.get("mode") == "星检"
              and p.get("verdict") in ("过", "不过")
              and "理由" in (p.get("report") or ""), p)

        outp = os.path.join(tmp, "sub", "账.md")
        r = c.call_tool("xzntv_gen_journal",
                        {"axis_path": axis, "star_path": star, "name": NAME, "now": NOW,
                         "out_path": outp})
        p = payload(r)
        disk = open(outp, "rb").read() if os.path.isfile(outp) else b""
        POS += 1
        check("P9 out_path 落盘与回传全文一致（等价 CLI --out）",
              p and p.get("wrote") == outp and disk == p.get("text", "").encode("utf-8"), p and p.get("wrote"))

        r = c.call_tool("xzntv_gen_journal",
                        {"axis_path": axis, "star_path": star, "name": NAME, "now": NOW})
        p2 = payload(r)
        POS += 1
        check("P10 确定性：同输入+同 now 复跑逐字节一致（三跑对账）",
              p2 and p2.get("text") == p.get("text")
              and p2.get("text", "").encode("utf-8") == golden_j, "复跑比对")

        # ---------- 负例 ----------
        print("-- 负例（拦测）--")
        r = c.call_tool("xzntv_nope", {})
        NEG += 1
        check("B1 未知工具 → -32602", (r.get("error") or {}).get("code") == -32602, r)

        r = c.rpc("foo/bar", {})
        NEG += 1
        check("B2 未知方法 → -32601", (r.get("error") or {}).get("code") == -32601, r)

        c.send_raw('{"jsonrpc":"2.0","id":9,"method":')
        r = c.recv()
        ok_parse = (r.get("error") or {}).get("code") == -32700 and r.get("id") is None
        r = c.ping()
        NEG += 1
        check("B3 坏 JSON 报文 → -32700，且服务器存活（后续 ping 通）",
              ok_parse and "result" in r, r)

        r = c.call_tool("xzntv_gen_journal", {})
        NEG += 1
        check("B4 缺必填入参（axis_path）→ -32602",
              (r.get("error") or {}).get("code") == -32602, r)

        r = c.call_tool("xzntv_gen_journal", {"axis_path": 123})
        NEG += 1
        check("B5 入参类型错（axis_path=123）→ -32602",
              (r.get("error") or {}).get("code") == -32602, r)

        r = c.call_tool("xzntv_version", {"nope": 1})
        NEG += 1
        check("B6 未知入参（additionalProperties:false）→ -32602",
              (r.get("error") or {}).get("code") == -32602, r)

        r = c.call_tool("xzntv_check", {"mode": "星检", "star_path": star})
        NEG += 1
        check("B7 星检缺 action → -32602", (r.get("error") or {}).get("code") == -32602, r)

        r = c.call_tool("xzntv_check", {"mode": "轴件校验"})
        NEG += 1
        check("B8 轴件校验缺 axis_path → -32602",
              (r.get("error") or {}).get("code") == -32602, r)

        def domain_reject(tool_name, args, code):
            r = c.call_tool(tool_name, args)
            p = payload(r)
            required = contract.CONTRACTS[tool_name]["出参"]["required"]
            return (r.get("result") or {}).get("isError") is False and p \
                and p.get("status") == "rejected" and code in (p.get("拦因码") or []) \
                and all(k in p for k in required), r

        ok, r = domain_reject("xzntv_gen_journal", {"axis_path": bad_grade}, "E03")
        NEG += 1
        check("B9 坏轴件（证据级 D）→ 正常出参 rejected+E03（非传输错）", ok, r)

        ok, r = domain_reject("xzntv_gen_journal",
                              {"axis_path": os.path.join(tmp, "没有这个文件.jsonl")}, "E09")
        NEG += 1
        check("B10 文件不存在 → rejected+E09", ok, r)

        ok, r = domain_reject("xzntv_gen_journal", {"axis_path": dup_id}, "E07")
        NEG += 1
        check("B11 重复 T 号 → rejected+E07", ok, r)

        ok, r = domain_reject("xzntv_gen_journal", {"axis_path": long_field}, "E05")
        NEG += 1
        check("B12 字段超长 5000 字 → rejected+E05", ok, r)

        ok, r = domain_reject("xzntv_gen_journal", {"axis_path": empty_axis}, "E01")
        NEG += 1
        check("B13 空轴件 → rejected+E01", ok, r)

        ok, r = domain_reject("xzntv_gen_journal", {"axis_path": bad_utf8}, "E04")
        NEG += 1
        check("B14 非 UTF-8 → rejected+E04", ok, r)

        ok, r = domain_reject("xzntv_gen_journal",
                              {"axis_path": axis, "star_path": bad_star}, "E08")
        NEG += 1
        check("B15 坏星件（缺 star 字段）→ rejected+E08", ok, r)

        ok, r = domain_reject("xzntv_check",
                              {"mode": "轴件校验", "axis_path": bad_grade}, "E03")
        NEG += 1
        check("B17 校验口 rejected 回执补齐全字段", ok, r)

        c.notify("notifications/随便什么")
        r = c.ping()
        NEG += 1
        check("B16 未知通知静默（无回执），随后 ping 通",
              "result" in r and (r.get("id") == c._next_id), r)
    finally:
        rc = c.close()
        if a.transcript:
            with open(a.transcript, "w", encoding="utf-8") as f:
                f.write("\n".join(c.transcript) + "\n")
            print("报文留痕 → %s" % a.transcript)

    # 协议协商（独立第二个会话，不占主会话报文序）
    c2 = MCPStdioClient(server, env={"XZNTV_SRC": engine})
    try:
        r = c2.initialize()
        r = c2.rpc("initialize", {"protocolVersion": "1999-01-01", "capabilities": {},
                                  "clientInfo": {"name": "neg", "version": "0"}})
        ver = (r.get("result") or {}).get("protocolVersion")
        POS += 1
        check("P11 协议协商：不支持的版本回退 2025-06-18", ver == "2025-06-18", ver)
    finally:
        c2.close()

    n_ports = len(FIVE)
    print("五口真调 %d/%d：%s" % (n_ports, n_ports, "／".join(
        ["生成自叙账", "生成成长叙事", "立对己卡", "校验星件", "查版本"])))
    print("PLUGTEST RESULT: %d PASS / %d FAIL（正例 %d｜负例 %d）" % (NPASS, NFAIL, POS, NEG))
    return 1 if NFAIL else 0


if __name__ == "__main__":
    sys.exit(main())
