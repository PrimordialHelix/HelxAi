(() => {
  const state = {
    view: "chat",
    conversations: [],
    activeConversationId: null,
    privateMode: false,
    mode: "normal",
    voiceSupported: false,
    voiceEnabled: false,
    thinkingEnabled: true,
    streaming: false,
    abortController: null,
    filterQuery: "",
    editingConversationId: null,
    totalTokens: 0,
    contextLimit: 8192,
    temperature: 0.1,
    modelsData: null,
    hardwareData: null,
    settingsData: null,
    setupDismissed: false,
    modelPollTimer: null,
    modelsTab: "catalog",
    sizeFilter: "all",
    capFilter: "all",
    searchSource: "catalog",
    searchQuery: "",
    remoteSearchResults: null,
    settingsTab: "general",
  };

  const dom = {
    shell: document.getElementById("studioShell"),
    conversationList: document.getElementById("conversationList"),
    conversationSearch: document.getElementById("conversationSearch"),
    sidebarPrivateBadge: document.getElementById("sidebarPrivateBadge"),
    sidebarModelsCount: document.getElementById("sidebarModelsCount"),
    navButtons: Array.from(document.querySelectorAll(".nav-item")),
    newChatBtn: document.getElementById("newChatBtn"),
    toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
    toggleInspectorBtn: document.getElementById("toggleInspectorBtn"),
    refreshInspectorBtn: document.getElementById("refreshInspectorBtn"),
    statusPill: document.getElementById("statusPill"),
    statusDot: document.getElementById("statusDot"),
    modelLabel: document.getElementById("modelLabel"),
    tokenCounter: document.getElementById("tokenCounter"),
    modelsBtn: document.getElementById("modelsBtn"),
    settingsBtn: document.getElementById("settingsBtn"),
    privateToggleBtn: document.getElementById("privateToggleBtn"),
    privateDot: document.getElementById("privateDot"),
    chatView: document.getElementById("chatView"),
    modelsView: document.getElementById("modelsView"),
    settingsView: document.getElementById("settingsView"),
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
    thinkToggleBtn: document.getElementById("thinkToggleBtn"),
    contextMeter: document.getElementById("contextMeter"),
    composerTempLabel: document.getElementById("composerTempLabel"),
    composerModelPill: document.getElementById("composerModelPill"),
    composerModelDot: document.getElementById("composerModelDot"),
    composerModelText: document.getElementById("composerModelText"),
    composerInspectorBtn: document.getElementById("composerInspectorBtn"),
    composerModelsBtn: document.getElementById("composerModelsBtn"),
    composerSettingsBtn: document.getElementById("composerSettingsBtn"),
    modeButtons: Array.from(document.querySelectorAll(".mode-btn")),
    starterCards: Array.from(document.querySelectorAll(".starter-card")),
    inspectorActiveProvider: document.getElementById("inspectorActiveProvider"),
    providerList: document.getElementById("providerList"),
    inspectorLatency: document.getElementById("inspectorLatency"),
    routeTraceList: document.getElementById("routeTraceList"),
    inspectorUser: document.getElementById("inspectorUser"),
    inspectorProfileMode: document.getElementById("inspectorProfileMode"),
    inspectorPersistence: document.getElementById("inspectorPersistence"),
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
    modelsBackBtn: document.getElementById("modelsBackBtn"),
    tabGetNewBtn: document.getElementById("tabGetNewBtn"),
    tabInstalledBtn: document.getElementById("tabInstalledBtn"),
    modelSearchSource: document.getElementById("modelSearchSource"),
    modelSearchInput: document.getElementById("modelSearchInput"),
    modelSearchBtn: document.getElementById("modelSearchBtn"),
    modelsHardwareStrip: document.getElementById("modelsHardwareStrip"),
    modelsProgressWrap: document.getElementById("modelsProgressWrap"),
    modelsProgressLabel: document.getElementById("modelsProgressLabel"),
    modelsProgressBar: document.getElementById("modelsProgressBar"),
    modelsCancelBtn: document.getElementById("modelsCancelBtn"),
    fitsPcFilterBtn: document.getElementById("fitsPcFilterBtn"),
    sizeFilterButtons: Array.from(document.querySelectorAll("#sizeFilterGroup .filter-chip")),
    capFilterButtons: Array.from(document.querySelectorAll("#capFilterGroup .filter-chip")),
    modelsGrid: document.getElementById("modelsGrid"),
    settingsBackBtn: document.getElementById("settingsBackBtn"),
    saveSettingsBtn: document.getElementById("saveSettingsBtn"),
    settingsStatusNote: document.getElementById("settingsStatusNote"),
    settingsCatButtons: Array.from(document.querySelectorAll(".settings-cat-btn")),
    settingsPanels: Array.from(document.querySelectorAll("[data-settings-panel]")),
    setAccentTheme: document.getElementById("setAccentTheme"),
    setCompactMode: document.getElementById("setCompactMode"),
    setTemperature: document.getElementById("setTemperature"),
    setTopK: document.getElementById("setTopK"),
    setRepeatPenalty: document.getElementById("setRepeatPenalty"),
    setContextLimit: document.getElementById("setContextLimit"),
    setDefaultPrivate: document.getElementById("setDefaultPrivate"),
    setPreferredBackend: document.getElementById("setPreferredBackend"),
    setLocalLlmUrl: document.getElementById("setLocalLlmUrl"),
    setOllamaUrl: document.getElementById("setOllamaUrl"),
    setSearchProvider: document.getElementById("setSearchProvider"),
    setThinkingEnabled: document.getElementById("setThinkingEnabled"),
    setVoiceEnabled: document.getElementById("setVoiceEnabled"),
    settingsHardwareReadout: document.getElementById("settingsHardwareReadout"),
    settingsPathReadout: document.getElementById("settingsPathReadout"),
    settingsModelsDirReadout: document.getElementById("settingsModelsDirReadout"),
    settingsApiKeysList: document.getElementById("settingsApiKeysList"),
    settingsVoiceReadout: document.getElementById("settingsVoiceReadout"),
    exportBackupBtn: document.getElementById("exportBackupBtn"),
    runHealthCheckBtn: document.getElementById("runHealthCheckBtn"),
    healthCheckResult: document.getElementById("healthCheckResult"),
    testBackendBtn: document.getElementById("testBackendBtn"),
    backendTestResult: document.getElementById("backendTestResult"),
  };

  function clearChildren(element) {
    while (element && element.firstChild) {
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

  function updateContextMeter() {
    dom.contextMeter.textContent = state.totalTokens + " / " + state.contextLimit + " ctx";
    dom.tokenCounter.textContent = String(state.totalTokens);
    dom.composerTempLabel.textContent = "Temp: " + Number(state.temperature || 0.1).toFixed(2);
  }

  function setStreaming(isStreaming) {
    state.streaming = isStreaming;
    dom.sendBtn.hidden = isStreaming;
    dom.sendBtn.disabled = isStreaming;
    dom.stopBtn.hidden = !isStreaming;
    dom.promptInput.disabled = isStreaming;
  }

  function switchView(targetView) {
    state.view = targetView;
    dom.chatView.hidden = targetView !== "chat";
    dom.modelsView.hidden = targetView !== "models";
    dom.settingsView.hidden = targetView !== "settings";
    dom.navButtons.forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.view === targetView);
    });
    if (targetView === "models") {
      refreshHardware();
      refreshModels();
    } else if (targetView === "settings") {
      refreshHardware();
      refreshSettings();
    }
  }

  function switchSettingsTab(tabName) {
    state.settingsTab = tabName;
    dom.settingsCatButtons.forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.settingsTab === tabName);
    });
    dom.settingsPanels.forEach((panel) => {
      panel.hidden = panel.dataset.settingsPanel !== tabName;
    });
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
      // Ignore copy fallback errors.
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
        const heading = document.createElement("h" + headingMatch[1].length);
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
    const thinking =
      state.thinkingEnabled && typeof meta.thinking === "string" ? meta.thinking.trim() : "";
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
      parts.push(route.length + " steps");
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
      titleBtn.addEventListener("click", () => {
        switchView("chat");
        selectConversation(conv.id);
      });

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
      dom.composerModelDot.className = "dot dot-ok";
      const label = status.model || "HELX-ready";
      dom.modelLabel.textContent = label;
      if (!state.modelsData || !state.modelsData.active_model) {
        dom.composerModelText.textContent = label;
      }
      state.totalTokens = Number(status.tokens || 0);
      updateContextMeter();
      renderInspectorProviders(status.provider_status, status.model);
      renderInspectorRoute(status.route || [], status.latency_ms || 0);
      renderInspectorProfile(status.profile);
    } catch (_err) {
      dom.statusDot.className = "dot dot-err";
      dom.composerModelDot.className = "dot dot-err";
      dom.modelLabel.textContent = "Offline";
      dom.composerModelText.textContent = "Offline";
    }

    try {
      const orch = await apiJson("/api/orchestrator/status");
      if (orch && orch.last_trace) {
        renderInspectorRoute(orch.last_trace.route || [], orch.last_trace.latency_ms || 0);
      }
    } catch (_err) {
      // Keep status values from /api/status.
    }
  }

  async function refreshVoiceStatus() {
    try {
      const voice = await apiJson("/api/voice/status");
      state.voiceSupported = Boolean(voice && voice.voice_output);
      dom.voiceToggleBtn.hidden = !state.voiceSupported;
      dom.settingsVoiceReadout.textContent =
        "Voice Input: " +
        (voice.voice_input ? "Available" : "Unavailable") +
        " | Voice Output: " +
        (voice.voice_output ? "Available" : "Unavailable");
    } catch (_err) {
      state.voiceSupported = false;
      dom.voiceToggleBtn.hidden = true;
      dom.settingsVoiceReadout.textContent = "Voice engine status unavailable.";
    }
  }

  async function refreshHardware() {
    try {
      const hw = await apiJson("/api/hardware");
      state.hardwareData = hw;
      const cpu = hw.cpu || {};
      const ram = hw.ram || {};
      const gpu = hw.gpu || {};
      const storage = hw.storage || {};
      const gpuText = gpu.available
        ? gpu.name + " (" + gpu.vram_gb + " GB VRAM)"
        : "CPU only";
      const line =
        "CPU: " +
        (cpu.name || "Unknown") +
        " (" +
        (cpu.logical_cores || 1) +
        " threads) · GPU: " +
        gpuText +
        " · RAM: " +
        (ram.total_gb || 0) +
        " GB · Free Storage: " +
        (storage.free_gb || 0) +
        " GB";
      dom.modelsHardwareStrip.textContent = line;
      dom.fitsPcFilterBtn.textContent = "Fits my PC (<=" + (hw.fit_budget_gb || 0) + " GB)";
      dom.settingsHardwareReadout.textContent =
        line + "\nRecommended model fit budget: " + (hw.fit_budget_gb || 0) + " GB";
    } catch (_err) {
      dom.modelsHardwareStrip.textContent = "Hardware detection unavailable.";
    }
  }

  function applySettingsToUi(settings) {
    if (!settings) {
      return;
    }
    state.temperature = Number(settings.temperature ?? 0.1);
    state.contextLimit = Number(settings.context_limit ?? 8192);
    state.thinkingEnabled = Boolean(settings.thinking_enabled ?? true);
    state.voiceEnabled = Boolean(settings.voice_enabled ?? false);

    document.body.classList.toggle("compact-mode", Boolean(settings.compact_mode));
    document.body.classList.remove("theme-cyan-slate", "theme-amber-mono");
    if (settings.accent_theme === "cyan-slate") {
      document.body.classList.add("theme-cyan-slate");
    } else if (settings.accent_theme === "amber-mono") {
      document.body.classList.add("theme-amber-mono");
    }

    dom.thinkToggleBtn.setAttribute("aria-pressed", String(state.thinkingEnabled));
    dom.thinkToggleBtn.classList.toggle("is-active", state.thinkingEnabled);
    dom.voiceToggleBtn.setAttribute("aria-pressed", String(state.voiceEnabled));
    dom.voiceLabel.textContent = state.voiceEnabled ? "Voice on" : "Voice";
    updateContextMeter();

    dom.setAccentTheme.value = settings.accent_theme || "studio-dark";
    dom.setCompactMode.checked = Boolean(settings.compact_mode);
    dom.setTemperature.value = String(state.temperature);
    dom.setTopK.value = String(settings.top_k ?? 50);
    dom.setRepeatPenalty.value = String(settings.repeat_penalty ?? 1.1);
    dom.setContextLimit.value = String(state.contextLimit);
    dom.setDefaultPrivate.checked = Boolean(settings.default_private);
    dom.setPreferredBackend.value = settings.preferred_backend || "auto";
    dom.setLocalLlmUrl.value = settings.local_llm_base_url || "";
    dom.setOllamaUrl.value = settings.ollama_base_url || "";
    dom.setSearchProvider.value = settings.search_provider || "auto";
    dom.setThinkingEnabled.checked = state.thinkingEnabled;
    dom.setVoiceEnabled.checked = state.voiceEnabled;
  }

  async function refreshSettings() {
    try {
      const payload = await apiJson("/api/settings");
      state.settingsData = payload;
      applySettingsToUi(payload.settings);
      dom.settingsPathReadout.textContent = "Settings file: " + (payload.settings_path || "-");
      if (state.modelsData && state.modelsData.models_dir) {
        dom.settingsModelsDirReadout.textContent = "Models folder: " + state.modelsData.models_dir;
      }

      clearChildren(dom.settingsApiKeysList);
      const keys = payload.api_keys || {};
      Object.keys(keys).forEach((provider) => {
        const row = document.createElement("div");
        row.className = "kv-row";
        const name = document.createElement("span");
        name.className = "kv-key";
        name.textContent = provider.toUpperCase() + " API key";
        const badge = document.createElement("span");
        badge.className = "meta-pill";
        badge.textContent = keys[provider] && keys[provider].configured ? "configured" : "not set";
        row.appendChild(name);
        row.appendChild(badge);
        dom.settingsApiKeysList.appendChild(row);
      });
    } catch (err) {
      dom.settingsStatusNote.textContent = "Failed to load settings: " + err.message;
    }
  }

  async function saveSettingsFromForm() {
    dom.settingsStatusNote.textContent = "Saving...";
    try {
      const updates = {
        accent_theme: dom.setAccentTheme.value,
        compact_mode: dom.setCompactMode.checked,
        temperature: Number(dom.setTemperature.value),
        top_k: parseInt(dom.setTopK.value, 10),
        repeat_penalty: Number(dom.setRepeatPenalty.value),
        context_limit: parseInt(dom.setContextLimit.value, 10),
        default_private: dom.setDefaultPrivate.checked,
        preferred_backend: dom.setPreferredBackend.value,
        local_llm_base_url: dom.setLocalLlmUrl.value.trim(),
        ollama_base_url: dom.setOllamaUrl.value.trim(),
        search_provider: dom.setSearchProvider.value,
        thinking_enabled: dom.setThinkingEnabled.checked,
        voice_enabled: dom.setVoiceEnabled.checked,
      };
      const payload = await apiJson("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      state.settingsData = payload;
      applySettingsToUi(payload.settings);
      dom.settingsStatusNote.textContent = "Saved";
      window.setTimeout(() => {
        if (dom.settingsStatusNote.textContent === "Saved") {
          dom.settingsStatusNote.textContent = "";
        }
      }, 2000);
    } catch (err) {
      dom.settingsStatusNote.textContent = "Save failed: " + err.message;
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
    switchView("chat");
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
    const requestMode = state.mode === "agent" ? "normal" : state.mode;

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
          web_search: requestMode === "online",
          mode: requestMode,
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
          mode: donePayload.mode || requestMode,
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
          updateContextMeter();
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

  function formatMb(bytes) {
    return (Number(bytes || 0) / (1024 * 1024)).toFixed(1) + " MB";
  }

  function formatSpeed(bps) {
    const mbps = Number(bps || 0) / (1024 * 1024);
    return mbps >= 0.1 ? mbps.toFixed(1) + " MB/s" : "";
  }

  function formatContext(ctx) {
    const num = Number(ctx || 0);
    return num >= 1024 ? Math.round(num / 1024) + "K ctx" : num + " ctx";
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

  async function startModelDownload(payload) {
    hideError();
    try {
      await apiJson("/api/models/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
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
    hideError();
    try {
      const updated = await apiJson("/api/models/select", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_id: modelId }),
      });
      renderModelsUi(updated);
      await refreshStatus();
    } catch (err) {
      showError("Could not activate model: " + err.message);
    }
  }

  function matchesModelFilters(model) {
    if (state.modelsTab === "installed" && !model.installed) {
      return false;
    }

    const q = state.searchQuery.trim().toLowerCase();
    if (q && state.searchSource === "catalog") {
      const hay = (model.name + " " + model.repo + " " + (model.description || "")).toLowerCase();
      if (!hay.includes(q)) {
        return false;
      }
    }

    if (state.sizeFilter === "fits") {
      const fitStatus = model.fit && model.fit.status;
      if (fitStatus !== "fits_gpu" && fitStatus !== "fits_ram") {
        return false;
      }
    } else if (state.sizeFilter !== "all" && model.tier !== state.sizeFilter) {
      return false;
    }

    const caps = model.capabilities || {};
    if (state.capFilter === "tools" && !caps.tools) {
      return false;
    }
    if (state.capFilter === "vision" && !caps.vision) {
      return false;
    }
    if (state.capFilter === "fast" && !caps.fast) {
      return false;
    }

    return true;
  }

  function buildCatalogModelCard(model, isDownloading, dl) {
    const card = document.createElement("article");
    card.className = "model-card";

    const top = document.createElement("div");
    top.className = "model-card-top";

    const titleRow = document.createElement("div");
    titleRow.className = "model-card-title-row";

    const nameEl = document.createElement("span");
    nameEl.className = "model-card-name";
    nameEl.textContent = model.name;
    titleRow.appendChild(nameEl);

    const caps = model.capabilities || {};
    if (caps.tools) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "T";
      tag.title = "Agent & tools";
      titleRow.appendChild(tag);
    }
    if (caps.vision) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "V";
      tag.title = "Vision";
      titleRow.appendChild(tag);
    }
    if (caps.cpu_friendly) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "C";
      tag.title = "CPU-friendly";
      titleRow.appendChild(tag);
    }

    const infoBtn = document.createElement("button");
    infoBtn.type = "button";
    infoBtn.className = "mini-icon-btn";
    infoBtn.textContent = "Info";

    top.appendChild(titleRow);
    top.appendChild(infoBtn);
    card.appendChild(top);

    const desc = document.createElement("p");
    desc.className = "model-desc";
    desc.textContent = model.description || model.tag || "";
    card.appendChild(desc);

    const fit = model.fit || { status: "fits_ram", label: "Runs on CPU (RAM)" };
    const fitNote = document.createElement("div");
    fitNote.className = "model-fit-note";
    fitNote.textContent = model.tag || "";
    card.appendChild(fitNote);

    const metaRow = document.createElement("div");
    metaRow.className = "model-meta-row";

    const sizePill = document.createElement("span");
    sizePill.className = "meta-pill";
    sizePill.textContent = model.size_gb ? Number(model.size_gb).toFixed(1) + " GB" : model.size_label;
    metaRow.appendChild(sizePill);

    const ctxPill = document.createElement("span");
    ctxPill.className = "meta-pill";
    ctxPill.textContent = formatContext(model.context_window);
    metaRow.appendChild(ctxPill);

    const fitEl = document.createElement("span");
    const fitClass =
      fit.status === "fits_gpu"
        ? "fit-gpu"
        : fit.status === "fits_ram"
        ? "fit-ram"
        : "fit-too-large";
    fitEl.className = "fit-indicator " + fitClass;
    const fitDot = document.createElement("span");
    fitDot.className =
      "dot " +
      (fit.status === "fits_gpu"
        ? "dot-ok"
        : fit.status === "fits_ram"
        ? "dot-warn"
        : "dot-err");
    const fitLabel = document.createElement("span");
    fitLabel.textContent = fit.label;
    fitEl.appendChild(fitDot);
    fitEl.appendChild(fitLabel);
    metaRow.appendChild(fitEl);
    card.appendChild(metaRow);

    const infoDrawer = document.createElement("div");
    infoDrawer.className = "model-info-drawer";
    infoDrawer.hidden = true;
    infoDrawer.textContent =
      "Repo: " + model.repo + "\nFile: " + model.filename + "\nTier: " + model.tier;
    card.appendChild(infoDrawer);

    infoBtn.addEventListener("click", () => {
      infoDrawer.hidden = !infoDrawer.hidden;
    });

    const footer = document.createElement("div");
    footer.className = "model-card-footer";

    const statusSpan = document.createElement("span");
    statusSpan.className = "muted-note mono";
    statusSpan.textContent = model.installed ? "Installed" : model.recommended ? "Recommended" : "";
    footer.appendChild(statusSpan);

    const isThisDownloading = isDownloading && dl.model_id === model.id;
    if (isThisDownloading) {
      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.className = "stop-btn";
      cancelBtn.textContent = "Cancel";
      cancelBtn.addEventListener("click", cancelModelDownload);
      footer.appendChild(cancelBtn);
    } else if (model.active) {
      const activeBtn = document.createElement("button");
      activeBtn.type = "button";
      activeBtn.className = "ghost-btn";
      activeBtn.disabled = true;
      activeBtn.textContent = "Active";
      footer.appendChild(activeBtn);
    } else if (model.installed) {
      const useBtn = document.createElement("button");
      useBtn.type = "button";
      useBtn.className = "primary-btn";
      useBtn.textContent = "Use";
      useBtn.addEventListener("click", () => selectLocalModel(model.id));
      footer.appendChild(useBtn);
    } else {
      const dlBtn = document.createElement("button");
      dlBtn.type = "button";
      dlBtn.className = "primary-btn";
      dlBtn.textContent = "Download";
      dlBtn.disabled = isDownloading;
      dlBtn.addEventListener("click", () => startModelDownload({ model_id: model.id }));
      footer.appendChild(dlBtn);
    }

    card.appendChild(footer);
    return card;
  }

  function renderRemoteSearchResults(payload) {
    clearChildren(dom.modelsGrid);
    const results = (payload && payload.results) || [];
    if (!results.length) {
      const empty = document.createElement("div");
      empty.className = "muted-note";
      empty.textContent =
        payload && payload.source === "ollama" && payload.available === false
          ? "Local Ollama is not running on the configured URL."
          : "No models matched your search.";
      dom.modelsGrid.appendChild(empty);
      return;
    }

    results.forEach((item) => {
      const card = document.createElement("article");
      card.className = "model-card";

      const title = document.createElement("div");
      title.className = "model-card-name";
      title.textContent = item.repo || item.name || item.id;
      card.appendChild(title);

      const meta = document.createElement("div");
      meta.className = "model-meta-row";
      if (payload.source === "ollama") {
        const sizePill = document.createElement("span");
        sizePill.className = "meta-pill";
        sizePill.textContent = (item.size_gb || 0) + " GB";
        meta.appendChild(sizePill);
        const tag = document.createElement("span");
        tag.className = "fit-indicator fit-gpu";
        tag.textContent = "Installed in Ollama";
        meta.appendChild(tag);
      } else {
        const dlPill = document.createElement("span");
        dlPill.className = "meta-pill";
        dlPill.textContent = (item.downloads || 0) + " downloads";
        meta.appendChild(dlPill);
        const likesPill = document.createElement("span");
        likesPill.className = "meta-pill";
        likesPill.textContent = (item.likes || 0) + " likes";
        meta.appendChild(likesPill);
      }
      card.appendChild(meta);

      if (payload.source === "huggingface") {
        const filesContainer = document.createElement("div");
        filesContainer.className = "form-stack";
        card.appendChild(filesContainer);

        const footer = document.createElement("div");
        footer.className = "model-card-footer";
        const inspectBtn = document.createElement("button");
        inspectBtn.type = "button";
        inspectBtn.className = "ghost-btn";
        inspectBtn.textContent = "List GGUF files";
        inspectBtn.addEventListener("click", async () => {
          inspectBtn.disabled = true;
          inspectBtn.textContent = "Loading...";
          try {
            const resp = await apiJson(
              "/api/models/search?repo=" + encodeURIComponent(item.repo)
            );
            clearChildren(filesContainer);
            const files = resp.files || [];
            if (!files.length) {
              const none = document.createElement("span");
              none.className = "muted-note";
              none.textContent = "No .gguf files found in repo.";
              filesContainer.appendChild(none);
            } else {
              files.slice(0, 6).forEach((f) => {
                const row = document.createElement("div");
                row.className = "kv-row";
                const fname = document.createElement("span");
                fname.className = "mono muted-note";
                fname.textContent = f.filename;
                const dlBtn = document.createElement("button");
                dlBtn.type = "button";
                dlBtn.className = "primary-btn";
                dlBtn.textContent = "Download";
                dlBtn.addEventListener("click", () =>
                  startModelDownload({ repo: item.repo, filename: f.filename })
                );
                row.appendChild(fname);
                row.appendChild(dlBtn);
                filesContainer.appendChild(row);
              });
            }
          } catch (err) {
            showError("Could not list GGUF files: " + err.message);
          } finally {
            inspectBtn.disabled = false;
            inspectBtn.textContent = "List GGUF files";
          }
        });
        footer.appendChild(inspectBtn);
        card.appendChild(footer);
      }

      dom.modelsGrid.appendChild(card);
    });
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
    const activeModelObj = models.find((m) => m.id === data.active_model);

    dom.sidebarModelsCount.textContent = String(installedCount);
    dom.tabInstalledBtn.textContent = "Installed (" + installedCount + ")";
    if (activeModelObj) {
      dom.composerModelText.textContent = activeModelObj.name;
    }
    if (data.models_dir) {
      dom.settingsModelsDirReadout.textContent = "Models folder: " + data.models_dir;
    }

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
        ")";
      dom.setupDownloadBtn.textContent = "Download " + recommended.name;
      dom.setupDownloadBtn.dataset.modelId = recommended.id;
    }
    dom.setupDownloadBtn.hidden = isDownloading;
    dom.setupCancelBtn.hidden = !isDownloading;
    dom.setupProgressWrap.hidden = !isDownloading;
    dom.setupProgressBar.style.width = Math.min(100, Number(dl.percent || 0)) + "%";
    dom.setupProgressText.textContent = progressText;

    dom.modelsProgressWrap.hidden = !isDownloading;
    dom.modelsProgressLabel.textContent = "Downloading " + (dl.model_id || "") + ": " + progressText;
    dom.modelsProgressBar.style.width = Math.min(100, Number(dl.percent || 0)) + "%";

    if (state.searchSource !== "catalog" && state.remoteSearchResults) {
      renderRemoteSearchResults(state.remoteSearchResults);
    } else {
      clearChildren(dom.modelsGrid);
      const visible = models.filter(matchesModelFilters);
      if (!visible.length) {
        const empty = document.createElement("div");
        empty.className = "muted-note";
        empty.textContent = "No models match the active filters.";
        dom.modelsGrid.appendChild(empty);
      } else {
        visible.forEach((model) => {
          dom.modelsGrid.appendChild(buildCatalogModelCard(model, isDownloading, dl));
        });
      }
    }

    if (isDownloading) {
      ensureModelPolling();
    } else {
      stopModelPolling();
      if (dl.status === "error" && dl.error) {
        showError("Model download error: " + dl.error);
      }
    }
  }

  async function refreshModels() {
    try {
      const data = await apiJson("/api/models");
      renderModelsUi(data);
    } catch (_err) {
      stopModelPolling();
    }
  }

  async function runModelSearch() {
    state.searchSource = dom.modelSearchSource.value;
    state.searchQuery = dom.modelSearchInput.value.trim();

    if (state.searchSource === "catalog") {
      state.remoteSearchResults = null;
      renderModelsUi(state.modelsData);
      return;
    }

    dom.modelSearchBtn.disabled = true;
    dom.modelSearchBtn.textContent = "Searching...";
    try {
      const url =
        "/api/models/search?source=" +
        encodeURIComponent(state.searchSource) +
        "&q=" +
        encodeURIComponent(state.searchQuery);
      state.remoteSearchResults = await apiJson(url);
      renderRemoteSearchResults(state.remoteSearchResults);
    } catch (err) {
      showError("Model search failed: " + err.message);
    } finally {
      dom.modelSearchBtn.disabled = false;
      dom.modelSearchBtn.textContent = "Search";
    }
  }

  dom.navButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view || "chat"));
  });

  dom.modelsBtn.addEventListener("click", () => switchView("models"));
  dom.settingsBtn.addEventListener("click", () => switchView("settings"));
  dom.statusPill.addEventListener("click", () => switchView("models"));
  dom.composerModelsBtn.addEventListener("click", () => switchView("models"));
  dom.composerSettingsBtn.addEventListener("click", () => switchView("settings"));
  dom.composerModelPill.addEventListener("click", () => switchView("models"));
  dom.setupManageBtn.addEventListener("click", () => switchView("models"));
  dom.modelsBackBtn.addEventListener("click", () => switchView("chat"));
  dom.settingsBackBtn.addEventListener("click", () => switchView("chat"));

  dom.toggleSidebarBtn.addEventListener("click", () => {
    dom.shell.classList.toggle("sidebar-collapsed");
  });

  function toggleInspector() {
    const collapsed = dom.shell.classList.toggle("inspector-collapsed");
    dom.toggleInspectorBtn.setAttribute("aria-pressed", String(!collapsed));
  }

  dom.toggleInspectorBtn.addEventListener("click", toggleInspector);
  dom.composerInspectorBtn.addEventListener("click", toggleInspector);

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
    dom.voiceLabel.textContent = state.voiceEnabled ? "Voice on" : "Voice";
  });

  dom.thinkToggleBtn.addEventListener("click", () => {
    state.thinkingEnabled = !state.thinkingEnabled;
    dom.thinkToggleBtn.setAttribute("aria-pressed", String(state.thinkingEnabled));
    dom.thinkToggleBtn.classList.toggle("is-active", state.thinkingEnabled);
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

  dom.stopBtn.addEventListener("click", () => {
    if (state.abortController) {
      state.abortController.abort();
    }
  });

  dom.setupDownloadBtn.addEventListener("click", () => {
    const modelId = dom.setupDownloadBtn.dataset.modelId;
    if (modelId) {
      startModelDownload({ model_id: modelId });
    }
  });
  dom.setupCancelBtn.addEventListener("click", cancelModelDownload);
  dom.modelsCancelBtn.addEventListener("click", cancelModelDownload);
  dom.dismissSetupBtn.addEventListener("click", () => {
    state.setupDismissed = true;
    dom.setupBanner.hidden = true;
  });

  [dom.tabGetNewBtn, dom.tabInstalledBtn].forEach((btn) => {
    btn.addEventListener("click", () => {
      state.modelsTab = btn.dataset.modelTab || "catalog";
      state.searchSource = "catalog";
      dom.modelSearchSource.value = "catalog";
      state.remoteSearchResults = null;
      dom.tabGetNewBtn.classList.toggle("is-active", state.modelsTab === "catalog");
      dom.tabInstalledBtn.classList.toggle("is-active", state.modelsTab === "installed");
      renderModelsUi(state.modelsData);
    });
  });

  dom.sizeFilterButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.sizeFilter = btn.dataset.size || "all";
      dom.sizeFilterButtons.forEach((b) => b.classList.toggle("is-active", b === btn));
      renderModelsUi(state.modelsData);
    });
  });

  dom.capFilterButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.capFilter = btn.dataset.cap || "all";
      dom.capFilterButtons.forEach((b) => b.classList.toggle("is-active", b === btn));
      renderModelsUi(state.modelsData);
    });
  });

  dom.modelSearchBtn.addEventListener("click", runModelSearch);
  dom.modelSearchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      runModelSearch();
    }
  });
  dom.modelSearchInput.addEventListener("input", () => {
    if (dom.modelSearchSource.value === "catalog") {
      state.searchQuery = dom.modelSearchInput.value;
      renderModelsUi(state.modelsData);
    }
  });

  dom.settingsCatButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchSettingsTab(btn.dataset.settingsTab || "general"));
  });

  dom.saveSettingsBtn.addEventListener("click", saveSettingsFromForm);

  dom.exportBackupBtn.addEventListener("click", async () => {
    try {
      const data = await apiJson("/api/conversations");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const blobUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = blobUrl;
      anchor.download = "helxai-conversations-backup.json";
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      URL.revokeObjectURL(blobUrl);
    } catch (err) {
      showError("Backup export failed: " + err.message);
    }
  });

  dom.runHealthCheckBtn.addEventListener("click", async () => {
    dom.healthCheckResult.textContent = "Checking...";
    try {
      const health = await apiJson("/api/health");
      const status = await apiJson("/api/status");
      dom.healthCheckResult.textContent =
        "Health: " + (health.status || "ok") + " | Model: " + (status.model || "ready");
    } catch (err) {
      dom.healthCheckResult.textContent = "Failed: " + err.message;
    }
  });

  dom.testBackendBtn.addEventListener("click", async () => {
    dom.backendTestResult.textContent = "Testing...";
    try {
      const ollama = await apiJson("/api/models/search?source=ollama");
      const status = await apiJson("/api/status");
      const ollamaState = ollama.available
        ? "Ollama online (" + (ollama.results || []).length + " models)"
        : "Ollama offline";
      dom.backendTestResult.textContent =
        "Server: " + (status.status || "ok") + " | " + ollamaState;
    } catch (err) {
      dom.backendTestResult.textContent = "Test failed: " + err.message;
    }
  });

  refreshStatus();
  refreshVoiceStatus();
  refreshHardware();
  refreshSettings().then(() => {
    if (state.settingsData && state.settingsData.settings && state.settingsData.settings.default_private) {
      setPrivateMode(true);
    }
  });
  refreshModels();
  loadConversations();
})();
