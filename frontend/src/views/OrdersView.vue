<template>
  <div class="orders-page">
    <header class="header">
      <div class="header-inner">
        <div class="brand" @click="router.push('/')">
          <svg viewBox="0 0 40 40" fill="none" class="logo-icon">
            <rect width="40" height="40" rx="10" fill="#6366f1"/>
            <path d="M12 20L18 26L28 14" stroke="white" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
          <span>智选商城</span>
        </div>
        <div class="header-actions">
          <router-link to="/" class="action-link">返回首页</router-link>
          <div class="user-dropdown">
            <div class="avatar">{{ auth.username?.[0]?.toUpperCase() || 'U' }}</div>
            <span>{{ auth.username }}</span>
          </div>
        </div>
      </div>
    </header>

    <div class="orders-container">
      <h1>我的订单</h1>
      <p class="orders-hint">订单数据来自对话中查询，您可以通过右下角客服查询具体订单</p>
      <div class="orders-empty">
        <div class="empty-icon">📦</div>
        <p>暂无订单数据</p>
        <p class="empty-hint">点击右下角客服按钮，查询您的订单信息</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
</script>
