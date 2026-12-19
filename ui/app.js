(() => {
  const state = {
    conversations: [],
    activeConversationId: null,
    privateMode: false,
    mode: "normal",
    voiceSupported: false,
    voiceEnabled: false,
    streaming: false,
    abortController: null,
    filterQuery: "",
    editingConversationId: null,
    totalTokens: 0,
    modelsData: null,
    setupDismissed: false,
    modelPollTimer: null,
  };

  const dom = {
    shell: document.getElementById("studioShell"),
    conversationList: document.getElementById("conversationList"),
    conversationSearch: document.getElementById("conversationSearch"),
    sidebarPrivateBadge: document.getElementById("sidebarPrivateBadge"),
    newChatBtn: document.getElementById("newChatBtn"),
    toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
    toggleInspectorBtn: document.getElementById("toggleInspectorBtn"),
    refreshInspectorBtn: document.getElementById("refreshInspectorBtn"),
    statusDot: document.getElementById("statusDot"),
    modelLabel: document.getElementById("modelLabel"),
    tokenCounter: document.getElementById("tokenCounter"),
    privateToggleBtn: document.getElementById("privateToggleBtn"),
    privateDot: document.getElementById("privateDot"),
    chatCanvas: document.getElementById("chatCanvas"),
    chatStream: document.getElementById("chatStream"),
    emptyState: document.getElementById("emptyState"),
    errorBanner: document.getElementById("errorBanner"),
    errorText: document.getElementById("errorText"),
    dismissErrorBtn: document.getElementById("dismissErrorBtn"),
    composerForm: document.getElementById("composerForm"),
    promptInput: document.getElementById("promptInput"),
    sendBtn: document.getElementById("sendBtn"),
    stopBtn: document.getElementById("stopBtn"),
    voiceToggleBtn: document.getElementById("voiceToggleBtn"),
    voiceLabel: document.getElementById("voiceLabel"),
    modeButtons: Array.from(document.querySelectorAll(".mode-btn")),
    starterCards: Array.from(document.querySelectorAll(".starter-card")),
    inspectorActiveProvider: document.getElementById("inspectorActiveProvider"),
    providerList: document.getElementById("providerList"),
    inspectorLatency: document.getElementById("inspectorLatency"),
    routeTraceList: document.getElementById("routeTraceList"),
    inspectorUser: document.getElementById("inspectorUser"),
    inspectorProfileMode: document.getElementById("inspectorProfileMode"),
    inspectorPersistence: document.getElementById("inspectorPersistence"),
    modelsBtn: document.getElementById("modelsBtn"),
    setupBanner: document.getElementById("setupBanner"),
    setupTitle: document.getElementById("setupTitle"),
    setupDesc: document.getElementById("setupDesc"),
    setupDownloadBtn: document.getElementById("setupDownloadBtn"),
    setupCancelBtn: document.getElementById("setupCancelBtn"),
    setupManageBtn: document.getElementById("setupManageBtn"),
    dismissSetupBtn: document.getElementById("dismissSetupBtn"),
    setupProgressWrap: document.getElementById("setupProgressWrap"),
    setupProgressBar: document.getElementById("setupProgressBar"),
    setupProgressText: document.getElementById("setupProgressText"),
    modelsModal: document.getElementById("modelsModal"),
    modelsMetaLine: document.getElementById("modelsMetaLine"),
    closeModelsBtn: document.getElementById("closeModelsBtn"),
    modalProgressWrap: document.getElementById("modalProgressWrap"),
    modalProgressLabel: document.getElementById("modalProgressLabel"),
    modalProgressBar: document.getElementById("modalProgressBar"),
    modalCancelBtn: document.getElementById("modalCancelBtn"),
    modelsModalList: document.getElementById("modelsModalList"),
  };

  function clearChildren(element) {
    while (element.firstChild) {
      element.removeChild(element.firstChild);
    }
  }

  function showError(message) {
    dom.errorText.textContent = message || "Request failed.";
    dom.errorBanner.hidden = false;
  }

  function hideError() {
    dom.errorBanner.hidden = true;
    dom.errorText.textContent = "";
  }

  function scrollToBottom() {
    dom.chatCanvas.scrollTop = dom.chatCanvas.scrollHeight;
  }

  function resizeTextarea() {
    dom.promptInput.style.height = "auto";
    dom.promptInput.style.height = Math.min(dom.promptInput.scrollHeight, 180) + "px";
  }

  function setStreaming(isStreaming) {
    state.streaming = isStreaming;
    dom.sendBtn.hidden = isStreaming;
    dom.sendBtn.disabled = isStreaming;
    dom.stopBtn.hidden = !isStreaming;
    dom.promptInput.disabled = isStreaming;
  }

  async function apiJson(url, options) {
    const response = await fetch(url, options);
    let payload = null;
    try {
      payload = await response.json();
    } catch (_err) {
      payload = null;
    }
    if (!response.ok) {
      const detail = (payload && payload.error) || ("HTTP " + response.status);
      throw new Error(detail);
    }
    return payload;
  }

  function copyText(text, button) {
    const finish = () => {
      const original = button.textContent;
      button.textContent = "Copied";
      window.setTimeout(() => {
        button.textContent = original;
      }, 1400);
    };

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(finish).catch(() => {
        fallbackCopy(text);
        finish();
      });
      return;
    }
    fallbackCopy(text);
    finish();
  }

  function fallbackCopy(text) {
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    try {
      document.execCommand("copy");
    } catch (_err) {
      // Ignore copy fallback errors in restricted environments.
    }
    document.body.removeChild(helper);
  }

  function appendInlineMarkdown(parent, text) {
    const tokenRegex = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*)/g;
    let lastIndex = 0;
    let match;

    while ((match = tokenRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parent.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const token = match[0];
      if (token.startsWith("`") && token.endsWith("`")) {
        const code = document.createElement("code");
        code.className = "inline-code";
        code.textContent = token.slice(1, -1);
        parent.appendChild(code);
      } else if (token.startsWith("**") && token.endsWith("**")) {
        const strong = document.createElement("strong");
        strong.textContent = token.slice(2, -2);
        parent.appendChild(strong);
      } else if (token.startsWith("*") && token.endsWith("*")) {
        const em = document.createElement("em");
        em.textContent = token.slice(1, -1);
        parent.appendChild(em);
      }
      lastIndex = tokenRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function buildCodeBlock(language, codeText) {
    const wrapper = document.createElement("div");
    wrapper.className = "code-block";

    const header = document.createElement("div");
    header.className = "code-header";

    const langLabel = document.createElement("span");
    langLabel.textContent = language || "text";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "copy-code-btn";
    copyBtn.textContent = "Copy";
    copyBtn.addEventListener("click", () => copyText(codeText, copyBtn));

    header.appendChild(langLabel);
    header.appendChild(copyBtn);

    const pre = document.createElement("pre");
    const code = document.createElement("code");
    code.textContent = codeText;
    pre.appendChild(code);

    wrapper.appendChild(header);
    wrapper.appendChild(pre);
    return wrapper;
  }

  function renderPlainSegment(container, text) {
    const lines = text.split("\n");
    let listEl = null;
    let listTag = null;
    let paragraphLines = [];

    function flushParagraph() {
      if (!paragraphLines.length) {
        return;
      }
      const p = document.createElement("p");
      paragraphLines.forEach((line, idx) => {
        if (idx > 0) {
          p.appendChild(document.createElement("br"));
        }
        appendInlineMarkdown(p, line);
      });
      container.appendChild(p);
      paragraphLines = [];
    }

    function flushList() {
      if (listEl) {
        container.appendChild(listEl);
        listEl = null;
        listTag = null;
      }
    }

    for (const rawLine of lines) {
      const trimmed = rawLine.trim();
      if (!trimmed) {
        flushParagraph();
        flushList();
        continue;
      }

      const headingMatch = /^(#{1,3})\s+(.+)$/.exec(trimmed);
      if (headingMatch) {
        flushParagraph();
        flushList();
        const tag = "h" + headingMatch[1].length;
        const heading = document.createElement(tag);
        appendInlineMarkdown(heading, headingMatch[2]);
        container.appendChild(heading);
        continue;
      }

      const ulMatch = /^[-*]\s+(.+)$/.exec(trimmed);
      if (ulMatch) {
        flushParagraph();
        if (listTag !== "ul") {
          flushList();
          listEl = document.createElement("ul");
          listTag = "ul";
        }
        const li = document.createElement("li");
        appendInlineMarkdown(li, ulMatch[1]);
        listEl.appendChild(li);
        continue;
      }

      const olMatch = /^\d+\.\s+(.+)$/.exec(trimmed);
      if (olMatch) {
        flushParagraph();
        if (listTag !== "ol") {
          flushList();
          listEl = document.createElement("ol");
          listTag = "ol";
        }
        const li = document.createElement("li");
        appendInlineMarkdown(li, olMatch[1]);
        listEl.appendChild(li);
        continue;
      }

      flushList();
      paragraphLines.push(rawLine);
    }

    flushParagraph();
    flushList();
  }

  function renderSafeMarkdown(container, rawText) {
    clearChildren(container);
    const text = String(rawText || "");
    if (!text) {
      return;
    }

    const fenceRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
    let lastIndex = 0;
    let match;

    while ((match = fenceRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        renderPlainSegment(container, text.slice(lastIndex, match.index));
      }
      container.appendChild(buildCodeBlock(match[1], match[2].replace(/\n$/, "")));
      lastIndex = fenceRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      renderPlainSegment(container, text.slice(lastIndex));
    }
  }

  function buildTraceBlock(meta) {
    if (!meta) {
      return null;
    }
    const route = Array.isArray(meta.route) ? meta.route : [];
    const provider = meta.provider || "";
    const latency = typeof meta.latency_ms === "number" ? meta.latency_ms : null;
    const thinking = typeof meta.thinking === "string" ? meta.thinking.trim() : "";
    if (!route.length && !provider && latency === null && !thinking) {
      return null;
    }

    const details = document.createElement("details");
    details.className = "trace-details";

    const summary = document.createElement("summary");
    const parts = [];
    if (provider) {
      parts.push("provider=" + provider);
    }
    if (meta.mode) {
      parts.push("mode=" + meta.mode);
    }
    if (latency !== null) {
      parts.push(latency + " ms");
    }
    if (route.length) {
      parts.push(route.length + " route steps");
    }
    if (thinking) {
      parts.push("reasoning");
    }
    summary.textContent = "Trace: " + parts.join(" | ");
    details.appendChild(summary);

    if (thinking) {
      const pre = document.createElement("pre");
      pre.className = "trace-thinking";
      pre.textContent = thinking;
      details.appendChild(pre);
    }

    if (route.length) {
      const list = document.createElement("ol");
      list.className = "trace-steps";
      route.forEach((step) => {
        const li = document.createElement("li");
        li.textContent = String(step);
        list.appendChild(li);
      });
      details.appendChild(list);
    }

    return details;
  }

  function appendMessage(role, text, meta) {
    dom.emptyState.hidden = true;

    const article = document.createElement("article");
    article.className = "message " + (role === "user" ? "message-user" : "message-assistant");

    const header = document.createElement("div");
    header.className = "message-meta";

    const roleSpan = document.createElement("span");
    roleSpan.className = "message-role";
    roleSpan.textContent = role === "user" ? "You" : "HelxAI";
    header.appendChild(roleSpan);

    if (meta && meta.provider) {
      const providerSpan = document.createElement("span");
      providerSpan.className = "mono";
      providerSpan.textContent = meta.provider;
      header.appendChild(providerSpan);
    }

    const body = document.createElement("div");
    body.className = "message-body";
    if (role === "user") {
      const p = document.createElement("p");
      p.textContent = text;
      body.appendChild(p);
    } else {
      renderSafeMarkdown(body, text);
    }

    article.appendChild(header);
    article.appendChild(body);

    const traceBlock = role === "assistant" ? buildTraceBlock(meta) : null;
    if (traceBlock) {
      article.appendChild(traceBlock);
    }

    dom.chatStream.appendChild(article);
    scrollToBottom();
    return { article, body, header };
  }

  function resetCanvas() {
    clearChildren(dom.chatStream);
    dom.emptyState.hidden = false;
    dom.chatStream.appendChild(dom.emptyState);
  }

  function renderConversations() {
    clearChildren(dom.conversationList);
    const query = state.filterQuery.trim().toLowerCase();
    const filtered = state.conversations.filter((conv) => {
      if (!query) {
        return true;
      }
      return String(conv.title || "").toLowerCase().includes(query);
    });

    if (!filtered.length) {
      const note = document.createElement("div");
      note.className = "muted-note";
      note.style.padding = "8px";
      note.textContent = query ? "No matching conversations." : "No saved conversations.";
      dom.conversationList.appendChild(note);
      return;
    }

    filtered.forEach((conv) => {
      const row = document.createElement("div");
      row.className = "conv-item";
      row.setAttribute("role", "listitem");
      if (conv.id === state.activeConversationId && !state.privateMode) {
        row.classList.add("is-active");
      }

      if (state.editingConversationId === conv.id) {
        row.classList.add("is-editing");
        const input = document.createElement("input");
        input.type = "text";
        input.className = "conv-rename-input";
        input.value = conv.title || "Conversation";
        input.setAttribute("aria-label", "Rename conversation");

        const commitRename = async () => {
          const nextTitle = input.value.trim();
          state.editingConversationId = null;
          if (!nextTitle || nextTitle === conv.title) {
            renderConversations();
            return;
          }
          try {
            await apiJson("/api/conversations/" + conv.id + "/rename", {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ title: nextTitle }),
            });
            await loadConversations();
          } catch (err) {
            showError("Rename failed: " + err.message);
            renderConversations();
          }
        };

        input.addEventListener("keydown", (event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            commitRename();
          } else if (event.key === "Escape") {
            state.editingConversationId = null;
            renderConversations();
          }
        });
        input.addEventListener("blur", commitRename);
        row.appendChild(input);
        dom.conversationList.appendChild(row);
        input.focus();
        input.select();
        return;
      }

      const titleBtn = document.createElement("button");
      titleBtn.type = "button";
      titleBtn.className = "conv-title-btn";
      titleBtn.textContent = conv.title || "Untitled";
      titleBtn.title = conv.title || "Untitled";
      titleBtn.addEventListener("click", () => selectConversation(conv.id));

      const actions = document.createElement("div");
      actions.className = "conv-actions";

      const renameBtn = document.createElement("button");
      renameBtn.type = "button";
      renameBtn.className = "conv-action-btn";
      renameBtn.textContent = "Rename";
      renameBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        state.editingConversationId = conv.id;
        renderConversations();
      });

      const deleteBtn = document.createElement("button");
      deleteBtn.type = "button";
      deleteBtn.className = "conv-action-btn danger";
      deleteBtn.textContent = "Del";
      deleteBtn.addEventListener("click", async (event) => {
        event.stopPropagation();
        try {
          await apiJson("/api/conversations/" + conv.id, { method: "DELETE" });
          if (state.activeConversationId === conv.id) {
            state.activeConversationId = null;
            resetCanvas();
          }
          await loadConversations();
        } catch (err) {
          showError("Delete failed: " + err.message);
        }
      });

      actions.appendChild(renameBtn);
      actions.appendChild(deleteBtn);
      row.appendChild(titleBtn);
      row.appendChild(actions);
      dom.conversationList.appendChild(row);
    });
  }

  function renderInspectorProviders(providerStatus, fallbackModel) {
    clearChildren(dom.providerList);
    const active = (providerStatus && providerStatus.current_provider) || fallbackModel || "-";
    dom.inspectorActiveProvider.textContent = active;

    const providers = (providerStatus && providerStatus.available_providers) || [];
    if (!providers.length) {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "No provider health data reported.";
      dom.providerList.appendChild(note);
      return;
    }

    providers.forEach((item) => {
      const row = document.createElement("div");
      row.className = "provider-row";

      const left = document.createElement("span");
      left.className = "provider-name";

      const dot = document.createElement("span");
      dot.className = "dot " + (item.available ? "dot-ok" : "dot-err");

      const name = document.createElement("span");
      name.textContent = item.provider || "unknown";

      left.appendChild(dot);
      left.appendChild(name);

      const status = document.createElement("span");
      status.className = "muted-note";
      status.textContent = item.available ? "ready" : "offline";

      row.appendChild(left);
      row.appendChild(status);
      dom.providerList.appendChild(row);
    });
  }

  function renderInspectorRoute(route, latencyMs) {
    dom.inspectorLatency.textContent = (latencyMs || 0) + " ms";
    clearChildren(dom.routeTraceList);

    if (!Array.isArray(route) || !route.length) {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "No route steps recorded.";
      dom.routeTraceList.appendChild(note);
      return;
    }

    route.forEach((step) => {
      const chip = document.createElement("div");
      chip.className = "route-chip";
      chip.textContent = String(step);
      dom.routeTraceList.appendChild(chip);
    });
  }

  function renderInspectorProfile(profile) {
    dom.inspectorUser.textContent = (profile && profile.user_label) || "HelxAI User";
    dom.inspectorProfileMode.textContent = (profile && profile.mode_label) || "HELX";
    dom.inspectorPersistence.textContent = state.privateMode
      ? "Private (not saved)"
      : "Saved to history";
  }

  async function refreshStatus() {
    try {
      const status = await apiJson("/api/status");
      dom.statusDot.className = "dot dot-ok";
      dom.modelLabel.textContent = status.model || "HELX-ready";
      state.totalTokens = Number(status.tokens || 0);
      dom.tokenCounter.textContent = String(state.totalTokens);
      renderInspectorProviders(status.provider_status, status.model);
      renderInspectorRoute(status.route || [], status.latency_ms || 0);
      renderInspectorProfile(status.profile);
    } catch (_err) {
      dom.statusDot.className = "dot dot-err";
      dom.modelLabel.textContent = "Offline";
    }

    try {
      const orch = await apiJson("/api/orchestrator/status");
      if (orch && orch.last_trace) {
        renderInspectorRoute(orch.last_trace.route || [], orch.last_trace.latency_ms || 0);
      }
    } catch (_err) {
      // Keep status values already rendered from /api/status.
    }
  }

  async function refreshVoiceStatus() {
    try {
      const voice = await apiJson("/api/voice/status");
      state.voiceSupported = Boolean(voice && voice.voice_output);
      dom.voiceToggleBtn.hidden = !state.voiceSupported;
    } catch (_err) {
      state.voiceSupported = false;
      dom.voiceToggleBtn.hidden = true;
    }
  }

  async function loadConversations() {
    try {
      const data = await apiJson("/api/conversations");
      state.conversations = Array.isArray(data.conversations) ? data.conversations : [];
      renderConversations();
    } catch (err) {
      showError("Could not load conversations: " + err.message);
    }
  }

  async function selectConversation(conversationId) {
    hideError();
    if (state.privateMode) {
      setPrivateMode(false);
    }
    try {
      const data = await apiJson("/api/conversations/" + conversationId);
      const conversation = data.conversation;
      state.activeConversationId = conversation.id;
      clearChildren(dom.chatStream);
      const messages = Array.isArray(conversation.messages) ? conversation.messages : [];
      if (!messages.length) {
        resetCanvas();
      } else {
        dom.emptyState.hidden = true;
        messages.forEach((msg) => {
          const role = msg.sender === "user" ? "user" : "assistant";
          appendMessage(role, msg.content || "", {
            provider: msg.provider || "",
          });
        });
      }
      renderConversations();
    } catch (err) {
      showError("Could not open conversation: " + err.message);
    }
  }

  function setPrivateMode(enabled) {
    state.privateMode = Boolean(enabled);
    dom.privateToggleBtn.setAttribute("aria-pressed", String(state.privateMode));
    dom.privateDot.className = "dot " + (state.privateMode ? "dot-warn" : "dot-muted");
    dom.sidebarPrivateBadge.hidden = !state.privateMode;
    dom.inspectorPersistence.textContent = state.privateMode
      ? "Private (not saved)"
      : "Saved to history";

    state.activeConversationId = null;
    resetCanvas();
    renderConversations();
  }

  async function createNewChat() {
    hideError();
    if (state.privateMode) {
      state.activeConversationId = null;
      resetCanvas();
      dom.promptInput.focus();
      return;
    }

    try {
      const data = await apiJson("/api/conversations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_private: false }),
      });
      state.activeConversationId = data.conversation.id;
      resetCanvas();
      await loadConversations();
      dom.promptInput.focus();
    } catch (err) {
      showError("Could not create conversation: " + err.message);
    }
  }

  function parseSseBlock(block, onEvent) {
    let eventName = "message";
    const dataLines = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (!dataLines.length) {
      return;
    }
    const raw = dataLines.join("\n");
    try {
      onEvent(eventName, JSON.parse(raw));
    } catch (_err) {
      onEvent(eventName, raw);
    }
  }

  async function sendMessage(rawText) {
    const text = String(rawText || "").trim();
    if (!text || state.streaming) {
      return;
    }

    hideError();
    dom.promptInput.value = "";
    resizeTextarea();

    appendMessage("user", text);
    const assistantNode = appendMessage("assistant", "Thinking...");
    let accumulated = "";
    let donePayload = null;

    state.abortController = new AbortController();
    setStreaming(true);

    try {
      const response = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: state.abortController.signal,
        body: JSON.stringify({
          message: text,
          conversation_id: state.privateMode ? null : state.activeConversationId,
          private_chat: state.privateMode,
          web_search: state.mode === "online",
          mode: state.mode,
        }),
      });

      if (!response.ok) {
        let errDetail = "HTTP " + response.status;
        try {
          const errJson = await response.json();
          if (errJson && errJson.error) {
            errDetail = errJson.error;
          }
        } catch (_err) {
          // Ignore non-JSON error payloads.
        }
        throw new Error(errDetail);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }
        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const block of parts) {
          parseSseBlock(block, (eventName, payload) => {
            if (eventName === "chunk") {
              accumulated += typeof payload === "string" ? payload : String(payload || "");
              renderSafeMarkdown(assistantNode.body, accumulated);
              scrollToBottom();
            } else if (eventName === "done") {
              donePayload = payload;
            } else if (eventName === "error") {
              const msg = (payload && payload.message) || "Streaming failed.";
              showError(msg);
            }
          });
        }
      }

      if (buffer.trim()) {
        parseSseBlock(buffer, (eventName, payload) => {
          if (eventName === "done") {
            donePayload = payload;
          }
        });
      }

      if (donePayload) {
        const finalResponse = donePayload.response || accumulated;
        renderSafeMarkdown(assistantNode.body, finalResponse);
        const trace = buildTraceBlock({
          provider: donePayload.provider,
          mode: donePayload.mode || state.mode,
          latency_ms: donePayload.latency_ms,
          route: donePayload.route,
          thinking: donePayload.thinking || "",
        });
        if (trace) {
          assistantNode.article.appendChild(trace);
        }

        if (donePayload.provider) {
          dom.modelLabel.textContent = donePayload.provider;
        }
        if (typeof donePayload.tokens_used === "number") {
          state.totalTokens += donePayload.tokens_used;
          dom.tokenCounter.textContent = String(state.totalTokens);
        }
        if (donePayload.profile) {
          renderInspectorProfile(donePayload.profile);
        }
        renderInspectorRoute(donePayload.route || [], donePayload.latency_ms || 0);

        if (!state.privateMode && donePayload.conversation && donePayload.conversation.id) {
          state.activeConversationId = donePayload.conversation.id;
          await loadConversations();
        }

        if (state.voiceEnabled && state.voiceSupported && finalResponse) {
          apiJson("/api/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: finalResponse, blocking: false }),
          }).catch(() => {});
        }
      }
    } catch (err) {
      if (err && err.name === "AbortError") {
        const stoppedText = accumulated
          ? accumulated + "\n\n[Generation stopped]"
          : "[Generation stopped]";
        renderSafeMarkdown(assistantNode.body, stoppedText);
      } else {
        const message = (err && err.message) || "Request failed.";
        showError(message);
        renderSafeMarkdown(assistantNode.body, "Error: " + message);
      }
    } finally {
      state.abortController = null;
      setStreaming(false);
      dom.promptInput.focus();
      scrollToBottom();
    }
  }

  dom.toggleSidebarBtn.addEventListener("click", () => {
    dom.shell.classList.toggle("sidebar-collapsed");
  });

  dom.toggleInspectorBtn.addEventListener("click", () => {
    const collapsed = dom.shell.classList.toggle("inspector-collapsed");
    dom.toggleInspectorBtn.setAttribute("aria-pressed", String(!collapsed));
  });

  dom.refreshInspectorBtn.addEventListener("click", refreshStatus);
  dom.newChatBtn.addEventListener("click", createNewChat);
  dom.dismissErrorBtn.addEventListener("click", hideError);

  dom.privateToggleBtn.addEventListener("click", () => {
    setPrivateMode(!state.privateMode);
  });

  dom.conversationSearch.addEventListener("input", () => {
    state.filterQuery = dom.conversationSearch.value;
    renderConversations();
  });

  dom.modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.mode = btn.dataset.mode || "normal";
      dom.modeButtons.forEach((other) => {
        const active = other === btn;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      });
    });
  });

  dom.voiceToggleBtn.addEventListener("click", () => {
    state.voiceEnabled = !state.voiceEnabled;
    dom.voiceToggleBtn.setAttribute("aria-pressed", String(state.voiceEnabled));
    dom.voiceLabel.textContent = state.voiceEnabled ? "Voice on" : "Voice off";
  });

  dom.starterCards.forEach((card) => {
    card.addEventListener("click", () => {
      sendMessage(card.dataset.prompt || "");
    });
  });

  dom.promptInput.addEventListener("input", resizeTextarea);
  dom.promptInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(dom.promptInput.value);
    }
  });

  dom.composerForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(dom.promptInput.value);
  });

  function formatMb(bytes) {
    return (Number(bytes || 0) / (1024 * 1024)).toFixed(1) + " MB";
  }

  function formatSpeed(bps) {
    const mbps = Number(bps || 0) / (1024 * 1024);
    return mbps >= 0.1 ? mbps.toFixed(1) + " MB/s" : "";
  }

  function stopModelPolling() {
    if (state.modelPollTimer) {
      window.clearInterval(state.modelPollTimer);
      state.modelPollTimer = null;
    }
  }

  function ensureModelPolling() {
    if (state.modelPollTimer) {
      return;
    }
    state.modelPollTimer = window.setInterval(() => {
      refreshModels();
    }, 600);
  }

  function renderModelsUi(data) {
    if (!data) {
      return;
    }
    state.modelsData = data;
    const models = Array.isArray(data.models) ? data.models : [];
    const dl = data.download || {};
    const isDownloading = dl.status === "downloading" || dl.status === "cancelling";
    const installedCount = models.filter((m) => m.installed).length;
    const recommended = models.find((m) => m.id === data.recommended_model) || models[0];

    const progressText = [
      (dl.percent || 0).toFixed(1) + "%",
      formatMb(dl.downloaded_bytes) + " / " + formatMb(dl.total_bytes),
      formatSpeed(dl.speed_bps),
    ]
      .filter(Boolean)
      .join(" | ");

    const shouldShowSetup =
      !state.setupDismissed &&
      (isDownloading || (installedCount === 0 && !data.has_hosted_provider));
    dom.setupBanner.hidden = !shouldShowSetup;
    if (recommended) {
      dom.setupTitle.textContent = isDownloading
        ? "Downloading " + (dl.model_id || recommended.name)
        : "No local model installed";
      dom.setupDesc.textContent =
        "Detected " +
        (data.ram_gb || "?") +
        " GB RAM. Recommended: " +
        recommended.name +
        " (" +
        recommended.size_label +
        ", " +
        recommended.tag +
        ")";
      dom.setupDownloadBtn.textContent = "Download " + recommended.name;
      dom.setupDownloadBtn.dataset.modelId = recommended.id;
    }
    dom.setupDownloadBtn.hidden = isDownloading;
    dom.setupCancelBtn.hidden = !isDownloading;
    dom.setupProgressWrap.hidden = !isDownloading;
    dom.setupProgressBar.style.width = Math.min(100, Number(dl.percent || 0)) + "%";
    dom.setupProgressText.textContent = progressText;

    dom.modelsMetaLine.textContent =
      (data.ram_gb || "?") + " GB RAM detected | Storage: " + (data.models_dir || "local");
    dom.modalProgressWrap.hidden = !isDownloading;
    dom.modalProgressLabel.textContent = "Downloading " + (dl.model_id || "") + ": " + progressText;
    dom.modalProgressBar.style.width = Math.min(100, Number(dl.percent || 0)) + "%";

    clearChildren(dom.modelsModalList);
    models.forEach((model) => {
      const card = document.createElement("div");
      card.className = "model-card";

      const info = document.createElement("div");
      info.className = "model-card-info";

      const head = document.createElement("div");
      head.className = "model-card-head";
      const nameEl = document.createElement("span");
      nameEl.className = "model-card-name";
      nameEl.textContent = model.name;
      head.appendChild(nameEl);

      if (model.recommended) {
        const recBadge = document.createElement("span");
        recBadge.className = "model-badge";
        recBadge.textContent = "Recommended";
        head.appendChild(recBadge);
      }
      if (model.active) {
        const activeBadge = document.createElement("span");
        activeBadge.className = "model-badge is-active";
        activeBadge.textContent = "Active";
        head.appendChild(activeBadge);
      }

      const metaEl = document.createElement("div");
      metaEl.className = "muted-note";
      metaEl.textContent = model.tag + " | " + model.size_label;

      const fileEl = document.createElement("div");
      fileEl.className = "muted-note mono";
      fileEl.textContent = model.filename;

      info.appendChild(head);
      info.appendChild(metaEl);
      info.appendChild(fileEl);

      const actionBtn = document.createElement("button");
      actionBtn.type = "button";
      if (model.installed) {
        actionBtn.className = model.active ? "tool-btn" : "send-btn";
        actionBtn.textContent = model.active ? "Selected" : "Use model";
        actionBtn.disabled = Boolean(model.active);
        actionBtn.addEventListener("click", () => selectLocalModel(model.id));
      } else {
        actionBtn.className = "send-btn";
        actionBtn.textContent =
          isDownloading && dl.model_id === model.id ? "Downloading..." : "Download";
        actionBtn.disabled = isDownloading;
        actionBtn.addEventListener("click", () => startModelDownload(model.id));
      }

      card.appendChild(info);
      card.appendChild(actionBtn);
      dom.modelsModalList.appendChild(card);
    });

    if (isDownloading) {
      ensureModelPolling();
    } else {
      stopModelPolling();
      if (dl.status === "error" && dl.error) {
        showError("Model download failed: " + dl.error);
      }
    }
  }

  async function refreshModels() {
    try {
      const data = await apiJson("/api/models");
      renderModelsUi(data);
    } catch (_err) {
      // Keep UI functional if models endpoint is unavailable.
    }
  }

  async function startModelDownload(modelId) {
    if (!modelId) {
      return;
    }
    hideError();
    try {
      await apiJson("/api/models/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_id: modelId }),
      });
      ensureModelPolling();
      await refreshModels();
    } catch (err) {
      showError("Download failed: " + err.message);
    }
  }

  async function cancelModelDownload() {
    try {
      await apiJson("/api/models/cancel", { method: "POST" });
      await refreshModels();
    } catch (err) {
      showError("Cancel failed: " + err.message);
    }
  }

  async function selectLocalModel(modelId) {
    try {
      const updated = await apiJson("/api/models/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_id: modelId }),
      });
      renderModelsUi(updated);
    } catch (err) {
      showError("Select model failed: " + err.message);
    }
  }

  dom.modelsBtn.addEventListener("click", () => {
    dom.modelsModal.hidden = false;
    refreshModels();
  });
  dom.setupManageBtn.addEventListener("click", () => {
    dom.modelsModal.hidden = false;
    refreshModels();
  });
  dom.closeModelsBtn.addEventListener("click", () => {
    dom.modelsModal.hidden = true;
  });
  dom.modelsModal.addEventListener("click", (event) => {
    if (event.target === dom.modelsModal) {
      dom.modelsModal.hidden = true;
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !dom.modelsModal.hidden) {
      dom.modelsModal.hidden = true;
    }
  });
  dom.setupDownloadBtn.addEventListener("click", () => {
    startModelDownload(dom.setupDownloadBtn.dataset.modelId);
  });
  dom.setupCancelBtn.addEventListener("click", cancelModelDownload);
  dom.modalCancelBtn.addEventListener("click", cancelModelDownload);
  dom.dismissSetupBtn.addEventListener("click", () => {
    state.setupDismissed = true;
    dom.setupBanner.hidden = true;
  });

  dom.stopBtn.addEventListener("click", () => {
    if (state.abortController) {
      state.abortController.abort();
    }
  });

  Promise.all([
    refreshStatus(),
    refreshVoiceStatus(),
    loadConversations(),
    refreshModels(),
  ]).catch(() => {});
})();
