"""命令行多轮对话入口（LangChain Agent）。"""

from __future__ import annotations

import argparse

from langchain_core.messages import AIMessage, HumanMessage

from langchain_cs.agent import create_cs_agent, last_ai_text


def main():
    parser = argparse.ArgumentParser(description="LangChain 电商客服 CLI")
    parser.add_argument(
        "--user-id",
        default=None,
        help="当前用户 ID（订单查询会校验）",
    )
    parser.add_argument(
        "--no-graph",
        action="store_true",
        help="禁用 Neo4j 商品图谱工具",
    )
    args = parser.parse_args()

    agent = create_cs_agent(
        user_id=args.user_id,
        graph=False if args.no_graph else True,
    )
    messages: list = []

    print("输入「退出」结束对话。\n")
    while True:
        try:
            q = input("用户: ").strip()
        except EOFError:
            break
        if not q or q in ("退出", "quit", "exit"):
            break
        messages.append(HumanMessage(content=q))
        state = agent.invoke({"messages": messages})
        msgs = state.get("messages", messages)
        messages = list(msgs)
        reply = last_ai_text(messages)
        print("客服:", reply or "(无文本回复)", "\n")


if __name__ == "__main__":
    main()
