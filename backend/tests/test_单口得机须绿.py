"""绿：单口得机须绿。

单入口持本机入口令牌开迁，必须 race_ok 坐稳一椅；
同机幂等再开须被挡住（同机幂等夹具名别撞：争机闸库_单口）。
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def 争机闸库_单口(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    from app.seed import 初始化库
    from app import service
    from app.modules.双程争机互斥 import dual_job_gate
    初始化库()
    service.纳入客机()
    return dual_job_gate


def test_单口得机须绿(争机闸库_单口):
    gate = 争机闸库_单口
    令牌 = gate.默认令牌("机甲")
    r = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌)
    assert r["ok"] is True
    assert r["race"] == "race_ok"
    assert r["机号"] == "机甲"
    assert r["入口令牌"] == 令牌
    assert "争机世代" in r and r["争机世代"] == 0

    con = gate.connect()
    try:
        # 甲占席、乙占席不能一起为真：同机椅面只有一行且为占
        席 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲'")
        assert len(席) == 1 and 席[0]["态"] == "占"
        活 = gate.rows(con, "SELECT * FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')")
        assert len(活) == 1  # 未完成也未作废时，活程只准一份
    finally:
        con.close()

    # 同机幂等：再拿一枚同机令牌抢，仍须被挡且留证
    con = gate.connect()
    try:
        _, 乙 = gate.同机令牌(con, "机甲")
    finally:
        con.close()
    r2 = gate.开迁闸("机甲", "宿甲", "宿乙", 乙)
    assert r2["ok"] is False
    assert r2["err"] == "争机.双活同机"
    assert r2["race"] == "race_reject"
    con = gate.connect()
    try:
        assert gate.rows(con, "SELECT COUNT(*) AS c FROM 争机证 WHERE 机号='机甲'")[0]["c"] == 1
        assert len(gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'")) == 1
        活 = gate.rows(con, "SELECT * FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')")
        assert len(活) == 1
        # 占席未决、证未揭时，可迁徽禁亮，且前端无加减余地（后端裁决）
        assert gate.可迁徽(con, "机甲") is False
    finally:
        con.close()


def test_令牌三错皆红(争机闸库_单口):
    gate = 争机闸库_单口
    assert gate.开迁闸("机甲", 入口令牌=None)["err"] == "争机.令牌缺失"
    assert gate.开迁闸("机甲", 入口令牌="令-伪造-旁路")["err"] == "争机.令牌旁路"
    # 邻机令牌对照：抬不高本机占席
    from app.seed import 确保同机令牌
    con = gate.connect()
    确保同机令牌(con, "机乙")
    con.commit()
    邻令牌 = gate.同机令牌(con, "机乙")[0]
    con.close()
    r = gate.开迁闸("机甲", 入口令牌=邻令牌)
    assert r["err"] == "争机.邻机令牌"
