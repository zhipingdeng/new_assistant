"""地区路由：省、市、区级联查询。"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query

from db.db_table_class import Region
from langgraph_cs.auth.dependencies import get_current_user
from langgraph_cs.database.engine import get_session

router = APIRouter(prefix="/api/v1/regions", tags=["地区"])


@router.get("/provinces")
def get_provinces():
    """获取所有省份。"""
    with get_session(read_only=True) as session:
        rows = session.query(Region.province).distinct().all()
    return {"provinces": [r[0] for r in rows]}


@router.get("/cities")
def get_cities(province: str = Query(...)):
    """获取指定省份的城市。"""
    with get_session(read_only=True) as session:
        rows = session.query(Region.city).filter(Region.province == province).distinct().all()
    return {"cities": [r[0] for r in rows]}


@router.get("/districts")
def get_districts(
    province: str = Query(...),
    city: str = Query(...),
):
    """获取指定城市的区县。"""
    with get_session(read_only=True) as session:
        rows = (
            session.query(Region.district)
            .filter(Region.province == province, Region.city == city)
            .distinct()
            .all()
        )
    return {"districts": [r[0] for r in rows]}
