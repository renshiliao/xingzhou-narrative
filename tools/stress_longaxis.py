# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""压测②：长轴/大库性能。合成 N 行轴（真实模板+机钟固定），量 gen-journal/gen-bio/cards 耗时与内存。"""

import json
import os
import resource
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from xzntv.loader import load_axis  # noqa: E402
from xzntv.engine import gen_journal, gen_bio, gen_cards  # noqa: E402

KINDS = ["荣光", "伤", "坠落", "混迹", "自大", "冲突", "义气", "刺痛", "裂缝",
         "复仇", "行动", "爆发", "崩塌", "摇摆", "回归", "回正", "决策", "转折"]


def synth(n, path):
    with open(path, "w", encoding="utf-8") as f:
        for i in range(n):
            rec = {"id": "T%d" % i, "time": "2026-%02d-%02d %02d:%02d" % (1 + (i // 28) % 12, 1 + i % 28, i % 24, i % 60),
                   "kind": KINDS[i % len(KINDS)], "event": "合成事件第%d号：交付与复核" % i,
                   "status": "完成" if i % 7 else "进行中", "cred": "凭证%d" % i,
                   "grade": "ABC"[i % 3], "note": "内心声第%d号" % i}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return path


def main():
    star = {"schema": "xzntv-star/1.0", "name": "压测合成体",
            "star": [{"id": "S1", "layer": "表层方向", "text": "把事做完", "keywords": ["做完", "交付"]},
                     {"id": "S2", "layer": "坚定层", "text": "诚实", "keywords": ["诚实", "复核"]}],
            "口癖": ["嗯"], "底线": ["不编造"], "关系": [{"name": "同伴", "role": "同路"}]}
    lm = {"S1": 1, "S2": 2, "txt:嗯": 1, "txt:不编造": 1, "txt:同伴": 1}
    tmp = os.path.join(HERE, "..", "压测", "out")
    os.makedirs(tmp, exist_ok=True)
    print("压测② 长轴性能（机钟固定 2026-11-27T02:50:49+08:00）")
    print("N(行) | 装载s | gen-journal s | gen-bio s | cards s | 输出MB | RSS_MB")
    for n in [1000, 10000, 50000, 100000]:
        p = synth(n, os.path.join(tmp, "synth-%d.jsonl" % n))
        t0 = time.perf_counter(); evs = load_axis(p); t1 = time.perf_counter()
        j = gen_journal(evs, "2026-11-27T02:50:49+08:00", axis_name="axis.jsonl", star=star); t2 = time.perf_counter()
        b = gen_bio(evs, star, lm, "2026-11-27T02:50:49+08:00", axis_name="axis.jsonl"); t3 = time.perf_counter()
        c = gen_cards(evs, star, lm, "2026-11-27T02:50:49+08:00", axis_name="axis.jsonl"); t4 = time.perf_counter()
        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        rss = raw / (1024.0 * 1024.0) if sys.platform == "darwin" else raw / 1024.0  # macOS=字节
        print("%d | %.3f | %.3f | %.3f | %.3f | %.1f | %.0f" %
              (n, t1 - t0, t2 - t1, t3 - t2, t4 - t3, (len(j) + len(b)) / 1e6, rss))
        assert "未达" in j and "未达" in b
    return 0


if __name__ == "__main__":
    sys.exit(main())
