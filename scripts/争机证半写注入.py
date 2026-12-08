#!/usr/bin/env python3
"""争机证半写注入 · 模拟占席写到一半进程被杀。

用法：
  python scripts/争机证半写注入.py [数据目录] [机号默认机甲] [程号默认程999]

只落一个半写占位（认领席 + 争机占席，态='半写'），程票不提交：
半写不能让两块名牌都算占席。注入后立刻给出三项指认：
争机核半写占位、可迁徽禁亮、再抢须以 争机.半写占位(race_torn) 见红。
清残请走闸口 dual_job_gate.清半写残（或 /api/争机/清残）。
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(_BACKEND))


def main() -> int:
    数据目录 = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("数据目录", tempfile.mkdtemp(prefix="livemig-半写-"))
    机号 = sys.argv[2] if len(sys.argv) > 2 else "机甲"
    程号 = sys.argv[3] if len(sys.argv) > 3 else "程999"
    os.environ["数据目录"] = 数据目录
    os.environ.setdefault("预置目录", str(Path(__file__).resolve().parents[1] / "fixtures"))

    from app.seed import 初始化库
    from app import service
    from app.modules.双程争机互斥 import dual_job_gate as gate

    初始化库()
    service.纳入客机()

    con = gate.connect()
    令牌, _ = gate.同机令牌(con, 机号)
    世代 = gate._读世代(con, 机号)
    con.close()

    # 半截写入：进程被杀，只留占位，程票不提交
    gate.注半写(机号, 程号, 令牌, 世代)

    con = gate.connect()
    占 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号=?", (机号,))
    认领 = gate.rows(con, "SELECT * FROM 认领席 WHERE 机号=? AND 态='半写'", (机号,))
    票 = gate.rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    徽 = gate.可迁徽(con, 机号)
    核 = gate.争机核(con)
    con.close()

    print(f"数据目录: {数据目录}　机号: {机号}　注入令牌: {令牌}")
    print(f"  争机占席: {占}")
    print(f"  认领席半写行: {len(认领)}（须为1）　程票 {程号} 行数={len(票)}（须为0，未提交）")
    print(f"  可迁徽: {'亮' if 徽 else '灭'}（半写须灭）")
    print(f"  争机核: 通过={核['通过']} 半写占位={核['半写占位']} 因={核['因']}")

    再 = gate.开迁闸(机号, "宿甲", "宿乙", 令牌)
    print(f"  清残前再抢: ok={再.get('ok')} race={再.get('race')} err={再.get('err')} 证={再.get('争机证', '')}")

    ok = (
        len(占) == 1 and 占[0]["态"] == "半写"
        and len(认领) == 1 and not 票 and 徽 is False
        and 核["通过"] is False and 机号 in 核["半写占位"]
        and 再.get("race") == "race_torn" and 再.get("err") == "争机.半写占位"
    )
    print("结果:", "半写只留一，再抢见红" if ok else "错：半写被当成双占席")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
