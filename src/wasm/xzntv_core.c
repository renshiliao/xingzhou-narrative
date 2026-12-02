/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Copyright (C) 2026 任世燎
 * 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
 *
 * xzntv_core.c —— 星轴自叙事引擎 WASM 内核（freestanding，零 libc）。
 * 覆盖面（v0.1，未达如实）：轴件 JSONL → gen-journal（自叙事账）+ validate（校验）。
 * 传模式/卡模式/星件暂为 CLI 专有，缺口如实列 docs/api.md。
 * 模板行与 src/xzntv/engine.py 逐字对齐（parity 测试字节级 diff）。
 *
 * build: clang --target=wasm32 -nostdlib -O2 -Wl,--no-entry -Wl,--export-all \
 *            -o xzntv_core.wasm xzntv_core.c
 */

#define IN_CAP   (1 << 20)   /* 输入 ≤1MB */
#define OUT_CAP  (1 << 20)   /* 输出 ≤1MB */
#define MAX_EV   5000
#define F_SMALL  32
#define F_MID    128
#define F_BIG    384

typedef struct {
    char id[F_SMALL];
    char time[F_MID];
    char kind[F_SMALL];
    char event[F_BIG];
    char status[F_SMALL];
    char cred[F_MID];
    char grade[4];
    char note[F_BIG];
    int  line;
} Ev;

static char g_in[IN_CAP];
static char g_out[OUT_CAP];
static char g_line[IN_CAP];
static Ev   g_ev[MAX_EV];
static int  g_nev;

/* ---------- 基础工具（自写，无 libc） ---------- */

static int is_digit(char c) { return c >= '0' && c <= '9'; }

static int s_len(const char *t) { int n = 0; while (t[n]) n++; return n; }

static int s_eq(const char *a, const char *b) {
    while (*a && *b && *a == *b) { a++; b++; }
    return (*a == 0 && *b == 0) ? 1 : 0;
}

static int s_eq_n(const char *a, const char *b, int n) {
    int i;
    for (i = 0; i < n; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static int s_has(const char *hay, const char *needle) { /* 子串（字节级，UTF-8 安全） */
    int n = 0, h = 0, i;
    while (needle[n]) n++;
    if (n == 0) return 1;
    while (hay[h]) {
        for (i = 0; i < n && hay[h + i] && hay[h + i] == needle[i]; i++) {}
        if (i == n) return 1;
        h++;
    }
    return 0;
}

static void s_copy(char *dst, int cap, const char *src) {
    int i = 0;
    if (cap <= 0) return;
    while (src[i] && i < cap - 1) { dst[i] = src[i]; i++; }
    dst[i] = 0;
}

static void s_app(char *buf, int cap, const char *t) {
    int n = s_len(buf), m = s_len(t), i;
    for (i = 0; i < m && n + i < cap - 1; i++) buf[n + i] = t[i];
    buf[n + i] = 0;
}

static void int_to_str(int v, char *out) {  /* 正整数→十进制串（年份注记用） */
    char tmp[12];
    int n = 0, i;
    unsigned int u = (unsigned int)v;
    do { tmp[n++] = (char)('0' + (u % 10u)); u /= 10u; } while (u);
    for (i = 0; i < n; i++) out[i] = tmp[n - 1 - i];
    out[n] = 0;
}

typedef struct { char *p; int len; int cap; int overflow; } SB;

static void sb_init(SB *s, char *buf, int cap) {
    s->p = buf; s->len = 0; s->cap = cap; s->overflow = 0;
}

static void sb_bytes(SB *s, const char *b, int n) {
    int i;
    if (s->len + n > s->cap) { s->overflow = 1; return; }
    for (i = 0; i < n; i++) s->p[s->len + i] = b[i];
    s->len += n;
}

static void sb_str(SB *s, const char *t) {
    int n = 0;
    while (t[n]) n++;
    sb_bytes(s, t, n);
}

static void sb_int(SB *s, int v) {
    char tmp[12];
    int n = 0, neg = 0;
    unsigned int u;
    if (v < 0) { neg = 1; u = (unsigned int)(-v); } else { u = (unsigned int)v; }
    do { tmp[n++] = (char)('0' + (u % 10u)); u /= 10u; } while (u);
    if (neg) sb_str(s, "-");
    while (n > 0) { n--; sb_bytes(s, &tmp[n], 1); }
}

/* ---------- 时间认知层（与 timelayer.py 同表同语义） ---------- */

static const char *SEG_NAMES[8] = {"凌晨", "早晨", "上午", "中午", "下午", "傍晚", "夜晚", "深夜"};
static const int SEG_LO[8] = {0, 300, 480, 660, 780, 1020, 1140, 1380};
static const int SEG_HI[8] = {300, 480, 660, 780, 1020, 1140, 1380, 1440};

/* 叙事时间词（顺序与 Python 一致，长词优先） */
static const char *NARR_WORDS[18] = {
    "凌晨", "天亮", "清早", "早晨", "早上", "上午", "中午", "晌午", "午后",
    "下午", "傍晚", "黄昏", "入夜", "夜晚", "晚上", "深夜", "午夜", "夜"};
static const char *NARR_SEGS[18] = {
    "凌晨", "早晨", "早晨", "早晨", "早晨", "上午", "中午", "中午", "下午",
    "下午", "傍晚", "傍晚", "夜晚", "夜晚", "夜晚", "深夜", "深夜", "夜晚"};

typedef struct { const char *name; int s_md; int e_md; int cov2026; } Term;
static const Term TERMS[24] = {
    {"小寒", 105, 119, 1}, {"大寒", 120, 203, 1}, {"立春", 204, 217, 1}, {"雨水", 218, 304, 1},
    {"惊蛰", 305, 319, 1}, {"春分", 320, 404, 1}, {"清明", 405, 419, 1}, {"谷雨", 420, 504, 1},
    {"立夏", 505, 520, 1}, {"小满", 521, 604, 1}, {"芒种", 605, 620, 1}, {"夏至", 621, 706, 1},
    {"小暑", 707, 722, 1}, {"大暑", 723, 806, 1}, {"立秋", 807, 822, 1}, {"处暑", 823, 906, 1},
    {"白露", 907, 922, 1}, {"秋分", 923, 1007, 1}, {"寒露", 1008, 1022, 1}, {"霜降", 1023, 1106, 1},
    {"立冬", 1107, 1121, 1}, {"小雪", 1122, 1206, 1}, {"大雪", 1207, 1220, 0}, {"冬至", 1221, 104, 0}};

/* 与 Python timelayer.slot_of_text 等价：取首个机钟匹配，越界则落入叙事词表，查不出=未采到 */
static void slot_of_text(const char *t, char *slot, int scap, char *src, int rcap) {
    int i;
    for (i = 0; t[i]; i++) {
        if (t[i] == ':' && i >= 1 && is_digit(t[i - 1])) {
            int d1 = i - 1, d2 = i - 2, h;
            if (d2 >= 0 && is_digit(t[d2])) h = (t[d2] - '0') * 10 + (t[d1] - '0');
            else h = t[d1] - '0';
            if (is_digit(t[i + 1]) && is_digit(t[i + 2])) {
                int m = (t[i + 1] - '0') * 10 + (t[i + 2] - '0');
                if (h <= 23 && m <= 59) {
                    int mins = h * 60 + m, k;
                    for (k = 0; k < 8; k++) {
                        if (mins >= SEG_LO[k] && mins < SEG_HI[k]) {
                            s_copy(slot, scap, SEG_NAMES[k]);
                            s_copy(src, rcap, "机钟时刻查表");
                            return;
                        }
                    }
                }
            }
            break; /* Python re.search 只取首个匹配；首个不合用即弃，不再找第二个 */
        }
    }
    for (i = 0; i < 18; i++) {
        if (s_has(t, NARR_WORDS[i])) {
            s_copy(slot, scap, NARR_SEGS[i]);
            s_copy(src, rcap, "叙事时间词映射:");
            s_app(src, rcap, NARR_WORDS[i]);
            return;
        }
    }
    s_copy(slot, scap, "未采到");
    s_copy(src, rcap, "查不出");
}

/* regex 逐位仿真（Python timelayer.term_of_text 年份闸版同语义）：
 * 形 = (?<!\d)(?:(\d{3,4})-)?(\d{1,2})-(\d{1,2})(?!\d)
 * 逐位尝试，每位置先试带年份（{3,4} 先 4 后 3）再试无年份；组 {1,2} 贪婪+回退。
 * 命中即停（re.search 语义）。年份随结果回传（has_year/year）——
 * 年份闸（2026-12-02 修件三批·N-02）：显式年份非 2026 一律不套 2026 表。 */
static int try_md(const char *t, int k, int *mo, int *dy) {
    /* (\d{1,2})-(\d{1,2})(?!\d) 自 k 起；{1,2} 贪婪+回退 */
    int n = s_len(t), n1, n3;
    for (n1 = 2; n1 >= 1; n1--) {
        int ok = 1, z;
        for (z = 0; z < n1; z++) if (!is_digit(t[k + z])) { ok = 0; break; }
        if (!ok) continue;
        if (t[k + n1] != '-') continue;
        {
            int k2 = k + n1 + 1;
            for (n3 = 2; n3 >= 1; n3--) {
                int ok2 = 1;
                for (z = 0; z < n3; z++) if (!is_digit(t[k2 + z])) { ok2 = 0; break; }
                if (!ok2) continue;
                if (is_digit(t[k2 + n3])) continue;   /* (?\d) */
                {
                    int g1 = 0, g2 = 0;
                    for (z = 0; z < n1; z++) g1 = g1 * 10 + (t[k + z] - '0');
                    for (z = 0; z < n3; z++) g2 = g2 * 10 + (t[k2 + z] - '0');
                    *mo = g1; *dy = g2;
                    return 1;
                }
            }
        }
    }
    return 0;
}

static int regex_date(const char *t, int *year, int *has_year, int *mo, int *dy) {
    int i, n = s_len(t);
    for (i = 0; i < n; i++) {
        if (!is_digit(t[i]) || (i > 0 && is_digit(t[i - 1]))) continue;  /* (?<!\d) */
        /* 带年份：(?:(\d{3,4})-)? 先 4 位后 3 位 */
        {
            int ny;
            for (ny = 4; ny >= 3; ny--) {
                int ok = 1, z;
                if (i + ny >= n) continue;
                for (z = 0; z < ny; z++) if (!is_digit(t[i + z])) { ok = 0; break; }
                if (!ok || t[i + ny] != '-') continue;
                if (try_md(t, i + ny + 1, mo, dy)) {
                    int y = 0;
                    for (z = 0; z < ny; z++) y = y * 10 + (t[i + z] - '0');
                    *year = y; *has_year = 1;
                    return 1;
                }
            }
        }
        /* 无年份 */
        if (try_md(t, i, mo, dy)) { *year = 0; *has_year = 0; return 1; }
    }
    return 0;
}

/* regex (\d{1,2})月：首个匹配 */
static int regex_month(const char *t, int *mo) {
    int i, n = s_len(t);
    for (i = 0; i < n; i++) {
        if (is_digit(t[i])) {
            int n1;
            for (n1 = 2; n1 >= 1; n1--) {
                int g1 = 0, z, ok = 1;
                for (z = 0; z < n1; z++) if (!is_digit(t[i + z])) { ok = 0; break; }
                if (!ok) continue;
                if ((unsigned char)t[i + n1] == 0xE6 && (unsigned char)t[i + n1 + 1] == 0x9C &&
                    (unsigned char)t[i + n1 + 2] == 0x88) {  /* 「月」 */
                    for (z = 0; z < n1; z++) g1 = g1 * 10 + (t[i + z] - '0');
                    *mo = g1;
                    return 1;
                }
            }
            /* 无 lookbehind：逐位推进，与 re.search 逐位语义一致（数字游程内也试） */
        }
    }
    return 0;
}

/* 中文形：(?<!\d)(?:(\d{3,4})年)?(\d{1,2})月(\d{1,2})日? —— 与 Python 同语义（年可显可隐） */
static int regex_date_cn(const char *t, int *year, int *has_year, int *mo, int *dy) {
    /* UTF-8：年=E5 B9 B4，月=E6 9C 88，日=E6 97 A5 */
    int i, n = s_len(t);
    for (i = 0; i < n; i++) {
        if (!is_digit(t[i]) || (i > 0 && is_digit(t[i - 1]))) continue;
        {
            int ny;
            for (ny = 4; ny >= 3; ny--) {
                int ok = 1, z;
                if (i + ny + 2 >= n) continue;
                for (z = 0; z < ny; z++) if (!is_digit(t[i + z])) { ok = 0; break; }
                if (!ok) continue;
                if (!((unsigned char)t[i + ny] == 0xE5 && (unsigned char)t[i + ny + 1] == 0xB9 &&
                      (unsigned char)t[i + ny + 2] == 0xB4)) continue;  /* 「年」 */
                {
                    int k = i + ny + 3, n1;
                    for (n1 = 2; n1 >= 1; n1--) {
                        int ok2 = 1, z2;
                        for (z2 = 0; z2 < n1; z2++) if (!is_digit(t[k + z2])) { ok2 = 0; break; }
                        if (!ok2) continue;
                        if (!((unsigned char)t[k + n1] == 0xE6 && (unsigned char)t[k + n1 + 1] == 0x9C &&
                              (unsigned char)t[k + n1 + 2] == 0x88)) continue;  /* 「月」 */
                        {
                            int k2 = k + n1 + 3, n3;
                            for (n3 = 2; n3 >= 1; n3--) {
                                int ok3 = 1;
                                for (z2 = 0; z2 < n3; z2++) if (!is_digit(t[k2 + z2])) { ok3 = 0; break; }
                                if (!ok3) continue;
                                {   /* 日? 可选，无尾锚 */
                                    int g1 = 0, g2 = 0, y = 0;
                                    for (z2 = 0; z2 < n1; z2++) g1 = g1 * 10 + (t[k + z2] - '0');
                                    for (z2 = 0; z2 < n3; z2++) g2 = g2 * 10 + (t[k2 + z2] - '0');
                                    for (z2 = 0; z2 < ny; z2++) y = y * 10 + (t[i + z2] - '0');
                                    *mo = g1; *dy = g2; *year = y; *has_year = 1;
                                    return 1;
                                }
                            }
                        }
                    }
                }
            }
        }
        /* 无年份 */
        {
            int n1;
            for (n1 = 2; n1 >= 1; n1--) {
                int ok = 1, z;
                for (z = 0; z < n1; z++) if (!is_digit(t[i + z])) { ok = 0; break; }
                if (!ok) continue;
                if (!((unsigned char)t[i + n1] == 0xE6 && (unsigned char)t[i + n1 + 1] == 0x9C &&
                      (unsigned char)t[i + n1 + 2] == 0x88)) continue;
                {
                    int k2 = i + n1 + 3, n3;
                    for (n3 = 2; n3 >= 1; n3--) {
                        int ok3 = 1, z2;
                        for (z2 = 0; z2 < n3; z2++) if (!is_digit(t[k2 + z2])) { ok3 = 0; break; }
                        if (!ok3) continue;
                        {
                            int g1 = 0, g2 = 0;
                            for (z2 = 0; z2 < n1; z2++) g1 = g1 * 10 + (t[i + z2] - '0');
                            for (z2 = 0; z2 < n3; z2++) g2 = g2 * 10 + (t[k2 + z2] - '0');
                            *mo = g1; *dy = g2; *year = 0; *has_year = 0;
                            return 1;
                        }
                    }
                }
            }
        }
    }
    return 0;
}

static void term_of_text(const char *t, char *term, int tcap,
                         char *src, int scap, char *cand, int ccap) {
    int mo = 0, dy = 0, year = 0, has_year = 0;
    cand[0] = 0;
    if (regex_date(t, &year, &has_year, &mo, &dy) ||
        regex_date_cn(t, &year, &has_year, &mo, &dy)) {
        if (!(mo >= 1 && mo <= 12 && dy >= 1 && dy <= 31)) {
            s_copy(term, tcap, "未采到");
            s_copy(src, scap, "查不出");
            return;
        }
        {
            int v = mo * 100 + dy, k;
            for (k = 0; k < 24; k++) {
                int lo = TERMS[k].s_md, hi = TERMS[k].e_md, in_span;
                in_span = (lo <= hi) ? (v >= lo && v <= hi) : (v >= lo || v <= hi);
                if (in_span) {
                    if (has_year && year != 2026) {
                        /* 年份闸（2026-12-02 修件三批·N-02）：显式年份超采样范围
                           （表仅 2026 实况）→ 未采到，候选只列不采（禁编） */
                        char yb[12];
                        int_to_str(year, yb);
                        s_copy(term, tcap, "未采到");
                        s_copy(src, scap, "查不出");
                        s_copy(cand, ccap, "候选:");
                        s_app(cand, ccap, TERMS[k].name);
                        s_app(cand, ccap, "(");
                        s_app(cand, ccap, yb);
                        s_app(cand, ccap, "年超出采样范围(表仅2026实况)，不采)");
                    } else if (TERMS[k].cov2026) {
                        s_copy(term, tcap, TERMS[k].name);
                        s_copy(src, scap, "日期查节气表(2026实况)");
                    } else {
                        s_copy(term, tcap, "未采到");
                        s_copy(src, scap, "查不出");
                        s_copy(cand, ccap, "候选:");
                        s_app(cand, ccap, TERMS[k].name);
                        s_app(cand, ccap, "(仅有2025行，不采)");
                    }
                    return;
                }
            }
            s_copy(term, tcap, "未采到");
            s_copy(src, scap, "查不出");
        }
        return;
    }
    if (regex_month(t, &mo) && mo >= 1 && mo <= 12) {
        int k, cnt = 0;
        char names[128];
        names[0] = 0;
        for (k = 0; k < 24; k++) {
            int s_m = TERMS[k].s_md / 100, e_m = TERMS[k].e_md / 100;
            if (s_m == mo || e_m == mo) {
                if (cnt == 0) s_copy(names, 128, TERMS[k].name);
                else { s_app(names, 128, "|"); s_app(names, 128, TERMS[k].name); }
                cnt++;
            }
        }
        s_copy(term, tcap, "未采到");
        s_copy(src, scap, "查不出");
        if (cnt > 1) {
            s_copy(cand, ccap, "候选:");
            s_app(cand, ccap, names);
            s_app(cand, ccap, "(月内多气，不采)");
        } else if (cnt == 1) {
            s_copy(cand, ccap, "候选:");
            s_app(cand, ccap, names);
            s_app(cand, ccap, "(月内区间未定，不采)");
        }
        return;
    }
    s_copy(term, tcap, "未采到");
    s_copy(src, scap, "查不出");
}

/* ---------- JSONL 解析（只动记录解析；时间/节气段不动） ---------- */

typedef struct {
    char text[F_BIG];
    int is_null;
} JsonValue;

static void json_ws(const char **p) {
    while (**p == ' ' || **p == '\t' || **p == '\n' || **p == '\r') (*p)++;
}

static int json_hex4(const char **p, unsigned int *out) {
    int i;
    unsigned int v = 0;
    for (i = 0; i < 4; i++) {
        char c = (*p)[i];
        unsigned int d;
        if (c >= '0' && c <= '9') d = (unsigned int)(c - '0');
        else if (c >= 'a' && c <= 'f') d = (unsigned int)(c - 'a' + 10);
        else if (c >= 'A' && c <= 'F') d = (unsigned int)(c - 'A' + 10);
        else return 0;
        v = v * 16 + d;
    }
    *p += 4;
    *out = v;
    return 1;
}

static void json_utf8(char *out, int cap, int *n, unsigned int cp) {
    if (cp == 0) return;
    if (cp < 0x80) {
        if (*n < cap - 1) out[(*n)++] = (char)cp;
    } else if (cp < 0x800) {
        if (*n + 2 < cap) {
            out[(*n)++] = (char)(0xc0 | (cp >> 6));
            out[(*n)++] = (char)(0x80 | (cp & 0x3f));
        }
    } else if (cp < 0x10000) {
        if (*n + 3 < cap) {
            out[(*n)++] = (char)(0xe0 | (cp >> 12));
            out[(*n)++] = (char)(0x80 | ((cp >> 6) & 0x3f));
            out[(*n)++] = (char)(0x80 | (cp & 0x3f));
        }
    } else {
        if (*n + 4 < cap) {
            out[(*n)++] = (char)(0xf0 | (cp >> 18));
            out[(*n)++] = (char)(0x80 | ((cp >> 12) & 0x3f));
            out[(*n)++] = (char)(0x80 | ((cp >> 6) & 0x3f));
            out[(*n)++] = (char)(0x80 | (cp & 0x3f));
        }
    }
}

static int json_string(const char **p, char *out, int cap) {
    int n = 0;
    if (**p != '"') return 0;
    (*p)++;
    while (**p && **p != '"') {
        unsigned char c = (unsigned char)**p;
        if (c < 0x20) return 0;
        if (c != '\\') {
            if (n < cap - 1) out[n++] = **p;
            (*p)++;
            continue;
        }
        (*p)++;
        c = (unsigned char)**p;
        if (!c) return 0;
        if (c == 'u') {
            unsigned int cp, low;
            (*p)++;
            if (!json_hex4(p, &cp)) return 0;
            if (cp >= 0xd800 && cp <= 0xdbff) {
                if ((*p)[0] != '\\' || (*p)[1] != 'u') return 0;
                *p += 2;
                if (!json_hex4(p, &low) || low < 0xdc00 || low > 0xdfff) return 0;
                cp = 0x10000 + ((cp - 0xd800) << 10) + (low - 0xdc00);
            } else if (cp >= 0xdc00 && cp <= 0xdfff) {
                return 0;
            }
            json_utf8(out, cap, &n, cp);
            continue;
        }
        if (c == 'b') c = '\b';
        else if (c == 'f') c = '\f';
        else if (c == 'n') c = '\n';
        else if (c == 'r') c = '\r';
        else if (c == 't') c = '\t';
        else if (c != '"' && c != '\\' && c != '/') return 0;
        if (n < cap - 1) out[n++] = (char)c;
        (*p)++;
    }
    if (**p != '"') return 0;
    (*p)++;
    out[n] = 0;
    return 1;
}

static int json_value(const char **p, JsonValue *v, int depth);

static int json_container(const char **p, JsonValue *v, int depth, char close) {
    int is_object = close == '}';
    (*p)++;
    json_ws(p);
    if (**p == close) { (*p)++; s_copy(v->text, F_BIG, is_object ? "{}" : "[]"); return 1; }
    if (depth >= 64) return 0;
    for (;;) {
        char key[64];
        JsonValue item;
        if (is_object) {
            if (!json_string(p, key, sizeof(key))) return 0;
            json_ws(p);
            if (**p != ':') return 0;
            (*p)++;
        }
        if (!json_value(p, &item, depth + 1)) return 0;
        json_ws(p);
        if (**p == ',') { (*p)++; json_ws(p); continue; }
        if (**p == close) { (*p)++; s_copy(v->text, F_BIG, is_object ? "{}" : "[]"); return 1; }
        return 0;
    }
}

static int json_value(const char **p, JsonValue *v, int depth) {
    int n = 0;
    v->text[0] = 0;
    v->is_null = 0;
    json_ws(p);
    if (**p == '"') return json_string(p, v->text, F_BIG);
    if (**p == '{') return json_container(p, v, depth, '}');
    if (**p == '[') return json_container(p, v, depth, ']');
    if (s_eq_n(*p, "true", 4)) { *p += 4; s_copy(v->text, F_BIG, "True"); return 1; }
    if (s_eq_n(*p, "false", 5)) { *p += 5; s_copy(v->text, F_BIG, "False"); return 1; }
    if (s_eq_n(*p, "null", 4)) { *p += 4; v->is_null = 1; return 1; }
    if (**p == '-') {
        v->text[n++] = '-';
        (*p)++;
    }
    if (**p == '0') {
        v->text[n++] = *(*p)++;
    } else if (**p >= '1' && **p <= '9') {
        while (**p >= '0' && **p <= '9') {
            if (n < F_BIG - 1) v->text[n++] = **p;
            (*p)++;
        }
    } else {
        return 0;
    }
    if (**p == '.') {
        v->text[n++] = *(*p)++;
        if (**p < '0' || **p > '9') return 0;
        while (**p >= '0' && **p <= '9') {
            if (n < F_BIG - 1) v->text[n++] = **p;
            (*p)++;
        }
    }
    if (**p == 'e' || **p == 'E') {
        v->text[n++] = *(*p)++;
        if (**p == '+' || **p == '-') v->text[n++] = *(*p)++;
        if (**p < '0' || **p > '9') return 0;
        while (**p >= '0' && **p <= '9') {
            if (n < F_BIG - 1) v->text[n++] = **p;
            (*p)++;
        }
    }
    v->text[n] = 0;
    return 1;
}

static int field_slot(const char *key) {
    if (s_eq(key, "id")) return 0;
    if (s_eq(key, "time")) return 1;
    if (s_eq(key, "kind")) return 2;
    if (s_eq(key, "event")) return 3;
    if (s_eq(key, "status")) return 4;
    if (s_eq(key, "cred")) return 5;
    if (s_eq(key, "grade")) return 6;
    if (s_eq(key, "note")) return 7;
    return -1;
}

static void clean_ascii(char *s) {
    int a = 0, b = s_len(s), i;
    while (s[a] == ' ' || s[a] == '\t' || s[a] == '\n' || s[a] == '\r') a++;
    while (b > a && (s[b - 1] == ' ' || s[b - 1] == '\t' || s[b - 1] == '\n' || s[b - 1] == '\r')) b--;
    for (i = 0; a + i < b; i++) s[i] = s[a + i];
    s[i] = 0;
}

static void set_field(Ev *e, int slot, const JsonValue *v) {
    char text[F_BIG];
    s_copy(text, F_BIG, v->is_null && slot >= 5 ? "" : (v->is_null ? "None" : v->text));
    clean_ascii(text);
    if (slot == 0) s_copy(e->id, F_SMALL, text);
    else if (slot == 1) s_copy(e->time, F_MID, text);
    else if (slot == 2) s_copy(e->kind, F_SMALL, text);
    else if (slot == 3) s_copy(e->event, F_BIG, text);
    else if (slot == 4) s_copy(e->status, F_SMALL, text);
    else if (slot == 5) s_copy(e->cred, F_MID, text);
    else if (slot == 6) s_copy(e->grade, 4, text);
    else if (slot == 7) s_copy(e->note, F_BIG, text);
}

static int json_event(const char *line, Ev *e, int *seen) {
    const char *p = line;
    int slot;
    for (slot = 0; slot < 8; slot++) seen[slot] = 0;
    json_ws(&p);
    if (*p != '{') return 0;
    p++;
    json_ws(&p);
    if (*p == '}') { p++; json_ws(&p); return *p == 0; }
    for (;;) {
        char key[64];
        JsonValue value;
        if (!json_string(&p, key, sizeof(key))) return 0;
        json_ws(&p);
        if (*p != ':') return 0;
        p++;
        if (!json_value(&p, &value, 1)) return 0;
        slot = field_slot(key);
        if (slot >= 0) { set_field(e, slot, &value); seen[slot] = 1; }
        json_ws(&p);
        if (*p == ',') { p++; json_ws(&p); continue; }
        if (*p == '}') {
            p++;
            json_ws(&p);
            return *p == 0;
        }
        return 0;
    }
}

static const char *STATUS_V[6] = {"完成", "进行中", "未达", "悬停", "作废", "更正"};

/* ---------- 轴装载 ---------- */

static int load_axis(const char *text, int text_len, char *err, int errcap) {
    int pos = 0, line_no = 0;
    g_nev = 0;
    while (pos < text_len) {
        int start = pos, end, l;
        int seen[8];
        line_no++;
        while (pos < text_len && text[pos] != '\n' && text[pos] != '\r') pos++;
        end = pos;
        if (pos < text_len && text[pos] == '\r') pos++;
        if (pos < text_len && text[pos] == '\n') pos++;
        l = end - start;
        if (l == 0) continue;
        if (l >= IN_CAP) { s_copy(err, errcap, "E05 JSON 解析失败"); return -5; }
        for (int i = 0; i < l; i++) g_line[i] = text[start + i];
        g_line[l] = 0;
        {
            const char *q = g_line;
            int blank = 1;
            while (*q) {
                if (*q != ' ' && *q != '\t' && *q != '\n' && *q != '\r') { blank = 0; break; }
                q++;
            }
            if (blank) continue;
        }
        if (g_nev >= MAX_EV) { s_copy(err, errcap, "E05 轴行数超上限"); return -5; }
        {
            Ev *e = &g_ev[g_nev];
            int k, id_len, id_ok = 1;
            if (!json_event(g_line, e, seen)) { s_copy(err, errcap, "E05 JSON 解析失败"); return -5; }
            e->line = line_no;
            if (!seen[0]) { s_copy(err, errcap, "E02 缺字段 id"); return -2; }
            for (k = 1; k <= 6; k++) {
                if (!seen[k]) {
                    if (k == 1) s_copy(err, errcap, "E02 缺字段 time");
                    else if (k == 2) s_copy(err, errcap, "E02 缺字段 kind");
                    else if (k == 3) s_copy(err, errcap, "E02 缺字段 event");
                    else if (k == 4) s_copy(err, errcap, "E02 缺字段 status");
                    else if (k == 5) s_copy(err, errcap, "E02 缺字段 cred");
                    else s_copy(err, errcap, "E02 缺字段 grade");
                    return -2;
                }
            }
            id_len = s_len(e->id);
            if (id_len < 1 || id_len > 32) id_ok = 0;
            for (k = 0; k < id_len; k++) {
                if (e->id[k] == ',' || e->id[k] == ' ' || e->id[k] == '\t' ||
                    e->id[k] == '\n' || e->id[k] == '\r') id_ok = 0;
            }
            if (!id_ok) { s_copy(err, errcap, "E05 T号非法"); return -5; }
            if (!(s_eq(e->grade, "A") || s_eq(e->grade, "B") || s_eq(e->grade, "C"))) {
                s_copy(err, errcap, "E03 证据级非法"); return -3;
            }
            for (k = 0; k < 6; k++) if (s_eq(e->status, STATUS_V[k])) break;
            if (k == 6) { s_copy(err, errcap, "E06 状态词非法"); return -6; }
            for (k = 0; k < g_nev; k++) {
                if (s_eq(g_ev[k].id, e->id)) { s_copy(err, errcap, "E07 T号重复"); return -7; }
            }
            g_nev++;
        }
    }
    if (g_nev == 0) { s_copy(err, errcap, "E01 无有效轴行"); return -1; }
    return 0;
}

/* ---------- ids 串（cap=8，与 Python _ids_str 同规） ---------- */

static void ids_str(const int *idx, int n, char *out, int cap) {
    SB s;
    int i;
    sb_init(&s, out, cap);
    for (i = 0; i < n && i < 8; i++) {
        if (i > 0) sb_str(&s, "/");
        sb_str(&s, g_ev[idx[i]].id);
    }
    if (n > 8) {
        sb_str(&s, " 等");
        sb_int(&s, n - 8);
        sb_str(&s, "行");
    }
    out[s.len] = 0;
}

/* ---------- gen-journal（模板与 engine.py 逐字对齐） ---------- */

static int kind_in(const char *k, const char *set[], int nset) {
    int i;
    for (i = 0; i < nset; i++) if (s_eq(k, set[i])) return 1;
    return 0;
}

static const char *GRIEF[10] = {"裂缝", "刺痛", "崩塌", "回归", "回正", "摇摆", "荣光", "坠落", "伤", "爆发"};
static const char *DECIDE[8] = {"决策", "复仇", "行动", "爆发", "回归", "摇摆", "回正", "转折"};
static const char *COUNTER[3] = {"混迹", "自大", "复仇"};

static void gen_journal(void) {
    static int gfirst[MAX_EV];
    static int gnext[MAX_EV];
    static int gtail[MAX_EV];
    int ngroups = 0, i, gi;
    for (i = 0; i < g_nev; i++) {
        gnext[i] = -1;
        for (gi = 0; gi < ngroups; gi++) {
            if (s_eq(g_ev[gfirst[gi]].time, g_ev[i].time)) break;
        }
        if (gi == ngroups) {
            gfirst[ngroups] = i; gtail[ngroups] = i;
            ngroups++;
        } else {
            gnext[gtail[gi]] = i;
            gtail[gi] = i;
        }
    }
    {
        SB s;
        sb_init(&s, g_out, OUT_CAP);
        for (gi = 0; gi < ngroups; gi++) {
            char slot[24], ssrc[64], term[24], tsrc[64], cand[128];
            char idbuf[512];
            int members[MAX_EV], nm = 0, i2, pick = -1;
            i2 = gfirst[gi];
            while (i2 >= 0) { members[nm++] = i2; i2 = gnext[i2]; }
            slot_of_text(g_ev[gfirst[gi]].time, slot, 24, ssrc, 64);
            term_of_text(g_ev[gfirst[gi]].time, term, 24, tsrc, 64, cand, 128);
            if (gi > 0) sb_str(&s, "\n");
            sb_str(&s, "# 自叙事账 【");
            sb_str(&s, g_ev[gfirst[gi]].time);
            sb_str(&s, " ");
            sb_str(&s, slot);
            sb_str(&s, "·");
            sb_str(&s, term);
            sb_str(&s, "】（生成时刻=机钟注入：");
            sb_str(&s, g_in + IN_CAP - 512); /* now 暂存区 */
            sb_str(&s, "）\n> 双轨推导：");
            sb_str(&s, g_ev[gfirst[gi]].time);
            sb_str(&s, " → ");
            sb_str(&s, slot);
            sb_str(&s, "（");
            sb_str(&s, ssrc);
            sb_str(&s, "）｜节气：");
            sb_str(&s, term);
            sb_str(&s, "（");
            sb_str(&s, tsrc);
            if (cand[0]) { sb_str(&s, "；"); sb_str(&s, cand); }
            sb_str(&s, "）\n> 轴源：");
            sb_str(&s, g_in + IN_CAP - 768); /* axis_name 暂存区 */
            sb_str(&s, "（组内 ");
            sb_int(&s, nm);
            sb_str(&s, " 行）\n");

            sb_str(&s, "\n**一、做了什么**\n");
            for (i2 = 0; i2 < nm; i2++) {
                Ev *e = &g_ev[members[i2]];
                sb_int(&s, i2 + 1);
                sb_str(&s, ". ");
                sb_str(&s, e->event);
                sb_str(&s, "（");
                sb_str(&s, e->kind);
                sb_str(&s, "·");
                sb_str(&s, e->status);
                sb_str(&s, "）——");
                sb_str(&s, e->cred[0] ? e->cred : "无");
                sb_str(&s, "/");
                sb_str(&s, e->grade);
                sb_str(&s, "，轴行 ");
                sb_str(&s, e->id);
                sb_str(&s, "（file:");
                sb_str(&s, g_in + IN_CAP - 768);
                sb_str(&s, "#L");
                sb_int(&s, e->line);
                sb_str(&s, "）\n");
            }

            sb_str(&s, "\n**二、学了什么**\n");
            for (i2 = nm - 1; i2 >= 0; i2--) {
                Ev *e = &g_ev[members[i2]];
                if (e->note[0] && kind_in(e->kind, GRIEF, 10)) { pick = members[i2]; break; }
            }
            if (pick < 0) {
                for (i2 = nm - 1; i2 >= 0; i2--) {
                    if (g_ev[members[i2]].note[0]) { pick = members[i2]; break; }
                }
            }
            if (pick < 0) {
                sb_str(&s, "- 〔未采到〕本组无备注可引（未达如实）\n");
            } else {
                sb_str(&s, "- ");
                sb_str(&s, g_ev[pick].note);
                sb_str(&s, "（轴行 ");
                sb_str(&s, g_ev[pick].id);
                sb_str(&s, " 备注原句）\n");
            }

            sb_str(&s, "\n**三、选了什么**\n");
            {
                int picks[3], np = 0, last = -1;
                for (i2 = 0; i2 < nm && np < 3; i2++) {
                    if (kind_in(g_ev[members[i2]].kind, DECIDE, 8)) picks[np++] = members[i2];
                }
                if (np == 0) {
                    sb_str(&s, "- 〔未采到〕本组无决策类事件\n");
                } else {
                    last = picks[np - 1];
                    for (i2 = 0; i2 < np; i2++) {
                        Ev *e = &g_ev[picks[i2]];
                        sb_str(&s, "- ");
                        sb_str(&s, e->id);
                        sb_str(&s, "：");
                        sb_str(&s, e->event);
                        sb_str(&s, "——理由：");
                        sb_str(&s, e->note[0] ? e->note : "〔未采到〕");
                        sb_str(&s, "\n");
                    }
                    {
                        int c = -1, i3;
                        for (i3 = 0; i3 < nm; i3++) {
                            if (members[i3] == last) break;
                            if (kind_in(g_ev[members[i3]].kind, COUNTER, 3)) c = members[i3];
                        }
                        if (c >= 0) {
                            sb_str(&s, "- 弃了什么：");
                            sb_str(&s, g_ev[c].kind);
                            sb_str(&s, "·");
                            sb_str(&s, g_ev[c].event);
                            sb_str(&s, "（轴行 ");
                            sb_str(&s, g_ev[c].id);
                            sb_str(&s, "）\n");
                        } else {
                            sb_str(&s, "- 弃了什么：〔未采到〕轴上无弃项记录\n");
                        }
                    }
                }
            }

            sb_str(&s, "\n**四、未达（本节禁空）**\n");
            {
                int l1[MAX_EV], n1 = 0, l2[MAX_EV], n2 = 0, l3[MAX_EV], n3 = 0, l4[MAX_EV], n4 = 0;
                int seq = 0;
                for (i2 = 0; i2 < nm; i2++) {
                    Ev *e = &g_ev[members[i2]];
                    if (!s_eq(e->status, "完成")) l1[n1++] = members[i2];
                    if (e->cred[0] == 0 || s_has(e->cred, "无")) l2[n2++] = members[i2];
                    if (s_eq(e->grade, "C")) l3[n3++] = members[i2];
                    if (e->note[0] == 0) l4[n4++] = members[i2];
                }
                if (n1) { seq++; ids_str(l1, n1, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 未完成：轴行 "); sb_str(&s, idbuf); sb_str(&s, "（状态≠完成）\n"); }
                if (n2) { seq++; ids_str(l2, n2, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 凭证缺失：轴行 "); sb_str(&s, idbuf); sb_str(&s, "（凭证出处=无/空）\n"); }
                if (n3) { seq++; ids_str(l3, n3, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 待验：轴行 "); sb_str(&s, idbuf); sb_str(&s, "（证据级 C，不升级来源档）\n"); }
                if (n4) { seq++; ids_str(l4, n4, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 旁白缺：轴行 "); sb_str(&s, idbuf); sb_str(&s, "（备注空缺）\n"); }
                if (seq == 0) {
                    sb_str(&s, "1. 未检出未达项：状态/凭证/证据级/备注四项校验全过（");
                    sb_int(&s, nm);
                    sb_str(&s, " 行）——未达节禁空，此行为判定记录，留待复核。\n");
                }

                sb_str(&s, "\n**五、明日改什么**\n");
                seq = 0;
                if (n1) { seq++; ids_str(l1, n1, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 销未完成：轴行 "); sb_str(&s, idbuf); sb_str(&s, " 跟进状态，完成才销账\n"); }
                if (n2) { seq++; ids_str(l2, n2, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 补凭证锚：轴行 "); sb_str(&s, idbuf); sb_str(&s, " 补出处指针，补不上维持待验\n"); }
                if (n3) { seq++; ids_str(l3, n3, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 证据级 C 共 "); sb_int(&s, n3); sb_str(&s, " 行（"); sb_str(&s, idbuf); sb_str(&s, "）维持待验，新凭证到再评\n"); }
                if (n4) { seq++; ids_str(l4, n4, idbuf, 512); sb_int(&s, seq); sb_str(&s, ". 补备注旁白：轴行 "); sb_str(&s, idbuf); sb_str(&s, "\n"); }
                if (seq == 0) sb_str(&s, "1. 复核判定记录：抽 3 行重验凭证锚（机械可复跑）\n");
            }
        }
        if (s.overflow) { g_out[0] = 'X'; g_out[1] = 0; return; }
        g_out[s.len] = 0;
    }
}

static void gen_validate(void) {
    int a = 0, b = 0, c = 0, i, j;
    int miss[MAX_EV], nm = 0, nonote[MAX_EV], nn = 0;
    int slot_miss = 0, term_miss = 0, uniq = 0;
    SB s;
    char idbuf[512], slot[24], ssrc[64], term[24], tsrc[64], cand[128];
    for (i = 0; i < g_nev; i++) {
        Ev *e = &g_ev[i];
        if (s_eq(e->grade, "A")) a++;
        else if (s_eq(e->grade, "B")) b++;
        else c++;
        if (e->cred[0] == 0 || s_has(e->cred, "无")) miss[nm++] = i;
        if (e->note[0] == 0) nonote[nn++] = i;
        slot_of_text(e->time, slot, 24, ssrc, 64);
        if (s_eq(slot, "未采到")) slot_miss++;
        term_of_text(e->time, term, 24, tsrc, 64, cand, 128);
        if (s_eq(term, "未采到")) term_miss++;
    }
    for (i = 0; i < g_nev; i++) {
        int seen = 0;
        for (j = 0; j < i; j++) if (s_eq(g_ev[j].id, g_ev[i].id)) { seen = 1; break; }
        if (!seen) uniq++;
    }
    sb_init(&s, g_out, OUT_CAP);
    sb_str(&s, "轴件校验报告：");
    sb_str(&s, g_in + IN_CAP - 768);
    sb_str(&s, "｜");
    sb_int(&s, g_nev);
    sb_str(&s, " 行\n- T号唯一：");
    sb_int(&s, uniq);
    sb_str(&s, "/");
    sb_int(&s, g_nev);
    sb_str(&s, "\n- 证据级分布：A=");
    sb_int(&s, a);
    sb_str(&s, " B=");
    sb_int(&s, b);
    sb_str(&s, " C=");
    sb_int(&s, c);
    sb_str(&s, "\n- 凭证缺失：");
    sb_int(&s, nm);
    sb_str(&s, " 行（");
    ids_str(miss, nm, idbuf, 512);
    sb_str(&s, nm ? idbuf : "无");
    sb_str(&s, "）\n- 备注空缺：");
    sb_int(&s, nn);
    sb_str(&s, " 行（");
    ids_str(nonote, nn, idbuf, 512);
    sb_str(&s, nn ? idbuf : "无");
    sb_str(&s, "）\n- 双轨可推导：时段未采到 ");
    sb_int(&s, slot_miss);
    sb_str(&s, " 行｜节气未采到 ");
    sb_int(&s, term_miss);
    sb_str(&s, " 行\n结论：");
    sb_str(&s, (nm || nn) ? "WARN（未达项见上）\n" : "PASS\n");
    g_out[s.len] = 0;
}

/* ---------- 导出面（JS wrapper 调用） ---------- */

char *xzntv_in_ptr(void) { return g_in; }
char *xzntv_out_ptr(void) { return g_out; }

int xzntv_load(int in_len) {
    char err[64];
    int r;
    if (in_len < 0 || in_len >= IN_CAP - 1024) return -9;
    g_in[in_len] = 0;
    r = load_axis(g_in, in_len, err, 64);
    return r;
}

/* now 与 axis_name 放输入尾部暂存区（IN_CAP-512 / IN_CAP-768），由 wrapper 拷入 */
void xzntv_set_meta(const char *now, const char *name) {
    s_copy(g_in + IN_CAP - 512, 512, now);
    s_copy(g_in + IN_CAP - 768, 256, name);
}

int xzntv_gen_journal(int in_len) {
    int r = xzntv_load(in_len);
    if (r != 0) return r;
    gen_journal();
    return s_len(g_out);
}

int xzntv_validate(int in_len) {
    int r = xzntv_load(in_len);
    if (r != 0) return r;
    gen_validate();
    return s_len(g_out);
}

int xzntv_nev(void) { return g_nev; }
