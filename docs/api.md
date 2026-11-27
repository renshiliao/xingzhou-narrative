# docs/api.md —— CLI 与 WASM 接口（v0.1）

## 一、CLI（Python 3.9+，零第三方依赖）

```sh
cd src
python3 -m xzntv gen-journal --star star.json --axis axis.jsonl --out 账.md [--now ISO] [--name 轴名]
python3 -m xzntv gen-bio     --star star.json --axis axis.jsonl --out 传.md [--now ISO] [--nature 标注]
python3 -m xzntv cards       --star star.json --axis axis.jsonl --out 卡.json [--now ISO]
python3 -m xzntv validate    --axis axis.jsonl
python3 -m xzntv star-check  --star star.json --action "动作"
python3 -m xzntv version
```

- `--now`：生成时刻（机钟注入）；缺省取系统时钟。同输入+同 --now ⇒ 输出逐字节一致（可复跑）。
- `--name`：轴件名（落进指针 `file:<名>#L行号`）；缺省=轴文件名。
- 退出码：0 成功｜2 校验失败（stderr 带 E 码）｜1 内部错误（stderr 带 E00）。

## 二、WASM（xzntv_core.wasm，95KB 级，零依赖零 WASI）

构建：`sh src/wasm/build.sh`（zig cc 或 clang+wasm-ld）。导出 7 口：

| 导出 | 签名 | 说明 |
|---|---|---|
| xzntv_in_ptr() → ptr | 读 | 输入暂存区指针（≤1MB） |
| xzntv_out_ptr() → ptr | 读 | 输出暂存区指针（≤1MB） |
| xzntv_load(in_len) → i32 | 调 | 解析轴件；0=通过，负=E 码 |
| xzntv_set_meta(now*, name*) | 调 | 生成时刻与轴件名（拷入暂存区） |
| xzntv_gen_journal(in_len) → i32 | 调 | 自叙事账全文；返回字节数，负=E 码 |
| xzntv_validate(in_len) → i32 | 调 | 校验报告全文；返回字节数，负=E 码 |
| xzntv_nev() → i32 | 读 | 已装载事件行数 |

Node 用法（浏览器同款 API，见 src/wasm/xzntv_wasm.js）：

```sh
node src/wasm/xzntv_wasm.js gen-journal samples/01-三井寿/axis.jsonl "2026-11-27T02:50:49+08:00"
node src/wasm/xzntv_wasm.js validate samples/01-三井寿/axis.jsonl
```

## 三、双版差异（v0.1，未达如实）

| 能力 | CLI | WASM |
|---|---|---|
| gen-journal（无星件） | ✅ | ✅（**字节级一致**，tests/wasm_parity.js 实测 5/5） |
| gen-journal（含星件行） | ✅ | ❌ 不解析星件 |
| gen-bio / cards / star-check | ✅ | ❌ 仅 CLI |
| 轴件格式 | JSONL+CSV | 仅 JSONL |
| 输入上限 | 40MB / 20 万行 | 1MB / 5000 行 / 字段 384 字节 |
| validate | ✅ | ✅（字节级一致） |

## 四、容错红线

- 恶意输入一律带码退出，无裸 traceback、无执行外部命令（零 subprocess 调用面）。
- 字段超长/行数超限/编码错误→E 码拒收；模板注入串按普通字面量输出不执行。
  压测实录见 docs/压测指引.md 与随包压测报告。
