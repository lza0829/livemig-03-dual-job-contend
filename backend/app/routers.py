from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import service
from app.modules.双程争机互斥 import dual_job_gate

api = APIRouter(prefix="/api")


class 开迁体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"
    入口令牌: str | None = None
    锁序: str = "客先"


class 程号体(BaseModel):
    程号: str | None = None


class 揭证体(BaseModel):
    机号: str = "机甲"
    入口令牌: str | None = None
    证号: str | None = None


class 清残体(BaseModel):
    机号: str = "机甲"


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "活迁"}


@api.get("/总览")
def 总览():
    return service.总览()


@api.get("/迁成核")
def 迁成核():
    return service.迁成核()


@api.post("/迁面卸净")
def 迁面卸净():
    return service.迁面卸净()


@api.post("/纳入客机")
def 纳入客机():
    return service.纳入客机()


@api.post("/开迁程")
def 开迁程(body: 开迁体):
    return service.开迁程(body.机号, body.源宿, body.对端宿, body.入口令牌, body.锁序)


@api.post("/争机/开迁闸")
def 争机开迁闸(body: 开迁体):
    # 闸口不补默认令牌：入口令牌缺失须直接红
    return dual_job_gate.开迁闸(
        body.机号, body.源宿, body.对端宿, body.入口令牌, body.锁序
    )


@api.post("/争机/揭证")
def 揭争机证(body: 揭证体):
    return dual_job_gate.揭争机证(body.机号, body.入口令牌, body.证号)


@api.post("/争机/清残")
def 清半写残(body: 清残体):
    return dual_job_gate.清半写残(body.机号)


@api.post("/追赶一轮")
def 追赶一轮(body: 程号体 = 程号体()):
    return service.追赶一轮(body.程号)


@api.post("/开窗切轨")
def 开窗切轨(body: 程号体 = 程号体()):
    return service.开窗切轨(body.程号)


@api.post("/对端认领起卷")
def 对端认领起卷(body: 程号体 = 程号体()):
    return service.对端认领起卷(body.程号)


@api.post("/零一主链")
def 零一主链():
    return service.零一主链()
