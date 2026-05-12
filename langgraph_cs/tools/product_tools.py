"""商品知识图谱工具（适配当前 SKU → Category 图结构）。"""

from __future__ import annotations

import logging
from functools import lru_cache

from langchain_core.tools import tool
from neo4j import GraphDatabase

logger = logging.getLogger(__name__)

_driver = None
_driver_attempted = False


def _get_driver():
    global _driver, _driver_attempted
    if _driver_attempted:
        return _driver
    _driver_attempted = True
    try:
        from langgraph_cs.config import NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

        _driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        _driver.verify_connectivity()
    except Exception as e:
        logger.error("Neo4j 连接失败: %s", e)
        _driver = None
    return _driver


def _query_neo4j(cypher: str, params: dict | None = None) -> list[dict]:
    driver = _get_driver()
    if not driver:
        return []
    try:
        from langgraph_cs.config import NEO4J_DATABASE

        records, _, _ = driver.execute_query(
            cypher, parameters_=params or {}, database_=NEO4J_DATABASE
        )
        return [dict(r) for r in records]
    except Exception as e:
        logger.warning("Neo4j 查询失败: %s", e)
        return []


@tool
def search_product_graph(query: str) -> str:
    """搜索商品知识图谱，回答关于商品、分类、价格的问题。

    Args:
        query: 用户的商品相关问题（如"推荐手机"、"有什么数码产品"、"XX多少钱"）
    """
    driver = _get_driver()
    if not driver:
        return "商品知识图谱暂不可用"

    query_lower = query.strip().lower()

    # 尝试按商品名称搜索
    name_results = _query_neo4j(
        "MATCH (s:SKU) WHERE toLower(s.name) CONTAINS $q "
        "OPTIONAL MATCH (s)-[:BELONG]->(c:Category) "
        "RETURN s.sku_id AS sku_id, s.name AS name, s.price AS price, "
        "s.count AS stock, c.name AS category "
        "LIMIT 10",
        {"q": query_lower},
    )

    # 如果名称没匹配，尝试按分类搜索
    if not name_results:
        # 从 query 中提取关键词做分类匹配
        cat_results = _query_neo4j(
            "MATCH (s:SKU)-[:BELONG]->(c:Category) "
            "WHERE toLower(c.name) CONTAINS $q "
            "RETURN s.sku_id AS sku_id, s.name AS name, s.price AS price, "
            "s.count AS stock, c.name AS category "
            "LIMIT 10",
            {"q": query_lower},
        )
        if cat_results:
            name_results = cat_results

    # 如果仍然没有结果，尝试用 jieba 分词后的关键词匹配
    if not name_results:
        try:
            import jieba
            words = [
                w.strip() for w in jieba.lcut(query)
                if len(w.strip()) >= 2 and w.strip() not in ("推荐", "有什么", "哪些", "什么", "帮我", "看看", "我想", "需要")
            ]
            for word in words[:3]:
                results = _query_neo4j(
                    "MATCH (s:SKU) WHERE toLower(s.name) CONTAINS $w "
                    "OPTIONAL MATCH (s)-[:BELONG]->(c:Category) "
                    "RETURN s.sku_id AS sku_id, s.name AS name, s.price AS price, "
                    "s.count AS stock, c.name AS category "
                    "LIMIT 5",
                    {"w": word.lower()},
                )
                if results:
                    name_results.extend(results)
                    break
                # 也搜分类
                results = _query_neo4j(
                    "MATCH (s:SKU)-[:BELONG]->(c:Category) "
                    "WHERE toLower(c.name) CONTAINS $w "
                    "RETURN s.sku_id AS sku_id, s.name AS name, s.price AS price, "
                    "s.count AS stock, c.name AS category "
                    "LIMIT 5",
                    {"w": word.lower()},
                )
                if results:
                    name_results.extend(results)
                    break
        except Exception:
            pass

    # 去重
    seen = set()
    unique = []
    for r in name_results:
        key = r.get("sku_id")
        if key not in seen:
            seen.add(key)
            unique.append(r)
    name_results = unique

    if not name_results:
        # 最后兜底：返回所有商品的概览
        all_results = _query_neo4j(
            "MATCH (s:SKU) OPTIONAL MATCH (s)-[:BELONG]->(c:Category) "
            "RETURN s.sku_id AS sku_id, s.name AS name, s.price AS price, "
            "s.count AS stock, c.name AS category "
            "ORDER BY s.price DESC LIMIT 10"
        )
        if all_results:
            name_results = all_results

    if not name_results:
        return "未找到相关商品信息"

    # 格式化结果
    lines = ["为您找到以下商品：\n"]
    for r in name_results:
        cat = r.get("category", "未分类")
        stock = r.get("stock", 0)
        stock_info = f"库存充足" if stock > 50 else (f"仅剩{stock}件" if stock > 0 else "暂时缺货")
        lines.append(
            f"- **{r['name']}** | 分类: {cat} | 价格: ¥{r['price']:.2f} | {stock_info}"
        )

    return "\n".join(lines)


@tool
def list_categories() -> str:
    """查询所有商品分类列表。"""
    results = _query_neo4j(
        "MATCH (c:Category) OPTIONAL MATCH (s:SKU)-[:BELONG]->(c) "
        "RETURN c.name AS name, count(s) AS sku_count "
        "ORDER BY sku_count DESC"
    )
    if not results:
        return "暂无商品分类数据"
    lines = ["商品分类列表：\n"]
    for r in results:
        lines.append(f"- **{r['name']}**（{r['sku_count']}件商品）")
    return "\n".join(lines)
