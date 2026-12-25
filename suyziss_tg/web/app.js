const $ = (id) => document.getElementById(id);
const api = async (url, options = {}) => {
  const headers = options.body instanceof FormData ? {} : { "Content-Type": "application/json" };
  const response = await fetch(url, { ...options, headers: { ...headers, ...(options.headers || {}) } });
  const data = response.headers.get("content-type")?.includes("application/json") ? await response.json() : null;
  if (!response.ok) throw new Error(data?.detail || "Ошибка запроса");
  return data;
};
const escapeHtml = (value = "") => String(value).replace(/[&<>"']/g, ch => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[ch]));
const shortTime = value => {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
};
const state = {
  chats: [], activeChat: null, replyTo: null, poll: null, profile: null,
  folder: 0, filter: "all", messages: [], oldestId: 0, newestId: 0,
  loadingOlder: false, loadingLatest: false, searchMode: false
};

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
    await api("/api/auth/send-code", {method:"POST",body:JSON.stringify({phone:$("phone").value.trim()})});
    showAuth("code");
    $("auth-hint").textContent = "Введи код подтверждения из Telegram";
  } catch (error) { $("auth-error").textContent = error.message; }
});
$("code-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const result = await api("/api/auth/verify-code", {method:"POST",body:JSON.stringify({code:$("code").value.trim()})});
    if (result.next === "password") showAuth("password");
    else await init();
  } catch (error) { $("auth-error").textContent = error.message; }
});
$("password-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    await api("/api/auth/verify-password", {method:"POST",body:JSON.stringify({password:$("password").value})});
    await init();
  } catch (error) { $("auth-error").textContent = error.message; }
});

async function loadChats() {
  $("top-title").textContent = state.folder ? "Архив" : "Suyziss Telegram";
  $("top-subtitle").textContent = "Загрузка диалогов…";
  state.chats = await api(`/api/dialogs?limit=200&folder=${state.folder}`);
  renderChats();
  $("top-subtitle").textContent = state.profile?.name || "Telegram";
}
function visibleChats() {
  const query = $("chat-filter").value.trim().toLocaleLowerCase();
  return state.chats.filter(chat => {
    const matchesQuery = chat.title.toLocaleLowerCase().includes(query) ||
      (chat.username || "").toLocaleLowerCase().includes(query);
    const matchesFilter = state.filter === "all" ||
      (state.filter === "unread" && chat.unread > 0) ||
      (state.filter === "groups" && chat.is_group) ||
      (state.filter === "channels" && chat.is_channel);
    return matchesQuery && matchesFilter;
  });
}
function renderChats() {
  const chats = visibleChats();
  $("chat-list").innerHTML = chats.map(chat => {
    const initial = escapeHtml((chat.title || "?").trim().slice(0,1));
    const preview = chat.preview || (chat.username ? "@" + chat.username : "Нет сообщений");
    return `<article class="chat-row ${chat.pinned ? "pinned" : ""}" data-id="${chat.id}">
      <div class="chat-avatar"><img src="${chat.avatar_url}" alt="" loading="lazy" onerror="this.remove()"><span>${initial}</span></div>
      <div class="chat-meta">
        <div class="chat-line"><strong>${escapeHtml(chat.title)}</strong><span class="chat-time">${shortTime(chat.date)}</span></div>
        <div class="chat-line"><span class="chat-preview">${escapeHtml(preview)}</span>${chat.unread ? `<span class="unread">${chat.unread > 99 ? "99+" : chat.unread}</span>` : ""}</div>
      </div>
    </article>`;
  }).join("");
  $("empty-chats").classList.toggle("hidden", chats.length > 0);
  $("chat-list").querySelectorAll(".chat-row").forEach(row =>
    row.addEventListener("click", () => openChat(Number(row.dataset.id)))
  );
}
function messageMarkup(message) {
  const text = message.text || ({
    photo:"", video:"", voice:"🎤 Голосовое сообщение",
    audio:"🎵 Аудио", document:"📎 Документ", file:"📎 Вложение"
  }[message.media_kind] || "");
  const mediaPreview = message.media_url && message.media_kind === "photo"
    ? `<img class="message-media" src="${message.media_url}" loading="lazy" alt="Фото">`
    : message.media_url && message.media_kind === "video"
      ? `<video class="message-media" src="${message.media_url}" controls preload="metadata"></video>`
      : message.media_url && ["audio", "voice"].includes(message.media_kind)
        ? `<audio class="message-audio" src="${message.media_url}" controls preload="none"></audio>`
        : "";
  const mediaAction = message.media ? `<button data-action="download" data-id="${message.id}">Скачать</button>` : "";
  const ownActions = message.out ? `<button data-action="edit" data-id="${message.id}">Изменить</button><button data-action="delete" data-id="${message.id}">Удалить</button>` : "";
  return `<article class="message ${message.out ? "out" : "in"}" data-id="${message.id}">
    ${message.reply_to ? `<div class="chat-preview">↪ Ответ на #${message.reply_to}</div>` : ""}
    ${!message.out && state.activeChat?.is_group ? `<div class="message-sender">${escapeHtml(message.sender || "")}</div>` : ""}
    ${mediaPreview}
    ${text ? `<div class="message-text">${escapeHtml(text)}</div>` : ""}
    <div class="message-foot"><span>${shortTime(message.date)}</span>${message.edited ? "<span>изм.</span>" : ""}${message.out ? "<span>✓✓</span>" : ""}</div>
    <div class="message-actions"><button data-action="reply" data-id="${message.id}">Ответить</button><button data-action="react" data-id="${message.id}">Реакция</button>${mediaAction}${ownActions}</div>
  </article>`;
}
function bindMessageActions(root = $("messages")) {
  root.querySelectorAll("button[data-action]").forEach(button => {
    if (button.dataset.bound) return;
    button.dataset.bound = "1";
    button.addEventListener("click", () => messageAction(button.dataset.action, Number(button.dataset.id)));
  });
}
function renderMessages({keepBottom = false, preserveTop = false} = {}) {
  const box = $("messages");
  const oldHeight = box.scrollHeight;
  const oldTop = box.scrollTop;
  box.innerHTML = state.messages.map(messageMarkup).join("") ||
    '<div class="empty-state">Пока нет сообщений</div>';
  bindMessageActions(box);
  if (preserveTop) box.scrollTop = box.scrollHeight - oldHeight + oldTop;
  else if (keepBottom) box.scrollTop = box.scrollHeight;
}
async function openChat(id) {
  const chat = state.chats.find(item => item.id === id);
  if (!chat) return;
  clearInterval(state.poll);
  state.activeChat = chat;
  state.replyTo = null;
  state.messages = [];
  state.oldestId = 0;
  state.newestId = 0;
  $("reply-preview").classList.add("hidden");
  $("chat-title").textContent = chat.title;
  $("chat-subtitle").textContent = chat.username ? "@" + chat.username : chat.is_channel ? "Канал" : chat.is_group ? "Группа" : "Telegram";
  $("chat-avatar").innerHTML = `<span>${escapeHtml((chat.title || "?").slice(0,1))}</span><img src="/api/chats/${chat.id}/avatar" alt="" onerror="this.remove()">`;
  $("chats-view").classList.remove("active");
  $("profile-view").classList.remove("active");
  $("conversation-view").classList.add("active");
  $("back").classList.remove("hidden");
  document.querySelector(".bottom-nav").classList.add("hidden");
  $("top-title").textContent = chat.title;
  $("top-subtitle").textContent = "Переписка";
  $("messages").innerHTML = '<div class="loading">Загрузка сообщений…</div>';
  try {
    await loadInitialMessages();
    await api(`/api/chats/${id}/read`, {method:"POST"});
    state.poll = setInterval(() => loadLatestMessages().catch(error => toast(error.message)), 4000);
  } catch (error) { toast(error.message); }
  $("message-input").focus();
}
async function loadInitialMessages() {
  const items = await api(`/api/chats/${state.activeChat.id}/messages?limit=50`);
  state.messages = items;
  state.oldestId = items[0]?.id || 0;
  state.newestId = items[items.length - 1]?.id || 0;
  renderMessages({keepBottom:true});
}
async function loadOlderMessages() {
  if (!state.activeChat || !state.oldestId || state.loadingOlder) return;
  state.loadingOlder = true;
  try {
    const items = await api(`/api/chats/${state.activeChat.id}/messages?limit=40&offset_id=${state.oldestId}`);
    if (!items.length) return;
    const known = new Set(state.messages.map(item => item.id));
    state.messages = [...items.filter(item => !known.has(item.id)), ...state.messages];
    state.oldestId = state.messages[0]?.id || state.oldestId;
    renderMessages({preserveTop:true});
  } finally { state.loadingOlder = false; }
}
async function loadLatestMessages() {
  if (!state.activeChat || state.loadingLatest || !state.newestId || state.searchMode) return;
  state.loadingLatest = true;
  try {
    const items = await api(`/api/chats/${state.activeChat.id}/messages?limit=30&min_id=${state.newestId}`);
    if (!items.length) return;
    const known = new Set(state.messages.map(item => item.id));
    const added = items.filter(item => !known.has(item.id));
    if (!added.length) return;
    const box = $("messages");
    const nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 120;
    state.messages.push(...added);
    state.newestId = Math.max(state.newestId, ...added.map(item => item.id));
    renderMessages({keepBottom:nearBottom});
    const chat = state.chats.find(item => item.id === state.activeChat.id);
    if (chat) chat.preview = added[added.length - 1].text || "Новое сообщение";
  } finally { state.loadingLatest = false; }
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
      if (emoji) {
        await api(`/api/chats/${chatId}/messages/${id}/reaction`, {method:"POST",body:JSON.stringify({emoji})});
        toast("Реакция отправлена");
      }
    } else if (action === "edit") {
      const current = state.messages.find(item => item.id === id)?.text || "";
      const text = prompt("Изменить сообщение", current);
      if (text !== null && text.trim()) {
        await api(`/api/chats/${chatId}/messages/${id}/edit`, {method:"POST",body:JSON.stringify({text})});
        await refreshCurrentHistory();
      }
    } else if (action === "delete" && confirm("Удалить сообщение?")) {
      await api(`/api/chats/${chatId}/messages/${id}`, {method:"DELETE"});
      state.messages = state.messages.filter(item => item.id !== id);
      renderMessages();
    } else if (action === "download") {
      window.location.href = `/api/chats/${chatId}/messages/${id}/download`;
    }
  } catch (error) { toast(error.message); }
}
async function refreshCurrentHistory() {
  const items = await api(`/api/chats/${state.activeChat.id}/messages?limit=50`);
  state.messages = items;
  state.oldestId = items[0]?.id || 0;
  state.newestId = items[items.length - 1]?.id || 0;
  renderMessages({keepBottom:true});
}
$("composer").addEventListener("submit", async event => {
  event.preventDefault();
  const text = $("message-input").value.trim();
  if (!text || !state.activeChat) return;
  $("send-button").disabled = true;
  try {
    await api(`/api/chats/${state.activeChat.id}/messages`, {method:"POST",body:JSON.stringify({text,reply_to:state.replyTo})});
    $("message-input").value = "";
    $("message-input").style.height = "38px";
    state.replyTo = null;
    $("reply-preview").classList.add("hidden");
    await loadLatestMessages();
  } catch (error) { toast(error.message); }
  finally { $("send-button").disabled = false; }
});
$("message-input").addEventListener("input", event => {
  event.target.style.height = "auto";
  event.target.style.height = Math.min(event.target.scrollHeight,120) + "px";
});
$("cancel-reply").addEventListener("click", () => {
  state.replyTo = null;
  $("reply-preview").classList.add("hidden");
});
$("attachment").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file || !state.activeChat) return;
  const form = new FormData();
  form.append("file",file);
  try {
    await api(`/api/chats/${state.activeChat.id}/upload`,{method:"POST",body:form});
    toast("Файл отправлен");
    await loadLatestMessages();
  } catch (error) { toast(error.message); }
  event.target.value = "";
});
$("messages").addEventListener("scroll", () => {
  if ($("messages").scrollTop < 80) loadOlderMessages().catch(error => toast(error.message));
});
$("chat-filter").addEventListener("input",renderChats);
$("refresh").addEventListener("click",() => loadChats().catch(error => toast(error.message)));
document.querySelectorAll("[data-chat-filter]").forEach(button => button.addEventListener("click",() => {
  state.filter = button.dataset.chatFilter;
  document.querySelectorAll("[data-chat-filter]").forEach(item => item.classList.toggle("selected",item === button));
  renderChats();
}));
$("archive-toggle").addEventListener("click",async () => {
  state.folder = state.folder ? 0 : 1;
  $("archive-toggle").textContent = state.folder ? "Основные" : "Архив";
  state.filter = "all";
  document.querySelectorAll("[data-chat-filter]").forEach(item => item.classList.toggle("selected",item.dataset.chatFilter === "all"));
  await loadChats();
});
$("back").addEventListener("click",() => {
  clearInterval(state.poll);
  state.activeChat = null;
  $("conversation-view").classList.remove("active");
  $("profile-view").classList.remove("active");
  $("chats-view").classList.add("active");
  $("back").classList.add("hidden");
  document.querySelector(".bottom-nav").classList.remove("hidden");
  $("top-title").textContent = state.folder ? "Архив" : "Suyziss Telegram";
  $("top-subtitle").textContent = state.profile?.name || "Telegram";
});
function renderProfile() {
  const p = state.profile || {};
  $("profile-name").textContent = p.name || "Профиль";
  $("profile-username").textContent = p.username ? "@" + p.username : "Telegram";
  $("profile-avatar").innerHTML = `<span>${escapeHtml((p.name || "S").slice(0,1))}</span><img src="/api/profile/avatar" alt="" onerror="this.remove()">`;
  $("profile-button").innerHTML = `<span>${escapeHtml((p.name || "S").slice(0,1))}</span><img src="/api/profile/avatar" alt="" onerror="this.remove()">`;
}
function showView(name) {
  clearInterval(state.poll);
  $("conversation-view").classList.remove("active");
  $("chats-view").classList.toggle("active",name === "chats");
  $("profile-view").classList.toggle("active",name === "profile");
  $("back").classList.add("hidden");
  document.querySelector(".bottom-nav").classList.remove("hidden");
  document.querySelectorAll(".nav-item").forEach(item => item.classList.toggle("selected",item.dataset.view === name));
  $("top-title").textContent = name === "profile" ? "Профиль" : (state.folder ? "Архив" : "Suyziss Telegram");
  $("top-subtitle").textContent = state.profile?.name || "Telegram";
}
document.querySelectorAll(".nav-item").forEach(item => item.addEventListener("click",() => showView(item.dataset.view)));
$("profile-button").addEventListener("click",() => showView("profile"));
$("back-to-chats").addEventListener("click",() => showView("chats"));
$("search-in-chat").addEventListener("click",() => $("message-search").classList.toggle("hidden"));
$("run-search").addEventListener("click",async () => {
  const query = $("message-query").value.trim();
  if (!query || !state.activeChat) return;
  try {
    state.searchMode = true;
    const results = await api(`/api/search?chat_id=${state.activeChat.id}&q=${encodeURIComponent(query)}`);
    $("messages").innerHTML = results.map(item => `<article class="message ${item.out ? "out" : "in"}"><div class="message-text">${escapeHtml(item.text || "Вложение")}</div><div class="message-foot">#${item.id} · ${shortTime(item.date)}</div></article>`).join("") || '<div class="empty-state">Ничего не найдено</div>';
  } catch (error) { toast(error.message); }
});
$("message-query").addEventListener("input",() => { state.searchMode = false; });
$("chat-menu").addEventListener("click",async () => {
  if (!state.activeChat) return;
  try {
    await api(`/api/chats/${state.activeChat.id}/read`,{method:"POST"});
    toast("Чат отмечен прочитанным");
  } catch (error) { toast(error.message); }
});
init();
