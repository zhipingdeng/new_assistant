<template>
  <aside class="sidebar">
    <div class="sidebar-header">
      <button @click="chat.clearMessages()" class="btn-new-chat">新对话</button>
    </div>
    <div class="sidebar-footer">
      <button @click="clearHistory" class="btn-clear">清空历史</button>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { useChatStore } from '../stores/chat'
import client from '../api/client'

const chat = useChatStore()

async function clearHistory() {
  try {
    await client.delete('/v1/chat/history')
    chat.clearMessages()
  } catch {}
}
</script>
