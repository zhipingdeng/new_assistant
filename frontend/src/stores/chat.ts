import { defineStore } from 'pinia'
import { ref } from 'vue'
import { sendMessageApi, streamMessageApi } from '../api/chat'
import { useAuthStore } from './auth'

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  timestamp: number
}

export const useChatStore = defineStore('chat', () => {
  const messages = ref<ChatMessage[]>([])
  const isStreaming = ref(false)

  async function sendMessage(content: string) {
    const auth = useAuthStore()
    if (!content.trim() || isStreaming.value) return

    // 添加用户消息
    messages.value.push({
      role: 'user',
      content,
      timestamp: Date.now(),
    })

    // 添加占位 AI 消息
    const aiMsg: ChatMessage = {
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
    }
    messages.value.push(aiMsg)
    isStreaming.value = true

    try {
      const history = messages.value.slice(0, -2).map((m) => ({
        role: m.role,
        content: m.content,
      }))

      const stream = streamMessageApi(content, history, auth.token)
      for await (const event of stream) {
        if (event.type === 'token') {
          aiMsg.content += event.text
        } else if (event.type === 'end') {
          aiMsg.content = event.reply
        }
      }
      // 流结束但没有收到内容
      if (!aiMsg.content) {
        aiMsg.content = '抱歉，暂时无法回复，请稍后再试。'
      }
    } catch (e: any) {
      aiMsg.content = `错误：${e.message || '请求失败'}`
    } finally {
      isStreaming.value = false
    }
  }

  function clearMessages() {
    messages.value = []
  }

  return { messages, isStreaming, sendMessage, clearMessages }
})
