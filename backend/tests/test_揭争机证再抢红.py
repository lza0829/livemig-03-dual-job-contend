"""再抢的红：揭争机证再抢红。

顺序：先让两个入口撞上 → 读争机证 → 清掉半写（如有）→ 单程复测 →
揭开证之后再抢应当仍红（活程未完成，同机幂等）。
另：争机证缺失时可迁徽禁亮；旁路、邻机令牌抬不起本机争机证。
"""
from __future__ import annotations

import threading
from pathlib import Path

import pytest

from app.db import connect, rows

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def 争机闸库_揭证(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    from app.seed import 初始化库
    from app import service
    from app.modules.双程争机互斥 import dual_job_gate
    初始化库()
    service.纳入客机()
    return dual_job_gate


def test_揭争机证再抢红(争机闸库_揭证):
    gate = 争机闸库_揭证
    con = connect()
    甲, 乙 = gate.同机令牌(con, "机甲")
    con.close()

    # 1) 两个入口同窗撞上
    结果, 出发, 记 = [], threading.Barrier(2), threading.Lock()

    def 抢(令牌):
        出发.wait()
        r = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌)
        with 记:
            结果.append(r)

    t1, t2 = threading.Thread(target=抢, args=(甲,)), threading.Thread(target=抢, args=(乙,))
    t1.start(); t2.start(); t1.join(); t2.join()
    胜者 = next(r for r in 结果 if r.get("ok"))
    败者 = next(r for r in 结果 if not r.get("ok"))
    assert 败者["err"] == "争机.双活同机"

    # 2) 读争机证：甲乙入口令牌与争机世代同屏
    con = connect()
    证 = rows(con, "SELECT * FROM 争机证 WHERE 机号='机甲'")
    con.close()
    assert len(证) == 1 and 证[0]["态"] == "未揭"
    assert 证[0]["甲令牌"] == 甲 and 证[0]["乙令牌"] == 乙
    assert 证[0]["胜者令牌"] == 胜者["入口令牌"]
    assert 证[0]["败者令牌"] == 败者["入口令牌"]

    # 证未揭（缺失核证）时，可迁徽禁亮，前端也无权加减
    con = connect()
    assert gate.可迁徽(con, "机甲") is False
    con.close()

    # 3) 清残（本场景无半写，幂等空清）
    q = gate.清半写残("机甲")
    assert q["ok"] and q["清占席"] == 0

    # 4) 单程复测：胜者再走一次仍坐稳，活程唯一
    con = connect()
    活 = rows(con, "SELECT 程号 FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')")
    con.close()
    assert len(活) == 1

    # 5) 揭证：须持本机入口令牌；旁路抬不起、邻机抬不高
    assert gate.揭争机证("机甲", "令-伪造-旁路")["err"] == "争机.令牌旁路"
    from app.seed import 确保同机令牌
    con = connect()
    确保同机令牌(con, "机乙")
    con.commit()
    邻 = gate.同机令牌(con, "机乙")[0]
    con.close()
    assert gate.揭争机证("机甲", 邻)["err"] == "争机.邻机令牌"
    # 证还未被揭
    con = connect()
    assert rows(con, "SELECT 态 FROM 争机证 WHERE 证号=?", (证[0]["证号"],))[0]["态"] == "未揭"
    con.close()

    揭 = gate.揭争机证("机甲", 甲)
    assert 揭["ok"] and 揭["态"] == "已揭" and 揭["证号"] == 证[0]["证号"]
    # 无未揭证可揭时
    assert gate.揭争机证("机甲", 甲)["err"] == "争机.证未揭"

    # 6) 揭证之后再抢：活程仍在，仍须红
    再 = gate.开迁闸("机甲", "宿甲", "宿乙", 乙)
    assert 再["ok"] is False and 再["err"] == "争机.双活同机"
    con = connect()
    活 = rows(con, "SELECT 程号 FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')")
    占 = rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'")
    con.close()
    assert len(活) == 1 and len(占) == 1  # 名牌没被第二张程点亮


def test_揭证不放松占席(争机闸库_揭证):
    """揭证与清残交错：揭证只改证态，不释放占席、不清半写。"""
    gate = 争机闸库_揭证
    con = connect()
    令牌, _ = gate.同机令牌(con, "机甲")
    con.close()
    gate.注半写("机甲", "程998", 令牌, 0)
    r = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌)
    assert r["race"] == "race_torn"
    证号 = r["争机证"]
    gate.揭争机证("机甲", 令牌, 证号)
    con = connect()
    # 半写仍在：揭证没有顺手清残
    assert len(rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='半写'")) == 1
    con.close()
    q = gate.清半写残("机甲")
    assert q["清占席"] == 1
