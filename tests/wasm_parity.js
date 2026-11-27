// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 任世燎
// 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
// WASM↔CLI 字节级 parity：node tests/wasm_parity.js <repo_root> <now-iso>
// 对照基线=CLI 无星件跑（WASM v0.1 不含星件解析，差异见 docs/api.md）。
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { load } = require(path.join(__dirname, '..', 'src', 'wasm', 'xzntv_wasm.js'));

(async () => {
  const root = path.resolve(process.argv[2] || path.join(__dirname, '..'));
  const now = process.argv[3] || '2026-11-27T02:50:49+08:00';
  const samplesDir = path.join(root, 'samples');
  const dirs = fs.readdirSync(samplesDir).filter((d) => d.startsWith('0')).sort();
  const api = await load();
  let pass = 0, fail = 0;
  for (const d of dirs) {
    const axis = path.join(samplesDir, d, 'axis.jsonl');
    const text = fs.readFileSync(axis, 'utf8');
    const cli = execFileSync('python3', ['-m', 'xzntv', 'gen-journal', '--axis', axis,
      '--name', 'axis.jsonl', '--now', now], { cwd: path.join(root, 'src'), encoding: 'utf8' });
    const r = api.genJournal(text, now, 'axis.jsonl');
    if (r.error) { console.log(d + ' ERROR ' + r.error); fail++; continue; }
    const ok = r.output === cli;
    console.log((ok ? 'PASS' : 'FAIL') + ' ' + d + ' wasm_bytes=' + Buffer.byteLength(r.output) + ' cli_bytes=' + Buffer.byteLength(cli));
    if (ok) pass++; else fail++;
    const rv = api.validate(text, now, 'axis.jsonl');
    const cliV = execFileSync('python3', ['-m', 'xzntv', 'validate', '--axis', axis],
      { cwd: path.join(root, 'src'), encoding: 'utf8' });
    const vok = rv.output === cliV;
    console.log((vok ? 'PASS' : 'FAIL') + ' ' + d + ' validate parity');
    if (vok) pass++; else fail++;
  }
  console.log('parity: ' + pass + '/' + (pass + fail));
  process.exit(fail ? 1 : 0);
})();
