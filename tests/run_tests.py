# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""单元+不变量测试（零神经纯规则）。跑法：python3 tests/run_tests.py ｜输出 PASS/FAIL 计数。"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from xzntv.timelayer import slot_of_clock, slot_of_text, term_of_text  # noqa: E402
from xzntv.loader import AxisError, Event, load_axis, load_star  # noqa: E402
from xzntv.engine import gen_bio, gen_cards, gen_journal, _shortfall  # noqa: E402

NPASS = 0
NFAIL = 0


def check(name, cond):
    global NPASS, NFAIL
    if cond:
        NPASS += 1
        print("PASS " + name)
    else:
        NFAIL += 1
        print("FAIL " + name)


# 1. 八段边界（无缺口无重叠）
check("slot 04:59=凌晨", slot_of_clock(4, 59)[0] == "凌晨")
check("slot 05:00=早晨", slot_of_clock(5, 0)[0] == "早晨")
check("slot 12:59=中午", slot_of_clock(12, 59)[0] == "中午")
check("slot 13:00=下午", slot_of_clock(13, 0)[0] == "下午")
check("slot 22:59=夜晚", slot_of_clock(22, 59)[0] == "夜晚")
check("slot 23:00=深夜", slot_of_clock(23, 0)[0] == "深夜")
check("slot 23:59=深夜", slot_of_clock(23, 59)[0] == "深夜")
check("slot 00:00=凌晨", slot_of_clock(0, 0)[0] == "凌晨")
cov = set()
for m in range(0, 1440):
    cov.add(slot_of_clock(m // 60, m % 60)[0])
check("八段 24h 全覆盖 8 段", len(cov) == 8)

# 2. 时间文本双轨
check("text 23:13→深夜", slot_of_text("2026-11-24 23:13")[0] == "深夜")
check("text 周五·夜→夜晚(映射)", slot_of_text("周五·夜") == ("夜晚", "叙事时间词映射:夜"))
check("text 国一·四月→未采到", slot_of_text("国一·四月")[0] == "未采到")
check("term 2026-11-24→小雪", term_of_text("2026-11-24 23:13")[0] == "小雪")
check("term 11-25→小雪", term_of_text("11-25")[0] == "小雪")
t = term_of_text("2026-12-10")
check("term 2026-12-10→未采到(2025行不采)", t[0] == "未采到" and "大雪" in t[2])
t = term_of_text("国三·3月")
check("term 3月→未采到+候选", t[0] == "未采到" and "候选" in t[2])
check("term 汉字月(三月)→未采到不编", term_of_text("国三·三月")[0] == "未采到")
check("term 周五→未采到", term_of_text("周五·夜")[0] == "未采到")
# 年份闸（2026-12-02 修件三批·N-02）：他年禁套 2026 表，超采样范围=未采到+候选（禁编）
t = term_of_text("1995-02-04")
check("term 1995-02-04→未采到(他年不套2026表)", t[0] == "未采到" and "1995年超出采样范围" in t[2])
t = term_of_text("627-06-15")
check("term 627-06-15→未采到(贞观年不套)", t[0] == "未采到" and "627年超出采样范围" in t[2])
t = term_of_text("1995年2月4日")
check("term 中文形他年→未采到(双形同闸)", t[0] == "未采到" and "立春" in t[2])
check("term 2026年6月15日→芒种(在域照采)", term_of_text("2026年6月15日")[0] == "芒种")

# 3. 恶意/坏输入错误码（不崩、带码退出）
tmp = tempfile.mkdtemp()


def run_cli(args):
    p = subprocess.run([sys.executable, "-m", "xzntv"] + args,
                       cwd=os.path.join(ROOT, "src"), capture_output=True, text=True)
    return p.returncode, p.stderr.strip()


def wf(name, text):
    path = os.path.join(tmp, name)
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    return path


check("E01 空文件", run_cli(["validate", "--axis", wf("e01.jsonl", "")])[0] == 2 and "E01" in run_cli(["validate", "--axis", wf("e01.jsonl", "")])[1])
check("E04 非UTF8", "E04" in run_cli(["validate", "--axis", wf("e04.jsonl", b"\xff\xfe bad")])[1])
check("E05 坏JSON行", "E05" in run_cli(["validate", "--axis", wf("e05.jsonl", "{broken\n")])[1])
check("E02 缺字段", "E02" in run_cli(["validate", "--axis", wf("e02.jsonl", '{"id":"T1","time":"x","kind":"k"}\n')])[1])
check("E03 证据级非法", "E03" in run_cli(["validate", "--axis", wf("e03.jsonl", '{"id":"T1","time":"x","kind":"k","event":"e","status":"完成","cred":"c","grade":"Z"}\n')])[1])
check("E06 状态词非法", "E06" in run_cli(["validate", "--axis", wf("e06.jsonl", '{"id":"T1","time":"x","kind":"k","event":"e","status":"胡写","cred":"c","grade":"A"}\n')])[1])
check("E07 T号重复", "E07" in run_cli(["validate", "--axis", wf("e07.jsonl", '{"id":"T1","time":"x","kind":"k","event":"e","status":"完成","cred":"c","grade":"A"}\n{"id":"T1","time":"y","kind":"k","event":"e","status":"完成","cred":"c","grade":"A"}\n')])[1])
big = '{"id":"T1","time":"x","kind":"k","event":"' + "A" * 5000 + '","status":"完成","cred":"c","grade":"A"}\n'
check("字段超长 E05", "E05" in run_cli(["validate", "--axis", wf("big.jsonl", big)])[1])
inj = '{"id":"T1","time":"x","kind":"k","event":"{{__import__(\'os\').system(\'id\')}}","status":"完成","cred":"c","grade":"A"}\n'
rc, err = run_cli(["gen-journal", "--axis", wf("inj.jsonl", inj), "--now", "2026-01-01T00:00:00+08:00"])
check("注入串不执行、正常生成", rc == 0)

# 4. 未达节禁空不变量（随机轴压测）
import random  # noqa: E402
random.seed(20261127)
for trial in range(50):
    evs = []
    for i in range(random.randint(1, 30)):
        evs.append(type("E", (), {
            "id": "T%d" % i, "time_raw": random.choice(["2026-11-24 10:00", "周五·夜", "x"]),
            "kind": random.choice(["荣光", "裂缝", "决策", "混迹", "伤"]),
            "event": "e%d" % i, "status": random.choice(["完成", "进行中"]),
            "cred": random.choice(["有据", "无(独行)", ""]), "grade": random.choice("ABC"),
            "note": random.choice(["n", ""]), "line": i + 1})())
    nl, ml = _shortfall(evs)
    if not nl or not ml:
        check("未达节禁空 trial%d" % trial, False)
        break
else:
    check("未达节禁空不变量 ×50 随机轴", True)

# 5. 黄金真值：固定样本+固定机钟的三件哈希与未达集合语义
fixed_events = [
    Event("T1", "2026-11-24", "裂缝", "e1", "进行中", "有据", "A", "n", 1),
    Event("T2", "2026-11-24", "裂缝", "e2", "完成", "", "B", "n", 2),
    Event("T3", "2026-11-24", "裂缝", "e3", "完成", "有据", "C", "n", 3),
    Event("T4", "2026-11-24", "裂缝", "e4", "完成", "有据", "A", "", 4),
    Event("T5", "2026-11-24", "裂缝", "e5", "完成", "有据", "A", "n", 5),
]
n_lines, m_lines = _shortfall(fixed_events)
check("未达集合四轴语义（状态/凭证/C/备注）", n_lines == [
    "1. 未完成：轴行 T1（状态≠完成）\n",
    "2. 凭证缺失：轴行 T2（凭证出处=无/空）\n",
    "3. 待验：轴行 T3（证据级 C，不升级来源档）\n",
    "4. 旁白缺：轴行 T4（备注空缺）\n",
] and len(m_lines) == 4 and all(("T%d" % i) in line for i, line in enumerate(m_lines, 1)))

golden_root = os.path.join(ROOT, "samples", "01-三井寿")
golden_events = load_axis(os.path.join(golden_root, "axis.jsonl"))
golden_star, golden_linemap = load_star(os.path.join(golden_root, "star.json"))
golden_now = "2026-11-27T02:50:49+08:00"
golden_outputs = [
    ("gen_journal 黄金真值 sha256",
     gen_journal(golden_events, golden_now, axis_name="axis.jsonl", star=golden_star),
     "1c5c3a62cacb785a233ef09c2f785d7739f568be9b75faaaf1f4949b913b6048"),
    ("gen_bio 黄金真值 sha256",
     gen_bio(golden_events, golden_star, golden_linemap, golden_now,
             axis_name="axis.jsonl", nature=""),
     "d6df0ed5f1bc6799307f24889f297cf53accc5a8d4f417dfd602217cb2e8d326"),
    ("gen_cards 黄金真值 sha256",
     json.dumps(gen_cards(golden_events, golden_star, golden_linemap, golden_now,
                          axis_name="axis.jsonl"), ensure_ascii=False, indent=1) + "\n",
     "0c792a8c92a626df40ca5c389fa1cf02189ca80852d5746a5fd7e5b41a3286d7"),
]
for check_name, text, expected in golden_outputs:
    check(check_name, hashlib.sha256(text.encode("utf-8")).hexdigest() == expected)

# 6. 确定性：同输入同 --now 两次输出一致
ax = wf("det.jsonl", '{"id":"T1","time":"2026-11-24 23:13","kind":"荣光","event":"交件","status":"完成","cred":"盘","grade":"A","note":"好"}\n')
p1 = subprocess.run([sys.executable, "-m", "xzntv", "gen-journal", "--axis", ax, "--now", "2026-11-27T02:50:00+08:00", "--name", "axis.jsonl"], cwd=os.path.join(ROOT, "src"), capture_output=True, text=True)
p2 = subprocess.run([sys.executable, "-m", "xzntv", "gen-journal", "--axis", ax, "--now", "2026-11-27T02:50:00+08:00", "--name", "axis.jsonl"], cwd=os.path.join(ROOT, "src"), capture_output=True, text=True)
check("确定性（同输入同机钟输出一致）", p1.stdout == p2.stdout and p1.returncode == 0)

print("RESULT: %d/%d PASS" % (NPASS, NPASS + NFAIL))
sys.exit(1 if NFAIL else 0)
