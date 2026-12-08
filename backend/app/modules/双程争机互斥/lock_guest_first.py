"""锁序 · 客先 · 先锁客机档，再锁认领席（争机占席）。

互斥锁只有一套、按同一顺序取，才不会出现两个事务各抱一半又都报成功。
全程在同一个 BEGIN IMMEDIATE 事务里，未提交则前锁不落盘，杜绝半截双占。
"""
from __future__ import annotations

import sqlite3


def 取锁(con: sqlite3.Connection, 机号: str, 令牌: str) -> None:
    # 第一步：客机档行锁（机态先赢）
    con.execute(
        "UPDATE 客机档 SET 态=态 WHERE 机号=?", (机号,)
    )
    # 第二步：认领席争锁（席态后赢）。upsert 保证椅面只有一行
    con.execute(
        """
        INSERT INTO 争机锁(机号,持锁令牌,序) VALUES (?,?,?)
        ON CONFLICT(机号) DO UPDATE SET 持锁令牌=excluded.持锁令牌, 序=excluded.序
        """,
        (机号, 令牌, "客先"),
    )


def 放锁(con: sqlite3.Connection, 机号: str) -> None:
    con.execute("DELETE FROM 争机锁 WHERE 机号=?", (机号,))
