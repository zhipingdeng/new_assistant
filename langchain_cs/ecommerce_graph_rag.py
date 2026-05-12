"""
商品图谱检索（从 `addons/information_retrieval.py` 的 GraphRAG 剥离 Rasa 依赖）。
保留：路由 → Neo4j 混合检索入口节点 → 生成/校验/修正 Cypher → 执行。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any, Text

import dotenv
import jieba
from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_community.graphs.neo4j_graph import Neo4jGraph
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_community.chains.graph_qa.cypher import CypherQueryCorrector, Schema
from langchain_core.prompts import (
    ChatPromptTemplate,
    HumanMessagePromptTemplate,
    SystemMessagePromptTemplate,
)
from neo4j import GraphDatabase
from neo4j.exceptions import CypherSyntaxError
from neo4j_graphrag.retrievers import HybridRetriever
from neo4j_graphrag.retrievers.text2cypher import extract_cypher
from pydantic import BaseModel, Field

logger = logging.getLogger("langchain_cs.graph_rag")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO)


class RouteItem(BaseModel):
    label: str = Field(..., description="节点类型")
    entity: str = Field(..., description="实体文本")


class RouteOutput(BaseModel):
    outputs: list[RouteItem]


def get_chat_history_from_events(
    events: list[dict[str, Any]] | None, user_id: str | None
) -> str:
    if not events:
        return ""
    lines: list[str] = []
    for event in events:
        if event.get("event") == "user":
            role = "user_id=" + user_id if user_id else "user"
            lines.append(f"{role}:{(event.get('text') or '').strip()}")
        elif event.get("event") == "bot":
            lines.append(f"bot:{(event.get('text') or '').strip()}")
    return "\n".join(lines[-5:])


class EcommerceGraphRAG:
    """Neo4j 商品知识图谱问答（原 Rasa EnterpriseSearchPolicy 向量存储逻辑）。"""

    def __init__(self, embeddings: Embeddings):
        self.embeddings = embeddings
        self.optional_label = (
            "- Category1:   一级分类，如“食品饮料”、“家用电器”、“手机”\n"
            "- Category2:   二级分类，如“大家电”、“香水彩妆”\n"
            "- Category3:   三级分类，如“手机”、“香水”、“笔记本”\n"
            "- Trademark:   品牌，如“华为”、“索芙特”、“金沙河”\n"
            "- SPU:         商品名称，如“华为Mate 40 pro”\n"
            "- SKU:         单品名称\n"
            "- Attr:        商品属性值，如“70英寸”、“蓝色”\n"
            "- User:        用户ID，如“176”\n"
        )
        self.route_label_prompt = ChatPromptTemplate.from_messages(
            [
                SystemMessagePromptTemplate.from_template(
                    "你是一个智能检索路由Agent。"
                    "现在根据用户输入判断最可能需要的一个或多个标签以及每个标签对应的实体，作为后续Neo4j查询的入口节点\n"
                    "**注意：如果查询与用户相关，需要将用户信息加入入口节点**\n"
                    '以严格JSON格式输出结果，比如“[{{"label": "SPU", "entity": "iPhone 16 Pro"}}]”。'
                    "可选节点类型:\n{optional_label}"
                ),
                HumanMessagePromptTemplate.from_template("{query}"),
            ]
        )
        self.generate_cypher_prompt = ChatPromptTemplate.from_messages(
            [
                SystemMessagePromptTemplate.from_template(
                    "你是一个Cypher专家，正在根据入口节点信息和用户输入，参照schema生成准确无误的Cypher查询语句。"
                    "**注意：查询结果中不可以包含嵌入向量等多余属性**\n"
                    "仅返回Cypher语句。\n"
                    "schema:\n{schema}"
                ),
                HumanMessagePromptTemplate.from_template(
                    "入口节点:\n{entry_nodes}\n\n用户输入:\n{query}\n\nCypher语句:"
                ),
            ]
        )
        self.validate_cypher_prompt = ChatPromptTemplate.from_messages(
            [
                SystemMessagePromptTemplate.from_template(
                    "你是一位Cypher专家，正在审查一位初级开发人员编写的Cypher语句。你需要根据schema和用户输入，检查如下内容：\n"
                    "* Cypher语句中是否需要包含用户信息作为过滤条件？\n"
                    "* Cypher语句中是否有任何语法错误？\n"
                    "* Cypher语句中的关系方向是否符合schema中的定义？\n"
                    "* Cypher语句中是否漏定义了变量或使用了未定义的变量？\n"
                    "* Cypher语句检索出的内容能否用于回答用户的问题？\n"
                    '以严格JSON列表格式输出错误信息，比如["错误1", "错误2"]，始终解释schema与Cypher语句之间的差异。'
                    "如果确认没有问题，返回[]即可。\n"
                    "schema:\n{schema}"
                ),
                HumanMessagePromptTemplate.from_template(
                    "入口节点:\n{entry_nodes}\n\n"
                    "用户输入:\n{query}\n\n"
                    "待验证的Cypher语句:\n{cypher}"
                ),
            ]
        )
        self.correct_cypher_prompt = ChatPromptTemplate.from_messages(
            [
                SystemMessagePromptTemplate.from_template(
                    "你是一位Cypher专家，正在根据schema以及提供的错误信息更正Cypher语句。"
                    "仅返回Cypher语句。\n"
                    "schema:\n{schema}"
                ),
                HumanMessagePromptTemplate.from_template(
                    "入口节点:\n{entry_nodes}\n\n"
                    "用户输入:\n{query}\n\n"
                    "错误信息:\n{errors}\n\n"
                    "待更正的Cypher语句:\n{cypher}\n\n"
                    "更正后的Cypher语句:"
                ),
            ]
        )
        self.driver = None
        self.neo4j_schema = ""
        self.cypher_corrector = None
        self.llm = None
        self._database = "shopping"

    def connect(
        self,
        neo4j_url: str,
        neo4j_auth: tuple[str, str],
        *,
        database: str = "shopping",
    ) -> None:
        self._database = database
        self.driver = GraphDatabase.driver(neo4j_url, auth=neo4j_auth)
        neo4j_graph = Neo4jGraph(
            neo4j_url,
            neo4j_auth[0],
            neo4j_auth[1],
            database=database,
            enhanced_schema=True,
        )
        self.neo4j_schema = neo4j_graph.schema
        corrector_schema = [
            Schema(el["start"], el["type"], el["end"])
            for el in neo4j_graph.structured_schema.get("relationships", [])
        ]
        self.cypher_corrector = CypherQueryCorrector(corrector_schema)
        model_name = os.getenv("GRAPH_RAG_LLM_MODEL", "qwen3-coder-480b-a35b-instruct")
        dotenv.load_dotenv()
        api_key = os.getenv("API_KEY")
        if not api_key:
            raise ValueError("商品图谱检索需要配置 API_KEY（通义）")
        self.llm = ChatTongyi(model=model_name, api_key=api_key)

    async def route_label(self, query: str) -> list[RouteItem]:
        prompt = self.route_label_prompt.format_prompt(
            optional_label=self.optional_label, query=query
        )
        llm_output = await self.llm.with_structured_output(RouteOutput).ainvoke(prompt)
        logger.info("入口节点标签与实体:%s", llm_output.outputs)
        return llm_output.outputs

    async def node_retrieval(self, route_res: list[RouteItem], top_k: int):
        pairs = []
        retrieved_nodes: dict[str, list] = {}

        for i in route_res:
            if not i.entity:
                continue
            if i.label == "User":
                user_node = self.driver.execute_query(
                    "match (u:User) where u.user_id = $user_id return u;",
                    {"user_id": int(i.entity)},
                )
                retrieved_nodes.setdefault(i.label, []).append(user_node)
            else:
                pairs.append((i.label, i.entity))

        if not pairs:
            return retrieved_nodes

        labels, entities = zip(*pairs)
        labels, entities = list(labels), list(entities)

        query_texts = [
            " OR ".join(
                [
                    word.strip()
                    for word in jieba.lcut(entity)
                    if re.fullmatch(r"[a-zA-Z0-9\u4e00-\u9fa5]+", word.strip())
                ]
            )
            for entity in entities
        ]
        query_vectors = self.embeddings.embed_documents(list(entities))

        tasks = []
        for label, query_text, query_vector in zip(labels, query_texts, query_vectors):
            retriever = HybridRetriever(
                self.driver,
                vector_index_name=label.lower() + "_vector",
                fulltext_index_name=label.lower() + "_fulltext",
            )
            tasks.append(
                asyncio.to_thread(
                    lambda qt=query_text, qv=query_vector, tk=top_k, r=retriever: r.get_search_results(
                        qt, qv, tk, effective_search_ratio=2
                    )
                )
            )
        results = await asyncio.gather(*tasks)

        for (label, _), result in zip(pairs, results):
            if label != "Attr":
                retrieved_nodes.setdefault(label, []).extend(
                    [
                        {
                            f"{label.lower()}_name": i["node"][f"{label.lower()}_name"],
                            "score": i["score"],
                        }
                        for i in result.records
                    ]
                )
            else:
                retrieved_nodes.setdefault(label, []).extend(
                    [
                        {
                            "attr_name": i["node"]["name"],
                            "score": i["score"],
                        }
                        for i in result.records
                    ]
                )
        logger.info("入口节点:%s", retrieved_nodes)
        return retrieved_nodes

    async def generate_cypher(self, query: str, entry_nodes) -> str:
        prompt = self.generate_cypher_prompt.format_prompt(
            schema=self.neo4j_schema, query=query, entry_nodes=entry_nodes
        )
        llm_output = await self.llm.ainvoke(prompt)
        cypher = extract_cypher(llm_output.content)
        logger.info("Cypher生成:%s", cypher)
        return cypher

    async def validate_cypher(self, query: str, entry_nodes, cypher: str) -> list:
        errors: list = []
        try:
            self.driver.execute_query(f"explain {cypher}")
        except CypherSyntaxError as e:
            errors.append(str(e))

        prompt = self.validate_cypher_prompt.format_prompt(
            schema=self.neo4j_schema,
            query=query,
            cypher=cypher,
            entry_nodes=entry_nodes,
        )
        llm_output = await self.llm.ainvoke(prompt)
        try:
            parsed = json.loads(llm_output.content)
            if isinstance(parsed, list):
                errors.extend(parsed)
            elif parsed:
                errors.append(str(parsed))
        except json.JSONDecodeError:
            logger.warning("Cypher 验证 LLM 输出非 JSON: %s", llm_output.content[:200])

        logger.info("Cypher验证:%s", errors)
        return errors

    async def correct_cypher(self, query: str, entry_nodes, cypher: str, errors) -> str:
        prompt = self.correct_cypher_prompt.format_prompt(
            schema=self.neo4j_schema,
            query=query,
            cypher=cypher,
            entry_nodes=entry_nodes,
            errors=errors,
        )
        llm_output = await self.llm.ainvoke(prompt)
        return extract_cypher(llm_output.content)

    async def search_raw(
        self,
        query: str,
        *,
        user_id: str | None = None,
        events: list[dict[str, Any]] | None = None,
    ) -> list[Document]:
        query = (query or "").strip()
        if not query:
            return [Document(page_content="空")]

        chat_history = get_chat_history_from_events(events, user_id)
        # 与 Rasa 版一致：路由用近期对话；首轮无历史时用当前问句
        route_res = await self.route_label(chat_history or query)
        entry_nodes = await self.node_retrieval(route_res, 10)
        cypher = await self.generate_cypher(query, entry_nodes)
        errors = await self.validate_cypher(query, entry_nodes, cypher)
        if errors:
            cypher = await self.correct_cypher(query, entry_nodes, cypher, errors)
        cypher = self.cypher_corrector(cypher)
        logger.info("Cypher校正:%s", cypher)

        try:
            records = self.driver.execute_query(cypher).records
            return [Document(page_content=str(dict(rec))) for rec in records]
        except Exception as e:
            logger.warning("执行Cypher语句异常: %s", e)
            return [Document(page_content=f"查询执行失败: {e}")]

    async def search_as_context(
        self,
        query: str,
        *,
        user_id: str | None = None,
        events: list[dict[str, Any]] | None = None,
    ) -> str:
        docs = await self.search_raw(query, user_id=user_id, events=events)
        if not docs:
            return "（无图谱检索结果）"
        return "\n".join(d.page_content for d in docs[:20])
