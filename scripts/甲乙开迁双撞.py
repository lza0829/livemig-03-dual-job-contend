#!/usr/bin/env python3
"""甲乙开迁双撞 · 真双线程同窗对撞同一块名牌（机甲）。

用法：
  python scripts/甲乙开迁双撞.py [数据目录] [锁序:客先|席先]

两线程用 Barrier 同窗对齐，各持机甲一枚入口令牌（甲匣/乙匣，分开保管），
经争机互斥闸开迁。预期：恰一个 race_ok 坐稳，另一个以 争机.双活同机 失败闭，
绝不出现 race_torn（半截双占）。库路径用参数/环境变量传入，不在脚本内写死。
"""
from __future__ import annotations

import os
import sys
import threading
import tempfile
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(_BACKEND))


def main() -> int:
    数据目录 = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("数据目录", tempfile.mkdtemp(prefix="livemig-撞-"))
    锁序 = sys.argv[2] if len(sys.argv) > 2 else "客先"
    os.environ["数据目录"] = 数据目录
    os.environ.setdefault("预置目录", str(Path(__file__).resolve().parents[1] / "fixtures"))

    from app.seed import 初始化库
    from app import service
    from app.modules.双程争机互斥 import dual_job_gate as gate

    初始化库()
    service.纳入客机()

    con = gate.connect()
    甲, 乙 = gate.同机令牌(con, "机甲")
    con.close()

    结果: list[dict] = []
    出发 = threading.Barrier(2)
    记 = threading.Lock()

    def 抢(名: str, 令牌: str) -> None:
        try:
            出发.wait()  # 同窗对撞
            r = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌, 锁序)
            r["线程"] = 名
            with 记:
                结果.append(r)
        except Exception as e:  # 线程异常也要显式见红，不许静默
            with 记:
                结果.append({"ok": False, "err": f"线程异常:{e!r}", "线程": 名})

    t甲 = threading.Thread(target=抢, args=("甲", 甲))
    t乙 = threading.Thread(target=抢, args=("乙", 乙))
    t甲.start(); t乙.start()
    t甲.join(); t乙.join()

    绿 = [r for r in 结果 if r.get("ok")]
    红 = [r for r in 结果 if not r.get("ok")]
    撕 = [r for r in 结果 if r.get("race") == "race_torn"]

    print(f"数据目录: {数据目录}　锁序: {锁序}")
    for r in 结果:
        print(f"  {r['线程']}: ok={r.get('ok')} race={r.get('race')} err={r.get('err')} 令牌={r.get('入口令牌')} 证={r.get('争机证', '')}")

    con = gate.connect()
    占 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'")
    活 = gate.rows(con, "SELECT 程号 FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')")
    证 = gate.rows(con, "SELECT * FROM 争机证 WHERE 机号='机甲'")
    con.close()
    print(f"  占席行数={len(占)}（须为1）　活程数={len(活)}（须为1）　争机证={len(证)}（须为1）")

    ok = len(绿) == 1 and len(红) == 1 and not 撕 and len(占) == 1 and len(活) == 1 and len(证) == 1
    print("结果:", "一绿一红，闭" if ok else "错：双活/半截双占")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
