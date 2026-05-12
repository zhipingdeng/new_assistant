"""Neo4j 入库脚本（适配当前 ORM schema）。

图结构：
  (SKU)-[:BELONG]->(Category)
"""

from __future__ import annotations

import pymysql
from neo4j import GraphDatabase

import config


def query_mysql():
    """从 MySQL 查询商品数据。"""
    conn = pymysql.connect(**config.MYSQL_CONFIG)
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cur:
            cur.execute(
                "SELECT s.sku_id, s.sku_name, s.sku_price, s.sku_count, "
                "s.sku_category "
                "FROM sku_info s"
            )
            skus = cur.fetchall()

            cur.execute("SELECT product_category FROM product_category")
            categories = [r["product_category"] for r in cur.fetchall()]

        return {"skus": skus, "categories": categories}
    finally:
        conn.close()


def import_to_neo4j(data):
    """导入数据到 Neo4j。"""
    driver = GraphDatabase.driver(config.NEO4J_URI, auth=config.NEO4J_AUTH)

    try:
        driver.execute_query("MATCH (n) DETACH DELETE n")

        for c in [
            "CREATE CONSTRAINT sku_id IF NOT EXISTS FOR (s:SKU) REQUIRE s.sku_id IS UNIQUE",
            "CREATE CONSTRAINT cat_name IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE",
        ]:
            driver.execute_query(c)

        # Category 节点
        for name in data["categories"]:
            driver.execute_query(
                "MERGE (c:Category {name: $name})", parameters_={"name": name}
            )

        # SKU 节点 + BELONG 关系
        for sku in data["skus"]:
            driver.execute_query(
                "MERGE (s:SKU {sku_id: $sku_id}) "
                "SET s.name = $name, s.price = $price, s.count = $count",
                parameters_={
                    "sku_id": sku["sku_id"],
                    "name": sku["sku_name"],
                    "price": float(sku["sku_price"]),
                    "count": sku["sku_count"],
                },
            )
            if sku["sku_category"]:
                driver.execute_query(
                    "MATCH (s:SKU {sku_id: $sku_id}), (c:Category {name: $cat}) "
                    "MERGE (s)-[:BELONG]->(c)",
                    parameters_={"sku_id": sku["sku_id"], "cat": sku["sku_category"]},
                )

        print(f"导入完成：{len(data['skus'])} 个 SKU，{len(data['categories'])} 个分类")
    finally:
        driver.close()


if __name__ == "__main__":
    print("正在从 MySQL 查询数据...")
    data = query_mysql()
    print(f"查询到 {len(data['skus'])} 个 SKU，{len(data['categories'])} 个分类")
    print("正在导入 Neo4j...")
    import_to_neo4j(data)
    print("完成！")
