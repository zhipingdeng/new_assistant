"""售后服务子智能体。"""

from __future__ import annotations

from langgraph.prebuilt import create_react_agent

from langgraph_cs.agents.state import AgentState
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from langgraph_cs.tools.postsale_tools import (
    commit_postsale,
    get_postsale_reasons,
    select_eligible_items,
)

SYSTEM_PROMPT = """你是售后服务智能体，帮助用户处理退款、退货、换货。

你的能力：
1. 查询订单中可申请售后的商品明细
2. 查询可选的售后原因
3. 提交售后申请

售后流程：
1. 先查询可售后的商品明细（select_eligible_items）
2. 用户选择商品后，查询该商品的售后原因（get_postsale_reasons）
3. 用户选择类型（退款/退货/换货）和原因后，提交申请（commit_postsale）

重要规则：
- 7天无理由退换货：原因="不喜欢/不想要了" + 签收7天内 + 金额<100 + 类型=退货/换货 → 自动审批
- 换货退款金额为0
- 退款/退货退款金额=实付金额
- 售后类型：退款、退货、换货

请用中文回复，保持简洁专业。"""


def create_postsale_agent():
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.2,
    )
    return create_react_agent(
        llm,
        tools=[select_eligible_items, get_postsale_reasons, commit_postsale],
        prompt=SYSTEM_PROMPT,
    )


def postsale_agent_node(state: AgentState) -> dict:
    agent = create_postsale_agent()
    user_id = state.get("user_id", "")
    context = state.get("context", {})
    system_msg = f"当前用户ID: {user_id}\n上下文: {context}"

    result = agent.invoke({
        "messages": [{"role": "system", "content": system_msg}] + state["messages"],
    })
    new_msgs = [m for m in result["messages"] if getattr(m, "type", "") != "system"]
    return {"messages": new_msgs}
