#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
# 构建 WASM 内核（freestanding，零 libc）。两种工具链任选：
#   A) zig cc（pip install ziglang 即得，本包所附 xzntv_core.wasm 即此法产出）
#   B) clang + wasm-ld（LLVM 工具链）
set -e
cd "$(dirname "$0")"
if python3 -c "import ziglang" 2>/dev/null; then
  EXP=""
  for n in xzntv_in_ptr xzntv_out_ptr xzntv_load xzntv_set_meta xzntv_gen_journal xzntv_validate xzntv_nev; do
    EXP="$EXP -Wl,--export=$n"
  done
  python3 -m ziglang cc --target=wasm32-freestanding -O2 -nostdlib \
    -Wl,--no-entry -Wl,--export-memory $EXP -o xzntv_core.wasm xzntv_core.c
elif command -v wasm-ld >/dev/null 2>&1; then
  clang --target=wasm32 -nostdlib -O2 \
    -Wl,--no-entry -Wl,--export-all -o xzntv_core.wasm xzntv_core.c
else
  echo "E: 需要 zig cc（pip install ziglang）或 clang+wasm-ld" >&2
  exit 1
fi
echo "built: $(pwd)/xzntv_core.wasm"
ls -l xzntv_core.wasm
shasum -a 256 xzntv_core.wasm 2>/dev/null || sha256sum xzntv_core.wasm
