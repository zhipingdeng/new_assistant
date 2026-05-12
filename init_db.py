"""初始化数据库：创建所有表。"""

from db.db_table_class import Base
from sqlalchemy import create_engine

import config

url = f"mysql+pymysql://{config.MYSQL_CONFIG['user']}:{config.MYSQL_CONFIG['password']}@{config.MYSQL_CONFIG['host']}:{config.MYSQL_CONFIG['port']}/{config.MYSQL_CONFIG['database']}?charset=utf8"
engine = create_engine(url)

print("正在创建所有表...")
Base.metadata.create_all(engine)
print("所有表创建完成！")
print(f"表列表：{list(Base.metadata.tables.keys())}")
