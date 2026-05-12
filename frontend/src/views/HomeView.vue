<template>
  <div class="home-page">
    <!-- 顶部导航 -->
    <header class="header">
      <div class="header-inner">
        <div class="brand" @click="router.push('/')">
          <svg viewBox="0 0 40 40" fill="none" class="logo-icon">
            <rect width="40" height="40" rx="10" fill="#6366f1"/>
            <path d="M12 20L18 26L28 14" stroke="white" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          <span>智选商城</span>
        </div>
        <div class="search-bar">
          <svg class="search-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z" clip-rule="evenodd"/></svg>
          <input v-model="searchQuery" type="text" placeholder="搜索商品、品牌、类目..." @keydown.enter="handleSearch" />
          <button class="btn-search" @click="handleSearch">搜索</button>
        </div>
        <div class="header-actions">
          <router-link to="/orders" class="action-link">
            <svg viewBox="0 0 20 20" fill="currentColor"><path d="M9 2a1 1 0 000 2h2a1 1 0 100-2H9z"/><path fill-rule="evenodd" d="M4 5a2 2 0 012-2 3 3 0 003 3h2a3 3 0 003-3 2 2 0 012 2v11a2 2 0 01-2 2H6a2 2 0 01-2-2V5zm3 4a1 1 0 000 2h.01a1 1 0 100-2H7zm3 0a1 1 0 000 2h3a1 1 0 100-2h-3zm-3 4a1 1 0 100 2h.01a1 1 0 100-2H7zm3 0a1 1 0 100 2h3a1 1 0 100-2h-3z" clip-rule="evenodd"/></svg>
            我的订单
          </router-link>
          <div class="user-dropdown" @click="showUserMenu = !showUserMenu">
            <div class="avatar">{{ auth.username?.[0]?.toUpperCase() || 'U' }}</div>
            <span>{{ auth.username }}</span>
            <div class="dropdown-menu" v-if="showUserMenu">
              <div class="dropdown-item" @click="handleLogout">退出登录</div>
            </div>
          </div>
        </div>
      </div>
    </header>

    <!-- 分类导航 -->
    <nav class="category-nav">
      <div class="category-inner">
        <div class="category-item" :class="{ active: activeCategory === 'all' }" @click="activeCategory = 'all'">全部商品</div>
        <div class="category-item" :class="{ active: activeCategory === 'phone' }" @click="activeCategory = 'phone'">手机数码</div>
        <div class="category-item" :class="{ active: activeCategory === 'computer' }" @click="activeCategory = 'computer'">电脑办公</div>
        <div class="category-item" :class="{ active: activeCategory === 'appliance' }" @click="activeCategory = 'appliance'">家用电器</div>
        <div class="category-item" :class="{ active: activeCategory === 'clothing' }" @click="activeCategory = 'clothing'">服饰鞋包</div>
        <div class="category-item" :class="{ active: activeCategory === 'food' }" @click="activeCategory = 'food'">食品生鲜</div>
        <div class="category-item" :class="{ active: activeCategory === 'beauty' }" @click="activeCategory = 'beauty'">美妆护肤</div>
      </div>
    </nav>

    <!-- 轮播 Banner -->
    <section class="banner">
      <div class="banner-content">
        <h2>618 年中大促</h2>
        <p>全场低至5折起，更有满减优惠等你来</p>
        <button class="btn-banner">立即抢购</button>
      </div>
      <div class="banner-badges">
        <div class="badge">
          <span class="badge-num">08</span>
          <span class="badge-label">时</span>
        </div>
        <span class="badge-sep">:</span>
        <div class="badge">
          <span class="badge-num">23</span>
          <span class="badge-label">分</span>
        </div>
        <span class="badge-sep">:</span>
        <div class="badge">
          <span class="badge-num">45</span>
          <span class="badge-label">秒</span>
        </div>
      </div>
    </section>

    <!-- 商品列表 -->
    <section class="products-section">
      <div class="section-header">
        <h2>热门推荐</h2>
        <div class="sort-tabs">
          <span :class="{ active: sortBy === 'default' }" @click="sortBy = 'default'">综合排序</span>
          <span :class="{ active: sortBy === 'sales' }" @click="sortBy = 'sales'">销量</span>
          <span :class="{ active: sortBy === 'price' }" @click="sortBy = 'price'">价格</span>
        </div>
      </div>
      <div class="products-grid">
        <div v-for="product in filteredProducts" :key="product.id" class="product-card" @click="viewProduct(product)">
          <div class="product-image" :style="{ background: product.color }">
            <span class="product-emoji">{{ product.emoji }}</span>
            <div class="product-tag" v-if="product.tag">{{ product.tag }}</div>
          </div>
          <div class="product-info">
            <h3 class="product-name">{{ product.name }}</h3>
            <p class="product-desc">{{ product.desc }}</p>
            <div class="product-bottom">
              <div class="product-price">
                <span class="price-symbol">¥</span>
                <span class="price-value">{{ product.price }}</span>
                <span class="price-original" v-if="product.originalPrice">¥{{ product.originalPrice }}</span>
              </div>
              <div class="product-sales">已售 {{ product.sales }}</div>
            </div>
            <div class="product-actions">
              <button class="btn-cart" @click.stop="addToCart(product)">加入购物车</button>
              <button class="btn-buy" @click.stop="buyNow(product)">立即购买</button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 底部 -->
    <footer class="footer">
      <div class="footer-inner">
        <div class="footer-col">
          <h4>购物指南</h4>
          <p>购物流程</p>
          <p>会员介绍</p>
          <p>生活旅行</p>
        </div>
        <div class="footer-col">
          <h4>配送方式</h4>
          <p>上门自提</p>
          <p>配送服务</p>
          <p>配送费收取</p>
        </div>
        <div class="footer-col">
          <h4>售后服务</h4>
          <p>退换货政策</p>
          <p>退换货流程</p>
          <p>价格保护</p>
        </div>
        <div class="footer-col">
          <h4>关于我们</h4>
          <p>联系我们</p>
          <p>招贤纳士</p>
          <p>商家入驻</p>
        </div>
      </div>
      <div class="footer-bottom">
        <p>© 2026 智选商城 版权所有 | 基于 LangGraph 多智能体架构</p>
      </div>
    </footer>

    <!-- 商品详情弹窗 -->
    <div class="modal-overlay" v-if="selectedProduct" @click.self="selectedProduct = null">
      <div class="modal-content">
        <button class="modal-close" @click="selectedProduct = null">×</button>
        <div class="modal-body">
          <div class="modal-image" :style="{ background: selectedProduct.color }">
            <span class="product-emoji large">{{ selectedProduct.emoji }}</span>
          </div>
          <div class="modal-info">
            <h2>{{ selectedProduct.name }}</h2>
            <p class="modal-desc">{{ selectedProduct.desc }}</p>
            <div class="modal-price">
              <span class="price-symbol">¥</span>
              <span class="price-value large">{{ selectedProduct.price }}</span>
              <span class="price-original" v-if="selectedProduct.originalPrice">¥{{ selectedProduct.originalPrice }}</span>
            </div>
            <div class="modal-specs">
              <div class="spec-row">
                <span class="spec-label">品牌</span>
                <span class="spec-value">{{ selectedProduct.brand }}</span>
              </div>
              <div class="spec-row">
                <span class="spec-label">分类</span>
                <span class="spec-value">{{ selectedProduct.category }}</span>
              </div>
              <div class="spec-row">
                <span class="spec-label">销量</span>
                <span class="spec-value">{{ selectedProduct.sales }}</span>
              </div>
            </div>
            <div class="modal-actions">
              <button class="btn-cart" @click="addToCart(selectedProduct)">加入购物车</button>
              <button class="btn-buy" @click="buyNow(selectedProduct)">立即购买</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const searchQuery = ref('')
const activeCategory = ref('all')
const sortBy = ref('default')
const showUserMenu = ref(false)
const selectedProduct = ref<any>(null)

const products = ref([
  { id: 1, name: 'iPhone 15 Pro Max', desc: 'A17 Pro 芯片 | 钛金属设计 | 48MP 主摄', price: 9999, originalPrice: 10999, sales: '2.3万', category: '手机', brand: 'Apple', emoji: '📱', color: 'linear-gradient(135deg, #1a1a2e 0%, #16213e 100%)', tag: '新品' },
  { id: 2, name: 'HUAWEI Mate 60 Pro', desc: '麒麟9000S | 卫星通信 | 昆仑玻璃', price: 6999, originalPrice: 7999, sales: '5.1万', category: '手机', brand: '华为', emoji: '📲', color: 'linear-gradient(135deg, #0f3460 0%, #16213e 100%)', tag: '热销' },
  { id: 3, name: 'MacBook Pro 14"', desc: 'M3 Pro 芯片 | 18GB 统一内存 | 续航17小时', price: 14999, originalPrice: 16499, sales: '8600', category: '电脑', brand: 'Apple', emoji: '💻', color: 'linear-gradient(135deg, #2d3436 0%, #636e72 100%)', tag: '' },
  { id: 4, name: 'Xiaomi 14 Ultra', desc: '骁龙8 Gen3 | 徕卡光学 | 120W快充', price: 5999, originalPrice: 6499, sales: '3.2万', category: '手机', brand: '小米', emoji: '📷', color: 'linear-gradient(135deg, #e17055 0%, #d63031 100%)', tag: '限时' },
  { id: 5, name: 'Sony WH-1000XM5', desc: '降噪旗舰 | 30小时续航 | LDAC', price: 2499, originalPrice: 2999, sales: '1.5万', category: '数码', brand: 'Sony', emoji: '🎧', color: 'linear-gradient(135deg, #2d3436 0%, #000000 100%)', tag: '' },
  { id: 6, name: 'iPad Air M2', desc: 'M2 芯片 | 11" Liquid Retina | Apple Pencil Pro', price: 4799, originalPrice: 5499, sales: '1.8万', category: '电脑', brand: 'Apple', emoji: '📋', color: 'linear-gradient(135deg, #74b9ff 0%, #0984e3 100%)', tag: '新品' },
  { id: 7, name: 'Dyson V15 Detect', desc: '激光探测 | 60分钟续航 | 整机HEPA过滤', price: 4490, originalPrice: 5290, sales: '6800', category: '家电', brand: 'Dyson', emoji: '🧹', color: 'linear-gradient(135deg, #a29bfe 0%, #6c5ce7 100%)', tag: '' },
  { id: 8, name: 'Nintendo Switch 2', desc: '全新 Joy-Con | 8英寸屏幕 | 向下兼容', price: 2599, originalPrice: 2999, sales: '4.2万', category: '数码', brand: 'Nintendo', emoji: '🎮', color: 'linear-gradient(135deg, #ff6b6b 0%, #ee5a24 100%)', tag: '热卖' },
  { id: 9, name: '戴森吹风机 HD15', desc: '智能温控 | 防飞翘 | 多款风嘴', price: 3199, originalPrice: 3699, sales: '2.8万', category: '个护', brand: 'Dyson', emoji: '💨', color: 'linear-gradient(135deg, #fd79a8 0%, #e84393 100%)', tag: '' },
  { id: 10, name: 'Samsung Galaxy S24 Ultra', desc: '骁龙8 Gen3 | Galaxy AI | 钛金属', price: 9699, originalPrice: 10499, sales: '1.9万', category: '手机', brand: 'Samsung', emoji: '🌌', color: 'linear-gradient(135deg, #2d3436 0%, #636e72 100%)', tag: '' },
  { id: 11, name: 'ThinkPad X1 Carbon', desc: 'i7-1365U | 32GB | 2.8K OLED', price: 11999, originalPrice: 13999, sales: '4500', category: '电脑', brand: '联想', emoji: '🖥️', color: 'linear-gradient(135deg, #636e72 0%, #2d3436 100%)', tag: '' },
  { id: 12, name: 'Air Jordan 1 Retro', desc: '经典配色 | 真皮材质 | 限量发售', price: 1299, originalPrice: 1599, sales: '3.5万', category: '鞋靴', brand: 'Nike', emoji: '👟', color: 'linear-gradient(135deg, #e17055 0%, #d63031 100%)', tag: '限量' },
])

const filteredProducts = computed(() => {
  let result = [...products.value]
  if (activeCategory.value !== 'all') {
    const catMap: Record<string, string[]> = {
      phone: ['手机'],
      computer: ['电脑'],
      appliance: ['家电'],
      clothing: ['服饰'],
      food: ['食品'],
      beauty: ['美妆'],
    }
    const cats = catMap[activeCategory.value] || []
    result = result.filter(p => cats.some(c => p.category.includes(c)) || p.category === cats[0])
  }
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    result = result.filter(p =>
      p.name.toLowerCase().includes(q) ||
      p.desc.toLowerCase().includes(q) ||
      p.brand.toLowerCase().includes(q) ||
      p.category.toLowerCase().includes(q)
    )
  }
  return result
})

function handleSearch() {}
function viewProduct(product: any) { selectedProduct.value = product }
function addToCart(product: any) { alert(`已将 ${product.name} 加入购物车`) }
function buyNow(product: any) { alert(`正在跳转到 ${product.name} 的结算页面`) }
function handleLogout() { auth.logout(); router.push('/login') }
</script>
