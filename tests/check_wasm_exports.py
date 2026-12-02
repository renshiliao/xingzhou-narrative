#!/usr/bin/env python3
"""校验 WASM xzntv_* 函数导出面恰为七口；memory 导出按接口需要放行。"""

import sys


EXPECTED = {
    "xzntv_in_ptr", "xzntv_out_ptr", "xzntv_load", "xzntv_set_meta",
    "xzntv_gen_journal", "xzntv_validate", "xzntv_nev",
}


def uleb(data, pos):
    value = 0
    shift = 0
    while True:
        if pos >= len(data) or shift > 35:
            raise ValueError("bad LEB128")
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7f) << shift
        if not byte & 0x80:
            return value, pos
        shift += 7


def exports(path):
    data = open(path, "rb").read()
    if data[:4] != b"\x00asm" or data[4:8] != b"\x01\x00\x00\x00":
        raise ValueError("not wasm32")
    pos = 8
    found = []
    while pos < len(data):
        section_id = data[pos]
        pos += 1
        size, pos = uleb(data, pos)
        end = pos + size
        if end > len(data):
            raise ValueError("section overflow")
        if section_id == 7:
            count, cursor = uleb(data, pos)
            for _ in range(count):
                name_len, cursor = uleb(data, cursor)
                name = data[cursor:cursor + name_len].decode("utf-8")
                cursor += name_len
                if cursor >= end:
                    raise ValueError("export overflow")
                kind = data[cursor]
                cursor += 1
                _, cursor = uleb(data, cursor)
                found.append((name, kind))
        pos = end
    return found


def main(argv):
    if len(argv) != 2:
        print("usage: check_wasm_exports.py <xzntv_core.wasm>", file=sys.stderr)
        return 2
    try:
        found = exports(argv[1])
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print("FAIL wasm export parse: %s" % e)
        return 1
    functions = {name for name, kind in found if kind == 0}
    memories = [name for name, kind in found if kind == 2]
    if functions != EXPECTED or memories != ["memory"]:
        print("FAIL wasm exports functions=%s memories=%s" % (sorted(functions), memories))
        return 1
    print("PASS wasm exports exactly seven xzntv functions + memory")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
