# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""命令行口（CLI 版入口）。用法：python3 -m xzntv <命令> [参数]。

命令：
  gen-journal  --star S.json --axis A.jsonl --out OUT.md [--now ISO]
  gen-bio      --star S.json --axis A.jsonl --out OUT.md [--now ISO]
  cards        --star S.json --axis A.jsonl --out OUT.json [--now ISO]
  validate     --axis A.jsonl
  star-check   --star S.json --action "动作"
  version
"""

import argparse
import datetime
import json
import os
import sys

from . import __version__
from .engine import gen_bio, gen_cards, gen_journal, star_check, validate
from .loader import AxisError, load_axis, load_star


def _now(args):
    if args.now:
        return args.now
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _write(path, text):
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main(argv=None):
    p = argparse.ArgumentParser(prog="xzntv", description="星轴自叙事引擎（CLI）")
    sub = p.add_subparsers(dest="cmd")
    for c in ("gen-journal", "gen-bio", "cards", "validate", "star-check", "version"):
        sp = sub.add_parser(c)
        sp.add_argument("--star")
        sp.add_argument("--axis")
        sp.add_argument("--out")
        sp.add_argument("--now")
        sp.add_argument("--name")
        sp.add_argument("--nature")
        sp.add_argument("--action")
    args = p.parse_args(argv)
    if not args.cmd:
        p.print_help()
        return 0
    if args.cmd == "version":
        sys.stdout.write("xzntv %s\n" % __version__)
        return 0
    try:
        if args.cmd == "validate":
            evs = load_axis(args.axis)
            sys.stdout.write(validate(evs, os.path.basename(args.axis)))
            return 0
        if args.cmd == "star-check":
            star, _ = load_star(args.star)
            sys.stdout.write(star_check(args.action or "", star))
            return 0
        evs = load_axis(args.axis)
        star, linemap = (None, {})
        if args.star:
            star, linemap = load_star(args.star)
        now = _now(args)
        name = args.name or os.path.basename(args.axis)
        if args.cmd == "gen-journal":
            text = gen_journal(evs, now, axis_name=name, star=star)
        elif args.cmd == "gen-bio":
            if star is None:
                sys.stderr.write("E08 gen-bio 需要 --star\n")
                return 2
            text = gen_bio(evs, star, linemap, now, axis_name=name, nature=args.nature or "")
        else:  # cards
            if star is None:
                sys.stderr.write("E08 cards 需要 --star\n")
                return 2
            text = json.dumps(gen_cards(evs, star, linemap, now, axis_name=name),
                              ensure_ascii=False, indent=1) + "\n"
        if args.out:
            _write(args.out, text)
        else:
            sys.stdout.write(text)
        return 0
    except AxisError as e:
        sys.stderr.write("%s %s\n" % (e.code, e.msg))
        return 2
    except Exception as e:  # 容错红线：恶意输入不许裸 traceback
        sys.stderr.write("E00 内部错误:%s\n" % e.__class__.__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
