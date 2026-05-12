"""认证路由：注册、登录、刷新、当前用户。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from db.db_table_class import UserInfo
from langgraph_cs.auth.dependencies import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
)
from langgraph_cs.auth.models import AuthUser
from langgraph_cs.auth.password import hash_password, verify_password
from langgraph_cs.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserInfoResponse,
)
from langgraph_cs.database.engine import get_session

router = APIRouter(prefix="/api/v1/auth", tags=["认证"])


@router.post("/register", response_model=UserInfoResponse, status_code=201)
def register(req: RegisterRequest):
    """注册新用户，同时创建 auth_user 和 user_info 记录。"""
    with get_session() as db:
        if db.query(AuthUser).filter(AuthUser.username == req.username).first():
            raise HTTPException(status_code=409, detail="用户名已存在")

        new_user_id = "u" + uuid.uuid4().hex[:16]

        # 创建业务用户
        db.add(UserInfo(user_id=new_user_id))
        db.flush()

        # 创建认证用户
        auth_user = AuthUser(
            username=req.username,
            password_hash=hash_password(req.password),
            user_id=new_user_id,
            email=req.email,
        )
        db.add(auth_user)
        db.flush()
        db.refresh(auth_user)

        return UserInfoResponse(
            id=auth_user.id,
            username=auth_user.username,
            user_id=auth_user.user_id,
            email=auth_user.email,
            is_active=auth_user.is_active,
        )


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest):
    """登录获取 JWT。"""
    with get_session() as db:
        auth_user = db.query(AuthUser).filter(AuthUser.username == req.username).first()
        if not auth_user or not verify_password(req.password, auth_user.password_hash):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        if not auth_user.is_active:
            raise HTTPException(status_code=403, detail="账号已禁用")

        token_data = {"sub": auth_user.username, "user_id": auth_user.user_id}

    return TokenResponse(
        access_token=create_access_token(token_data),
        refresh_token=create_refresh_token(token_data),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(req: RefreshRequest):
    """用 refresh token 换取新的 access token。"""
    payload = decode_token(req.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=400, detail="需要 refresh token")

    token_data = {"sub": payload["sub"], "user_id": payload["user_id"]}
    return TokenResponse(
        access_token=create_access_token(token_data),
        refresh_token=req.refresh_token,
    )


@router.get("/me", response_model=UserInfoResponse)
def get_me(current_user: AuthUser = Depends(get_current_user)):
    """获取当前登录用户信息。"""
    return UserInfoResponse(
        id=current_user.id,
        username=current_user.username,
        user_id=current_user.user_id,
        email=current_user.email,
        is_active=current_user.is_active,
    )
