"""读取已有行情，不隐式触发采集或模型生成。"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request

router = APIRouter(prefix="/market/overview", tags=["market"])


def get_overview(request: Request):
    try:
        return request.app.state.runtime.overview
    except Exception:
        raise HTTPException(503, "投资总览存储暂不可用") from None


@router.get("")
def overview(day: date | None = None, months: int = 1, service=Depends(get_overview)):
    try:
        return service.read(day, months)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    except Exception:
        raise HTTPException(503, "投资总览读取失败，请稍后重试") from None
