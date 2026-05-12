<template>
  <div class="chat-layout">
    <NavBar />
    <div class="chat-main">
      <ChatSidebar />
      <div class="chat-content">
        <div class="messages" ref="messagesRef">
          <div v-if="chat.messages.length === 0" class="empty-state">
            <h2>欢迎使用电商智能客服</h2>
            <p>您可以问我：</p>
            <div class="suggestions">
              <button @click="sendSuggestion('查询我的订单')">查询订单</button>
              <button @click="sendSuggestion('查看订单详情')">订单详情</button>
              <button @click="sendSuggestion('帮我推荐手机')">商品推荐</button>
              <button @click="sendSuggestion('退换货政策是什么')">退换货政策</button>
            </div>
          </div>
          <ChatMessage
            v-for="(msg, i) in chat.messages"
            :key="i"
            :role="msg.role"
            :content="msg.content"
          />
          <div v-if="chat.isStreaming" class="typing-indicator">
            <span></span><span></span><span></span>
          </div>
        </div>
        <ChatInput @send="handleSend" :disabled="chat.isStreaming" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, nextTick, onUnmounted } from 'vue'
import { useChatStore } from '../stores/chat'
import NavBar from '../components/NavBar.vue'
import ChatSidebar from '../components/ChatSidebar.vue'
import ChatMessage from '../components/ChatMessage.vue'
import ChatInput from '../components/ChatInput.vue'

const chat = useChatStore()
const messagesRef = ref<HTMLElement>()

function scrollToBottom() {
  nextTick(() => {
    if (messagesRef.value) {
      messagesRef.value.scrollTop = messagesRef.value.scrollHeight
    }
  })
}

function handleSend(content: string) {
  chat.sendMessage(content)
}

function sendSuggestion(text: string) {
  chat.sendMessage(text)
}

// 新消息加入时滚动
watch(() => chat.messages.length, scrollToBottom)

// 流式输出时持续滚动
let scrollTimer: ReturnType<typeof setInterval> | null = null
watch(() => chat.isStreaming, (streaming) => {
  if (streaming) {
    scrollTimer = setInterval(scrollToBottom, 100)
  } else if (scrollTimer) {
    clearInterval(scrollTimer)
    scrollTimer = null
    scrollToBottom()
  }
})

onUnmounted(() => {
  if (scrollTimer) clearInterval(scrollTimer)
})
</script>
