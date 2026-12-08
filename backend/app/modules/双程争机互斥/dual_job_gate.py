"""入口空桩 · 双程争机互斥闸（dual_job_gate）。

一把椅子只准一块名牌：同机未完成也未作废的迁程只许一份。
- 入口令牌分匣保管，旁路令牌抬不起本机争机证，邻机令牌抬不高本机占席；
- 客机档与认领席（争机占席）按统一锁序在同一事务内取锁，未提交不落盘；
- 双活同机必留争机证，证核不出来则整笔判错；半写占位不算占席，须清残后复测；
- 可迁徽只由后端裁决，前端只许点亮不许加减。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime

from app.db import connect, rows
from app.modules.双程争机互斥 import lock_guest_first, lock_seat_first

# ---- 错码：前缀争机，双活同机 ------------------------------------------------
ERR_双活 = "争机.双活同机"
ERR_令牌缺失 = "争机.令牌缺失"
ERR_令牌旁路 = "争机.令牌旁路"
ERR_邻机令牌 = "争机.邻机令牌"
ERR_半写 = "争机.半写占位"
ERR_证未揭 = "争机.证未揭"

锁序表 = {"客先": lock_guest_first, "席先": lock_seat_first}


def _next(con, prefix: str, table: str, col: str) -> str:
    n = con.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"] + 1
    return f"{prefix}{n:03d}"


def 同机令牌(con, 机号: str) -> tuple[str, str]:
    """同机两枚入口令牌（甲匣、乙匣），分开保管；甲先乙后，次序不依赖库内排序。"""
    got = rows(con, "SELECT 令牌,保管位 FROM 入口令牌 WHERE 机号=?", (机号,))
    序 = {"甲匣": 0, "乙匣": 1}
    got.sort(key=lambda r: 序.get(r["保管位"], 9))
    return (got[0]["令牌"], got[1]["令牌"]) if len(got) >= 2 else ("", "")


def 默认令牌(机号: str) -> str:
    con = connect()
    try:
        甲, _ = 同机令牌(con, 机号)
        return 甲
    finally:
        con.close()


def _验令牌(con, 机号: str, 令牌: str | None) -> str | None:
    """返回错码；核验通过返回 None。"""
    if not 令牌:
        return ERR_令牌缺失
    持 = rows(con, "SELECT * FROM 入口令牌 WHERE 令牌=?", (令牌,))
    if not 持:
        return ERR_令牌旁路
    if 持[0]["机号"] != 机号:
        return ERR_邻机令牌
    return None


def _读世代(con, 机号: str) -> int:
    r = con.execute("SELECT 值 FROM 元 WHERE 键=?", (f"争机世代:{机号}",)).fetchone()
    return int(r["值"]) if r else 0


def _升世代(con, 机号: str) -> int:
    gen = _读世代(con, 机号) + 1
    con.execute(
        "INSERT INTO 元(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (f"争机世代:{机号}", str(gen)),
    )
    return gen


def _半写席(con, 机号: str) -> list[dict]:
    return rows(con, "SELECT * FROM 争机占席 WHERE 机号=? AND 态='半写'", (机号,))


def 半写检测(con, 机号: str) -> bool:
    return bool(_半写席(con, 机号))


def _写争机证(con, 机号: str, 因: str, 胜者: str | None, 败者: str | None) -> dict:
    gen = _升世代(con, 机号)
    甲, 乙 = 同机令牌(con, 机号)
    证号 = _next(con, "争证", "争机证", "证号")
    证 = {
        "证号": 证号,
        "机号": 机号,
        "争机世代": gen,
        "甲令牌": 甲,
        "乙令牌": 乙,
        "胜者令牌": 胜者,
        "败者令牌": 败者,
        "因": 因,
        "态": "未揭",
        "刻": datetime.now().isoformat(timespec="seconds"),
    }
    con.execute(
        """INSERT INTO 争机证(证号,机号,争机世代,甲令牌,乙令牌,胜者令牌,败者令牌,因,态,刻)
           VALUES (:证号,:机号,:争机世代,:甲令牌,:乙令牌,:胜者令牌,:败者令牌,:因,:态,:刻)""",
        证,
    )
    return 证


def 争机证一览(con=None) -> list[dict]:
    own = con is None
    if own:
        con = connect()
    out = rows(con, "SELECT * FROM 争机证 ORDER BY 证号")
    if own:
        con.close()
    return out


def 可迁徽(con, 机号: str) -> bool:
    """后端裁决：无活程、无占席/半写、无未揭争机证，才可点亮；前端不得加减。"""
    活 = rows(
        con, "SELECT 1 FROM 迁程条 WHERE 机号=? AND 态 NOT IN ('成','废') LIMIT 1", (机号,)
    )
    席 = rows(con, "SELECT 1 FROM 争机占席 WHERE 机号=? AND 态 IN ('占','半写') LIMIT 1", (机号,))
    证 = rows(con, "SELECT 1 FROM 争机证 WHERE 机号=? AND 态='未揭' LIMIT 1", (机号,))
    return not (活 or 席 or 证)


def 争机核(con) -> dict:
    """迁成核的争机证分核：双活同机、半写占位、未揭证都要能指认。"""
    双活 = [
        r["机号"]
        for r in rows(
            con,
            "SELECT 机号 FROM 迁程条 WHERE 态 NOT IN ('成','废') GROUP BY 机号 HAVING COUNT(*) > 1",
        )
    ]
    双占 = [
        r["机号"]
        for r in rows(
            con, "SELECT 机号 FROM 争机占席 WHERE 态='占' GROUP BY 机号 HAVING COUNT(*) > 1"
        )
    ]
    半写 = [r["机号"] for r in rows(con, "SELECT DISTINCT 机号 FROM 争机占席 WHERE 态='半写'")]
    未揭 = [r["证号"] for r in rows(con, "SELECT 证号 FROM 争机证 WHERE 态='未揭'")]
    有问题 = bool(双活 or 双占 or 半写 or 未揭)
    因 = ""
    if 双活 or 双占:
        因 = f"双活同机：{sorted(set(双活 + 双占))}"
    elif 半写:
        因 = f"半写占位：{sorted(半写)}"
    elif 未揭:
        因 = f"争机证未揭：{未揭}"
    return {
        "通过": not 有问题,
        "双活同机": sorted(set(双活 + 双占)),
        "半写占位": sorted(半写),
        "未揭证": 未揭,
        "因": 因,
    }


def 开迁闸(
    机号: str = "机甲",
    源宿: str = "宿甲",
    对端宿: str = "宿乙",
    入口令牌: str | None = None,
    锁序: str = "客先",
) -> dict:
    """同窗对撞的唯一入口。成功 race_ok，半截双占 race_torn，双活留证拒入。"""
    if 锁序 not in 锁序表:
        return {"ok": False, "err": f"争机.未知锁序:{锁序}"}
    locker = 锁序表[锁序]
    con = connect()
    try:
        con.isolation_level = None
        con.execute("BEGIN IMMEDIATE")  # 单写者串行化，同窗对撞在此排队

        错 = _验令牌(con, 机号, 入口令牌)
        if 错:
            con.execute("COMMIT")
            return {
                "ok": False, "err": 错, "race": "race_reject",
                "机号": 机号, "入口令牌": 入口令牌,
            }

        if not rows(con, "SELECT 1 FROM 客机档 WHERE 机号=?", (机号,)):
            con.execute("COMMIT")
            return {"ok": False, "err": "争机.无此客机", "race": "race_reject", "机号": 机号}

        # 半写占位：不算占席，但在清残前禁止再开，须留证
        if 半写检测(con, 机号):
            证 = _写争机证(con, 机号, "半写占位", None, 入口令牌)
            con.execute("COMMIT")
            return {
                "ok": False,
                "err": ERR_半写,
                "race": "race_torn",
                "机号": 机号,
                "争机证": 证["证号"],
                "争机世代": 证["争机世代"],
            }

        活 = rows(
            con, "SELECT 程号 FROM 迁程条 WHERE 机号=? AND 态 NOT IN ('成','废')", (机号,)
        )
        占 = rows(con, "SELECT * FROM 争机占席 WHERE 机号=? AND 态='占'", (机号,))
        if 活 or 占:
            胜者令牌 = 占[0]["令牌"] if 占 else None
            证 = _写争机证(con, 机号, "双活同机", 胜者令牌, 入口令牌)
            con.execute("COMMIT")
            return {
                "ok": False,
                "err": ERR_双活,
                "race": "race_reject",
                "机号": 机号,
                "入口令牌": 入口令牌,
                "争机证": 证["证号"],
                "争机世代": 证["争机世代"],
            }

        # 取锁：客先或席先，两把锁同一事务，不许各抱一半又都报成功
        locker.取锁(con, 机号, 入口令牌)

        g = rows(con, "SELECT * FROM 客机档 WHERE 机号=?", (机号,))
        世代 = _读世代(con, 机号)
        程号 = _next(con, "程", "迁程条", "程号")
        页 = int(g[0]["内存页估"])
        con.execute(
            """INSERT INTO 迁程条(程号,机号,源宿,对端宿,世代,态,入口令牌,争机世代)
               VALUES (?,?,?,?,1,?,?,?)""",
            (程号, 机号, 源宿, 对端宿, "预拷", 入口令牌, 世代),
        )
        con.execute("UPDATE 客机档 SET 态='迁中' WHERE 机号=?", (机号,))
        流水号 = _next(con, "流", "预拷流水", "流水号")
        con.execute(
            "INSERT INTO 预拷流水(流水号,程号,轮次,页数,字节估) VALUES (?,?,?,?,?)",
            (流水号, 程号, 1, 页, 页 * 4096),
        )
        # 认领席立名牌：同机椅面只此一行
        con.execute(
            """INSERT INTO 争机占席(机号,程号,令牌,争机世代,态) VALUES (?,?,?,?,'占')
               ON CONFLICT(机号) DO UPDATE SET 程号=excluded.程号, 令牌=excluded.令牌,
                 争机世代=excluded.争机世代, 态='占'""",
            (机号, 程号, 入口令牌, 世代),
        )
        locker.放锁(con, 机号)
        con.execute("COMMIT")
        return {
            "ok": True,
            "race": "race_ok",
            "机号": 机号,
            "程号": 程号,
            "流水号": 流水号,
            "入口令牌": 入口令牌,
            "争机世代": 世代,
            "锁序": 锁序,
        }
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def 揭争机证(机号: str = "机甲", 入口令牌: str | None = None, 证号: str | None = None) -> dict:
    """揭开争机证。揭证不放席、不清残；证上甲乙令牌与争机世代同屏可核。"""
    con = connect()
    try:
        con.isolation_level = None
        con.execute("BEGIN IMMEDIATE")
        错 = _验令牌(con, 机号, 入口令牌)
        if 错:
            con.execute("COMMIT")
            return {"ok": False, "err": 错}
        条件 = "机号=? AND 态='未揭'"
        参数: list = [机号]
        if 证号:
            条件 += " AND 证号=?"
            参数.append(证号)
        候 = rows(con, f"SELECT * FROM 争机证 WHERE {条件} ORDER BY 证号 DESC LIMIT 1", 参数)
        if not 候:
            con.execute("COMMIT")
            return {"ok": False, "err": ERR_证未揭, "机号": 机号}
        con.execute("UPDATE 争机证 SET 态='已揭' WHERE 证号=?", (候[0]["证号"],))
        con.execute("COMMIT")
        return {"ok": True, **候[0], "态": "已揭"}
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def 清半写残(机号: str = "机甲") -> dict:
    """清掉半写占位（争机占席与认领席两处），有效占席不动。"""
    con = connect()
    try:
        con.isolation_level = None
        con.execute("BEGIN IMMEDIATE")
        残席 = rows(con, "SELECT * FROM 争机占席 WHERE 机号=? AND 态='半写'", (机号,))
        残认领 = rows(
            con, "SELECT * FROM 认领席 WHERE 机号=? AND 态='半写'", (机号,)
        )
        con.execute("DELETE FROM 争机占席 WHERE 机号=? AND 态='半写'", (机号,))
        con.execute("DELETE FROM 认领席 WHERE 机号=? AND 态='半写'", (机号,))
        con.execute("COMMIT")
        return {"ok": True, "机号": 机号, "清占席": len(残席), "清认领": len(残认领)}
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def 注半写(机号: str, 程号: str, 令牌: str, 世代: int) -> None:
    """供注入脚本：模拟占席写到一半进程被杀，只落一个半写占位，不提交程票。"""
    con = connect()
    try:
        con.isolation_level = None
        con.execute("BEGIN IMMEDIATE")
        席号 = _next(con, "席", "认领席", "席号")
        con.execute(
            "INSERT INTO 认领席(席号,程号,机号,对端卷号,态) VALUES (?,?,?,?,'半写')",
            (席号, 程号, 机号, "(半写)"),
        )
        con.execute(
            """INSERT INTO 争机占席(机号,程号,令牌,争机世代,态) VALUES (?,?,?,?,'半写')
               ON CONFLICT(机号) DO UPDATE SET 程号=excluded.程号, 令牌=excluded.令牌,
                 争机世代=excluded.争机世代, 态='半写'""",
            (机号, 程号, 令牌, 世代),
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
