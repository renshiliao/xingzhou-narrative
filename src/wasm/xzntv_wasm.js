// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 任世燎
// 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
// WASM 包装（Node/浏览器同款 API）：genJournal / validate。
// 用法（Node CLI）：node xzntv_wasm.js gen-journal axis.jsonl "2026-11-27T02:50:00+08:00"
//             或   node xzntv_wasm.js validate axis.jsonl
'use strict';
const fs = require('fs');
const path = require('path');

const IN_CAP = 1 << 20, OUT_CAP = 1 << 20;

async function load(wasmPath) {
  const bytes = fs.readFileSync(wasmPath || path.join(__dirname, 'xzntv_core.wasm'));
  const { instance } = await WebAssembly.instantiate(bytes, {});
  const ex = instance.exports;
  const dec = new TextDecoder(), enc = new TextEncoder();

  function setMeta(now, name) {
    const mem = new Uint8Array(ex.memory.buffer);
    const nowText = String(now || new Date().toISOString());
    const nameText = String(name || 'axis.jsonl');
    if (nowText.indexOf('\0') >= 0 || nameText.indexOf('\0') >= 0) return false;
    const nowBuf = enc.encode(nowText);
    const nameBuf = enc.encode(nameText);
    if (nowBuf.length > 500 || nameBuf.length > 250) throw new Error('meta too long');
    mem.set(nowBuf, ex.xzntv_in_ptr() + IN_CAP - 512);
    mem[ex.xzntv_in_ptr() + IN_CAP - 512 + nowBuf.length] = 0;
    mem.set(nameBuf, ex.xzntv_in_ptr() + IN_CAP - 768);
    mem[ex.xzntv_in_ptr() + IN_CAP - 768 + nameBuf.length] = 0;
    return true;
  }

  function run(fn, text, now, name) {
    const buf = enc.encode(text);
    if (buf.length >= IN_CAP - 1024) throw new Error('input over 1MB cap');
    const mem = new Uint8Array(ex.memory.buffer);
    mem.set(buf, ex.xzntv_in_ptr());
    if (!setMeta(now, name)) return { error: 'E05', output: '' };
    const n = fn(buf.length);
    if (n < 0) return { error: 'E' + (-n), output: '' };
    return { error: null, output: dec.decode(mem.subarray(ex.xzntv_out_ptr(), ex.xzntv_out_ptr() + n)) };
  }

  return {
    genJournal: (text, now, name) => run((n) => ex.xzntv_gen_journal(n), text, now, name),
    validate: (text, now, name) => run((n) => ex.xzntv_validate(n), text, now, name),
    nev: () => ex.xzntv_nev(),
  };
}

if (require.main === module) {
  const [cmd, file, now] = process.argv.slice(2);
  if (!cmd || !file) {
    console.error('usage: node xzntv_wasm.js gen-journal|validate <axis.jsonl> [now-iso]');
    process.exit(2);
  }
  const text = fs.readFileSync(file, 'utf8');
  load().then((api) => {
    const name = path.basename(file);
    const r = cmd === 'validate' ? api.validate(text, now, name) : api.genJournal(text, now, name);
    if (r.error) { console.error(r.error); process.exit(2); }
    process.stdout.write(r.output);
  }).catch((e) => { console.error('E00 ' + e.message); process.exit(1); });
}

module.exports = { load };
