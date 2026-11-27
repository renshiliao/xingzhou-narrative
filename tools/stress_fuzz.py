# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 任世燎
# 改动标注（AGPL §5(a)(b)）：2026-11-27 新增：首发新增件（无上游基线可 diff）
"""压测③：恶意输入容错。逐例喂 CLI：断言 不崩（无 Traceback）/带码退出/限时 5s。"""

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
TMP = os.path.join(HERE, "..", "压测", "out", "fuzz")
os.makedirs(TMP, exist_ok=True)

GOOD = {"id": "T1", "time": "2026-11-24 23:13", "kind": "荣光", "event": "e",
        "status": "完成", "cred": "c", "grade": "A", "note": "n"}


def J(o):
    return (json.dumps(o, ensure_ascii=False) + "\n").encode("utf-8")


def case(name, data, cmd="validate"):
    path = os.path.join(TMP, name.replace("/", "_"))
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    t0 = time.perf_counter()
    p = subprocess.run([sys.executable, "-m", "xzntv", cmd, "--axis", path],
                       cwd=SRC, capture_output=True, timeout=10)
    dt = time.perf_counter() - t0
    ok = p.returncode in (0, 2) and b"Traceback" not in p.stderr and dt < 5
    print("%s %-34s rc=%d %.2fs %s" % ("PASS" if ok else "FAIL", name, p.returncode, dt,
                                       p.stderr.decode("utf-8", "replace").strip()[:60]))
    return ok


def main():
    results = []
    results.append(case("二进制垃圾", bytes(range(256)) * 40))
    results.append(case("无效UTF8", b"\xff\xfe\x00{" + b'"id":"T1"}\n' * 3))
    results.append(case("NUL字节", b'{"id":"T1\x00","time":"x"}\n'))
    results.append(case("巨型字段5MB", b'{"id":"T1","time":"x","kind":"k","event":"' + b"A" * (5 * 1024 * 1024) + '","status":"完成","cred":"c","grade":"A"}\n'.encode("utf-8")))
    results.append(case("巨型单行10MB", b'{"id":"' + b"T" * (10 * 1024 * 1024) + b'"}\n'))
    results.append(case("6万行轴", b"".join(J(dict(GOOD, id="S%d" % i)) for i in range(60000))))
    results.append(case("重复T号", J(GOOD) + J(GOOD)))
    results.append(case("缺字段", b'{"id":"T2","time":"x"}\n'))
    results.append(case("坏JSON嵌套", b'{"id":"T1","time":{"a":{"b":1}}}\n'))
    results.append(case("数组行", b'[1,2,3]\n'))
    results.append(case("grade小写", J(dict(GOOD, grade="a"))))
    results.append(case("grade浮点", J(dict(GOOD, grade=1.0))))
    results.append(case("status乱写", J(dict(GOOD, status="已完成啦"))))
    results.append(case("note为null", J(dict(GOOD, note=None))))
    results.append(case("模板注入", J(dict(GOOD, event="{{__import__('os').system('id')}} {% print x %}"))))
    results.append(case("格式串", J(dict(GOOD, event="%s%s%n%x {{.}} ${jndi:ldap://x}"))))
    results.append(case("SQL注入样", J(dict(GOOD, event="'; DROP TABLE users;--"))))
    results.append(case("路径穿越串", J(dict(GOOD, cred="../../../../etc/passwd"))))
    results.append(case("XSS串", J(dict(GOOD, event="<script>alert(1)</script>"))))
    results.append(case("控制字符", J(dict(GOOD, event="a\x01\x02\x1b[31m\x07b"))))
    results.append(case("CRLF注入", J(dict(GOOD, note="a\r\nSet-Cookie: x=1\r\n\r\n"))))
    results.append(case("组合字符炸弹", J(dict(GOOD, event="Z" + "\u0301" * 2000))))
    results.append(case("RTL覆盖", J(dict(GOOD, event="abc\u202edanger\u202c"))))
    results.append(case("emoji洪水", J(dict(GOOD, event="\U0001f600" * 2000))))
    results.append(case("全空白", "   \n\t\n"))
    results.append(case("只有表头", "T号,机械时间,类,事件,状态,凭证出处,证据级,备注\n"))
    results.append(case("CSV列错位", "T1,x,k,e,完成,c,A,note,extra,more,cols\n"))
    results.append(case("CSV缺锚", "T1,x,k,e,完成,c,note\n"))
    results.append(case("JSON超深嵌套", b'{"id":"T1","time":"' + b"[" * 10000 + b'"}\n'))
    results.append(case("JSON键洪水", b'{' + b',"k%d":1' % 0 + b''.join(b',"k%d":1' % i for i in range(5000)) + b'}\n'))
    results.append(case("BOM头", b"\xef\xbb\xbf" + J(GOOD)))
    results.append(case("生成模式同样容错", J(dict(GOOD, event="<% import os %>")), cmd="gen-journal"))
    ok = sum(results)
    print("压测③ 恶意输入：%d/%d 全过（不崩/带码/限时）" % (ok, len(results)))
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
