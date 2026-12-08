"""只留一份：争机半写只留一。

占席写到一半进程被杀，认领席只剩一个半写占位：
半写不能让两块名牌都算占席，清残后单程复测须绿。
"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def 争机闸库_半写(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    from app.seed import 初始化库
    from app import service
    from app.modules.双程争机互斥 import dual_job_gate
    初始化库()
    service.纳入客机()
    return dual_job_gate


def test_争机半写只留一(争机闸库_半写):
    gate = 争机闸库_半写
    con = gate.connect()
    try:
        令牌, _ = gate.同机令牌(con, "机甲")
    finally:
        con.close()

    # 注入：写到一半被杀，只落半写占位，程票不提交
    gate.注半写("机甲", "程999", 令牌, 0)

    con = gate.connect()
    try:
        占 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲'")
        assert len(占) == 1 and 占[0]["态"] == "半写"  # 半写不算两块名牌
        认领 = gate.rows(con, "SELECT * FROM 认领席 WHERE 机号='机甲'")
        assert len(认领) == 1 and 认领[0]["态"] == "半写"
        # 没有活程票：迁程条不该留下未写完的程
        assert gate.rows(con, "SELECT * FROM 迁程条 WHERE 机号='机甲'") == []
        # 半写禁亮可迁徽
        assert gate.可迁徽(con, "机甲") is False
        核 = gate.争机核(con)
        assert 核["通过"] is False and "机甲" in 核["半写占位"]
    finally:
        con.close()

    # 半写未清前再抢：race_torn，整笔算错并留证
    r = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌)
    assert r["ok"] is False and r["err"] == "争机.半写占位"
    assert r["race"] == "race_torn" and r["争机证"]

    # 清残
    q = gate.清半写残("机甲")
    assert q["ok"] and q["清占席"] == 1 and q["清认领"] == 1

    con = gate.connect()
    try:
        assert gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲'") == []
        assert gate.rows(con, "SELECT * FROM 认领席 WHERE 机号='机甲'") == []
    finally:
        con.close()

    # 单程复测：一椅一名牌，须绿
    g = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌)
    assert g["ok"] is True and g["race"] == "race_ok"
    con = gate.connect()
    try:
        占 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'")
        assert len(占) == 1 and 占[0]["令牌"] == 令牌
    finally:
        con.close()
