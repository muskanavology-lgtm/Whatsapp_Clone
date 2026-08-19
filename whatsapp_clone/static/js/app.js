/* ==========================================================
   app.js - WhatsApp Clone Frontend Logic
   Real-time messaging, typing indicators, online status,
   notifications - Socket.IO ke through
   ========================================================== */

let socket = null;
let currentUser = null;
let activeChatUser = null;
let allUsers = [];
let typingTimeout = null;

// ---------------- SCREEN SWITCHING ----------------
function showScreen(name) {
    document.getElementById("login-screen").classList.add("hidden");
    document.getElementById("register-screen").classList.add("hidden");
    document.getElementById("app-screen").classList.add("hidden");
    if (name === "login") document.getElementById("login-screen").classList.remove("hidden");
    if (name === "register") document.getElementById("register-screen").classList.remove("hidden");
    if (name === "app") document.getElementById("app-screen").classList.remove("hidden");
}

// ---------------- AUTH ----------------
async function handleRegister() {
    const username = document.getElementById("reg-username").value.trim();
    const phone = document.getElementById("reg-phone").value.trim();
    const password = document.getElementById("reg-password").value;
    const errBox = document.getElementById("register-error");
    errBox.textContent = "";

    if (!username || !password) {
        errBox.textContent = "Username aur password bharein";
        return;
    }

    const res = await fetch("/api/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, phone, password })
    });
    const data = await res.json();
    if (data.success) {
        currentUser = data.user;
        initApp();
    } else {
        errBox.textContent = data.message || "Registration fail hua";
    }
}

async function handleLogin() {
    const username = document.getElementById("login-username").value.trim();
    const password = document.getElementById("login-password").value;
    const errBox = document.getElementById("login-error");
    errBox.textContent = "";

    if (!username || !password) {
        errBox.textContent = "Username aur password bharein";
        return;
    }

    const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password })
    });
    const data = await res.json();
    if (data.success) {
        currentUser = data.user;
        initApp();
    } else {
        errBox.textContent = data.message || "Login fail hua";
    }
}

async function handleLogout() {
    await fetch("/api/logout", { method: "POST" });
    if (socket) socket.disconnect();
    currentUser = null;
    activeChatUser = null;
    location.reload();
}

async function checkExistingSession() {
    const res = await fetch("/api/me");
    if (res.status === 200) {
        const data = await res.json();
        if (data.success) {
            currentUser = data.user;
            initApp();
            return;
        }
    }
    showScreen("login");
}

// ---------------- APP INIT ----------------
function initApp() {
    showScreen("app");
    document.getElementById("my-username").textContent = currentUser.username;
    document.getElementById("my-avatar").textContent = currentUser.avatar || currentUser.username[0].toUpperCase();

    connectSocket();
    loadUsers();
    setInterval(loadUsers, 8000); // periodically refresh chat list / last message previews
}

// ---------------- SOCKET.IO ----------------
function connectSocket() {
    socket = io();

    socket.on("connect", () => {
        socket.emit("join", { user_id: currentUser.id });
    });

    socket.on("receive_message", (msg) => {
        // agar ye active chat ka message hai to turant render karo
        if (activeChatUser && (msg.sender_id === activeChatUser.id || msg.receiver_id === activeChatUser.id)) {
            appendMessage(msg);
            scrollToBottom();
            if (msg.sender_id === activeChatUser.id) {
                markRead(activeChatUser.id);
            }
        } else {
            // dusre user se message aaya - notification dikhao
            showNotification(msg);
        }
        loadUsers(); // sidebar preview update
        playNotificationSound();
    });

    socket.on("message_sent", (msg) => {
        if (activeChatUser && msg.receiver_id === activeChatUser.id) {
            appendMessage(msg);
            scrollToBottom();
        }
        loadUsers();
    });

    socket.on("message_status_update", (data) => {
        const tickEl = document.querySelector(`[data-msg-id="${data.id}"] .tick`);
        if (tickEl) {
            tickEl.textContent = "✓✓";
            if (data.status === "read") tickEl.classList.add("read");
        }
    });

    socket.on("messages_read", (data) => {
        if (activeChatUser && data.reader_id === activeChatUser.id) {
            document.querySelectorAll(".msg-row.out .tick").forEach(t => {
                t.textContent = "✓✓";
                t.classList.add("read");
            });
        }
    });

    socket.on("user_status_changed", (data) => {
        updateUserOnlineStatus(data.user_id, data.is_online);
    });

    socket.on("typing", (data) => {
        if (activeChatUser && data.sender_id === activeChatUser.id) {
            document.getElementById("typing-indicator").textContent = `${activeChatUser.username} typing...`;
        }
    });

    socket.on("stop_typing", (data) => {
        if (activeChatUser && data.sender_id === activeChatUser.id) {
            document.getElementById("typing-indicator").textContent = "";
        }
    });
}

// ---------------- CHAT LIST / SIDEBAR ----------------
async function loadUsers() {
    const res = await fetch("/api/users");
    if (res.status !== 200) return;
    const data = await res.json();
    if (!data.success) return;
    allUsers = data.users;
    renderChatList(allUsers);
}

function renderChatList(users) {
    const list = document.getElementById("chat-list");
    list.innerHTML = "";

    if (users.length === 0) {
        list.innerHTML = `<div style="padding:20px; text-align:center; color:#667781;">Koi contact nahi mila</div>`;
        return;
    }

    users.forEach(u => {
        const item = document.createElement("div");
        item.className = "chat-item" + (activeChatUser && activeChatUser.id === u.id ? " active" : "");
        item.onclick = () => openChat(u);

        const timeStr = u.last_message_time ? formatTime(u.last_message_time) : "";
        const preview = u.last_message
            ? (u.last_message_sender === currentUser.id ? "You: " : "") + escapeHtml(u.last_message)
            : "Say hi 👋";

        item.innerHTML = `
            <div class="avatar" style="position:relative;">
                ${u.username[0].toUpperCase()}
                ${u.is_online ? '<span class="online-dot"></span>' : ''}
            </div>
            <div class="chat-item-info">
                <div class="chat-item-top">
                    <span class="chat-item-name">${escapeHtml(u.username)}</span>
                    <span class="chat-item-time ${u.unread_count > 0 ? 'unread-time' : ''}">${timeStr}</span>
                </div>
                <div class="chat-item-bottom">
                    <span class="chat-item-msg">${preview}</span>
                    ${u.unread_count > 0 ? `<span class="unread-badge">${u.unread_count}</span>` : ''}
                </div>
            </div>
        `;
        list.appendChild(item);
    });
}

function filterChats() {
    const q = document.getElementById("search-input").value.toLowerCase();
    const filtered = allUsers.filter(u => u.username.toLowerCase().includes(q));
    renderChatList(filtered);
}

function updateUserOnlineStatus(userId, isOnline) {
    const u = allUsers.find(x => x.id === userId);
    if (u) u.is_online = isOnline ? 1 : 0;
    renderChatList(allUsers);
    if (activeChatUser && activeChatUser.id === userId) {
        activeChatUser.is_online = isOnline ? 1 : 0;
        document.getElementById("chat-status").textContent = isOnline ? "online" : "offline";
    }
}

// ---------------- OPEN CHAT ----------------
async function openChat(user) {
    activeChatUser = user;
    document.getElementById("chat-placeholder").classList.add("hidden");
    document.getElementById("chat-window").classList.remove("hidden");
    document.getElementById("chat-window").style.display = "flex";

    document.getElementById("chat-avatar").textContent = user.username[0].toUpperCase();
    document.getElementById("chat-name").textContent = user.username;
    document.getElementById("chat-status").textContent = user.is_online ? "online" : "offline";
    document.getElementById("typing-indicator").textContent = "";

    renderChatList(allUsers); // highlight active

    const res = await fetch(`/api/messages/${user.id}`);
    const data = await res.json();
    const container = document.getElementById("messages-container");
    container.innerHTML = "";

    if (data.success) {
        let lastDate = "";
        data.messages.forEach(msg => {
            const msgDate = new Date(msg.timestamp).toDateString();
            if (msgDate !== lastDate) {
                const divider = document.createElement("div");
                divider.className = "date-divider";
                divider.style.alignSelf = "center";
                divider.textContent = formatDate(msg.timestamp);
                container.appendChild(divider);
                lastDate = msgDate;
            }
            appendMessage(msg, false);
        });
    }
    scrollToBottom();
    loadUsers(); // clear unread badge
}

function markRead(otherUserId) {
    fetch(`/api/messages/${otherUserId}`); // re-hitting also triggers mark_read server side
}

// ---------------- MESSAGES ----------------
function appendMessage(msg) {
    const container = document.getElementById("messages-container");
    const isOut = msg.sender_id === currentUser.id;

    const row = document.createElement("div");
    row.className = "msg-row " + (isOut ? "out" : "in");
    row.setAttribute("data-msg-id", msg.id);

    const tickHtml = isOut
        ? `<span class="tick ${msg.status === 'read' ? 'read' : ''}">${msg.status === 'sent' ? '✓' : '✓✓'}</span>`
        : "";

    row.innerHTML = `
        <div class="bubble ${isOut ? 'out' : 'in'}">
            ${escapeHtml(msg.content)}
            <div class="bubble-meta">
                <span>${formatTime(msg.timestamp)}</span>
                ${tickHtml}
            </div>
        </div>
    `;
    container.appendChild(row);
}

function sendMessage() {
    const input = document.getElementById("message-input");
    const content = input.value.trim();
    if (!content || !activeChatUser) return;

    socket.emit("send_message", {
        sender_id: currentUser.id,
        receiver_id: activeChatUser.id,
        content: content,
        msg_type: "text"
    });

    socket.emit("stop_typing", { sender_id: currentUser.id, receiver_id: activeChatUser.id });
    input.value = "";
}

// ---------------- TYPING INDICATOR ----------------
function handleTyping(event) {
    if (event.key === "Enter") {
        sendMessage();
        return;
    }
    if (!activeChatUser) return;

    socket.emit("typing", { sender_id: currentUser.id, receiver_id: activeChatUser.id });

    clearTimeout(typingTimeout);
    typingTimeout = setTimeout(() => {
        socket.emit("stop_typing", { sender_id: currentUser.id, receiver_id: activeChatUser.id });
    }, 1500);
}

// ---------------- NOTIFICATIONS ----------------
function showNotification(msg) {
    const sender = allUsers.find(u => u.id === msg.sender_id);
    const name = sender ? sender.username : "New message";

    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.innerHTML = `
        <div class="avatar">${name[0].toUpperCase()}</div>
        <div>
            <div class="toast-title">${escapeHtml(name)}</div>
            <div class="toast-body">${escapeHtml(msg.content)}</div>
        </div>
    `;
    toast.onclick = () => {
        if (sender) openChat(sender);
        toast.remove();
    };
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);

    // Browser native notification (agar permission mili ho)
    if (window.Notification && Notification.permission === "granted") {
        new Notification(name, { body: msg.content });
    }
}

function playNotificationSound() {
    try {
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const oscillator = audioCtx.createOscillator();
        const gainNode = audioCtx.createGain();
        oscillator.connect(gainNode);
        gainNode.connect(audioCtx.destination);
        oscillator.frequency.value = 800;
        gainNode.gain.setValueAtTime(0.1, audioCtx.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.3);
        oscillator.start();
        oscillator.stop(audioCtx.currentTime + 0.3);
    } catch (e) { /* ignore audio errors */ }
}

// ---------------- HELPERS ----------------
function scrollToBottom() {
    const container = document.getElementById("messages-container");
    container.scrollTop = container.scrollHeight;
}

function formatTime(isoString) {
    const d = new Date(isoString);
    let hours = d.getHours();
    const minutes = d.getMinutes().toString().padStart(2, "0");
    const ampm = hours >= 12 ? "PM" : "AM";
    hours = hours % 12 || 12;
    return `${hours}:${minutes} ${ampm}`;
}

function formatDate(isoString) {
    const d = new Date(isoString);
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(today.getDate() - 1);

    if (d.toDateString() === today.toDateString()) return "Today";
    if (d.toDateString() === yesterday.toDateString()) return "Yesterday";
    return d.toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

// ---------------- STARTUP ----------------
window.addEventListener("load", () => {
    checkExistingSession();
    if (window.Notification && Notification.permission === "default") {
        Notification.requestPermission();
    }
});
