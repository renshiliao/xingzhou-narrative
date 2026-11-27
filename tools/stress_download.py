# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""压测①：多人并发下载+跑样本。用法：python3 tools/stress_download.py <tar.gz> [并发数]
每个"用户"= 独立目录解包 → 跑 5 样本 gen-journal/gen-bio/cards → 比对黄金输出 sha256。"""

import hashlib
import io
import os
import shutil
import sys
import tarfile
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def one_user(i, tarpkg, tmp):
    t0 = time.perf_counter()
    d = os.path.join(tmp, "u%02d" % i)
    os.makedirs(d, exist_ok=True)
    with tarfile.open(tarpkg, "r:gz") as tf:
        tf.extractall(d)
    root = os.path.join(d, "xingzhou-narrative")
    src = os.path.join(root, "src")
    n_ok = 0
    outs = []
    for s in sorted(os.listdir(os.path.join(root, "samples"))):
        sd = os.path.join(root, "samples", s)
        if not os.path.isdir(sd) or not s.startswith("0"):
            continue
        import subprocess
        for cmd in ("gen-journal", "gen-bio", "cards"):
            args = [sys.executable, "-m", "xzntv", cmd, "--star", os.path.join(sd, "star.json"),
                    "--axis", os.path.join(sd, "axis.jsonl"), "--name", "axis.jsonl",
                    "--now", "2026-11-27T02:50:49+08:00"]
            p = subprocess.run(args, cwd=src, capture_output=True)
            if p.returncode == 0 and len(p.stdout) > 100:
                n_ok += 1
                outs.append(sha(p.stdout))
    return i, n_ok, sha("".join(sorted(outs)).encode()), time.perf_counter() - t0


def main():
    tarpkg = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "交付包", "xingzhou-narrative-v0.1.2.tar.gz")
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    tmp = os.path.join(HERE, "..", "压测", "out", "dl-stress-tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(one_user, range(n), [tarpkg] * n, [tmp] * n))
    wall = time.perf_counter() - t0
    times = sorted(r[3] for r in res)
    ok = sum(1 for r in res if r[1] == 15)
    hashes = set(r[2] for r in res)
    p50 = times[len(times) // 2]
    p95 = times[int(len(times) * 0.95) - 1]
    print("压测① 并发下载+跑样本：users=%d 任务全过=%d/%d 输出指纹一致=%s" % (n, ok, n, len(hashes) == 1))
    print("单用户耗时 P50=%.2fs P95=%.2fs max=%.2fs｜总墙钟=%.2fs" % (p50, p95, times[-1], wall))
    for i, n_ok, h, dt in res:
        print("  u%02d 样本任务 %d/15 时长 %.2fs 指纹 %s" % (i, n_ok, dt, h[:12]))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if (ok == n and len(hashes) == 1) else 1


if __name__ == "__main__":
    sys.exit(main())
