"""锁序 · 席先 · 先锁认领席（争机占席），再锁客机档。

与客先共用同一把争机锁台账，区别只在取锁顺序，用于对照测试：
两套顺序各自都必须串行化成功；绝不允许交叉抢锁（甲客先乙席先），
交叉会让票和机态各赢一半。同一事务内完成，未提交即不落盘。
"""
from __future__ import annotations

import sqlite3


def 取锁(con: sqlite3.Connection, 机号: str, 令牌: str) -> None:
    # 第一步：认领席争锁（席态先赢）
    con.execute(
        """
        INSERT INTO 争机锁(机号,持锁令牌,序) VALUES (?,?,?)
        ON CONFLICT(机号) DO UPDATE SET 持锁令牌=excluded.持锁令牌, 序=excluded.序
        """,
        (机号, 令牌, "席先"),
    )
    # 第二步：客机档行锁（机态后赢）
    con.execute(
        "UPDATE 客机档 SET 态=态 WHERE 机号=?", (机号,)
    )


def 放锁(con: sqlite3.Connection, 机号: str) -> None:
    con.execute("DELETE FROM 争机锁 WHERE 机号=?", (机号,))
