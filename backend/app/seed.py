from __future__ import annotations

import os
from pathlib import Path

from app.db import connect, data_dir, rows


DDL = """
CREATE TABLE IF NOT EXISTS 元(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS 客机档(
  机号 TEXT PRIMARY KEY, 名文 TEXT, 内存页估 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 迁程条(
  程号 TEXT PRIMARY KEY, 机号 TEXT, 源宿 TEXT, 对端宿 TEXT, 世代 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 预拷流水(
  流水号 TEXT PRIMARY KEY, 程号 TEXT, 轮次 INTEGER, 页数 INTEGER, 字节估 INTEGER
);
CREATE TABLE IF NOT EXISTS 脏页环(
  环号 TEXT PRIMARY KEY, 程号 TEXT, 迭代 INTEGER, 脏页数 INTEGER, 收敛 TEXT
);
CREATE TABLE IF NOT EXISTS 切轨窗(
  窗号 TEXT PRIMARY KEY, 程号 TEXT, 停机毫秒 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 认领席(
  席号 TEXT PRIMARY KEY, 程号 TEXT, 对端卷号 TEXT, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 页差帘(
  帘号 TEXT PRIMARY KEY, 程号 TEXT, 源页账 INTEGER, 对端页账 INTEGER, 差数 INTEGER
);
CREATE TABLE IF NOT EXISTS 空桩名录(名 TEXT PRIMARY KEY);
-- 双程争机互斥：同机两枚入口令牌分匣保管，旁路/邻机令牌抬不起本机占席
CREATE TABLE IF NOT EXISTS 入口令牌(
  令牌 TEXT PRIMARY KEY, 机号 TEXT NOT NULL, 保管位 TEXT NOT NULL, 态 TEXT NOT NULL DEFAULT '在匣'
);
-- 一张椅子：同机只许一个有效占席，半写占位态为 '半写'，不算占席
CREATE TABLE IF NOT EXISTS 争机占席(
  机号 TEXT PRIMARY KEY, 程号 TEXT, 令牌 TEXT, 争机世代 INTEGER NOT NULL DEFAULT 0, 态 TEXT NOT NULL
);
-- 互斥锁台账：客先/席先两套锁序共用，写入与程票同一事务提交，不许各抱一半
CREATE TABLE IF NOT EXISTS 争机锁(
  机号 TEXT PRIMARY KEY, 持锁令牌 TEXT, 序 TEXT
);
-- 争机证：双活同机必须留证，证核不出来则整笔判错
CREATE TABLE IF NOT EXISTS 争机证(
  证号 TEXT PRIMARY KEY,
  机号 TEXT NOT NULL,
  争机世代 INTEGER NOT NULL,
  甲令牌 TEXT,
  乙令牌 TEXT,
  胜者令牌 TEXT,
  败者令牌 TEXT,
  因 TEXT NOT NULL,
  态 TEXT NOT NULL,
  刻 TEXT NOT NULL
);
"""

# 旧库补列：新列不存在则补
_补列 = {
    "迁程条": [("入口令牌", "TEXT"), ("争机世代", "INTEGER NOT NULL DEFAULT 0")],
    "认领席": [("机号", "TEXT")],
}


def 预置目录() -> Path:
    return Path(os.environ.get("预置目录", str(Path(__file__).resolve().parents[2] / "fixtures")))


def _确保列(con) -> None:
    for 表, 列组 in _补列.items():
        既有 = {r["name"] for r in rows(con, f"PRAGMA table_info({表})")}
        for 列, 声明 in 列组:
            if 列 not in 既有:
                con.execute(f"ALTER TABLE {表} ADD COLUMN {列} {声明}")


def 确保同机令牌(con, 机号: str) -> tuple[str, str]:
    """同机两枚入口令牌，分甲匣乙匣保管；已在则不重发。"""
    甲 = f"令-{机号}-甲"
    乙 = f"令-{机号}-乙"
    con.execute(
        "INSERT OR IGNORE INTO 入口令牌(令牌,机号,保管位,态) VALUES (?,?,?,?)",
        (甲, 机号, "甲匣", "在匣"),
    )
    con.execute(
        "INSERT OR IGNORE INTO 入口令牌(令牌,机号,保管位,态) VALUES (?,?,?,?)",
        (乙, 机号, "乙匣", "在匣"),
    )
    return 甲, 乙


def 初始化库() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(DDL)
    _确保列(con)
    for name in [
        "预拷半截回滚", "同机幂等开迁", "双程争机互斥", "对端离线拒切", "跨宿架构禁迁",
        "迁程世代钉", "脏页顶格拒追", "追赶超时作废", "页账哈希核", "只读迁程禁改",
        "序轮空洞搁置", "忙点停机拒切", "邻机禁借页", "预拷半截收口", "维护冻迁写",
        "内存页容量钉", "封印拒开迁", "机迁卷位", "悬空对端收口", "预拷切轨热切",
        "入口宿钉闸", "同票迁核",
    ]:
        con.execute("INSERT OR IGNORE INTO 空桩名录(名) VALUES (?)", (name,))
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('迁面世代','0')")
    # 机甲两枚入口令牌入匣，分开保管
    确保同机令牌(con, "机甲")
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('争机世代:机甲','0')")
    con.commit()
    con.close()
