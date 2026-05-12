<template>
  <div class="order-card">
    <div class="order-header">
      <span class="status" :class="statusClass">{{ order.status }}</span>
      <span class="order-id">{{ order.order_id }}</span>
    </div>
    <div class="order-items">
      <div v-for="(item, i) in order.items" :key="i" class="item">
        {{ item.sku_name }} × {{ item.sku_count }}
        <span class="amount">{{ item.final_amount }}元</span>
      </div>
    </div>
    <div class="order-footer" v-if="order.actions?.length">
      <button
        v-for="(action, i) in order.actions"
        :key="i"
        @click="$emit('action', action.value)"
        class="btn-action"
      >
        {{ action.label }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  order: {
    order_id: string
    status: string
    items: { sku_name: string; sku_count: number; final_amount: number }[]
    actions?: { label: string; value: string }[]
  }
}>()

defineEmits<{ action: [value: string] }>()

const statusClass = computed(() => {
  const s = props.order.status
  if (s.includes('取消')) return 'cancelled'
  if (s.includes('完成')) return 'completed'
  if (s.includes('售后')) return 'postsale'
  return 'active'
})
</script>
