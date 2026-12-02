/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Copyright (C) 2026 任世燎
 * 改动标注（AGPL §5(a)(b)）：2026-12-02 新增：N-02 年份闸双核对拍·C 侧原生测试入口。
 *
 * 用法：clang -std=c99 -o /tmp/term_gate tests/test_term_gate.c && /tmp/term_gate < 语料.txt
 * 每行输入一个时间串，输出 "term|src|cand"——与 Python timelayer.term_of_text 逐行对拍。
 * 语料与断言见 测试输出/N02-双核年份闸回归（修件三批）；删年份闸必须红。
 */
#include "../src/wasm/xzntv_core.c"
#include <stdio.h>

int main(void) {
    char line[512], term[32], src[64], cand[160];
    while (fgets(line, sizeof line, stdin)) {
        int n = 0;
        while (line[n] && line[n] != '\n') n++;
        line[n] = 0;
        term_of_text(line, term, 32, src, 64, cand, 160);
        printf("%s|%s|%s\n", term, src, cand);
    }
    return 0;
}
