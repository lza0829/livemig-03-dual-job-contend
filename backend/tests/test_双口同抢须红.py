"""红：双口同抢须红。

甲乙真双线程、同窗对撞同一块名牌：只准一个 race_ok 坐稳，
另一个须以争机.双活同机 失败闭。客先、席先两套锁序都照此验证，
两把锁不许各抱一半又都报成功（race_torn 计数须为零）。
"""
from __future__ import annotations

import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def 争机闸库_双口(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    from app.seed import 初始化库
    from app import service
    from app.modules.双程争机互斥 import dual_job_gate
    初始化库()
    service.纳入客机()
    return dual_job_gate


def _同窗对撞(gate, 锁序: str):
    con = gate.connect()
    try:
        甲, 乙 = gate.同机令牌(con, "机甲")
    finally:
        con.close()
    结果: list[dict] = []
    出发 = threading.Barrier(2)
    记 = threading.Lock()

    def 抢(令牌):
        出发.wait()  # 同窗对齐
        r = gate.开迁闸("机甲", "宿甲", "宿乙", 令牌, 锁序)
        with 记:
            结果.append(r)

    t1 = threading.Thread(target=抢, args=(甲,))
    t2 = threading.Thread(target=抢, args=(乙,))
    t1.start(); t2.start()
    t1.join(); t2.join()
    return 结果


@pytest.mark.parametrize("锁序", ["客先", "席先"])
def test_双口同抢一绿一红(争机闸库_双口, 锁序):
    gate = 争机闸库_双口
    结果 = _同窗对撞(gate, 锁序)
    绿 = [r for r in 结果 if r.get("ok")]
    红 = [r for r in 结果 if not r.get("ok")]
    assert len(绿) == 1 and len(红) == 1
    assert 绿[0]["race"] == "race_ok"
    assert 红[0]["err"] == "争机.双活同机"
    assert 红[0]["race"] == "race_reject"
    # 半截双占一票否决
    assert not [r for r in 结果 if r.get("race") == "race_torn"]

    con = gate.connect()
    try:
        # 甲占席、乙占席不能一起为真
        占 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'")
        assert len(占) == 1
        assert 占[0]["令牌"] == 绿[0]["入口令牌"]
        # 迁程条不该留下两张未写完的程
        活 = gate.rows(con, "SELECT 程号 FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')")
        assert len(活) == 1
        # 双活须留证，证上甲乙令牌与争机世代同屏
        证 = gate.rows(con, "SELECT * FROM 争机证 WHERE 机号='机甲'")
        assert len(证) == 1
        assert 证[0]["因"] == "双活同机"
        assert 证[0]["甲令牌"] and 证[0]["乙令牌"]
        assert 证[0]["争机世代"] >= 1
        assert 证[0]["胜者令牌"] == 绿[0]["入口令牌"]
        assert 证[0]["败者令牌"] == 红[0]["入口令牌"]
        # 争机世代与机号同屏：程票钉世代，证也钉世代
        程 = gate.rows(con, "SELECT * FROM 迁程条 WHERE 机号='机甲'")[0]
        assert 程["争机世代"] == 0 and 程["机号"] == "机甲"
        # 迁成核的争机证必须能指出来
        核 = gate.争机核(con)
        assert 核["通过"] is False and 核["未揭证"] == [证[0]["证号"]]
        # 锁台账不许残留（放锁随提交）
        assert gate.rows(con, "SELECT * FROM 争机锁") == []
    finally:
        con.close()


def test_多轮对撞每轮仍只一名牌(争机闸库_双口):
    gate = 争机闸库_双口
    for 轮 in range(3):
        结果 = _同窗对撞(gate, "客先")
        assert len([r for r in 结果 if r.get("ok")]) == 1
        con = gate.connect()
        try:
            占 = gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'")
            assert len(占) == 1
        finally:
            con.close()
        # 清场：把唯一活程推到迁成放椅，证揭掉，再撞下一轮
        con = gate.connect()
        try:
            程号 = gate.rows(
                con, "SELECT 程号 FROM 迁程条 WHERE 机号='机甲' AND 态 NOT IN ('成','废')"
            )[0]["程号"]
            令牌 = gate.同机令牌(con, "机甲")[0]
        finally:
            con.close()
        from app import service
        追 = service.追赶一轮(程号)
        while 追.get("ok") and 追.get("收敛") != "是":
            追 = service.追赶一轮(程号)
        assert service.开窗切轨(程号)["ok"]
        assert service.对端认领起卷(程号)["ok"]
        con = gate.connect()
        try:
            证号 = gate.rows(con, "SELECT 证号 FROM 争机证 WHERE 机号='机甲' ORDER BY 证号 DESC LIMIT 1")[0]["证号"]
        finally:
            con.close()
        gate.揭争机证("机甲", 令牌, 证号)
        con = gate.connect()
        try:
            # 迁成放椅、证已揭：椅面清空，可开下一轮
            assert gate.rows(con, "SELECT * FROM 争机占席 WHERE 机号='机甲' AND 态='占'") == []
            assert gate.可迁徽(con, "机甲") is True
        finally:
            con.close()
