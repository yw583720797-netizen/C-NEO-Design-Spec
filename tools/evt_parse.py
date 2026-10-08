# -*- coding: utf-8 -*-
"""解析 wevtutil /f:text 导出的系统事件日志，挑出关机/电源/磁盘/NTFS 类事件。

用法: python evt_parse.py _qa/evt_system.txt
"""
import re
import sys
from collections import Counter

KEY = {
    41: "内核意外断电 (Kernel-Power，说明是硬断电/强制复位)",
    6008: "上次关机是意外的 (=上次没走正常关机流程)",
    6005: "事件日志服务启动 (=本次开机时刻)",
    6006: "事件日志服务停止 (=正常关机)",
    1001: "错误检查 (蓝屏 BugCheck)",
    109: "内核电源状态转换",
    12: "内核启动",
    13: "内核通用",
    7000: "服务启动失败",
    7001: "服务崩溃后需恢复 (可能拖垮系统)",
    7024: "服务异常终止",
    55: "NTFS 文件系统结构损坏 (会导致文件被清零)",
    98: "磁盘卷健康状态变化",
    129: "磁盘控制器重置/IO 超时",
    153: "磁盘 IO 重试",
    157: "磁盘已被意外移除 (掉盘)",
    51: "分页操作错误",
    7: "磁盘出现坏块",
    11: "磁盘控制器错误",
    1003: "系统已从休眠恢复",
    1074: "由某进程发起关机/重启",
}


def main(path):
    # GBK + 夹杂 NUL，用 errors=replace 读，别让编码问题毁掉取证
    txt = open(path, "rb").read().decode("gbk", errors="replace")
    blocks = re.split(r"Event\[\d+\]", txt)
    rows = []
    for b in blocks:
        gid = re.search(r"Event ID:\s*(\d+)", b)
        if not gid:
            continue
        gdt = re.search(r"Date:\s*\S+T(\d{2}:\d{2}:\d{2})", b)
        gsrc = re.search(r"Source:\s*(.+)", b)
        rows.append((gdt.group(1) if gdt else "?", int(gid.group(1)),
                     (gsrc.group(1).strip() if gsrc else ""), b))
    print("解析到事件数:", len(rows))
    print("\n=== 事件 ID 频次 TOP15 ===")
    for k, v in Counter(r[1] for r in rows).most_common(15):
        print("  ID=%-6d %3d 次   %s" % (k, v, KEY.get(k, "")))
    print("\n=== 关机 / 电源 / 磁盘 相关（时间正序）===")
    hit = [r for r in rows if r[1] in KEY]
    for t, i, s, b in sorted(hit):
        m = re.search(r"Description:\s*(.*)", b, re.S)
        d = re.sub(r"\s+", " ", m.group(1)).strip()[:110] if m else ""
        print("%s  ID=%-5d %-44s %s" % (t, i, s[:44], d))
    if not hit:
        print("  （无）")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "_qa/evt_system.txt")
