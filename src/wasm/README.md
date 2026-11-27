# src/wasm —— WASM 版（可移植内核）

- 构建：`sh build.sh`（需 clang；产出 `xzntv_core.wasm`，随包附预构建件）。
- 覆盖面（v0.1，未达如实）：轴件 JSONL → 自叙事账（gen-journal）+ 轴件校验（validate）。
  成长叙事 / 对己卡组 / 星件为 CLI 专有，双版差异表见 docs/api.md。
- 输入上限：1MB（约 5000 行）；字段上限 384 字节（UTF-8），超限报 E 码不崩。
- 与 CLI 同核同模板：同样输入下输出与 `python3 -m xzntv gen-journal` 字节一致
  （tests/run_tests.py 的 parity 用例实测 diff=0）。
