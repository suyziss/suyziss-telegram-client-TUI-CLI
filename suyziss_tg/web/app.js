const $ = (id) => document.getElementById(id);
const api = async (url, options = {}) => {
  const response = await fetch(url, {
    ...options,
    headers: { ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }), ...(options.headers || {}) }
  });
  const data = response.headers.get("content-type")?.includes("application/json") ? await response.json() : null;
  if (!response.ok) throw new Error(data?.detail || "Ошибка запроса");
  return data;
};
const escapeHtml = (value = "") => String(value).replace(/[&<>"']/g, ch => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[ch]));
const shortTime = (value) => {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
};
const state = { chats: [], activeChat: null, replyTo: null, poll: null, profile: null };

function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.remove("hidden");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $("toast").classList.add("hidden"), 2600);
}
function showAuth(step = "phone") {
  $("app").classList.add("hidden");
  $("auth").classList.remove("hidden");
  ["phone", "code", "password"].forEach(name => $(name + "-form").classList.toggle("hidden", name !== step));
  $("auth-error").textContent = "";
}
function showApp() {
  $("auth").classList.add("hidden");
  $("app").classList.remove("hidden");
}
async function init() {
  try {
    const info = await api("/api/state");
    if (!info.authorized) {
      $("phone").value = info.phone || "";
      showAuth("phone");
      return;
    }
    state.profile = info.profile;
    showApp();
    renderProfile();
    await loadChats();
  } catch (error) {
    showAuth("phone");
    $("auth-error").textContent = error.message;
  }
}
$("phone-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    await api("/api/auth/send-code", { method: "POST", body: JSON.stringify({ phone: $("phone").value.trim() }) });
    showAuth("code");
    $("auth-hint").textContent = "Введи код подтверждения из Telegram";
  } catch (error) { $("auth-error").textContent = error.message; }
});
$("code-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const result = await api("/api/auth/verify-code", { method: "POST", body: JSON.stringify({ code: $("code").value.trim() }) });
    if (result.next === "password") showAuth("password");
    else await init();
  } catch (error) { $("auth-error").textContent = error.message; }
});
$("password-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    await api("/api/auth/verify-password", { method: "POST", body: JSON.stringify({ password: $("password").value }) });
    await init();
  } catch (error) { $("auth-error").textContent = error.message; }
});

async function loadChats() {
  $("top-title").textContent = "Suyziss Telegram";
  $("top-subtitle").textContent = "Загрузка диалогов…";
  const chats = await api("/api/dialogs?limit=150");
  state.chats = chats;
  renderChats();
  $("top-subtitle").textContent = state.profile?.name || "Telegram";
}
function renderChats() {
  const query = $("chat-filter").value.trim().toLocaleLowerCase();
  const filtered = state.chats.filter(chat => chat.title.toLocaleLowerCase().includes(query) || (chat.username || "").toLocaleLowerCase().includes(query));
  $("chat-list").innerHTML = filtered.map(chat => {
    const initial = escapeHtml((chat.title || "?").trim().slice(0, 1));
    const username = chat.username ? "@" + chat.username : "";
    return `<article class="chat-row" data-id="${chat.id}">
      <div class="chat-avatar">${initial}</div>
      <div class="chat-meta">
        <div class="chat-line"><strong>${escapeHtml(chat.title)}</strong><span class="chat-time">${shortTime(chat.date)}</span></div>
        <div class="chat-line"><span class="chat-preview">${escapeHtml(chat.preview || username || "Нет сообщений")}</span>${chat.unread ? `<span class="unread">${chat.unread > 99 ? "99+" : chat.unread}</span>` : ""}</div>
      </div>
    </article>`;
  }).join("");
  $("empty-chats").classList.toggle("hidden", filtered.length > 0);
  $("chat-list").querySelectorAll(".chat-row").forEach(row => row.addEventListener("click", () => openChat(Number(row.dataset.id))));
}
async function openChat(id) {
  const chat = state.chats.find(item => item.id === id);
  if (!chat) return;
  state.activeChat = chat;
  state.replyTo = null;
  $("reply-preview").classList.add("hidden");
  $("chat-title").textContent = chat.title;
  $("chat-subtitle").textContent = chat.username ? "@" + chat.username : chat.is_channel ? "Канал" : chat.is_group ? "Группа" : "Telegram";
  $("chat-avatar").textContent = (chat.title || "?").slice(0, 1);
  $("chats-view").classList.remove("active");
  $("profile-view").classList.remove("active");
  $("conversation-view").classList.add("active");
  $("back").classList.remove("hidden");
  document.querySelector(".bottom-nav").classList.add("hidden");
  $("top-title").textContent = chat.title;
  $("top-subtitle").textContent = "Переписка";
  $("messages").innerHTML = '<div class="loading">Загрузка сообщений…</div>';
  await loadMessages();
  try { await api(`/api/chats/${id}/read`, { method: "POST" }); } catch (_) {}
  clearInterval(state.poll);
  state.poll = setInterval(() => loadMessages(true).catch(() => {}), 5000);
  $("message-input").focus();
}
async function loadMessages(quiet = false) {
  if (!state.activeChat) return;
  const items = await api(`/api/chats/${state.activeChat.id}/messages?limit=60`);
  const container = $("messages");
  const nearBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 100;
  container.innerHTML = items.map(message => {
    const time = shortTime(message.date);
    const text = message.text || (message.media ? (message.media_kind === "photo" ? "📷 Фото" : "📎 Вложение") : "");
    const mediaAction = message.media ? `<button data-action="download" data-id="${message.id}">Скачать</button>` : "";
    const ownActions = message.out ? `<button data-action="edit" data-id="${message.id}">Изменить</button><button data-action="delete" data-id="${message.id}">Удалить</button>` : "";
    return `<article class="message ${message.out ? "out" : "in"}" data-id="${message.id}">
      ${message.reply_to ? `<div class="chat-preview">↪ Ответ на #${message.reply_to}</div>` : ""}
      <div class="message-text">${escapeHtml(text)}</div>
      <div class="message-foot"><span>${time}</span>${message.edited ? "<span>изм.</span>" : ""}${message.out ? "<span>✓✓</span>" : ""}</div>
      <div class="message-actions"><button data-action="reply" data-id="${message.id}">Ответить</button><button data-action="react" data-id="${message.id}">Реакция</button>${mediaAction}${ownActions}</div>
    </article>`;
  }).join("") || '<div class="empty-state">Пока нет сообщений</div>';
  if (!quiet || nearBottom) container.scrollTop = container.scrollHeight;
  container.querySelectorAll("button[data-action]").forEach(button => button.addEventListener("click", () => messageAction(button.dataset.action, Number(button.dataset.id))));
}
async function messageAction(action, id) {
  const chatId = state.activeChat.id;
  try {
    if (action === "reply") {
      state.replyTo = id;
      $("reply-label").textContent = "Ответ на сообщение #" + id;
      $("reply-preview").classList.remove("hidden");
      $("message-input").focus();
    } else if (action === "react") {
      const emoji = prompt("Введи эмодзи реакции", "👍");
      if (emoji) await api(`/api/chats/${chatId}/messages/${id}/reaction`, { method: "POST", body: JSON.stringify({ emoji }) });
      toast("Реакция отправлена");
    } else if (action === "edit") {
      const oldText = document.querySelector(`.message[data-id="${id}"] .message-text`)?.textContent || "";
      const text = prompt("Изменить сообщение", oldText);
      if (text !== null && text.trim()) await api(`/api/chats/${chatId}/messages/${id}/edit`, { method: "POST", body: JSON.stringify({ text }) });
      await loadMessages(true);
    } else if (action === "delete") {
      if (confirm("Удалить сообщение?")) {
        await api(`/api/chats/${chatId}/messages/${id}`, { method: "DELETE" });
        await loadMessages(true);
      }
    } else if (action === "download") {
      window.location.href = `/api/chats/${chatId}/messages/${id}/download`;
    }
  } catch (error) { toast(error.message); }
}
$("composer").addEventListener("submit", async event => {
  event.preventDefault();
  const text = $("message-input").value.trim();
  if (!text || !state.activeChat) return;
  $("send-button").disabled = true;
  try {
    await api(`/api/chats/${state.activeChat.id}/messages`, {
      method: "POST",
      body: JSON.stringify({ text, reply_to: state.replyTo })
    });
    $("message-input").value = "";
    state.replyTo = null;
    $("reply-preview").classList.add("hidden");
    await loadMessages(true);
  } catch (error) { toast(error.message); }
  finally { $("send-button").disabled = false; }
});
$("message-input").addEventListener("input", event => {
  event.target.style.height = "auto";
  event.target.style.height = Math.min(event.target.scrollHeight, 120) + "px";
});
$("cancel-reply").addEventListener("click", () => {
  state.replyTo = null;
  $("reply-preview").classList.add("hidden");
});
$("attachment").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file || !state.activeChat) return;
  const form = new FormData();
  form.append("file", file);
  try {
    await api(`/api/chats/${state.activeChat.id}/upload`, { method: "POST", body: form });
    toast("Файл отправлен");
    await loadMessages(true);
  } catch (error) { toast(error.message); }
  event.target.value = "";
});
$("chat-filter").addEventListener("input", renderChats);
$("refresh").addEventListener("click", () => loadChats().catch(error => toast(error.message)));
$("back").addEventListener("click", () => {
  clearInterval(state.poll);
  state.activeChat = null;
  $("conversation-view").classList.remove("active");
  $("profile-view").classList.remove("active");
  $("chats-view").classList.add("active");
  $("back").classList.add("hidden");
  document.querySelector(".bottom-nav").classList.remove("hidden");
  $("top-title").textContent = "Suyziss Telegram";
  $("top-subtitle").textContent = state.profile?.name || "Telegram";
});
function renderProfile() {
  const p = state.profile || {};
  $("profile-name").textContent = p.name || "Профиль";
  $("profile-username").textContent = p.username ? "@" + p.username : "Telegram";
  $("profile-avatar").textContent = (p.name || "S").slice(0, 1);
  $("profile-button").textContent = (p.name || "S").slice(0, 1);
}
function showView(name) {
  clearInterval(state.poll);
  $("conversation-view").classList.remove("active");
  $("chats-view").classList.toggle("active", name === "chats");
  $("profile-view").classList.toggle("active", name === "profile");
  $("back").classList.add("hidden");
  document.querySelector(".bottom-nav").classList.remove("hidden");
  document.querySelectorAll(".nav-item").forEach(item => item.classList.toggle("selected", item.dataset.view === name));
  $("top-title").textContent = name === "profile" ? "Профиль" : "Suyziss Telegram";
  $("top-subtitle").textContent = state.profile?.name || "Telegram";
}
document.querySelectorAll(".nav-item").forEach(item => item.addEventListener("click", () => showView(item.dataset.view)));
$("profile-button").addEventListener("click", () => showView("profile"));
$("back-to-chats").addEventListener("click", () => showView("chats"));
$("search-in-chat").addEventListener("click", () => $("message-search").classList.toggle("hidden"));
$("run-search").addEventListener("click", async () => {
  const query = $("message-query").value.trim();
  if (!query || !state.activeChat) return;
  try {
    const results = await api(`/api/search?chat_id=${state.activeChat.id}&q=${encodeURIComponent(query)}`);
    $("messages").innerHTML = results.map(item => `<article class="message ${item.out ? "out" : "in"}"><div class="message-text">${escapeHtml(item.text || "Вложение")}</div><div class="message-foot">#${item.id} · ${shortTime(item.date)}</div></article>`).join("") || '<div class="empty-state">Ничего не найдено</div>';
  } catch (error) { toast(error.message); }
});
$("chat-menu").addEventListener("click", async () => {
  if (!state.activeChat) return;
  const choice = prompt("Действие: read — отметить прочитанным, refresh — обновить историю", "read");
  try {
    if (choice === "read") await api(`/api/chats/${state.activeChat.id}/read`, { method: "POST" });
    if (choice === "refresh") await loadMessages();
    toast("Готово");
  } catch (error) { toast(error.message); }
});
init();
