(() => {
  const chatContainer = document.getElementById("chatContainer");
  const chatForm = document.getElementById("chatForm");
  const input = document.getElementById("project-question");
  const statusLine = document.getElementById("statusLine");
  const suggestionButtons = Array.from(document.querySelectorAll(".suggestion-chip"));
  const clearChatButton = document.getElementById("clearChatButton");
  const renameChatButton = document.getElementById("renameChatButton");
  const newChatSidebarButton = document.getElementById("newChatSidebarButton");
  const privateToggle = document.getElementById("privateToggle");
  const voiceButton = document.getElementById("voiceButton");
  const stopVoiceButton = document.getElementById("stopVoiceButton");
  const webSearchToggle = document.getElementById("webSearchToggle");
  const recentList = document.getElementById("recentList");
  const sidebarSearchInput = document.getElementById("sidebarSearchInput");
  const profileName = document.getElementById("profileName");
  const profileSubtitle = document.getElementById("profileSubtitle");
  const profileAvatar = document.getElementById("profileAvatar");
  const calculatorButton = document.getElementById("calculatorButton");
  const flappyBirdButton = document.getElementById("flappyBirdButton");
  const alarmButton = document.getElementById("alarmButton");

  let messages = [];
  let conversationId = null;
  let isPrivate = false;
  let isSending = false;
  let lastUserMessage = "";
  let sendTimeout = null;
  let recognition = null;
  let mediaStream = null;
  let webSearchEnabled = false;
  let recentConversations = [];
  let currentUserLabel = "HelxAI User";
  let currentModeLabel = "HELX";
  const STORAGE_KEY = "helx-chat-state";
  const MESSAGE_STORAGE_KEY = "helx_messages";
  const API_BASE = window.__HELX_API_BASE__ || (window.location.origin.startsWith("http") ? window.location.origin : "http://127.0.0.1:8080");
  const apiUrl = (path) => `${API_BASE}${path}`;

  const setStatus = (text) => {
    statusLine.textContent = text;
  };

  const escapeHtml = (text) =>
    String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");

  const scrollToBottom = () => {
    requestAnimationFrame(() => {
      chatContainer.scrollTop = chatContainer.scrollHeight;
    });
  };

  const createMessageId = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

  const profileInitials = (name) => {
    const words = String(name || "HelxAI User").trim().split(/\s+/).filter(Boolean);
    return words.slice(0, 2).map((word) => word[0].toUpperCase()).join("") || "HU";
  };

  const syncProfileFooter = () => {
    profileName.textContent = currentUserLabel;
    profileSubtitle.textContent = currentModeLabel;
    profileAvatar.textContent = profileInitials(currentUserLabel);
  };

  const extractUserIdentity = (text) => {
    const lowered = String(text || "").trim().toLowerCase();
    const explicitName = lowered.match(/\b(?:my name is|call me)\s+([a-z][a-z0-9 _-]{1,40})\b/);
    if (explicitName) {
      return explicitName[1].trim().replace(/\b\w/g, (letter) => letter.toUpperCase());
    }
    if (lowered === "i am user" || lowered === "user") {
      currentModeLabel = "User Mode";
      return "Priti";
    }
    if (lowered === "i am primordialhelx" || lowered === "primordialhelx") {
      currentModeLabel = "PrimordialHelx";
      return "PrimordialHelx";
    }
    return "";
  };

  const persistState = () => {
    const payload = {
      messages: isPrivate ? [] : messages,
      conversationId: isPrivate ? null : conversationId,
      isPrivate,
      webSearchEnabled,
      currentUserLabel,
      currentModeLabel
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  };

  const saveMessages = () => {
    if (isPrivate) {
      window.localStorage.removeItem(MESSAGE_STORAGE_KEY);
      return;
    }
    window.localStorage.setItem(MESSAGE_STORAGE_KEY, JSON.stringify(messages));
  };

  const normalizeMessages = (items) =>
    (Array.isArray(items) ? items : []).map((message) => ({
      id: message.id || createMessageId(),
      role: message.role === "user" ? "user" : "ai",
      content: message.content || ""
    }));

  const loadMessages = () => {
    const stored = window.localStorage.getItem(MESSAGE_STORAGE_KEY);
    if (!stored) {
      return false;
    }
    try {
      messages = normalizeMessages(JSON.parse(stored));
      renderMessages();
      return true;
    } catch (error) {
      window.localStorage.removeItem(MESSAGE_STORAGE_KEY);
      return false;
    }
  };

  const copyText = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Copied");
    } catch (error) {
      setStatus("Copy failed");
    }
  };

  const shareText = async (text) => {
    if (navigator.share) {
      try {
        await navigator.share({ text });
        setStatus("Shared");
        return;
      } catch (error) {
        setStatus("Share cancelled");
        return;
      }
    }
    await copyText(text);
  };

  const speakText = async (text) => {
    try {
      const response = await fetch(apiUrl("/api/tts"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });
      const payload = await response.json();
      setStatus(payload.spoken ? "Speaking..." : "Voice unavailable");
    } catch (error) {
      setStatus("Voice unavailable");
    }
  };

  const transcribeVoice = async (transcript) => {
    const response = await fetch(apiUrl("/api/stt"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ transcript })
    });
    if (!response.ok) {
      throw new Error("STT failed");
    }
    return response.json();
  };

  const retryMessage = async () => {
    if (!lastUserMessage || isSending) return;
    await sendMessage(lastUserMessage, { retrying: true });
  };

  const updateMessage = (id, newContent) => {
    const message = messages.find((item) => item.id === id);
    if (!message) return;
    message.content = newContent;
    renderMessages();
  };

  const addControls = (bubble, text, role) => {
    if (role !== "ai" || !text) {
      return;
    }

    const controls = document.createElement("div");
    controls.className = "controls";

    const controlSpecs = [
      { label: "Copy", handler: () => copyText(text) },
      { label: "Retry", handler: () => retryMessage() },
      { label: "Speak", handler: () => speakText(text) },
      { label: "Share", handler: () => shareText(text) },
    ];

    controlSpecs.forEach((spec) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "control-button";
      button.textContent = spec.label;
      button.addEventListener("click", spec.handler);
      controls.appendChild(button);
    });

    bubble.appendChild(controls);
  };

  const renderMessages = () => {
    if (messages.length === 0) {
      chatContainer.innerHTML = "";
      saveMessages();
      persistState();
      return;
    }

    chatContainer.innerHTML = "";

    messages.forEach((msg) => {
      const row = document.createElement("div");
      row.className = `message-row ${msg.role === "user" ? "message-row-user" : "message-row-ai"}`;

      const meta = document.createElement("div");
      meta.className = "message-meta";
      meta.innerHTML = `<span class="message-role">${msg.role === "user" ? currentUserLabel : "HELX"}</span>`;

      const bubble = document.createElement("div");
      bubble.className = `message ${msg.role === "user" ? "user" : "ai"}`;
      bubble.innerHTML = escapeHtml(msg.content).replace(/\n/g, "<br>");
      addControls(bubble, msg.content, msg.role);

      row.appendChild(meta);
      row.appendChild(bubble);
      chatContainer.appendChild(row);
    });

    saveMessages();
    syncProfileFooter();
    persistState();
    scrollToBottom();
  };

  const renderRecents = () => {
    const filter = sidebarSearchInput.value.trim().toLowerCase();
    recentList.innerHTML = "";
    const filtered = recentConversations.filter((conversation) => {
      if (!filter) return true;
      return String(conversation.title || "").toLowerCase().includes(filter);
    });

    if (!filtered.length) {
      const empty = document.createElement("p");
      empty.className = "recent-empty";
      empty.textContent = "No chats yet";
      recentList.appendChild(empty);
      return;
    }

    filtered.slice(0, 12).forEach((conversation) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `recent-item ${String(conversation.id) === String(conversationId) ? "recent-item-active" : ""}`;
      button.textContent = conversation.title || "Untitled chat";
      button.addEventListener("click", async () => {
        try {
          await loadConversation(conversation.id);
          setStatus(`Loaded ${conversation.title || "chat"}`);
        } catch (error) {
          setStatus("Could not load chat");
        }
      });
      recentList.appendChild(button);
    });
  };

  const refreshRecents = async () => {
    try {
      const response = await fetch(apiUrl("/api/conversations"));
      if (!response.ok) {
        throw new Error("Conversation list failed");
      }
      const payload = await response.json();
      recentConversations = Array.isArray(payload.conversations) ? payload.conversations : [];
    } catch (error) {
      recentConversations = [];
    }
    renderRecents();
  };

  const addMessage = (role, content = "") => {
    const message = {
      id: createMessageId(),
      role,
      content
    };
    messages.push(message);
    renderMessages();
    return message.id;
  };

  const ensureConversation = async () => {
    if (conversationId) return conversationId;
    const response = await fetch(apiUrl("/api/conversations"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: isPrivate ? "Private HELX Chat" : "HELX Chat",
        is_private: isPrivate
      })
    });
    if (!response.ok) {
      throw new Error("Could not create conversation.");
    }
    const payload = await response.json();
    conversationId = payload.conversation.id;
    await refreshRecents();
    persistState();
    return conversationId;
  };

  const loadConversation = async (targetConversationId) => {
    if (!targetConversationId) return;
    const response = await fetch(apiUrl(`/api/conversations/${targetConversationId}`));
    if (!response.ok) {
      throw new Error("Conversation load failed");
    }
    const payload = await response.json();
    const conversation = payload.conversation || {};
    messages = normalizeMessages((conversation.messages || []).map((message) => ({
      role: message.sender === "user" ? "user" : "ai",
      content: message.content || ""
    })));
    conversationId = conversation.id || targetConversationId;
    isPrivate = Boolean(conversation.is_private);
    privateToggle.checked = isPrivate;
    renderRecents();
    renderMessages();
  };

  const applyResponseProfile = (payload, userMessage) => {
    if (payload && payload.profile) {
      if (payload.profile.user_label) {
        currentUserLabel = payload.profile.user_label;
      }
      if (payload.profile.mode_label) {
        currentModeLabel = payload.profile.mode_label;
      }
    }
    const explicitName = extractUserIdentity(userMessage);
    if (explicitName) {
      currentUserLabel = explicitName;
    }
    syncProfileFooter();
  };

  const sendMessageDebounced = (message, options = {}) => {
    clearTimeout(sendTimeout);
    sendTimeout = setTimeout(() => {
      sendMessage(message, options);
    }, 100);
  };

  const streamReply = async (message, aiMessageId) => {
    const response = await fetch(apiUrl("/api/chat/stream"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        conversation_id: conversationId,
        private_chat: isPrivate,
        web_search: webSearchEnabled
      })
    });
    if (!response.ok || !response.body) {
      throw new Error("Stream unavailable.");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let fullText = "";

    const processEvent = (rawEvent) => {
      const lines = rawEvent.split("\n").filter(Boolean);
      let eventType = "message";
      let data = "";
      for (const line of lines) {
        if (line.startsWith("event:")) eventType = line.slice(6).trim();
        if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (!data) return;
      const payload = JSON.parse(data);
      if (eventType === "chunk") {
        if (payload === "Helx is thinking..." && !fullText) {
          updateMessage(aiMessageId, payload);
        } else {
          fullText += payload;
          updateMessage(aiMessageId, fullText);
        }
      } else if (eventType === "done") {
        updateMessage(aiMessageId, payload.response || fullText);
        applyResponseProfile(payload, message);
        refreshRecents();
      } else if (eventType === "error") {
        throw new Error(payload.message || "Streaming failed.");
      }
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";
      events.forEach(processEvent);
    }
    if (buffer.trim()) processEvent(buffer);
  };

  const fallbackReply = async (message, aiMessageId) => {
    const response = await fetch(apiUrl("/api/chat"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        conversation_id: conversationId,
        private_chat: isPrivate,
        web_search: webSearchEnabled
      })
    });
    if (!response.ok) {
      throw new Error("HELX could not respond.");
    }
    const payload = await response.json();
    updateMessage(aiMessageId, payload.response || "");
    applyResponseProfile(payload, message);
    await refreshRecents();
  };

  const sendMessage = async (message, options = {}) => {
    if (!message || isSending) return;
    isSending = true;
    setStatus(options.retrying ? "Retrying..." : "Thinking...");
    input.value = "";
    input.focus();

    if (!options.retrying) {
      addMessage("user", message);
      lastUserMessage = message;
    }

    const aiMessageId = addMessage("ai", "");

    try {
      await ensureConversation();
      try {
        await streamReply(message, aiMessageId);
      } catch (streamError) {
        await fallbackReply(message, aiMessageId);
      }
      setStatus("Connected");
    } catch (error) {
      updateMessage(aiMessageId, "Something went wrong. Please try again.");
      setStatus("Connection issue");
    } finally {
      isSending = false;
      scrollToBottom();
    }
  };

  const clearChat = async () => {
    messages = [];
    conversationId = null;
    lastUserMessage = "";
    renderMessages();
    window.localStorage.removeItem(STORAGE_KEY);
    window.localStorage.removeItem(MESSAGE_STORAGE_KEY);
    await refreshRecents();
    setStatus("Chat cleared");
  };

  const renameChat = async () => {
    if (!conversationId) {
      setStatus("No chat to rename");
      return;
    }
    const title = window.prompt("Rename chat", "HELX Chat");
    if (!title) {
      return;
    }
    try {
      const response = await fetch(apiUrl(`/api/conversations/${conversationId}/rename`), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title })
      });
      if (!response.ok) {
        throw new Error("Rename failed");
      }
      await refreshRecents();
      setStatus(`Renamed to ${title}`);
    } catch (error) {
      setStatus("Rename failed");
    }
  };

  const initSpeechRecognition = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      return null;
    }
    const instance = new SpeechRecognition();
    instance.lang = "en-US";
    instance.interimResults = false;
    instance.maxAlternatives = 1;
    instance.onresult = async (event) => {
      const transcript = event.results[0][0].transcript;
      try {
        const payload = await transcribeVoice(transcript);
        input.value = payload.text || transcript;
        sendMessageDebounced((payload.text || transcript).trim());
      } catch (error) {
        input.value = transcript;
        sendMessageDebounced(transcript.trim());
      }
    };
    instance.onerror = () => {
      setStatus("Voice input failed");
    };
    instance.onend = () => {
      voiceButton.dataset.active = "false";
    };
    return instance;
  };

  clearChatButton.addEventListener("click", () => clearChat());
  newChatSidebarButton.addEventListener("click", () => clearChat());
  renameChatButton.addEventListener("click", renameChat);
  privateToggle.addEventListener("change", async () => {
    isPrivate = privateToggle.checked;
    await clearChat();
    setStatus(isPrivate ? "Private chat enabled" : "Private chat disabled");
  });

  webSearchToggle.addEventListener("change", () => {
    webSearchEnabled = webSearchToggle.checked;
    persistState();
    setStatus(webSearchEnabled ? "Web search enabled" : "Web search disabled");
  });

  sidebarSearchInput.addEventListener("input", renderRecents);

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessageDebounced(input.value.trim());
  });

  suggestionButtons.forEach((button) => {
    button.addEventListener("click", () => {
      input.value = button.textContent.trim();
      input.focus();
    });
  });

  calculatorButton.addEventListener("click", () => {
    input.value = "Calculate: ";
    input.focus();
    setStatus("Calculator ready");
  });

  flappyBirdButton.addEventListener("click", () => {
    setStatus("Flappy Bird coming soon");
  });

  alarmButton.addEventListener("click", () => {
    const minutes = window.prompt("Set alarm in how many minutes?", "5");
    const delay = Number(minutes);
    if (!Number.isFinite(delay) || delay <= 0) {
      setStatus("Alarm cancelled");
      return;
    }
    window.setTimeout(() => {
      window.alert(`HELX alarm: ${delay} minute(s) passed.`);
    }, delay * 60 * 1000);
    setStatus(`Alarm set for ${delay} minute(s)`);
  });

  voiceButton.addEventListener("click", async () => {
    if (!recognition) {
      recognition = initSpeechRecognition();
    }
    if (!recognition) {
      setStatus("Browser voice input unavailable");
      return;
    }
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (error) {
      setStatus("Microphone access denied");
      return;
    }
    voiceButton.dataset.active = "true";
    setStatus("Listening...");
    recognition.start();
  });

  stopVoiceButton.addEventListener("click", () => {
    if (recognition) {
      recognition.stop();
    }
    if (mediaStream) {
      mediaStream.getTracks().forEach((track) => track.stop());
      mediaStream = null;
    }
    setStatus("Voice stopped");
  });

  fetch(apiUrl("/api/status"))
    .then((response) => {
      if (!response.ok) throw new Error("Status unavailable");
      return response.json();
    })
    .then(async (statusData) => {
      const activeModel = statusData && statusData.model ? ` (${statusData.model})` : "";
      setStatus(`Connected${activeModel}`);
      const savedStateRaw = window.localStorage.getItem(STORAGE_KEY);
      if (savedStateRaw) {
        try {
          const savedState = JSON.parse(savedStateRaw);
          isPrivate = Boolean(savedState.isPrivate);
          messages = isPrivate ? [] : normalizeMessages(savedState.messages);
          conversationId = isPrivate ? null : (savedState.conversationId || null);
          webSearchEnabled = Boolean(savedState.webSearchEnabled);
          currentUserLabel = savedState.currentUserLabel || currentUserLabel;
          currentModeLabel = savedState.currentModeLabel || currentModeLabel;
          privateToggle.checked = isPrivate;
          webSearchToggle.checked = webSearchEnabled;
          syncProfileFooter();
          if (!isPrivate && conversationId) {
            await loadConversation(conversationId);
          } else if (messages.length) {
            renderMessages();
          }
        } catch (error) {
          window.localStorage.removeItem(STORAGE_KEY);
        }
      }
      if (!messages.length) {
        if (!loadMessages()) {
          messages = normalizeMessages([
            { role: "ai", content: "What can I help you with today?" }
          ]);
          renderMessages();
        }
      }
      await refreshRecents();
    })
    .catch(() => setStatus("Connection issue"));
})();
