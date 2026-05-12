from db.db_table_class import *
import random
from uuid import uuid4
from faker import Faker
from datetime import datetime, timedelta
from sqlalchemy import create_engine, or_
from sqlalchemy.orm import Session, joinedload

# 创建数据库引擎
db_host = "localhost"
db_port = 3306
db_name = "ecs"
db_user_name = "root"
db_password = "123456"
url = f"mysql+pymysql://{db_user_name}:{db_password}@{db_host}:{db_port}/{db_name}?charset=utf8"
engine = create_engine(url)

fake = Faker("zh_CN")

# 中国省市区数据（常用地区）
REGIONS_DATA = [
    ("北京市", "北京市", "东城区"), ("北京市", "北京市", "西城区"), ("北京市", "北京市", "朝阳区"),
    ("北京市", "北京市", "海淀区"), ("北京市", "北京市", "丰台区"), ("北京市", "北京市", "石景山区"),
    ("上海市", "上海市", "黄浦区"), ("上海市", "上海市", "徐汇区"), ("上海市", "上海市", "长宁区"),
    ("上海市", "上海市", "静安区"), ("上海市", "上海市", "普陀区"), ("上海市", "上海市", "浦东新区"),
    ("广东省", "广州市", "天河区"), ("广东省", "广州市", "越秀区"), ("广东省", "广州市", "海珠区"),
    ("广东省", "广州市", "白云区"), ("广东省", "深圳市", "福田区"), ("广东省", "深圳市", "南山区"),
    ("广东省", "深圳市", "罗湖区"), ("广东省", "深圳市", "宝安区"), ("广东省", "深圳市", "龙岗区"),
    ("广东省", "东莞市", "莞城区"), ("广东省", "东莞市", "南城区"), ("广东省", "佛山市", "禅城区"),
    ("浙江省", "杭州市", "西湖区"), ("浙江省", "杭州市", "上城区"), ("浙江省", "杭州市", "下城区"),
    ("浙江省", "杭州市", "拱墅区"), ("浙江省", "杭州市", "滨江区"), ("浙江省", "宁波市", "海曙区"),
    ("浙江省", "宁波市", "鄞州区"), ("浙江省", "温州市", "鹿城区"), ("浙江省", "温州市", "龙湾区"),
    ("江苏省", "南京市", "玄武区"), ("江苏省", "南京市", "秦淮区"), ("江苏省", "南京市", "鼓楼区"),
    ("江苏省", "南京市", "建邺区"), ("江苏省", "苏州市", "姑苏区"), ("江苏省", "苏州市", "虎丘区"),
    ("江苏省", "苏州市", "吴中区"), ("江苏省", "无锡市", "梁溪区"), ("江苏省", "无锡市", "锡山区"),
    ("四川省", "成都市", "锦江区"), ("四川省", "成都市", "青羊区"), ("四川省", "成都市", "武侯区"),
    ("四川省", "成都市", "成华区"), ("四川省", "成都市", "高新区"), ("四川省", "绵阳市", "涪城区"),
    ("湖北省", "武汉市", "江岸区"), ("湖北省", "武汉市", "江汉区"), ("湖北省", "武汉市", "硚口区"),
    ("湖北省", "武汉市", "武昌区"), ("湖北省", "武汉市", "洪山区"), ("湖北省", "武汉市", "东湖高新区"),
    ("湖南省", "长沙市", "芙蓉区"), ("湖南省", "长沙市", "天心区"), ("湖南省", "长沙市", "岳麓区"),
    ("湖南省", "长沙市", "开福区"), ("湖南省", "长沙市", "雨花区"),
    ("河南省", "郑州市", "中原区"), ("河南省", "郑州市", "二七区"), ("河南省", "郑州市", "管城区"),
    ("河南省", "郑州市", "金水区"), ("河南省", "郑州市", "上街区"),
    ("山东省", "济南市", "历下区"), ("山东省", "济南市", "市中区"), ("山东省", "济南市", "槐荫区"),
    ("山东省", "青岛市", "市南区"), ("山东省", "青岛市", "市北区"), ("山东省", "青岛市", "黄岛区"),
    ("福建省", "福州市", "鼓楼区"), ("福建省", "福州市", "台江区"), ("福建省", "厦门市", "思明区"),
    ("福建省", "厦门市", "湖里区"), ("福建省", "厦门市", "海沧区"),
    ("安徽省", "合肥市", "瑶海区"), ("安徽省", "合肥市", "庐阳区"), ("安徽省", "合肥市", "蜀山区"),
    ("河北省", "石家庄市", "长安区"), ("河北省", "石家庄市", "桥西区"), ("河北省", "石家庄市", "新华区"),
    ("陕西省", "西安市", "新城区"), ("陕西省", "西安市", "碑林区"), ("陕西省", "西安市", "莲湖区"),
    ("陕西省", "西安市", "雁塔区"), ("陕西省", "西安市", "未央区"),
    ("重庆市", "重庆市", "渝中区"), ("重庆市", "重庆市", "大渡口区"), ("重庆市", "重庆市", "江北区"),
    ("重庆市", "重庆市", "沙坪坝区"), ("重庆市", "重庆市", "九龙坡区"),
    ("天津市", "天津市", "和平区"), ("天津市", "天津市", "河东区"), ("天津市", "天津市", "河西区"),
    ("辽宁省", "沈阳市", "和平区"), ("辽宁省", "沈阳市", "沈河区"), ("辽宁省", "大连市", "中山区"),
    ("吉林省", "长春市", "南关区"), ("吉林省", "长春市", "宽城区"),
    ("黑龙江省", "哈尔滨市", "道里区"), ("黑龙江省", "哈尔滨市", "南岗区"),
    ("江西省", "南昌市", "东湖区"), ("江西省", "南昌市", "西湖区"),
    ("云南省", "昆明市", "五华区"), ("云南省", "昆明市", "盘龙区"),
    ("贵州省", "贵阳市", "南明区"), ("贵州省", "贵阳市", "云岩区"),
    ("甘肃省", "兰州市", "城关区"), ("甘肃省", "兰州市", "七里河区"),
    ("山西省", "太原市", "迎泽区"), ("山西省", "太原市", "杏花岭区"),
    ("海南省", "海口市", "龙华区"), ("海南省", "海口市", "美兰区"),
]


def import_region_data():
    """导入省市区基础数据"""
    with Session(engine) as session:
        # 检查是否已有数据
        count = session.query(Region).count()
        if count > 0:
            print(f"region 表已有 {count} 条数据，跳过导入")
            return

        regions = []
        for province, city, district in REGIONS_DATA:
            regions.append(Region(
                province=province,
                city=city,
                district=district,
            ))
        session.add_all(regions)
        session.commit()
        print(f"已导入 {len(regions)} 条地区数据")


# 确保 region 表有数据
import_region_data()

with Session(engine) as session:
    regions = session.query(Region).all()


def gen_new_time(this_time: datetime | None, delta_seconds: int) -> datetime | None:
    """生成处于[this_time, this_time+delta_seconds)，且不超过当前时间的新时间"""
    if this_time is None:
        return None
    delta_seconds = int(
        min(delta_seconds, (datetime.now() - this_time).total_seconds())
    )
    return this_time + timedelta(seconds=random.randint(0, delta_seconds))


def import_receive_info(nums=50):
    """导入收货信息"""
    if nums == 0:
        return
    region = random.choices(regions, k=nums)
    with Session(engine) as session:
        user_infos = session.query(UserInfo).all()
        receive_infos = [
            ReceiveInfo(
                receive_id="rec" + uuid4().hex[:16],
                user_id=random.choice(user_infos).user_id,
                receiver_name=fake.name(),
                receiver_phone=fake.phone_number(),
                receive_province=region[i].province,
                receive_city=region[i].city,
                receive_district=region[i].district,
                receive_street_address=fake.street_address(),
            )
            for i in range(nums)
        ]
        session.add_all(receive_infos)
        session.commit()


def import_order_info(nums=50):
    """导入订单信息"""
    if nums == 0:
        return
    with Session(engine) as session:
        user_infos = (
            session.query(UserInfo)
            .options(joinedload(UserInfo.receive_info))
            .filter(UserInfo.receive_info.any())
            .all()
        )
    if not user_infos:
        raise Exception("缺少收货信息")
    order_infos = [gen_order_info(random.choice(user_infos)) for _ in range(nums)]
    with Session(engine) as session:
        session.add_all(order_infos)
        session.commit()


def gen_logistics_tracking(
    create_time: datetime,
    shipping_info: ReceiveInfo,
    receive_info: ReceiveInfo,
    delivered: bool,
):
    """生成物流轨迹"""
    tracking = []
    this_time = gen_new_time(create_time, 6 * 60 * 60)
    this_address = (
        shipping_info.receive_province
        + shipping_info.receive_city
        + shipping_info.receive_district
    )
    tracking.append(
        this_time.strftime("%Y-%m-%d %H:%M:%S") + " " + this_address + " " + "已揽收"
    )
    for _ in range(random.randint(1, 3)):
        this_time = gen_new_time(this_time, 1 * 60 * 60)
        pre_address = this_address
        region = random.choice(regions)
        this_address = region.province + region.city
        tracking.append(
            this_time.strftime("%Y-%m-%d %H:%M:%S")
            + " 离开 "
            + pre_address
            + "，发往 "
            + this_address
        )
        this_time = gen_new_time(this_time, 6 * 60 * 60)
        tracking.append(
            this_time.strftime("%Y-%m-%d %H:%M:%S") + " 到达 " + this_address
        )
    this_time = gen_new_time(this_time, 1 * 60 * 60)
    pre_address = this_address
    this_address = receive_info.receive_province + receive_info.receive_city
    tracking.append(
        this_time.strftime("%Y-%m-%d %H:%M:%S")
        + " 离开 "
        + pre_address
        + "，发往 "
        + this_address
    )
    this_time = gen_new_time(this_time, 6 * 60 * 60)
    this_address += receive_info.receive_district
    tracking.append(this_time.strftime("%Y-%m-%d %H:%M:%S") + " 到达 " + this_address)
    this_time = gen_new_time(this_time, 3 * 60 * 60)
    this_address += receive_info.receive_street_address
    tracking.append(
        this_time.strftime("%Y-%m-%d %H:%M:%S")
        + " "
        + this_address
        + " "
        + fake.name()
        + fake.phone_number()
        + " 派送中"
    )
    delivered_time = gen_new_time(this_time, 3 * 60 * 60)
    tracking.append(
        delivered_time.strftime("%Y-%m-%d %H:%M:%S") + " " + this_address + " 已签收"
    )
    if delivered:
        return "\n".join(tracking), delivered_time
    else:
        return "\n".join(tracking[0 : random.randint(1, len(tracking) - 1)]), None


def gen_logistics(
    create_time: datetime,
    receive_info: ReceiveInfo,
    logistics_category: str,
    delivered: bool,
) -> Logistics:
    """生成物流信息"""
    if logistics_category not in [None, "退货", "换货退货", "换货发货"]:
        raise ValueError(
            "logistics_category must in [None, '退货', '换货退货','换货发货']"
        )
    region = random.choice(regions)
    # 发货信息
    shipping_info = ReceiveInfo(
        receive_id=None,
        user_id=None,
        receiver_name=None,
        receiver_phone=None,
        receive_province=region.province,
        receive_city=region.city,
        receive_district=region.district,
        receive_street_address=fake.street_address(),
    )
    create_time = gen_new_time(create_time, 6 * 60 * 60)
    if logistics_category in ["退货", "换货退货"]:
        # 调换发货信息和收货信息
        shipping_info, receive_info = receive_info, shipping_info
    logistics_tracking, delivered_time = gen_logistics_tracking(
        create_time, shipping_info, receive_info, delivered
    )
    return Logistics(
        logistics_id="lgt" + uuid4().hex[:16],
        create_time=create_time,
        delivered_time=delivered_time,
        logistics_tracking=logistics_tracking,
        logistics_category=logistics_category,
    )


def gen_postsale(
    create_time: datetime,
    order_detail: OrderDetail,
    receive_info: ReceiveInfo,
    postsale_type,
    postsale_status: PostsaleStatus,
) -> Postsale:
    """订单明细关联售后信息"""
    create_time = gen_new_time(create_time, 6 * 60 * 60)
    # 订单明细->商品信息->商品分类->售后原因
    with Session(engine) as session:
        sku_info = (
            session.query(SkuInfo).filter(SkuInfo.sku_id == order_detail.sku_id).first()
        )
        product_category = sku_info.sku_category
        postsale_reasons = (
            session.query(PostsaleReason)
            .filter(
                or_(
                    PostsaleReason.product_category == product_category,
                    PostsaleReason.product_category.is_(None),
                )
            )
            .all()
        )
    # 生成售后信息
    postsale = Postsale(
        postsale_id="pts" + uuid4().hex[:16],
        create_time=create_time,
        order_detail_id=order_detail.order_detail_id,
        postsale_reason=random.choice(postsale_reasons).postsale_reason,
        postsale_status=postsale_status.postsale_status,
        complete_time=None,
        refund_amount=order_detail.final_amount,
        postsale_type=postsale_type,
        receive_id=receive_info.receive_id,
    )
    if postsale_status.status_code <= 420:
        pass
    elif postsale_status.status_code >= 900 and postsale_status.status_code <= 920:
        # 生成完成时间
        postsale.complete_time = gen_new_time(create_time, 24 * 60 * 60)
    elif postsale_type == "退货":
        # 生成完成时间和退货物流信息
        logistics = gen_logistics(
            create_time, receive_info, "退货", postsale_status.status_code >= 900
        )
        postsale.logistics.append(logistics)
        postsale.complete_time = gen_new_time(logistics.delivered_time, 12 * 60 * 60)
    elif postsale_type == "换货":
        postsale.refund_amount = None
        # 生成完成时间和换货物流信息
        logistics = gen_logistics(
            create_time,
            receive_info,
            "换货退货",
            random.choice([True, False])
            or postsale_status.status_code >= 900
            or postsale_status.postsale_status == "换发货",
        )
        postsale.logistics.append(logistics)
        if (
            logistics.delivered_time is not None
            and postsale_status.postsale_status != "换退货"
        ):
            logistics = gen_logistics(
                logistics.delivered_time,
                receive_info,
                "换货发货",
                postsale_status.status_code >= 900,
            )
            postsale.logistics.append(logistics)
            postsale.complete_time = gen_new_time(logistics.delivered_time, 6 * 60 * 60)
    order_detail.postsale.append(postsale)
    return postsale


def gen_order_detail(order_id) -> OrderDetail:
    """生成不包含售后信息的订单明细信息"""
    with Session(engine) as session:
        # 选择商品信息
        sku_info = random.choice(session.query(SkuInfo).all())
    # 选择商品数量
    sku_count = random.choices([1, 2, 3, 4, 5, 6], weights=[70, 10, 5, 5, 5, 5])[0]
    total_amount = sku_info.sku_price * sku_count
    discount_amount = random.uniform(0, float(total_amount))
    final_amount = float(total_amount) - discount_amount
    order_detail = OrderDetail(
        order_detail_id="ordd" + uuid4().hex[:16],
        order_id=order_id,
        sku_id=sku_info.sku_id,
        sku_name=sku_info.sku_name,
        sku_count=sku_count,
        total_amount=total_amount,
        final_amount=final_amount,
        discount_amount=discount_amount,
    )
    return order_detail


def gen_order_info(user_info: UserInfo) -> OrderInfo:
    """生成订单信息"""
    # 选择收货信息
    receive_info = random.choice(user_info.receive_info)
    # 选择订单状态
    with Session(engine) as session:
        order_status = random.choice(session.query(OrderStatus).all())
    # 创建时间：当前时间2-14天之前
    create_time = datetime.now() - timedelta(
        seconds=random.randint(2 * 24 * 60 * 60, 14 * 24 * 60 * 60)
    )
    # 生成订单信息
    order_info = OrderInfo(
        order_id="ord" + uuid4().hex[:16],
        create_time=create_time,
        user_id=user_info.user_id,
        receive_id=receive_info.receive_id,
        order_status=order_status.order_status,
        payment_time=None,
        delivered_time=None,
        complete_time=None,
    )
    # 生成订单明细信息
    nums = random.choices([1, 2, 3], weights=[80, 18, 2])[0]
    order_details = [gen_order_detail(order_info.order_id) for _ in range(nums)]
    order_info.order_detail = order_details
    # 根据状态生成并调整其他信息
    if order_status.order_status == "待支付":
        return order_info
    # 生成支付时间
    order_info.payment_time = gen_new_time(create_time, 15 * 60)
    if order_status.order_status == "已取消":
        # 生成完成时间
        order_info.complete_time = gen_new_time(create_time, 6 * 60 * 60)
        # 可能在支付前取消
        if random.choice([True, False]):
            # 删除支付时间
            order_info.complete_time = order_info.payment_time
            order_info.payment_time = None
        return order_info
    if order_status.order_status == "待发货":
        return order_info
    # 生成物流信息
    delivered = True if order_status.status_code >= 330 else False
    logistics = gen_logistics(order_info.payment_time, receive_info, None, delivered)
    order_info.logistics = [logistics]
    order_info.delivered_time = logistics.delivered_time
    if order_status.status_code < 400:
        return order_info
    have_postsale = random.choices([True, False], weights=[20, 80])[0]
    # 如果已完成且没有售后记录，不生成售后信息
    if not have_postsale and order_status.order_status != "售后中":
        # 生成完成时间
        order_info.complete_time = gen_new_time(order_info.delivered_time, 6 * 60 * 60)
        return order_info
    # 确定售后类型和售后状态
    postsale_type = random.choice(["退款", "退货", "换货"])
    type_condition = {
        "退款": PostsaleStatus.is_refund == True,
        "退货": PostsaleStatus.is_return == True,
        "换货": PostsaleStatus.is_exchange == True,
    }
    status_condition = (
        PostsaleStatus.status_code >= 900
        if order_status.order_status == "已完成"
        else PostsaleStatus.status_code <= 499
    )
    with Session(engine) as session:
        postsale_status = random.choice(
            session.query(PostsaleStatus)
            .filter(
                type_condition[postsale_type],
                (status_condition),
            )
            .all()
        )
    # 选择若干个订单明细关联售后信息
    order_details = random.choices(
        order_info.order_detail,
        k=random.randint(1, len(order_info.order_detail)),
    )
    postsales = [
        gen_postsale(
            order_info.delivered_time,
            order_detail,
            receive_info,
            postsale_type,
            postsale_status,
        )
        for order_detail in order_details
    ]
    if order_status.order_status == "售后中":
        return order_info
    # 生成完成时间
    order_info.complete_time = max([postsale.complete_time for postsale in postsales])
    return order_info


def clear_tables(run=False):
    """清空生成的数据"""
    tables = [
        LogisticsComplaintsRecord,
        t_postsale_logistics,
        t_order_logistics,
        Logistics,
        Postsale,
        OrderDetail,
        OrderInfo,
        ReceiveInfo,
    ]

    with Session(engine) as session:
        try:
            for table in tables:
                session.query(table).delete()
            session.commit()
            print("已清空先前生成的数据")
        except Exception as e:
            session.rollback()
            print(f"清空失败: {e}")


if __name__ == "__main__":
    clear_tables(True)  # 清空先前生成的数据
    import_receive_info(30)  # 导入收货信息
    import_order_info(200)  # 导入订单信息
