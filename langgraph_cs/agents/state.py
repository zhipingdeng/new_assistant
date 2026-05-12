"""LangGraph 多智能体共享状态定义。"""

from __future__ import annotations

from typing import Annotated, TypedDict

from langgraph.graph import add_messages


class AgentState(TypedDict):
    """多智能体共享状态。"""

    messages: Annotated[list, add_messages]
    user_id: str | None
    next_agent: str | None
    context: dict
