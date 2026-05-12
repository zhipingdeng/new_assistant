const $ = (id) => document.getElementById(id);
const chatEl = $("chat");
const empty = $("emptyHint");
const input = $("input");
const send = $("send");
const userId = $("userId");
const apiToken = $("apiToken");
const useStream = $("useStream");
const status = $("status");

const history = [];

function authHeaders() {
  const t = (apiToken && apiToken.value) || "";
  if (!t.trim()) return {};
  return { Authorization: `Bearer ${t.trim()}` };
}

function appendMessage(role, text, { streaming = false } = {}) {
  if (empty) empty.remove();
  const wrap = document.createElement("div");
  wrap.className = `msg ${role === "user" ? "user" : "bot"}${streaming ? " streaming" : ""}`;
  const lab = document.createElement("div");
  lab.className = "label";
  lab.textContent = role === "user" ? "用户" : "客服";
  const body = document.createElement("div");
  body.className = "content";
  body.textContent = text;
  wrap.append(lab, body);
  chatEl.append(wrap);
  chatEl.scrollTop = chatEl.scrollHeight;
  return { wrap, body };
}

async function sendNonStream() {
  const msg = input.value.trim();
  if (!msg) return;
  appendMessage("user", msg);
  input.value = "";
  send.disabled = true;
  status.textContent = "思考中…";
  const res = await fetch("/api/v1/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({
      message: msg,
      user_id: userId.value.trim() || null,
      history,
    }),
  });
  if (!res.ok) {
    const err = await res.text();
    status.textContent = "错误";
    appendMessage("bot", `请求失败 ${res.status}: ${err}`);
    send.disabled = false;
    return;
  }
  const data = await res.json();
  appendMessage("bot", data.reply || "");
  history.push({ role: "user", content: msg });
  history.push({ role: "assistant", content: data.reply || "" });
  if (history.length > 20) {
    history.splice(0, history.length - 20);
  }
  status.textContent = "就绪";
  send.disabled = false;
}

async function sendStream() {
  const msg = input.value.trim();
  if (!msg) return;
  appendMessage("user", msg);
  input.value = "";
  send.disabled = true;
  status.textContent = "流式生成…";
  const { body } = appendMessage("bot", "", { streaming: true });
  const res = await fetch("/api/v1/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({
      message: msg,
      user_id: userId.value.trim() || null,
      history,
    }),
  });
  if (!res.ok) {
    const err = await res.text();
    body.textContent = `请求失败 ${res.status}: ${err}`;
    status.textContent = "错误";
    send.disabled = false;
    return;
  }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buffer = "";
  let full = "";
  let toolIndicator = null;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += dec.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";
    for (const block of parts) {
      if (!block.startsWith("data: ")) continue;
      const line = block.slice(6).trim();
      try {
        const ev = JSON.parse(line);
        if (ev.type === "token" && ev.text) {
          // 移除工具指示器
          if (toolIndicator) {
            toolIndicator.remove();
            toolIndicator = null;
          }
          full += ev.text;
          body.textContent = full;
          status.textContent = "生成中…";
        } else if (ev.type === "tool_start") {
          // 显示工具调用指示
          if (toolIndicator) toolIndicator.remove();
          toolIndicator = document.createElement("div");
          toolIndicator.className = "tool-indicator";
          toolIndicator.textContent = `🔍 正在查询: ${ev.tool || "数据库"}...`;
          body.appendChild(toolIndicator);
          status.textContent = "查询中…";
        } else if (ev.type === "tool_end") {
          if (toolIndicator) {
            toolIndicator.remove();
            toolIndicator = null;
          }
        } else if (ev.type === "error") {
          full += `\n⚠️ ${ev.text}`;
          body.textContent = full;
        } else if (ev.type === "end" && ev.reply) {
          full = ev.reply;
          body.textContent = full;
        }
      } catch {
        // ignore
      }
    }
    chatEl.scrollTop = chatEl.scrollHeight;
  }
  if (toolIndicator) toolIndicator.remove();
  body.closest(".msg").classList.remove("streaming");
  history.push({ role: "user", content: msg });
  history.push({ role: "assistant", content: full });
  if (history.length > 20) {
    history.splice(0, history.length - 20);
  }
  status.textContent = "就绪";
  send.disabled = false;
}

function onSend() {
  if (useStream.checked) return sendStream();
  return sendNonStream();
}

send.addEventListener("click", onSend);
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    onSend();
  }
});
