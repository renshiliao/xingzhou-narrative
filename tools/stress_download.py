# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""压测①：多人并发下载+跑样本。用法：
python3 tools/stress_download.py <tar.gz> [并发数] --manifest <manifest.json>

manifest 必须钉 tarball sha256、来源标识、15 项输出基线 sha256；无来源件按
不可信输入拒收。解包前逐成员拒绝路径逃逸、链接和非普通成员。
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tarfile
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST_SCHEMA = "xzntv-stress-download-manifest/1"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
MAX_MEMBERS = 10000
MAX_EXTRACTED_BYTES = 2 * 1024 * 1024 * 1024


class ArchiveTrustError(ValueError):
    pass


class ArchiveSecurityError(ValueError):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(manifest_path, tarpkg):
    if not manifest_path or not os.path.isfile(manifest_path):
        raise ArchiveTrustError("不可信输入：缺 manifest 来源基线，拒绝解包并执行")
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError) as e:
        raise ArchiveTrustError("不可信输入：manifest 读取/解析失败:%s" % e.__class__.__name__)
    if not isinstance(manifest, dict) or manifest.get("schema") != MANIFEST_SCHEMA:
        raise ArchiveTrustError("不可信输入：manifest schema 不符")
    if not isinstance(manifest.get("source"), str) or not manifest["source"].strip():
        raise ArchiveTrustError("不可信输入：manifest 缺来源标识")
    expected = manifest.get("archive_sha256")
    if not isinstance(expected, str) or not HEX64.fullmatch(expected):
        raise ArchiveTrustError("不可信输入：manifest 缺有效 archive_sha256")
    actual = file_sha256(tarpkg)
    if actual != expected:
        raise ArchiveTrustError("归档哈希不符：manifest=%s actual=%s" % (expected, actual))
    output_hash = manifest.get("output_sha256")
    if not isinstance(output_hash, str) or not HEX64.fullmatch(output_hash):
        raise ArchiveTrustError("不可信输入：manifest 缺有效 output_sha256 基线")
    if not isinstance(manifest.get("expected_tasks"), int) or manifest["expected_tasks"] <= 0:
        raise ArchiveTrustError("不可信输入：manifest 缺有效 expected_tasks")
    return manifest


def _member_path(name):
    if not name or "\\" in name or name.startswith("/"):
        raise ArchiveSecurityError("拒收危险成员名:%r" % name)
    parts = name.rstrip("/").split("/")
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise ArchiveSecurityError("拒收路径逃逸成员:%r" % name)
    return parts


def _validate_members(members):
    if len(members) > MAX_MEMBERS:
        raise ArchiveSecurityError("拒收成员数超上限:%d" % len(members))
    seen = set()
    total = 0
    for member in members:
        parts = _member_path(member.name)
        key = tuple(parts)
        if key in seen:
            raise ArchiveSecurityError("拒收重复成员:%r" % member.name)
        seen.add(key)
        if member.issym() or member.islnk():
            raise ArchiveSecurityError("拒收链接型成员:%r" % member.name)
        if not (member.isdir() or member.isfile()):
            raise ArchiveSecurityError("拒收非常规成员:%r" % member.name)
        total += max(0, member.size)
        if total > MAX_EXTRACTED_BYTES:
            raise ArchiveSecurityError("拒收解包体积超上限")


def safe_extract(tarpkg, dest, manifest_path):
    manifest = load_manifest(manifest_path, tarpkg)
    os.makedirs(dest, exist_ok=True)
    with tarfile.open(tarpkg, "r:gz") as tf:
        members = tf.getmembers()
        _validate_members(members)
        for member in members:
            target = os.path.join(dest, *(_member_path(member.name)))
            if member.isdir():
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            source = tf.extractfile(member)
            if source is None:
                raise ArchiveSecurityError("成员不可读:%r" % member.name)
            with open(target, "wb") as out:
                shutil.copyfileobj(source, out)
    return manifest


def one_user(i, tarpkg, tmp, manifest_path):
    t0 = time.perf_counter()
    d = os.path.join(tmp, "u%02d" % i)
    safe_extract(tarpkg, d, manifest_path)
    root = os.path.join(d, "xingzhou-narrative")
    src = os.path.join(root, "src")
    if not os.path.isfile(os.path.join(src, "xzntv", "__init__.py")):
        raise ArchiveSecurityError("执行来源布局不符：缺 src/xzntv/__init__.py")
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


def verify_output_baseline(manifest, task_count, aggregate_hash):
    if task_count != manifest["expected_tasks"]:
        return False
    return aggregate_hash == manifest["output_sha256"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("tarpkg")
    ap.add_argument("users", nargs="?", type=int, default=20)
    ap.add_argument("--manifest", required=True)
    args = ap.parse_args(argv)
    tarpkg = os.path.abspath(args.tarpkg)
    manifest_path = os.path.abspath(args.manifest)
    n = args.users
    manifest = load_manifest(manifest_path, tarpkg)
    tmp = os.path.join(HERE, "..", "压测", "out", "dl-stress-tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    t0 = time.perf_counter()
    try:
        with ProcessPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(one_user, range(n), [tarpkg] * n, [tmp] * n,
                              [manifest_path] * n))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    wall = time.perf_counter() - t0
    times = sorted(r[3] for r in res)
    ok = sum(1 for r in res if r[1] == manifest["expected_tasks"])
    hashes = set(r[2] for r in res)
    baseline_ok = len(hashes) == 1 and verify_output_baseline(
        manifest, manifest["expected_tasks"], next(iter(hashes)))
    p50 = times[len(times) // 2]
    p95 = times[int(len(times) * 0.95) - 1]
    print("压测① 并发下载+跑样本：users=%d 任务全过=%d/%d 输出指纹一致=%s 黄金基线=%s"
          % (n, ok, n, len(hashes) == 1, baseline_ok))
    print("单用户耗时 P50=%.2fs P95=%.2fs max=%.2fs｜总墙钟=%.2fs" % (p50, p95, times[-1], wall))
    for i, n_ok, h, dt in res:
        print("  u%02d 样本任务 %d/%s 时长 %.2fs 指纹 %s"
              % (i, n_ok, manifest["expected_tasks"], dt, h[:12]))
    return 0 if (ok == n and baseline_ok) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ArchiveTrustError, ArchiveSecurityError) as e:
        print("拒收：%s" % e, file=sys.stderr)
        sys.exit(2)
