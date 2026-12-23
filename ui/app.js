(() => {
  const state = {
    tab: "chat",
    theme: "dark",
    conversations: [],
    activeConversationId: null,
    privateMode: false,
    mode: "normal",
    sidebarMode: "normal",
    agentActive: false,
    persona: "Helpful",
    codeWorkspaceRoot: null,
    codeWorkspaceName: "",
    codeTree: [],
    codeActiveFile: null,
    codePermissionMode: "ask",
    codeSmallModel: false,
    voiceSupported: false,
    voiceEnabled: false,
    thinkingEnabled: true,
    thinkingMode: "auto",
    lastActiveThinkingMode: "auto",
    mcpServers: [],
    streaming: false,
    abortController: null,
    filterQuery: "",
    editingConversationId: null,
    totalTokens: 0,
    contextLimit: 8192,
    temperature: 0.1,
    topP: 0.95,
    maxTokens: 2048,
    modelsData: null,
    hardwareData: null,
    settingsData: null,
    setupDismissed: false,
    modelPollTimer: null,
    modelsTab: "catalog",
    modelSort: "recommended",
    categoryFilter: "all",
    sizeFilter: "all",
    capFilter: "all",
    slashMenuOpen: false,
    slashIndex: 0,
    slashFiltered: [],
    toastTimer: null,
    searchSource: "catalog",
    searchQuery: "",
    remoteSearchResults: null,
    settingsTab: "general",
    inspectorOpen: false,
    docsOpen: false,
    attachedDocs: [],
    providersList: [],
    lastStatus: null,
    refreshing: false,
  };

  const dom = {
    toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
    refreshAppBtn: document.getElementById("refreshAppBtn"),
    toggleInspectorBtn: document.getElementById("toggleInspectorBtn"),
    closeInspectorBtn: document.getElementById("closeInspectorBtn"),
    inspectorDrawer: document.getElementById("inspectorDrawer"),
    inspActiveModel: document.getElementById("inspActiveModel"),
    inspProviderDot: document.getElementById("inspProviderDot"),
    inspProviderState: document.getElementById("inspProviderState"),
    inspProviderList: document.getElementById("inspProviderList"),
    inspLastRoute: document.getElementById("inspLastRoute"),
    inspLastLatency: document.getElementById("inspLastLatency"),
    inspLastTokens: document.getElementById("inspLastTokens"),
    inspMemoryMode: document.getElementById("inspMemoryMode"),
    inspMemoryPersistence: document.getElementById("inspMemoryPersistence"),
    inspMemoryProfile: document.getElementById("inspMemoryProfile"),
    apiKeysStatusNote: document.getElementById("apiKeysStatusNote"),
    topTabs: Array.from(document.querySelectorAll(".top-tab")),
    themeToggleBtn: document.getElementById("themeToggleBtn"),
    themeIconSun: document.getElementById("themeIconSun"),
    themeIconMoon: document.getElementById("themeIconMoon"),
    downloadsBtn: document.getElementById("downloadsBtn"),
    downloadsBadge: document.getElementById("downloadsBadge"),
    downloadsPopover: document.getElementById("downloadsPopover"),
    downloadsPopoverBody: document.getElementById("downloadsPopoverBody"),
    chatTabView: document.getElementById("chatTabView"),
    voiceTabView: document.getElementById("voiceTabView"),
    compareTabView: document.getElementById("compareTabView"),
    benchmarkTabView: document.getElementById("benchmarkTabView"),
    remoteTabView: document.getElementById("remoteTabView"),
    modelsTabView: document.getElementById("modelsTabView"),
    settingsTabView: document.getElementById("settingsTabView"),
    compareForm: document.getElementById("compareForm"),
    comparePromptInput: document.getElementById("comparePromptInput"),
    compareRunBtn: document.getElementById("compareRunBtn"),
    compareStatusNote: document.getElementById("compareStatusNote"),
    compareTargetA: document.getElementById("compareTargetA"),
    compareTargetB: document.getElementById("compareTargetB"),
    compareMetricsA: document.getElementById("compareMetricsA"),
    compareMetricsB: document.getElementById("compareMetricsB"),
    compareOutputA: document.getElementById("compareOutputA"),
    compareOutputB: document.getElementById("compareOutputB"),
    benchHardwareSummary: document.getElementById("benchHardwareSummary"),
    benchStatusText: document.getElementById("benchStatusText"),
    benchRunBtn: document.getElementById("benchRunBtn"),
    benchKpiRow: document.getElementById("benchKpiRow"),
    benchPromptsList: document.getElementById("benchPromptsList"),
    benchHistoryBody: document.getElementById("benchHistoryBody"),
    remoteStatusBadge: document.getElementById("remoteStatusBadge"),
    remoteStartBtn: document.getElementById("remoteStartBtn"),
    remoteStopBtn: document.getElementById("remoteStopBtn"),
    remoteActivePanel: document.getElementById("remoteActivePanel"),
    remoteQrBox: document.getElementById("remoteQrBox"),
    remoteUrlText: document.getElementById("remoteUrlText"),
    remotePinText: document.getElementById("remotePinText"),
    remotePairPinInput: document.getElementById("remotePairPinInput"),
    remotePairBtn: document.getElementById("remotePairBtn"),
    remotePairResult: document.getElementById("remotePairResult"),
    sidebarChatModeBtn: document.getElementById("sidebarChatModeBtn"),
    sidebarAgentModeBtn: document.getElementById("sidebarAgentModeBtn"),
    sidebarCodeModeBtn: document.getElementById("sidebarCodeModeBtn"),
    codeTopBar: document.getElementById("codeTopBar"),
    codeStatusDot: document.getElementById("codeStatusDot"),
    codeWorkspaceLabel: document.getElementById("codeWorkspaceLabel"),
    codePermAskBtn: document.getElementById("codePermAskBtn"),
    codePermAutoBtn: document.getElementById("codePermAutoBtn"),
    codeSmallModelBtn: document.getElementById("codeSmallModelBtn"),
    codeSelectFolderBtn: document.getElementById("codeSelectFolderBtn"),
    codeFolderBar: document.getElementById("codeFolderBar"),
    codeFolderInput: document.getElementById("codeFolderInput"),
    codeFolderSubmitBtn: document.getElementById("codeFolderSubmitBtn"),
    codeFolderCancelBtn: document.getElementById("codeFolderCancelBtn"),
    codeTreeDrawer: document.getElementById("codeTreeDrawer"),
    codeTreeRefreshBtn: document.getElementById("codeTreeRefreshBtn"),
    codeTreeList: document.getElementById("codeTreeList"),
    codeFilePreview: document.getElementById("codeFilePreview"),
    codePreviewPath: document.getElementById("codePreviewPath"),
    codePreviewMeta: document.getElementById("codePreviewMeta"),
    codePreviewCloseBtn: document.getElementById("codePreviewCloseBtn"),
    codePreviewBody: document.getElementById("codePreviewBody"),
    conversationSearch: document.getElementById("conversationSearch"),
    sidebarPrivateBadge: document.getElementById("sidebarPrivateBadge"),
    conversationList: document.getElementById("conversationList"),
    newChatBtn: document.getElementById("newChatBtn"),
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
    chatCanvas: document.getElementById("chatCanvas"),
    chatStream: document.getElementById("chatStream"),
    emptyState: document.getElementById("emptyState"),
    emptyModelName: document.getElementById("emptyModelName"),
    errorBanner: document.getElementById("errorBanner"),
    errorText: document.getElementById("errorText"),
    dismissErrorBtn: document.getElementById("dismissErrorBtn"),
    composerAgentBtn: document.getElementById("composerAgentBtn"),
    composerAgentDot: document.getElementById("composerAgentDot"),
    contextMeter: document.getElementById("contextMeter"),
    privateToggleBtn: document.getElementById("privateToggleBtn"),
    exportChatBtn: document.getElementById("exportChatBtn"),
    composerForm: document.getElementById("composerForm"),
    slashMenu: document.getElementById("slashMenu"),
    promptInput: document.getElementById("promptInput"),
    toastBanner: document.getElementById("toastBanner"),
    voiceToggleBtn: document.getElementById("voiceToggleBtn"),
    voiceLabel: document.getElementById("voiceLabel"),
    thinkToggleBtn: document.getElementById("thinkToggleBtn"),
    thinkLevelSelect: document.getElementById("thinkLevelSelect"),
    docsToggleBtn: document.getElementById("docsToggleBtn"),
    docsBadgeCount: document.getElementById("docsBadgeCount"),
    docsDrawer: document.getElementById("docsDrawer"),
    closeDocsDrawerBtn: document.getElementById("closeDocsDrawerBtn"),
    docsDropZone: document.getElementById("docsDropZone"),
    docsFileInput: document.getElementById("docsFileInput"),
    docsBrowseBtn: document.getElementById("docsBrowseBtn"),
    docsStatusNote: document.getElementById("docsStatusNote"),
    docsList: document.getElementById("docsList"),
    clearDocsBtn: document.getElementById("clearDocsBtn"),
    mcpBadgeBtn: document.getElementById("mcpBadgeBtn"),
    mcpBadgeCount: document.getElementById("mcpBadgeCount"),
    mcpPopover: document.getElementById("mcpPopover"),
    mcpPopoverBody: document.getElementById("mcpPopoverBody"),
    openMcpSettingsBtn: document.getElementById("openMcpSettingsBtn"),
    mcpStatusNote: document.getElementById("mcpStatusNote"),
    mcpServersList: document.getElementById("mcpServersList"),
    mcpAddForm: document.getElementById("mcpAddForm"),
    mcpServerName: document.getElementById("mcpServerName"),
    mcpServerTransport: document.getElementById("mcpServerTransport"),
    mcpCmdField: document.getElementById("mcpCmdField"),
    mcpArgsField: document.getElementById("mcpArgsField"),
    mcpUrlField: document.getElementById("mcpUrlField"),
    mcpServerCommand: document.getElementById("mcpServerCommand"),
    mcpServerArgs: document.getElementById("mcpServerArgs"),
    mcpServerUrl: document.getElementById("mcpServerUrl"),
    mcpServerApproval: document.getElementById("mcpServerApproval"),
    checkUpdatesBtn: document.getElementById("checkUpdatesBtn"),
    updatesStatusNote: document.getElementById("updatesStatusNote"),
    updatesLinkWrap: document.getElementById("updatesLinkWrap"),
    personaBtn: document.getElementById("personaBtn"),
    personaLabel: document.getElementById("personaLabel"),
    personaPopover: document.getElementById("personaPopover"),
    personaOptions: Array.from(document.querySelectorAll(".popover-option[data-persona]")),
    samplingBtn: document.getElementById("samplingBtn"),
    samplingLabel: document.getElementById("samplingLabel"),
    samplingPopover: document.getElementById("samplingPopover"),
    popTempSlider: document.getElementById("popTempSlider"),
    popTempVal: document.getElementById("popTempVal"),
    popTopP: document.getElementById("popTopP"),
    popMaxTokens: document.getElementById("popMaxTokens"),
    popResetSamplingBtn: document.getElementById("popResetSamplingBtn"),
    popApplySamplingBtn: document.getElementById("popApplySamplingBtn"),
    modelSwitcherBtn: document.getElementById("modelSwitcherBtn"),
    composerModelDot: document.getElementById("composerModelDot"),
    composerModelText: document.getElementById("composerModelText"),
    modelSwitcherPopover: document.getElementById("modelSwitcherPopover"),
    modelSwitcherList: document.getElementById("modelSwitcherList"),
    unloadModelBtn: document.getElementById("unloadModelBtn"),
    openModelsFromSwitcherBtn: document.getElementById("openModelsFromSwitcherBtn"),
    stopBtn: document.getElementById("stopBtn"),
    sendBtn: document.getElementById("sendBtn"),
    voiceEngineStatus: document.getElementById("voiceEngineStatus"),
    voiceTabEnableToggle: document.getElementById("voiceTabEnableToggle"),
    voiceTestInput: document.getElementById("voiceTestInput"),
    voiceTestSpeakBtn: document.getElementById("voiceTestSpeakBtn"),
    voiceTestResult: document.getElementById("voiceTestResult"),
    sttTestInput: document.getElementById("sttTestInput"),
    sttTestBtn: document.getElementById("sttTestBtn"),
    sttTestResult: document.getElementById("sttTestResult"),
    railChatModelsBtn: document.getElementById("railChatModelsBtn"),
    railInstalledBtn: document.getElementById("railInstalledBtn"),
    vramGaugeText: document.getElementById("vramGaugeText"),
    vramGaugeBar: document.getElementById("vramGaugeBar"),
    ramGaugeText: document.getElementById("ramGaugeText"),
    ramGaugeBar: document.getElementById("ramGaugeBar"),
    tabGetNewBtn: document.getElementById("tabGetNewBtn"),
    tabInstalledBtn: document.getElementById("tabInstalledBtn"),
    modelSearchSource: document.getElementById("modelSearchSource"),
    modelSearchInput: document.getElementById("modelSearchInput"),
    modelSearchBtn: document.getElementById("modelSearchBtn"),
    importGgufToggleBtn: document.getElementById("importGgufToggleBtn"),
    importGgufBar: document.getElementById("importGgufBar"),
    pickLocalGgufBtn: document.getElementById("pickLocalGgufBtn"),
    importLocalPathInput: document.getElementById("importLocalPathInput"),
    importLocalGgufBtn: document.getElementById("importLocalGgufBtn"),
    importGgufStatusNote: document.getElementById("importGgufStatusNote"),
    importRepoInput: document.getElementById("importRepoInput"),
    importFileInput: document.getElementById("importFileInput"),
    importGgufSubmitBtn: document.getElementById("importGgufSubmitBtn"),
    importGgufCloseBtn: document.getElementById("importGgufCloseBtn"),
    modelsHardwareBadge: document.getElementById("modelsHardwareBadge"),
    modelSortSelect: document.getElementById("modelSortSelect"),
    modelsProgressWrap: document.getElementById("modelsProgressWrap"),
    modelsProgressLabel: document.getElementById("modelsProgressLabel"),
    modelsProgressBar: document.getElementById("modelsProgressBar"),
    modelsCancelBtn: document.getElementById("modelsCancelBtn"),
    fitsPcFilterBtn: document.getElementById("fitsPcFilterBtn"),
    categoryFilterButtons: Array.from(document.querySelectorAll("#categoryFilterGroup .seg-btn")),
    sizeFilterButtons: Array.from(document.querySelectorAll("#sizeFilterGroup .filter-chip")),
    capFilterButtons: Array.from(document.querySelectorAll("#capFilterGroup .filter-chip")),
    modelsGrid: document.getElementById("modelsGrid"),
    settingsCatButtons: Array.from(document.querySelectorAll(".settings-cat-btn")),
    settingsPanels: Array.from(document.querySelectorAll("[data-settings-panel]")),
    settingsStatusNote: document.getElementById("settingsStatusNote"),
    resetSettingsBtn: document.getElementById("resetSettingsBtn"),
    saveSettingsBtn: document.getElementById("saveSettingsBtn"),
    settingsApiKeysList: document.getElementById("settingsApiKeysList"),
    setThemeSelect: document.getElementById("setThemeSelect"),
    setCompactMode: document.getElementById("setCompactMode"),
    setTemperature: document.getElementById("setTemperature"),
    setTopK: document.getElementById("setTopK"),
    setRepeatPenalty: document.getElementById("setRepeatPenalty"),
    setContextLimit: document.getElementById("setContextLimit"),
    settingsHardwareReadout: document.getElementById("settingsHardwareReadout"),
    settingsRuntimeReadout: document.getElementById("settingsRuntimeReadout"),
    settingsRuntimeInstallWrap: document.getElementById("settingsRuntimeInstallWrap"),
    settingsInstallRuntimeBtn: document.getElementById("settingsInstallRuntimeBtn"),
    settingsCancelRuntimeBtn: document.getElementById("settingsCancelRuntimeBtn"),
    settingsRuntimeInstallLabel: document.getElementById("settingsRuntimeInstallLabel"),
    settingsRuntimeProgressTrack: document.getElementById("settingsRuntimeProgressTrack"),
    settingsRuntimeProgressBar: document.getElementById("settingsRuntimeProgressBar"),
    modelsRuntimeNotice: document.getElementById("modelsRuntimeNotice"),
    modelsRuntimeInstallLabel: document.getElementById("modelsRuntimeInstallLabel"),
    modelsInstallRuntimeBtn: document.getElementById("modelsInstallRuntimeBtn"),
    modelsCancelRuntimeBtn: document.getElementById("modelsCancelRuntimeBtn"),
    modelsRuntimeProgressTrack: document.getElementById("modelsRuntimeProgressTrack"),
    modelsRuntimeProgressBar: document.getElementById("modelsRuntimeProgressBar"),
    setGpuMode: document.getElementById("setGpuMode"),
    setCpuThreads: document.getElementById("setCpuThreads"),
    setCtxSize: document.getElementById("setCtxSize"),
    setIdleUnloadMinutes: document.getElementById("setIdleUnloadMinutes"),
    redetectHwBtn: document.getElementById("redetectHwBtn"),
    setDefaultPrivate: document.getElementById("setDefaultPrivate"),
    exportBackupBtn: document.getElementById("exportBackupBtn"),
    importBackupBtn: document.getElementById("importBackupBtn"),
    importBackupInput: document.getElementById("importBackupInput"),
    backupStatusNote: document.getElementById("backupStatusNote"),
    settingsPathReadout: document.getElementById("settingsPathReadout"),
    runHealthCheckBtn: document.getElementById("runHealthCheckBtn"),
    healthCheckResult: document.getElementById("healthCheckResult"),
    setPreferredBackend: document.getElementById("setPreferredBackend"),
    setLocalLlmUrl: document.getElementById("setLocalLlmUrl"),
    setOllamaUrl: document.getElementById("setOllamaUrl"),
    testBackendBtn: document.getElementById("testBackendBtn"),
    backendTestResult: document.getElementById("backendTestResult"),
    settingsModelsDirReadout: document.getElementById("settingsModelsDirReadout"),
    setSearchProvider: document.getElementById("setSearchProvider"),
    setAdaptiveModelSwitch: document.getElementById("setAdaptiveModelSwitch"),
    setThinkingEnabled: document.getElementById("setThinkingEnabled"),
    setVoiceEnabled: document.getElementById("setVoiceEnabled"),
    settingsVoiceReadout: document.getElementById("settingsVoiceReadout"),
  };

  function clearChildren(element) {
    while (element && element.firstChild) {
      element.removeChild(element.firstChild);
    }
  }

  function closeAllPopovers(except) {
    const popovers = [
      dom.downloadsPopover,
      dom.personaPopover,
      dom.samplingPopover,
      dom.modelSwitcherPopover,
      dom.mcpPopover,
    ];
    popovers.forEach((pop) => {
      if (pop && pop !== except) {
        pop.hidden = true;
      }
    });
  }

  function showError(message) {
    dom.errorText.textContent = message || "Request failed.";
    dom.errorBanner.hidden = false;
  }

  function showToast(message, isError) {
    if (!dom.toastBanner) {
      return;
    }
    if (state.toastTimer) {
      window.clearTimeout(state.toastTimer);
      state.toastTimer = null;
    }
    dom.toastBanner.textContent = String(message || "");
    dom.toastBanner.classList.toggle("is-error", Boolean(isError));
    dom.toastBanner.hidden = false;
    state.toastTimer = window.setTimeout(() => {
      dom.toastBanner.hidden = true;
      state.toastTimer = null;
    }, 3600);
  }

  const SLASH_COMMANDS = [
    {
      cmd: "/plan",
      desc: "Structured step-by-step plan",
      prefix: "Create a structured step-by-step plan for the following request:\n\n",
    },
    {
      cmd: "/review",
      desc: "Code review for bugs, edge cases, and security",
      prefix:
        "Review the following code for bugs, edge cases, and security issues. Be specific:\n\n",
    },
    {
      cmd: "/debug",
      desc: "Root-cause diagnosis and minimal fix",
      prefix: "Diagnose the root cause and propose a minimal fix for the following:\n\n",
    },
    {
      cmd: "/explain",
      desc: "Clear plain-language explanation",
      prefix: "Explain the following clearly in plain language:\n\n",
    },
    {
      cmd: "/summarize",
      desc: "Concise bullet summary",
      prefix: "Summarize the following in concise bullet points:\n\n",
    },
    {
      cmd: "/clear",
      desc: "Start a fresh conversation",
      action: "clear",
    },
  ];

  function closeSlashMenu() {
    state.slashMenuOpen = false;
    state.slashIndex = 0;
    state.slashFiltered = [];
    if (dom.slashMenu) {
      dom.slashMenu.hidden = true;
      clearChildren(dom.slashMenu);
    }
  }

  function applySlashCommand(entry) {
    if (!entry) {
      return;
    }
    closeSlashMenu();
    if (entry.action === "clear") {
      dom.promptInput.value = "";
      resizeTextarea();
      createNewChat();
      return;
    }
    dom.promptInput.value = entry.cmd + " ";
    resizeTextarea();
    dom.promptInput.focus();
    const len = dom.promptInput.value.length;
    dom.promptInput.setSelectionRange(len, len);
  }

  function renderSlashMenu() {
    if (!dom.slashMenu) {
      return;
    }
    clearChildren(dom.slashMenu);
    if (!state.slashFiltered.length) {
      closeSlashMenu();
      return;
    }
    state.slashFiltered.forEach((entry, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "slash-option" + (idx === state.slashIndex ? " is-active" : "");
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", String(idx === state.slashIndex));

      const cmdEl = document.createElement("span");
      cmdEl.className = "slash-cmd";
      cmdEl.textContent = entry.cmd;

      const descEl = document.createElement("span");
      descEl.className = "slash-desc";
      descEl.textContent = entry.desc;

      btn.appendChild(cmdEl);
      btn.appendChild(descEl);
      btn.addEventListener("mousedown", (event) => {
        event.preventDefault();
        applySlashCommand(entry);
      });
      dom.slashMenu.appendChild(btn);
    });
    dom.slashMenu.hidden = false;
    state.slashMenuOpen = true;
  }

  function updateSlashMenu() {
    const raw = dom.promptInput ? dom.promptInput.value : "";
    if (!raw.startsWith("/") || /\s/.test(raw)) {
      closeSlashMenu();
      return;
    }
    const query = raw.toLowerCase();
    const matches = SLASH_COMMANDS.filter((entry) => entry.cmd.startsWith(query));
    if (!matches.length) {
      closeSlashMenu();
      return;
    }
    state.slashFiltered = matches;
    if (state.slashIndex >= matches.length) {
      state.slashIndex = 0;
    }
    renderSlashMenu();
  }

  function expandSlashPrompt(text) {
    const trimmed = String(text || "").trim();
    for (const entry of SLASH_COMMANDS) {
      if (!entry.prefix) {
        continue;
      }
      if (trimmed === entry.cmd) {
        return entry.prefix.trim();
      }
      if (trimmed.toLowerCase().startsWith(entry.cmd + " ")) {
        const body = trimmed.slice(entry.cmd.length).trim();
        return entry.prefix + body;
      }
    }
    return text;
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

  function applyTheme(theme) {
    const next = theme === "light" ? "light" : "dark";
    state.theme = next;
    document.documentElement.setAttribute("data-theme", next);
    if (dom.themeIconSun) {
      dom.themeIconSun.hidden = next !== "dark";
    }
    if (dom.themeIconMoon) {
      dom.themeIconMoon.hidden = next === "dark";
    }
    if (dom.themeToggleBtn) {
      dom.themeToggleBtn.title = next === "dark" ? "Switch to light theme" : "Switch to dark theme";
    }
    dom.setThemeSelect.value = next;
    try {
      window.localStorage.setItem("helxai_theme", next);
    } catch (_err) {
      // Ignore storage errors in restricted environments.
    }
  }

  function formatRelativeTime(timestamp) {
    if (
      timestamp === null ||
      timestamp === undefined ||
      timestamp === "" ||
      typeof timestamp === "boolean" ||
      typeof timestamp === "object"
    ) {
      return "";
    }
    let epochSec = NaN;
    if (typeof timestamp === "number") {
      epochSec = timestamp;
    } else if (typeof timestamp === "string") {
      const trimmed = timestamp.trim();
      if (!trimmed) {
        return "";
      }
      if (/^-?\d+(\.\d+)?$/.test(trimmed)) {
        epochSec = Number(trimmed);
      } else {
        const parsedMs = Date.parse(trimmed);
        epochSec = Number.isFinite(parsedMs) ? parsedMs / 1000 : NaN;
      }
    }
    if (!Number.isFinite(epochSec) || epochSec <= 0) {
      return "";
    }
    if (epochSec >= 1e11) {
      epochSec /= 1000;
    }
    const seconds = Math.max(0, Math.floor(Date.now() / 1000 - epochSec));
    if (!Number.isFinite(seconds)) {
      return "";
    }
    if (seconds < 60) {
      return "Just now";
    }
    if (seconds < 3600) {
      return Math.floor(seconds / 60) + "m ago";
    }
    if (seconds < 86400) {
      return Math.floor(seconds / 3600) + "h ago";
    }
    return Math.floor(seconds / 86400) + "d ago";
  }

  function updateContextAndSamplingLabels() {
    const ctxK = Math.max(1, Math.round(state.contextLimit / 1024));
    dom.contextMeter.textContent = "ctx " + ctxK + "K";
    dom.samplingLabel.textContent = "Sampling: " + Number(state.temperature || 0.1).toFixed(2);
    dom.popTempVal.textContent = Number(state.temperature || 0.1).toFixed(2);
    dom.popTempSlider.value = String(state.temperature);
  }

  function setSidebarMode(nextMode) {
    const normalized = nextMode === "code" ? "code" : nextMode === "agent" ? "agent" : "normal";
    state.sidebarMode = normalized;
    state.agentActive = normalized === "agent";
    const isCode = normalized === "code";
    dom.composerAgentBtn.setAttribute("aria-pressed", String(state.agentActive));
    dom.composerAgentDot.className = "dot " + (state.agentActive ? "dot-ok" : "dot-muted");
    dom.sidebarChatModeBtn.classList.toggle("is-active", normalized === "normal");
    dom.sidebarAgentModeBtn.classList.toggle("is-active", normalized === "agent");
    dom.sidebarCodeModeBtn.classList.toggle("is-active", isCode);
    dom.codeTopBar.hidden = !isCode;
    dom.codeTreeDrawer.hidden = !isCode;
    dom.chatTabView.classList.toggle("code-mode-active", isCode);
    dom.promptInput.placeholder = isCode
      ? "Ask Coding Agent to inspect or edit files..."
      : "Message...";
    if (isCode) {
      refreshCodeTree();
    }
  }

  function setAgentMode(enabled) {
    setSidebarMode(enabled ? "agent" : "normal");
  }

  function setCodePermissionMode(perm) {
    const next = perm === "auto" ? "auto" : "ask";
    state.codePermissionMode = next;
    dom.codePermAskBtn.classList.toggle("is-active", next === "ask");
    dom.codePermAutoBtn.classList.toggle("is-active", next === "auto");
  }

  function renderCodeTree() {
    clearChildren(dom.codeTreeList);
    if (!state.codeWorkspaceRoot) {
      const note = document.createElement("div");
      note.className = "muted-note";
      note.style.padding = "8px";
      note.textContent = "Select a folder to browse files.";
      dom.codeTreeList.appendChild(note);
      return;
    }
    if (!state.codeTree.length) {
      const note = document.createElement("div");
      note.className = "muted-note";
      note.style.padding = "8px";
      note.textContent = "Folder is empty.";
      dom.codeTreeList.appendChild(note);
      return;
    }
    state.codeTree.forEach((entry) => {
      const indent = Math.min(Number(entry.depth || 0), 6) * 12 + 6;
      if (entry.type === "dir") {
        const dirEl = document.createElement("div");
        dirEl.className = "code-tree-item code-tree-dir mono";
        dirEl.style.paddingLeft = indent + "px";
        dirEl.textContent = entry.name + "/";
        dom.codeTreeList.appendChild(dirEl);
        return;
      }
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "code-tree-item mono" + (state.codeActiveFile === entry.path ? " is-active" : "");
      btn.style.paddingLeft = indent + "px";
      btn.textContent = entry.name;
      btn.title = entry.path;
      btn.addEventListener("click", () => openCodeFile(entry.path));
      dom.codeTreeList.appendChild(btn);
    });
  }

  async function refreshCodeTree() {
    try {
      const data = await apiJson("/api/code/tree");
      state.codeWorkspaceRoot = data.root || null;
      state.codeWorkspaceName = data.name || "";
      state.codeTree = Array.isArray(data.tree) ? data.tree : [];
      dom.codeStatusDot.className = "dot " + (state.codeWorkspaceRoot ? "dot-ok" : "dot-muted");
      dom.codeWorkspaceLabel.textContent = state.codeWorkspaceRoot
        ? state.codeWorkspaceName
        : "No folder selected";
      dom.codeWorkspaceLabel.title = state.codeWorkspaceRoot || "";
      renderCodeTree();
    } catch (err) {
      showError("Could not load workspace tree: " + err.message);
    }
  }

  async function openCodeWorkspace(folderPath) { 
    const cleaned = String(folderPath || "").trim();
    if (!cleaned) {
      showError("Enter a folder path to open.");
      return;
    }
    hideError();
    try {
      const data = await apiJson("/api/code/workspace", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: cleaned }),
      });
      state.codeWorkspaceRoot = data.root || null;
      state.codeWorkspaceName = data.name || "";
      state.codeTree = Array.isArray(data.tree) ? data.tree : [];
      state.codeActiveFile = null;
      dom.codeFilePreview.hidden = true;
      dom.codeFolderBar.hidden = true;
      dom.codeStatusDot.className = "dot dot-ok";
      dom.codeWorkspaceLabel.textContent = state.codeWorkspaceName || state.codeWorkspaceRoot;
      dom.codeWorkspaceLabel.title = state.codeWorkspaceRoot || "";
      renderCodeTree();
    } catch (err) {
      showError("Could not open folder: " + err.message);
    }
  }

  async function selectCodeFolder() {
    if (
      window.pywebview &&
      window.pywebview.api &&
      typeof window.pywebview.api.select_folder === "function"
    ) {
      try {
        const chosen = await window.pywebview.api.select_folder();
        if (chosen) {
          await openCodeWorkspace(chosen);
        }
        return;
      } catch (_err) {
        // Fall back to inline path input.
      }
    }
    dom.codeFolderBar.hidden = !dom.codeFolderBar.hidden;
    if (!dom.codeFolderBar.hidden) {
      if (state.codeWorkspaceRoot && !dom.codeFolderInput.value) {
        dom.codeFolderInput.value = state.codeWorkspaceRoot;
      }
      dom.codeFolderInput.focus();
    }
  }

  async function openCodeFile(relPath) {
    hideError();
    try {
      const file = await apiJson("/api/code/file?path=" + encodeURIComponent(relPath));
      state.codeActiveFile = file.path;
      dom.codePreviewPath.textContent = file.path;
      dom.codePreviewMeta.textContent = file.lines + " lines";
      dom.codePreviewBody.textContent = file.content || "";
      dom.codeFilePreview.hidden = false;
      renderCodeTree();
    } catch (err) {
      showError("Could not read file: " + err.message);
    }
  }

  function buildDiffCard(edit) {
    const card = document.createElement("section");
    card.className = "diff-card";

    const header = document.createElement("div");
    header.className = "diff-card-header";

    const meta = document.createElement("div");
    meta.className = "diff-card-meta";

    const pathEl = document.createElement("span");
    pathEl.className = "mono";
    pathEl.textContent = edit.path || "file";
    meta.appendChild(pathEl);

    const addEl = document.createElement("span");
    addEl.className = "mono diff-stat-add";
    addEl.textContent = "+" + Number(edit.additions || 0);
    meta.appendChild(addEl);

    const delEl = document.createElement("span");
    delEl.className = "mono diff-stat-del";
    delEl.textContent = "-" + Number(edit.deletions || 0);
    meta.appendChild(delEl);

    const badge = document.createElement("span");
    badge.className = "diff-status-badge";
    const setBadgeState = (status) => {
      badge.className = "diff-status-badge";
      if (status === "applied") {
        badge.classList.add("is-applied");
        badge.textContent = "Applied";
      } else if (status === "rejected") {
        badge.classList.add("is-rejected");
        badge.textContent = "Rejected";
      } else {
        badge.textContent = "Pending";
      }
    };
    setBadgeState(edit.status);

    header.appendChild(meta);
    header.appendChild(badge);
    card.appendChild(header);

    const body = document.createElement("div");
    body.className = "diff-body";
    const diffLines = String(edit.diff || "").split("\n");
    if (!diffLines.length || (diffLines.length === 1 && !diffLines[0])) {
      const lineEl = document.createElement("div");
      lineEl.className = "diff-line diff-ctx";
      lineEl.textContent = "(No textual diff)";
      body.appendChild(lineEl);
    } else {
      diffLines.forEach((line) => {
        const lineEl = document.createElement("div");
        if (line.startsWith("@@")) {
          lineEl.className = "diff-line diff-hunk";
        } else if (line.startsWith("+") && !line.startsWith("+++")) {
          lineEl.className = "diff-line diff-add";
        } else if (line.startsWith("-") && !line.startsWith("---")) {
          lineEl.className = "diff-line diff-del";
        } else {
          lineEl.className = "diff-line diff-ctx";
        }
        lineEl.textContent = line;
        body.appendChild(lineEl);
      });
    }
    card.appendChild(body);

    if (edit.status === "pending") {
      const footer = document.createElement("div");
      footer.className = "diff-card-footer";

      const rejectBtn = document.createElement("button");
      rejectBtn.type = "button";
      rejectBtn.className = "ghost-btn";
      rejectBtn.textContent = "Reject";

      const applyBtn = document.createElement("button");
      applyBtn.type = "button";
      applyBtn.className = "primary-btn";
      applyBtn.textContent = "Apply";

      applyBtn.addEventListener("click", async () => {
        applyBtn.disabled = true;
        rejectBtn.disabled = true;
        try {
          await apiJson("/api/code/apply", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ edit_id: edit.id }),
          });
          setBadgeState("applied");
          footer.hidden = true;
          await refreshCodeTree();
          if (state.codeActiveFile === edit.path) {
            await openCodeFile(edit.path);
          }
        } catch (err) {
          applyBtn.disabled = false;
          rejectBtn.disabled = false;
          showError("Apply failed: " + err.message);
        }
      });

      rejectBtn.addEventListener("click", async () => {
        applyBtn.disabled = true;
        rejectBtn.disabled = true;
        try {
          await apiJson("/api/code/reject", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ edit_id: edit.id }),
          });
          setBadgeState("rejected");
          footer.hidden = true;
        } catch (err) {
          applyBtn.disabled = false;
          rejectBtn.disabled = false;
          showError("Reject failed: " + err.message);
        }
      });

      footer.appendChild(rejectBtn);
      footer.appendChild(applyBtn);
      card.appendChild(footer);
    }

    return card;
  }

  function setStreaming(isStreaming) {
    state.streaming = isStreaming;
    dom.sendBtn.hidden = isStreaming;
    dom.sendBtn.disabled = isStreaming;
    dom.stopBtn.hidden = !isStreaming;
    dom.promptInput.disabled = isStreaming;
  }

  function switchTab(targetTab) {
    const validTabs = ["chat", "voice", "compare", "benchmark", "remote", "models", "settings"];
    const nextTab = validTabs.includes(targetTab) ? targetTab : "chat";
    state.tab = nextTab;
    closeAllPopovers();
    dom.chatTabView.hidden = nextTab !== "chat";
    dom.voiceTabView.hidden = nextTab !== "voice";
    dom.compareTabView.hidden = nextTab !== "compare";
    dom.benchmarkTabView.hidden = nextTab !== "benchmark";
    dom.remoteTabView.hidden = nextTab !== "remote";
    dom.modelsTabView.hidden = nextTab !== "models";
    dom.settingsTabView.hidden = nextTab !== "settings";
    dom.topTabs.forEach((btn) => {
      const active = btn.dataset.tab === nextTab;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", String(active));
      if (active) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    });
    if (nextTab === "models") {
      refreshHardware();
      refreshModels();
    } else if (nextTab === "settings") {
      refreshHardware();
      refreshSettings();
    } else if (nextTab === "voice") {
      refreshVoiceStatus();
    } else if (nextTab === "compare") {
      populateCompareTargets();
    } else if (nextTab === "benchmark") {
      refreshBenchmarkHistory();
    } else if (nextTab === "remote") {
      refreshRemoteStatus();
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
      // Ignore fallback errors.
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

  function buildThinkingAccordion(thinkingText, durationMs, isStreaming) {
    const clean = String(thinkingText || "").trim();
    if (!clean) {
      return null;
    }
    const details = document.createElement("details");
    details.className = "thinking-accordion";
    if (isStreaming) {
      details.open = true;
    }

    const summary = document.createElement("summary");
    const secs = Number(durationMs || 0) > 0 ? (Number(durationMs) / 1000).toFixed(1) : "0.0";
    summary.textContent = isStreaming
      ? "Thinking... " + secs + "s"
      : "Thought for " + secs + "s";
    details.appendChild(summary);

    const body = document.createElement("pre");
    body.className = "thinking-accordion-body";
    body.textContent = clean;
    details.appendChild(body);
    return details;
  }

  function updateThinkingAccordion(details, thinkingText, durationMs, isStreaming) {
    if (!details) {
      return;
    }
    const summary = details.querySelector("summary");
    const body = details.querySelector(".thinking-accordion-body");
    const secs = Number(durationMs || 0) > 0 ? (Number(durationMs) / 1000).toFixed(1) : "0.0";
    if (summary) {
      summary.textContent = isStreaming
        ? "Thinking... " + secs + "s"
        : "Thought for " + secs + "s";
    }
    if (body) {
      body.textContent = String(thinkingText || "").trim();
      body.scrollTop = body.scrollHeight;
    }
  }

  function buildTelemetryFooter(meta) {
    if (!meta) {
      return null;
    }
    const parts = [];
    if (typeof meta.tokens_per_sec === "number" && meta.tokens_per_sec > 0) {
      parts.push(meta.tokens_per_sec.toFixed(1) + " tok/s");
    }
    if (typeof meta.ttft_ms === "number" && meta.ttft_ms > 0) {
      parts.push((meta.ttft_ms / 1000).toFixed(1) + "s TTFT");
    }
    if (meta.compute_mode) {
      parts.push(String(meta.compute_mode));
    }
    if (!parts.length) {
      return null;
    }
    const footer = document.createElement("div");
    footer.className = "reply-telemetry";
    footer.textContent = parts.join(" · ");
    return footer;
  }

  function buildAdaptiveChip(decision) {
    if (!decision || typeof decision !== "object") {
      return null;
    }
    const rec = decision.recommended_switch;
    const reason = String(decision.reason || "").trim();
    if (!rec && (!reason || !reason.startsWith("Auto:"))) {
      return null;
    }
    const chip = document.createElement("div");
    chip.className = "adaptive-chip";

    const label = document.createElement("span");
    const parts = [];
    if (reason) {
      parts.push(reason);
    }
    if (rec && rec.name) {
      parts.push("Better fit: " + rec.name);
    }
    label.textContent = parts.join(" · ");
    chip.appendChild(label);

    if (rec && rec.id) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "micro-btn";
      btn.textContent = "Switch";
      btn.addEventListener("click", async () => {
        btn.disabled = true;
        btn.textContent = "Switching...";
        try {
          if (rec.kind === "cloud" && rec.provider) {
            await apiJson("/api/settings", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ preferred_provider: rec.provider }),
            });
            btn.textContent = "Switched";
          } else {
            await activateLocalModel(rec.id);
            btn.textContent = "Switched";
          }
        } catch (err) {
          btn.disabled = false;
          btn.textContent = "Switch";
          showError("Could not switch model: " + err.message);
        }
      });
      chip.appendChild(btn);
    }
    return chip;
  }

  function buildToolStepCard(step) {
    if (!step || typeof step !== "object") {
      return null;
    }
    const details = document.createElement("details");
    details.className = "tool-step-card";
    const summary = document.createElement("summary");
    const statusLabel = step.ok ? "ok" : "error";
    const dur = typeof step.duration_ms === "number" ? step.duration_ms.toFixed(1) + " ms" : "0 ms";
    summary.textContent =
      "Step " + String(step.step || 1) + ": " + String(step.tool || "tool") + " · " + dur + " · " + statusLabel;
    details.appendChild(summary);
    if (step.preview) {
      const pre = document.createElement("pre");
      pre.className = "tool-step-preview";
      pre.textContent = String(step.preview);
      details.appendChild(pre);
    }
    return details;
  }

  function buildToolApprovalCard(pending) {
    if (!pending || !pending.approval_id) {
      return null;
    }
    const card = document.createElement("div");
    card.className = "tool-approval-card";

    const title = document.createElement("div");
    title.className = "mono";
    title.textContent = "Approval required: " + String(pending.tool || "mutating tool");
    card.appendChild(title);

    const argsPre = document.createElement("pre");
    argsPre.className = "tool-step-preview";
    argsPre.textContent = JSON.stringify(pending.arguments || {}, null, 2);
    card.appendChild(argsPre);

    const actions = document.createElement("div");
    actions.className = "inline-actions";
    const approveBtn = document.createElement("button");
    approveBtn.type = "button";
    approveBtn.className = "primary-btn";
    approveBtn.textContent = "Approve";

    const rejectBtn = document.createElement("button");
    rejectBtn.type = "button";
    rejectBtn.className = "stop-btn";
    rejectBtn.textContent = "Reject";

    const statusSpan = document.createElement("span");
    statusSpan.className = "mono muted-note";

    const resolveDecision = async (approved) => {
      approveBtn.disabled = true;
      rejectBtn.disabled = true;
      statusSpan.textContent = approved ? "Executing..." : "Rejecting...";
      try {
        const res = await apiJson("/api/agent/tool-approve", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ approval_id: pending.approval_id, approved }),
        });
        statusSpan.textContent = res.approved
          ? "Executed (" + String(res.status || "ok") + ")"
          : "Rejected";
        if (res.step) {
          const stepNode = buildToolStepCard(res.step);
          if (stepNode) {
            card.appendChild(stepNode);
          }
        }
      } catch (err) {
        statusSpan.textContent = "Failed: " + err.message;
      }
    };

    approveBtn.addEventListener("click", () => resolveDecision(true));
    rejectBtn.addEventListener("click", () => resolveDecision(false));
    actions.appendChild(approveBtn);
    actions.appendChild(rejectBtn);
    actions.appendChild(statusSpan);
    card.appendChild(actions);
    return card;
  }

  function buildTraceBlock(meta) {
    if (!meta) {
      return null;
    }
    const route = Array.isArray(meta.route) ? meta.route : [];
    const provider = meta.provider || "";
    const latency = typeof meta.latency_ms === "number" ? meta.latency_ms : null;
    if (!route.length && !provider && latency === null) {
      return null;
    }

    const details = document.createElement("details");
    details.className = "trace-details";

    const summary = document.createElement("summary");
    const parts = [];
    if (provider) {
      parts.push(provider);
    }
    if (latency !== null) {
      parts.push(latency + " ms");
    }
    summary.textContent = "Trace: " + parts.join(" · ");
    details.appendChild(summary);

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
    if (role === "assistant" && state.thinkingMode !== "off" && meta && meta.thinking) {
      const thinkAcc = buildThinkingAccordion(meta.thinking, meta.thinking_duration_ms);
      if (thinkAcc) {
        article.appendChild(thinkAcc);
      }
    }
    article.appendChild(body);

    const traceBlock = role === "assistant" ? buildTraceBlock(meta) : null;
    if (traceBlock) {
      article.appendChild(traceBlock);
    }
    const telemetryFooter = role === "assistant" ? buildTelemetryFooter(meta) : null;
    if (telemetryFooter) {
      article.appendChild(telemetryFooter);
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
      note.textContent = query ? "No matching chats." : "No saved chats yet.";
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
      titleBtn.className = "conv-title-wrap";

      const titleText = document.createElement("span");
      titleText.className = "conv-title-text";
      titleText.textContent = conv.title || "Untitled";
      titleBtn.appendChild(titleText);

      const rel = formatRelativeTime(conv.updated_at) || formatRelativeTime(conv.created_at);
      if (rel) {
        const timeEl = document.createElement("span");
        timeEl.className = "conv-time mono";
        timeEl.textContent = rel;
        titleBtn.appendChild(timeEl);
      }

      titleBtn.addEventListener("click", () => {
        switchTab("chat");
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

  function setDocsDrawerOpen(open) {
    state.docsOpen = Boolean(open);
    if (state.docsOpen && state.inspectorOpen) {
      setInspectorOpen(false, false);
    }
    if (dom.docsDrawer) {
      dom.docsDrawer.classList.toggle("is-collapsed", !state.docsOpen);
      dom.docsDrawer.setAttribute("aria-hidden", String(!state.docsOpen));
    }
    if (dom.docsToggleBtn) {
      dom.docsToggleBtn.classList.toggle("is-active", state.docsOpen);
      dom.docsToggleBtn.setAttribute("aria-expanded", String(state.docsOpen));
    }
  }

  function formatFileSize(bytes) {
    const size = Number(bytes || 0);
    if (size >= 1024 * 1024) {
      return (size / (1024 * 1024)).toFixed(1) + " MB";
    }
    if (size >= 1024) {
      return (size / 1024).toFixed(1) + " KB";
    }
    return size + " B";
  }

  function renderDocsDrawer() {
    const enabledCount = state.attachedDocs.filter((doc) => doc.enabled).length;
    if (dom.docsBadgeCount) {
      dom.docsBadgeCount.textContent = String(enabledCount);
    }
    if (dom.docsToggleBtn && !state.docsOpen) {
      dom.docsToggleBtn.classList.toggle("is-active", enabledCount > 0);
    }
    if (dom.clearDocsBtn) {
      dom.clearDocsBtn.hidden = state.attachedDocs.length === 0;
    }
    if (!dom.docsList) {
      return;
    }
    clearChildren(dom.docsList);
    if (!state.attachedDocs.length) {
      const note = document.createElement("div");
      note.className = "muted-note";
      note.textContent = "Drop text, markdown, code, or JSON files above to ground replies.";
      dom.docsList.appendChild(note);
      return;
    }
    state.attachedDocs.forEach((doc) => {
      const item = document.createElement("div");
      item.className = "docs-item";
      item.setAttribute("role", "listitem");

      const head = document.createElement("div");
      head.className = "docs-item-head";

      const toggleLabel = document.createElement("label");
      toggleLabel.className = "docs-item-toggle";

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = Boolean(doc.enabled);
      checkbox.setAttribute("aria-label", "Use " + doc.name + " in chat");
      checkbox.addEventListener("change", () => {
        doc.enabled = checkbox.checked;
        renderDocsDrawer();
      });

      const nameEl = document.createElement("span");
      nameEl.className = "docs-item-name mono";
      nameEl.textContent = doc.name;
      nameEl.title = doc.name;

      toggleLabel.appendChild(checkbox);
      toggleLabel.appendChild(nameEl);

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "conv-action-btn danger";
      removeBtn.textContent = "Remove";
      removeBtn.addEventListener("click", () => {
        state.attachedDocs = state.attachedDocs.filter((entry) => entry.id !== doc.id);
        if (dom.docsStatusNote && !state.attachedDocs.length) {
          dom.docsStatusNote.textContent = "No documents attached.";
        }
        renderDocsDrawer();
      });

      head.appendChild(toggleLabel);
      head.appendChild(removeBtn);
      item.appendChild(head);

      const meta = document.createElement("div");
      meta.className = "docs-item-meta mono";
      const truncatedNote = doc.truncated ? " (truncated)" : "";
      meta.textContent =
        formatFileSize(doc.size) + " · " + doc.text.length + " chars" + truncatedNote;
      item.appendChild(meta);

      dom.docsList.appendChild(item);
    });
  }

  async function ingestDocFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) {
      return;
    }
    const maxCharsPerFile = 200000;
    const unsupportedExt = new Set([".pdf"]);
    const messages = [];
    let addedCount = 0;

    for (const file of files) {
      const lowerName = String(file.name || "").toLowerCase();
      const dotIdx = lowerName.lastIndexOf(".");
      const ext = dotIdx >= 0 ? lowerName.slice(dotIdx) : "";
      if (unsupportedExt.has(ext)) {
        messages.push(
          file.name + ": binary PDF parsing requires a backend parser; use .txt, .md, .py, or .json."
        );
        continue;
      }
      try {
        const raw = await file.text();
        if (!raw.trim()) {
          messages.push(file.name + ": file is empty.");
          continue;
        }
        if (raw.includes("\u0000")) {
          messages.push(file.name + ": binary file skipped.");
          continue;
        }
        const truncated = raw.length > maxCharsPerFile;
        const text = truncated ? raw.slice(0, maxCharsPerFile) : raw;
        const existingIdx = state.attachedDocs.findIndex(
          (entry) => entry.name === file.name && entry.size === file.size
        );
        const record = {
          id: String(Date.now()) + "-" + Math.random().toString(36).slice(2, 8),
          name: file.name,
          size: Number(file.size || text.length),
          text,
          truncated,
          enabled: true,
        };
        if (existingIdx >= 0) {
          state.attachedDocs[existingIdx] = record;
        } else {
          state.attachedDocs.push(record);
        }
        addedCount += 1;
      } catch (err) {
        messages.push(file.name + ": could not read file (" + err.message + ").");
      }
    }

    if (dom.docsStatusNote) {
      if (messages.length) {
        dom.docsStatusNote.textContent = messages.join(" ");
      } else if (addedCount > 0) {
        dom.docsStatusNote.textContent =
          "Attached " + addedCount + (addedCount === 1 ? " file." : " files.");
      }
    }
    renderDocsDrawer();
  }

  function buildDocsContextBlock(query) {
    const active = state.attachedDocs.filter((doc) => doc.enabled && doc.text);
    if (!active.length) {
      return "";
    }
    const maxTotalChars = 6000;
    const perDocBudget = Math.max(800, Math.floor(maxTotalChars / active.length));
    const terms = String(query || "")
      .toLowerCase()
      .split(/[^a-z0-9_]+/)
      .filter((token) => token.length >= 3);

    const sections = [];
    for (const doc of active) {
      let excerpt = doc.text;
      if (excerpt.length > perDocBudget && terms.length) {
        const chunks = excerpt.split(/\n{2,}/);
        const scored = chunks.map((chunk, idx) => {
          const lower = chunk.toLowerCase();
          let score = 0;
          for (const term of terms) {
            if (lower.includes(term)) {
              score += 1;
            }
          }
          return { chunk, idx, score };
        });
        scored.sort((a, b) => b.score - a.score || a.idx - b.idx);
        const picked = [];
        let used = 0;
        for (const item of scored) {
          if (used + item.chunk.length > perDocBudget && picked.length > 0) {
            break;
          }
          picked.push(item);
          used += item.chunk.length + 2;
        }
        picked.sort((a, b) => a.idx - b.idx);
        excerpt = picked.map((item) => item.chunk).join("\n\n");
      }
      if (excerpt.length > perDocBudget) {
        excerpt = excerpt.slice(0, perDocBudget);
      }
      sections.push("--- Document: " + doc.name + " ---\n" + excerpt);
    }

    return "[Attached Documents]\n" + sections.join("\n\n") + "\n[End Attached Documents]\n\n";
  }

  function setInspectorOpen(open, persist) {
    state.inspectorOpen = Boolean(open);
    if (state.inspectorOpen && state.docsOpen) {
      setDocsDrawerOpen(false);
    }
    if (dom.inspectorDrawer) {
      dom.inspectorDrawer.classList.toggle("is-collapsed", !state.inspectorOpen);
      dom.inspectorDrawer.setAttribute("aria-hidden", String(!state.inspectorOpen));
    }
    if (dom.toggleInspectorBtn) {
      dom.toggleInspectorBtn.classList.toggle("is-active", state.inspectorOpen);
      dom.toggleInspectorBtn.setAttribute("aria-expanded", String(state.inspectorOpen));
    }
    if (persist) {
      try {
        window.localStorage.setItem("helxai_inspector_open", state.inspectorOpen ? "1" : "0");
      } catch (_err) {
        // Ignore storage errors.
      }
    }
  }

  function renderInspector(status) {
    if (!dom.inspectorDrawer) {
      return;
    }
    const info = status || state.lastStatus || {};
    const activeModel = (state.modelsData && state.modelsData.active_model) || info.model || "HELX-ready";
    dom.inspActiveModel.textContent = String(activeModel);
    const isOnline = Boolean(info && info.status !== "offline");
    dom.inspProviderDot.className = state.streaming
      ? "dot dot-ok dot-streaming"
      : isOnline
        ? "dot dot-ok"
        : "dot dot-err";
    dom.inspProviderState.textContent = state.streaming ? "Streaming" : isOnline ? "Ready" : "Offline";

    clearChildren(dom.inspProviderList);
    const providers = Array.isArray(info.available_providers) ? info.available_providers : [];
    if (providers.length === 0) {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "Local runtime active";
      dom.inspProviderList.appendChild(note);
    } else {
      providers.slice(0, 6).forEach((entry) => {
        const name = Array.isArray(entry) ? entry[0] : (entry && entry.name) || String(entry);
        const ok = Array.isArray(entry) ? Boolean(entry[1]) : Boolean(entry && entry.available);
        const row = document.createElement("div");
        row.className = "kv-row";
        const left = document.createElement("span");
        left.className = "inspector-status-inline";
        const dot = document.createElement("span");
        dot.className = ok ? "dot dot-ok" : "dot dot-muted";
        const lbl = document.createElement("span");
        lbl.className = "kv-key";
        lbl.textContent = String(name);
        left.appendChild(dot);
        left.appendChild(lbl);
        const right = document.createElement("span");
        right.className = "mono muted-note";
        right.textContent = ok ? "ready" : "offline";
        row.appendChild(left);
        row.appendChild(right);
        dom.inspProviderList.appendChild(row);
      });
    }

    const trace = info.last_trace || {};
    dom.inspLastRoute.textContent = String(trace.route || info.last_route || "master_orchestrator");
    const latency = trace.latency_ms !== undefined ? trace.latency_ms : info.latency_ms || 0;
    dom.inspLastLatency.textContent = Math.round(Number(latency || 0)) + " ms";
    dom.inspLastTokens.textContent = String(state.totalTokens || 0);

    dom.inspMemoryMode.textContent = state.privateMode ? "Private" : (state.mode || "normal").toUpperCase();
    dom.inspMemoryPersistence.textContent = state.privateMode ? "Ephemeral" : "Saved";
    const profile = info.profile || {};
    dom.inspMemoryProfile.textContent = String(profile.user_name || "User");
  }

  async function refreshStatus() {
    try {
      const status = await apiJson("/api/status");
      state.lastStatus = status;
      dom.composerModelDot.className = state.streaming ? "dot dot-ok dot-streaming" : "dot dot-ok";
      const label = status.model || "HELX-ready";
      if (!state.modelsData || !state.modelsData.active_model) {
        dom.composerModelText.textContent = label;
        dom.emptyModelName.textContent = label;
      }
      state.totalTokens = Number(status.tokens || 0);
      updateContextAndSamplingLabels();
      renderInspector(status);
    } catch (_err) {
      dom.composerModelDot.className = "dot dot-err";
      dom.composerModelText.textContent = "Offline";
      dom.emptyModelName.textContent = "Offline";
      renderInspector({ status: "offline", model: "Offline" });
    }
  }

  async function refreshVoiceStatus() {
    try {
      const voice = await apiJson("/api/voice/status");
      state.voiceSupported = Boolean(voice && voice.voice_output);
      dom.voiceToggleBtn.hidden = !state.voiceSupported;
      const summary =
        "Input: " +
        (voice.voice_input ? "ready" : "unavailable") +
        " · Output: " +
        (voice.voice_output ? "ready" : "unavailable");
      dom.settingsVoiceReadout.textContent = summary;
      dom.voiceEngineStatus.textContent = summary;
    } catch (_err) {
      state.voiceSupported = false;
      dom.voiceToggleBtn.hidden = true;
      dom.settingsVoiceReadout.textContent = "Voice engine unavailable.";
      dom.voiceEngineStatus.textContent = "Voice engine unavailable.";
    }
  }

  function toFiniteNumber(value, fallback) {
    const num = Number(value);
    return value !== null && value !== undefined && value !== "" && Number.isFinite(num)
      ? num
      : fallback;
  }

  function renderHardwareUi(hw) {
    if (!hw || typeof hw !== "object") {
      return;
    }
    state.hardwareData = hw;
    const cpu = hw.cpu && typeof hw.cpu === "object" ? hw.cpu : {};
    const ram = hw.ram && typeof hw.ram === "object" ? hw.ram : {};
    const gpu = hw.gpu && typeof hw.gpu === "object" ? hw.gpu : {};
    const storage = hw.storage && typeof hw.storage === "object" ? hw.storage : {};

    const gpuVram = toFiniteNumber(gpu.vram_gb, 0);
    const gpuAvailable = Boolean(gpu.available) || gpuVram > 0;
    const ramTotal = toFiniteNumber(ram.total_gb, 0);
    const ramAvail = toFiniteNumber(ram.available_gb, 0);

    let storageFree = toFiniteNumber(storage.free_gb, null);
    if (storageFree === null) {
      const freeBytes = toFiniteNumber(storage.free_bytes, 0);
      storageFree = freeBytes > 0 ? Math.round((freeBytes / 1024 ** 3) * 10) / 10 : 0;
    }

    let storageTotal = toFiniteNumber(storage.total_gb, null);
    if (storageTotal === null) {
      const totalBytes = toFiniteNumber(storage.total_bytes, 0);
      storageTotal = totalBytes > 0 ? Math.round((totalBytes / 1024 ** 3) * 10) / 10 : 0;
    }

    let fitBudget = toFiniteNumber(hw.fit_budget_gb, null);
    if (fitBudget === null || (fitBudget <= 0 && (gpuVram >= 4 || ramTotal > 0))) {
      if (gpuVram >= 4) {
        fitBudget = Math.round(gpuVram * 0.85 * 10) / 10;
      } else if (ramTotal > 0) {
        fitBudget = Math.round(ramTotal * 0.65 * 10) / 10;
      } else {
        fitBudget = 0;
      }
    }

    const gpuLabel = gpuAvailable
      ? gpuVram + " GB GPU (" + (gpu.name || "GPU") + ")"
      : "CPU only";
    const badgeText =
      gpuLabel + " · " + ramTotal + " GB RAM · " + storageFree + " GB Free";
    dom.modelsHardwareBadge.textContent = badgeText;
    dom.fitsPcFilterBtn.textContent =
      fitBudget > 0 ? "Fits my PC (<=" + fitBudget + " GB)" : "Fits my PC";
    dom.settingsHardwareReadout.textContent =
      "CPU: " +
      (cpu.name || "Unknown") +
      " (" +
      (cpu.logical_cores || 1) +
      " threads)\nGPU: " +
      gpuLabel +
      "\nRAM: " +
      ramAvail +
      " / " +
      ramTotal +
      " GB available\nStorage: " +
      storageFree +
      " / " +
      storageTotal +
      " GB free\nModel fit budget: " +
      fitBudget +
      " GB";

    if (gpuAvailable && gpuVram > 0) {
      const rt = state.modelsData && state.modelsData.runtime;
      const activeId = state.modelsData && state.modelsData.active_model;
      const models = (state.modelsData && Array.isArray(state.modelsData.models))
        ? state.modelsData.models
        : [];
      const activeModel = models.find((m) => m.id === activeId);
      const activeSize = activeModel ? toFiniteNumber(activeModel.size_gb, 0) : 0;
      const vramUsed =
        rt && rt.running && activeSize > 0
          ? Math.min(gpuVram, Math.round(activeSize * 10) / 10)
          : 0;
      const vramPct = Math.min(100, Math.round((vramUsed / gpuVram) * 100));
      dom.vramGaugeText.textContent = vramUsed + " / " + gpuVram + " GB";
      dom.vramGaugeBar.style.width = vramPct + "%";
    } else {
      dom.vramGaugeText.textContent = "CPU only";
      dom.vramGaugeBar.style.width = "0%";
    }

    const ramUsed = Math.max(0, Number((ramTotal - ramAvail).toFixed(1)));
    const ramPct = ramTotal > 0 ? Math.min(100, Math.round((ramUsed / ramTotal) * 100)) : 0;
    dom.ramGaugeText.textContent = ramUsed + " / " + ramTotal + " GB";
    dom.ramGaugeBar.style.width = ramPct + "%";
  }

  async function refreshHardware() {
    try {
      const hw = await apiJson("/api/hardware");
      renderHardwareUi(hw);
    } catch (_err) {
      if (!state.hardwareData) {
        dom.modelsHardwareBadge.textContent = "Hardware detection unavailable.";
        dom.fitsPcFilterBtn.textContent = "Fits my PC";
      }
    }
  }

  function applySettingsToUi(settings) {
    if (!settings) {
      return;
    }
    state.temperature = Number(settings.temperature ?? 0.1);
    state.contextLimit = Number(settings.context_limit ?? 8192);
    state.thinkingEnabled = Boolean(settings.thinking_enabled ?? true);
    const savedThinkMode = String(settings.thinking_mode || "auto").toLowerCase();
    state.thinkingMode = state.thinkingEnabled ? savedThinkMode : "off";
    if (savedThinkMode !== "off") {
      state.lastActiveThinkingMode = savedThinkMode;
    }
    state.voiceEnabled = Boolean(settings.voice_enabled ?? false);

    if (settings.accent_theme === "light" || settings.accent_theme === "dark") {
      applyTheme(settings.accent_theme);
    }
    document.body.classList.toggle("compact-mode", Boolean(settings.compact_mode));

    const thinkOn = state.thinkingMode !== "off";
    dom.thinkToggleBtn.setAttribute("aria-pressed", String(thinkOn));
    dom.thinkToggleBtn.classList.toggle("is-active", thinkOn);
    if (dom.thinkLevelSelect) {
      dom.thinkLevelSelect.value = state.lastActiveThinkingMode || "auto";
      dom.thinkLevelSelect.disabled = !thinkOn;
    }
    dom.voiceToggleBtn.setAttribute("aria-pressed", String(state.voiceEnabled));
    dom.voiceLabel.textContent = state.voiceEnabled ? "Mic on" : "Mic";
    dom.voiceTabEnableToggle.checked = state.voiceEnabled;
    updateContextAndSamplingLabels();

    dom.setCompactMode.checked = Boolean(settings.compact_mode);
    dom.setTemperature.value = String(state.temperature);
    dom.setTopK.value = String(settings.top_k ?? 50);
    dom.setRepeatPenalty.value = String(settings.repeat_penalty ?? 1.1);
    dom.setContextLimit.value = String(state.contextLimit);
    if (dom.setGpuMode) {
      dom.setGpuMode.value = settings.gpu_mode || "auto";
    }
    if (dom.setCpuThreads) {
      dom.setCpuThreads.value = String(settings.cpu_threads ?? 0);
    }
    if (dom.setCtxSize) {
      dom.setCtxSize.value = String(settings.ctx_size ?? 0);
    }
    if (dom.setIdleUnloadMinutes) {
      dom.setIdleUnloadMinutes.value = String(settings.idle_unload_minutes ?? 10);
    }
    dom.setDefaultPrivate.checked = Boolean(settings.default_private);
    dom.setPreferredBackend.value = settings.preferred_backend || "auto";
    dom.setLocalLlmUrl.value = settings.local_llm_base_url || "";
    dom.setOllamaUrl.value = settings.ollama_base_url || "";
    dom.setSearchProvider.value = settings.search_provider || "auto";
    dom.setThinkingEnabled.checked = state.thinkingEnabled;
    if (dom.setAdaptiveModelSwitch) {
      dom.setAdaptiveModelSwitch.value = s.adaptive_model_switch ? "on" : "off";
    }
    dom.setVoiceEnabled.checked = state.voiceEnabled;
  }

  function renderCloudApiKeys(providers) {
    if (!dom.settingsApiKeysList) {
      return;
    }
    clearChildren(dom.settingsApiKeysList);
    const hosted = (providers || []).filter((item) => item && item.kind === "hosted");
    if (hosted.length === 0) {
      const empty = document.createElement("span");
      empty.className = "muted-note";
      empty.textContent = "No hosted providers available.";
      dom.settingsApiKeysList.appendChild(empty);
      return;
    }

    hosted.forEach((item) => {
      const row = document.createElement("div");
      row.className = "provider-key-row";
      row.dataset.provider = item.provider;

      const head = document.createElement("div");
      head.className = "provider-key-head";

      const titleWrap = document.createElement("div");
      titleWrap.className = "provider-key-title";
      const nameEl = document.createElement("span");
      nameEl.textContent = item.name || item.provider;
      const modelEl = document.createElement("span");
      modelEl.className = "mono muted-note";
      modelEl.textContent = item.model || "";
      titleWrap.appendChild(nameEl);
      if (item.model) {
        titleWrap.appendChild(modelEl);
      }

      const badge = document.createElement("span");
      badge.className = item.configured ? "meta-pill provider-badge-ok" : "meta-pill";
      badge.textContent = item.configured
        ? "Configured" + (item.masked ? " · " + item.masked : "")
        : "Not set";

      head.appendChild(titleWrap);
      head.appendChild(badge);
      row.appendChild(head);

      const controls = document.createElement("div");
      controls.className = "provider-key-controls";

      const keyInput = document.createElement("input");
      keyInput.type = "password";
      keyInput.className = "provider-key-input";
      keyInput.placeholder = item.configured ? "Replace saved API key..." : "Enter API key...";
      keyInput.autocomplete = "off";
      keyInput.setAttribute("aria-label", (item.name || item.provider) + " API key");
      controls.appendChild(keyInput);

      let baseUrlInput = null;
      let modelInput = null;
      let accountIdInput = null;

      if (item.provider === "opencode") {
        const extra = document.createElement("div");
        extra.className = "provider-key-extra";

        baseUrlInput = document.createElement("input");
        baseUrlInput.type = "text";
        baseUrlInput.placeholder = item.base_url || "Custom OpenAI-compatible Base URL";
        baseUrlInput.value = item.base_url || "";
        baseUrlInput.setAttribute("aria-label", "Custom Base URL");

        modelInput = document.createElement("input");
        modelInput.type = "text";
        modelInput.placeholder = item.model || "Custom Model ID";
        modelInput.value = item.model || "";
        modelInput.setAttribute("aria-label", "Custom Model ID");

        extra.appendChild(baseUrlInput);
        extra.appendChild(modelInput);
        row.appendChild(extra);
      } else if (item.requires_account_id) {
        accountIdInput = document.createElement("input");
        accountIdInput.type = "text";
        accountIdInput.placeholder = item.account_id_configured
          ? "Cloudflare Account ID (configured)"
          : "Cloudflare Account ID";
        accountIdInput.setAttribute("aria-label", "Cloudflare Account ID");
        row.appendChild(accountIdInput);
      }

      const rowNote = document.createElement("span");
      rowNote.className = "mono provider-row-note";

      const saveBtn = document.createElement("button");
      saveBtn.type = "button";
      saveBtn.className = "primary-btn";
      saveBtn.textContent = "Save";
      saveBtn.addEventListener("click", async () => {
        const apiKey = keyInput.value.trim();
        if (!apiKey) {
          rowNote.textContent = "Enter an API key first.";
          return;
        }
        saveBtn.disabled = true;
        rowNote.textContent = "Saving...";
        try {
          const body = { provider: item.provider, api_key: apiKey };
          if (baseUrlInput && baseUrlInput.value.trim()) {
            body.base_url = baseUrlInput.value.trim();
          }
          if (modelInput && modelInput.value.trim()) {
            body.model = modelInput.value.trim();
          }
          if (accountIdInput && accountIdInput.value.trim()) {
            body.account_id = accountIdInput.value.trim();
          }
          await apiJson("/api/settings/api-keys", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          });
          keyInput.value = "";
          if (dom.apiKeysStatusNote) {
            dom.apiKeysStatusNote.textContent = "Saved " + (item.name || item.provider);
          }
          await Promise.allSettled([refreshProviders(), refreshModels()]);
        } catch (err) {
          rowNote.textContent = "Save failed: " + err.message;
        } finally {
          saveBtn.disabled = false;
        }
      });

      const testBtn = document.createElement("button");
      testBtn.type = "button";
      testBtn.className = "ghost-btn";
      testBtn.textContent = "Test";
      testBtn.addEventListener("click", async () => {
        testBtn.disabled = true;
        rowNote.textContent = "Testing connection...";
        try {
          const resp = await fetch("/api/providers/" + encodeURIComponent(item.provider) + "/test", {
            method: "POST",
          });
          const data = await resp.json().catch(() => ({}));
          if (resp.ok && data.ok) {
            rowNote.textContent =
              "Connected (" +
              Math.round(Number(data.latency_ms || 0)) +
              " ms) · " +
              (data.model || "default");
          } else {
            rowNote.textContent = data.error || "Connection test failed.";
          }
        } catch (err) {
          rowNote.textContent = "Test failed: " + err.message;
        } finally {
          testBtn.disabled = false;
        }
      });

      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "ghost-btn";
      clearBtn.textContent = "Clear";
      clearBtn.disabled = !item.configured;
      clearBtn.addEventListener("click", async () => {
        clearBtn.disabled = true;
        rowNote.textContent = "Clearing...";
        try {
          await apiJson("/api/settings/api-keys/" + encodeURIComponent(item.provider), {
            method: "DELETE",
          });
          if (dom.apiKeysStatusNote) {
            dom.apiKeysStatusNote.textContent = "Cleared " + (item.name || item.provider);
          }
          await Promise.allSettled([refreshProviders(), refreshModels()]);
        } catch (err) {
          rowNote.textContent = "Clear failed: " + err.message;
        } finally {
          clearBtn.disabled = false;
        }
      });

      controls.appendChild(saveBtn);
      controls.appendChild(testBtn);
      controls.appendChild(clearBtn);
      row.appendChild(controls);
      row.appendChild(rowNote);
      dom.settingsApiKeysList.appendChild(row);
    });
  }

  async function refreshProviders() {
    try {
      const payload = await apiJson("/api/providers");
      state.providersList = Array.isArray(payload.providers) ? payload.providers : [];
      renderCloudApiKeys(state.providersList);
    } catch (_err) {
      if (state.settingsData && state.settingsData.api_keys) {
        const fallback = Object.keys(state.settingsData.api_keys).map((key) => ({
          provider: key,
          name: key.toUpperCase(),
          kind: "hosted",
          configured: Boolean(state.settingsData.api_keys[key].configured),
          masked: state.settingsData.api_keys[key].masked || "",
          model: state.settingsData.api_keys[key].model || "",
          base_url: state.settingsData.api_keys[key].base_url || "",
        }));
        renderCloudApiKeys(fallback);
      }
    }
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
      await refreshProviders();
    } catch (err) {
      dom.settingsStatusNote.textContent = "Load failed: " + err.message;
    }
  }

  async function saveSettingsPayload(updates, silent) {
    if (!silent) {
      dom.settingsStatusNote.textContent = "Saving...";
    }
    try {
      const payload = await apiJson("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      state.settingsData = payload;
      applySettingsToUi(payload.settings);
      if (!silent) {
        dom.settingsStatusNote.textContent = "Saved";
        window.setTimeout(() => {
          if (dom.settingsStatusNote.textContent === "Saved") {
            dom.settingsStatusNote.textContent = "";
          }
        }, 2000);
      }
    } catch (err) {
      if (!silent) {
        dom.settingsStatusNote.textContent = "Save failed: " + err.message;
      }
    }
  }

  async function saveSettingsFromForm() {
    await saveSettingsPayload(
      {
        accent_theme: dom.setThemeSelect.value,
        compact_mode: dom.setCompactMode.checked,
        temperature: Number(dom.setTemperature.value),
        top_k: parseInt(dom.setTopK.value, 10),
        repeat_penalty: Number(dom.setRepeatPenalty.value),
        context_limit: parseInt(dom.setContextLimit.value, 10),
        gpu_mode: dom.setGpuMode ? dom.setGpuMode.value : "auto",
        cpu_threads: dom.setCpuThreads ? parseInt(dom.setCpuThreads.value, 10) || 0 : 0,
        ctx_size: dom.setCtxSize ? parseInt(dom.setCtxSize.value, 10) || 0 : 0,
        idle_unload_minutes: dom.setIdleUnloadMinutes
          ? parseInt(dom.setIdleUnloadMinutes.value, 10) || 0
          : 10,
        default_private: dom.setDefaultPrivate.checked,
        preferred_backend: dom.setPreferredBackend.value,
        local_llm_base_url: dom.setLocalLlmUrl.value.trim(),
        ollama_base_url: dom.setOllamaUrl.value.trim(),
        search_provider: dom.setSearchProvider.value,
        thinking_enabled: dom.setThinkingEnabled.checked,
        adaptive_model_switch: dom.setAdaptiveModelSwitch
          ? dom.setAdaptiveModelSwitch.value === "on"
          : false,
        thinking_mode: dom.setThinkingEnabled.checked
          ? state.lastActiveThinkingMode || "auto"
          : "off",
        voice_enabled: dom.setVoiceEnabled.checked,
      },
      false
    );
  }

  async function exportConversationsJson() {
    try {
      const data = await apiJson("/api/conversations?include_messages=1");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const blobUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = blobUrl;
      anchor.download = "helxai-conversations-backup.json";
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      URL.revokeObjectURL(blobUrl);
      if (dom.backupStatusNote) {
        const count = Array.isArray(data.conversations) ? data.conversations.length : 0;
        dom.backupStatusNote.textContent =
          "Exported " + count + (count === 1 ? " conversation." : " conversations.");
      }
    } catch (err) {
      showError("Export failed: " + err.message);
    }
  }

  async function importBackupFile(file) {
    if (!file) {
      return;
    }
    let parsed = null;
    try {
      const text = await file.text();
      parsed = JSON.parse(text);
    } catch (err) {
      const msg = "Invalid JSON backup file: " + err.message;
      if (dom.backupStatusNote) {
        dom.backupStatusNote.textContent = msg;
      }
      showToast(msg, true);
      return;
    }
    if (!parsed || typeof parsed !== "object" || !Array.isArray(parsed.conversations)) {
      const msg = "Backup JSON must contain a 'conversations' array.";
      if (dom.backupStatusNote) {
        dom.backupStatusNote.textContent = msg;
      }
      showToast(msg, true);
      return;
    }
    try {
      const result = await apiJson("/api/conversations/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ conversations: parsed.conversations }),
      });
      await loadConversations();
      const imported = Number(result.imported || 0);
      const skipped = Number(result.skipped || 0);
      const summary =
        "Imported " +
        imported +
        (imported === 1 ? " conversation" : " conversations") +
        (skipped > 0 ? ", skipped " + skipped + " existing" : "") +
        ".";
      if (dom.backupStatusNote) {
        dom.backupStatusNote.textContent = summary;
      }
      showToast(summary, false);
    } catch (err) {
      const msg = "Import failed: " + err.message;
      if (dom.backupStatusNote) {
        dom.backupStatusNote.textContent = msg;
      }
      showToast(msg, true);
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
    dom.sidebarPrivateBadge.hidden = !state.privateMode;
    state.activeConversationId = null;
    resetCanvas();
    renderConversations();
  }

  async function createNewChat() {
    hideError();
    switchTab("chat");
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

  async function sendCodeMessage(text) {
    if (!state.codeWorkspaceRoot) {
      showError("Select a workspace folder before messaging the Coding Agent.");
      dom.codeFolderBar.hidden = false;
      dom.codeFolderInput.focus();
      return;
    }

    appendMessage("user", text);
    const assistantNode = appendMessage("assistant", "Analyzing workspace...");
    state.abortController = new AbortController();
    setStreaming(true);

    try {
      const result = await apiJson("/api/code/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: state.abortController.signal,
        body: JSON.stringify({
          message: text,
          permission_mode: state.codePermissionMode,
          small_model: state.codeSmallModel,
          active_file: state.codeActiveFile,
        }),
      });

      renderSafeMarkdown(assistantNode.body, result.response || "");
      const edits = Array.isArray(result.edits) ? result.edits : [];
      edits.forEach((edit) => {
        assistantNode.article.appendChild(buildDiffCard(edit));
      });
      const blocked = Array.isArray(result.blocked_edits) ? result.blocked_edits : [];
      if (blocked.length) {
        const warn = document.createElement("div");
        warn.className = "muted-note mono";
        warn.style.marginTop = "8px";
        warn.textContent = "Blocked out-of-workspace edit(s): " + blocked.map((b) => b.path).join(", ");
        assistantNode.article.appendChild(warn);
      }
      if (state.codePermissionMode === "auto" && edits.length) {
        await refreshCodeTree();
        if (state.codeActiveFile) {
          await openCodeFile(state.codeActiveFile);
        }
      }
    } catch (err) {
      const message = (err && err.message) || "Coding agent request failed.";
      showError(message);
      renderSafeMarkdown(assistantNode.body, "Error: " + message);
    } finally {
      state.abortController = null;
      setStreaming(false);
      dom.promptInput.focus();
      scrollToBottom();
    }
  }

  async function sendMessage(rawText) {
    const text = String(rawText || "").trim();
    if (!text || state.streaming) {
      return;
    }

    hideError();
    closeSlashMenu();
    dom.promptInput.value = "";
    resizeTextarea();

    if (text.trim().toLowerCase() === "/clear") {
      await createNewChat();
      return;
    }

    if (state.sidebarMode === "code") {
      await sendCodeMessage(expandSlashPrompt(text));
      return;
    }

    appendMessage("user", text);
    const assistantNode = appendMessage("assistant", "Thinking...");
    const docsContext = buildDocsContextBlock(text);
    const expandedText = expandSlashPrompt(text);
    const outgoingMessage = docsContext ? docsContext + "User message:\n" + expandedText : expandedText;
    let accumulated = "";
    let thinkingAccumulated = "";
    let thinkingNode = null;
    let thinkingStartedAt = null;
    let thinkingDurationMs = 0;
    let thinkingFinalized = false;
    let donePayload = null;
    const streamStartedAt = performance.now();
    let firstTokenAt = null;
    const liveTelemetryNode = document.createElement("div");
    liveTelemetryNode.className = "reply-telemetry is-streaming";
    liveTelemetryNode.textContent = "Waiting for first token...";
    assistantNode.article.appendChild(liveTelemetryNode);

    const updateLiveTelemetry = () => {
      const combined = (accumulated + " " + thinkingAccumulated).trim();
      const approxTokens = combined
        ? Math.max(combined.split(/\s+/).length, Math.floor(combined.length / 4))
        : 0;
      const elapsedSec = Math.max((performance.now() - streamStartedAt) / 1000, 0.05);
      const parts = [];
      if (approxTokens > 0) {
        parts.push((approxTokens / elapsedSec).toFixed(1) + " tok/s");
      }
      if (firstTokenAt !== null) {
        parts.push(((firstTokenAt - streamStartedAt) / 1000).toFixed(1) + "s TTFT");
      }
      parts.push("Streaming...");
      liveTelemetryNode.textContent = parts.join(" · ");
      if (thinkingNode && !thinkingFinalized && thinkingStartedAt !== null) {
        const liveThinkMs = performance.now() - thinkingStartedAt;
        updateThinkingAccordion(thinkingNode, thinkingAccumulated, liveThinkMs, true);
      }
    };
    const liveTelemetryTimer = setInterval(updateLiveTelemetry, 250);

    const effectiveMode = state.persona === "Planner" ? "planner" : state.mode;
    const effectiveThinkingMode =
      state.thinkingMode === "off"
        ? "off"
        : (dom.thinkLevelSelect && dom.thinkLevelSelect.value) || state.thinkingMode || "auto";

    state.abortController = new AbortController();
    setStreaming(true);

    try {
      const response = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: state.abortController.signal,
        body: JSON.stringify({
          message: outgoingMessage,
          conversation_id: state.privateMode ? null : state.activeConversationId,
          private_chat: state.privateMode,
          web_search: effectiveMode === "online",
          mode: effectiveMode,
          thinking_mode: effectiveThinkingMode,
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
            if (eventName === "thinking") {
              const isObj = payload && typeof payload === "object";
              const thinkText = isObj ? String(payload.text || "") : String(payload || "");
              const isIncremental = Boolean(isObj && payload.incremental);
              const thinkMs = isObj ? Number(payload.duration_ms || 0) : 0;
              if (thinkText && effectiveThinkingMode !== "off") {
                if (firstTokenAt === null) {
                  firstTokenAt = performance.now();
                }
                if (thinkingStartedAt === null) {
                  thinkingStartedAt = performance.now();
                }
                thinkingAccumulated = isIncremental
                  ? thinkingAccumulated + thinkText
                  : thinkText;
                thinkingDurationMs = thinkMs || performance.now() - thinkingStartedAt;
                if (!thinkingNode) {
                  thinkingNode = buildThinkingAccordion(
                    thinkingAccumulated,
                    thinkingDurationMs,
                    isIncremental
                  );
                  if (thinkingNode) {
                    assistantNode.article.insertBefore(thinkingNode, assistantNode.body);
                  }
                } else {
                  updateThinkingAccordion(
                    thinkingNode,
                    thinkingAccumulated,
                    thinkingDurationMs,
                    isIncremental
                  );
                }
                updateLiveTelemetry();
              }
              scrollToBottom();
            } else if (eventName === "chunk") {
              const piece = typeof payload === "string" ? payload : String(payload || "");
              if (piece) {
                if (firstTokenAt === null) {
                  firstTokenAt = performance.now();
                }
                if (thinkingNode && !thinkingFinalized) {
                  thinkingFinalized = true;
                  const finalThinkMs =
                    thinkingDurationMs ||
                    (thinkingStartedAt !== null ? performance.now() - thinkingStartedAt : 0);
                  updateThinkingAccordion(thinkingNode, thinkingAccumulated, finalThinkMs, false);
                }
                accumulated += piece;
                renderSafeMarkdown(assistantNode.body, accumulated);
                updateLiveTelemetry();
              }
              scrollToBottom();
            } else if (eventName === "tool_step") {
              const stepNode = buildToolStepCard(payload);
              if (stepNode) {
                assistantNode.article.insertBefore(stepNode, assistantNode.body);
              }
              scrollToBottom();
            } else if (eventName === "tool_approval_required") {
              const approvalNode = buildToolApprovalCard(payload);
              if (approvalNode) {
                assistantNode.article.appendChild(approvalNode);
              }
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

      if (liveTelemetryNode.parentNode) {
        liveTelemetryNode.parentNode.removeChild(liveTelemetryNode);
      }

      if (donePayload) {
        const finalResponse = donePayload.response || accumulated;
        const finalThinking = donePayload.thinking || thinkingAccumulated;
        const finalThinkMs = Number(
          donePayload.thinking_duration_ms ||
            thinkingDurationMs ||
            (thinkingStartedAt !== null ? performance.now() - thinkingStartedAt : 0)
        );
        if (effectiveThinkingMode !== "off" && finalThinking) {
          if (!thinkingNode) {
            const fallbackAcc = buildThinkingAccordion(finalThinking, finalThinkMs, false);
            if (fallbackAcc) {
              assistantNode.article.insertBefore(fallbackAcc, assistantNode.body);
              thinkingNode = fallbackAcc;
            }
          } else {
            updateThinkingAccordion(thinkingNode, finalThinking, finalThinkMs, false);
          }
        }
        renderSafeMarkdown(assistantNode.body, finalResponse);
        const trace = buildTraceBlock({
          provider: donePayload.provider,
          latency_ms: donePayload.latency_ms,
          route: donePayload.route,
        });
        if (trace) {
          assistantNode.article.appendChild(trace);
        }
        const telemetryFooter = buildTelemetryFooter({
          tokens_per_sec: donePayload.tokens_per_sec,
          ttft_ms: donePayload.ttft_ms,
          compute_mode: donePayload.compute_mode,
        });
        if (telemetryFooter) {
          assistantNode.article.appendChild(telemetryFooter);
        }
        const adaptiveChip = buildAdaptiveChip(donePayload.adaptive_decision);
        if (adaptiveChip) {
          assistantNode.article.appendChild(adaptiveChip);
        }

        if (typeof donePayload.tokens_used === "number") {
          state.totalTokens += donePayload.tokens_used;
          updateContextAndSamplingLabels();
        }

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
      if (liveTelemetryNode.parentNode) {
        liveTelemetryNode.parentNode.removeChild(liveTelemetryNode);
      }
      if (err && err.name === "AbortError") {
        if (thinkingNode && !thinkingFinalized) {
          updateThinkingAccordion(thinkingNode, thinkingAccumulated, thinkingDurationMs, false);
        }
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
      clearInterval(liveTelemetryTimer);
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
    return num >= 1024 ? Math.round(num / 1024) + "K" : String(num);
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
      closeAllPopovers();
    } catch (err) {
      showError("Could not activate model: " + err.message);
    }
  }

  let runtimeInstallPoller = null;

  function renderRuntimeInstallStatus(status, binaryFound) {
    const st = status || {};
    const installState = String(st.state || "idle");
    const active = installState === "checking" || installState === "downloading" || installState === "extracting";
    const found = Boolean(binaryFound || st.binary_found || installState === "installed");
    const pct = Math.max(0, Math.min(100, Number(st.progress || 0)));
    const showControls = !found || active || installState === "error";

    let statusText = "Local runtime (llama-server) is not installed.";
    if (active) {
      statusText = (st.message || "Installing llama-server...") + (pct > 0 ? " " + pct.toFixed(0) + "%" : "");
    } else if (installState === "installed") {
      statusText = st.message || "llama-server installed.";
    } else if (installState === "cancelled") {
      statusText = "Runtime installation cancelled.";
    } else if (installState === "error") {
      statusText = "Install failed: " + (st.error || "Unknown error");
    }

    if (dom.modelsRuntimeNotice) {
      dom.modelsRuntimeNotice.hidden = !showControls;
    }
    if (dom.modelsRuntimeInstallLabel) {
      dom.modelsRuntimeInstallLabel.textContent = statusText;
    }
    if (dom.modelsInstallRuntimeBtn) {
      dom.modelsInstallRuntimeBtn.hidden = active || found;
      dom.modelsInstallRuntimeBtn.disabled = active;
    }
    if (dom.modelsCancelRuntimeBtn) {
      dom.modelsCancelRuntimeBtn.hidden = !active;
    }
    if (dom.modelsRuntimeProgressTrack) {
      dom.modelsRuntimeProgressTrack.hidden = !active;
    }
    if (dom.modelsRuntimeProgressBar) {
      dom.modelsRuntimeProgressBar.style.width = pct + "%";
    }

    if (dom.settingsRuntimeInstallWrap) {
      dom.settingsRuntimeInstallWrap.hidden = !showControls;
    }
    if (dom.settingsRuntimeInstallLabel) {
      dom.settingsRuntimeInstallLabel.textContent = active || installState === "error" || installState === "cancelled" ? statusText : "";
    }
    if (dom.settingsInstallRuntimeBtn) {
      dom.settingsInstallRuntimeBtn.hidden = active || found;
      dom.settingsInstallRuntimeBtn.disabled = active;
    }
    if (dom.settingsCancelRuntimeBtn) {
      dom.settingsCancelRuntimeBtn.hidden = !active;
    }
    if (dom.settingsRuntimeProgressTrack) {
      dom.settingsRuntimeProgressTrack.hidden = !active;
    }
    if (dom.settingsRuntimeProgressBar) {
      dom.settingsRuntimeProgressBar.style.width = pct + "%";
    }
  }

  function stopRuntimeInstallPoller() {
    if (runtimeInstallPoller !== null) {
      clearInterval(runtimeInstallPoller);
      runtimeInstallPoller = null;
    }
  }

  function startRuntimeInstallPoller() {
    if (runtimeInstallPoller !== null) {
      return;
    }
    runtimeInstallPoller = setInterval(async () => {
      try {
        const st = await apiJson("/api/runtime/install/status");
        renderRuntimeInstallStatus(st, st.binary_found);
        const active =
          st.state === "checking" || st.state === "downloading" || st.state === "extracting";
        if (!active) {
          stopRuntimeInstallPoller();
          if (st.state === "installed") {
            await refreshRuntimeStatus();
            await refreshModels();
          }
        }
      } catch (_err) {
        stopRuntimeInstallPoller();
      }
    }, 700);
  }

  async function startRuntimeInstall() {
    hideError();
    try {
      const st = await apiJson("/api/runtime/install", { method: "POST" });
      renderRuntimeInstallStatus(st, false);
      startRuntimeInstallPoller();
    } catch (err) {
      showError("Could not start runtime install: " + err.message);
    }
  }

  async function cancelRuntimeInstall() {
    try {
      const st = await apiJson("/api/runtime/install/cancel", { method: "POST" });
      stopRuntimeInstallPoller();
      renderRuntimeInstallStatus(st, st.binary_found);
    } catch (err) {
      showError("Could not cancel runtime install: " + err.message);
    }
  }

  async function refreshRuntimeStatus() {
    try {
      const [rt, installStatus] = await Promise.all([
        apiJson("/api/runtime/status"),
        apiJson("/api/runtime/install/status").catch(() => null),
      ]);
      renderRuntimeInstallStatus(installStatus, rt.binary_found);
      if (
        installStatus &&
        (installStatus.state === "checking" ||
          installStatus.state === "downloading" ||
          installStatus.state === "extracting")
      ) {
        startRuntimeInstallPoller();
      }
      if (!dom.settingsRuntimeReadout) {
        return;
      }
      if (!rt.binary_found) {
        dom.settingsRuntimeReadout.textContent =
          "Local runtime: llama-server not installed. Click Install Local Runtime below.";
        return;
      }
      if (rt.running) {
        const flags = rt.flags || {};
        dom.settingsRuntimeReadout.textContent =
          "Local runtime: running (" +
          (rt.active_model_name || "model") +
          ") · GPU layers: " +
          String(flags.gpu_layers ?? 0) +
          " · Threads: " +
          String(flags.threads ?? 0) +
          " · Ctx: " +
          String(flags.ctx_size ?? 0) +
          " · Idle unload: " +
          String(rt.idle_unload_minutes ?? 10) +
          "m";
      } else {
        dom.settingsRuntimeReadout.textContent =
          "Local runtime: ready (idle) · llama-server detected · Idle unload: " +
          String(rt.idle_unload_minutes ?? 10) +
          "m";
      }
    } catch (_err) {
      if (dom.settingsRuntimeReadout) {
        dom.settingsRuntimeReadout.textContent = "Local runtime status unavailable.";
      }
    }
  }

  async function unloadLocalModel() {
    hideError();
    try {
      const updated = await apiJson("/api/models/unload", { method: "POST" });
      renderModelsUi(updated);
      closeAllPopovers();
      await Promise.allSettled([refreshStatus(), refreshRuntimeStatus()]);
    } catch (err) {
      showError("Could not unload model: " + err.message);
    }
  }

  function renderDownloadsPopover(dl, isDownloading, progressText) {
    clearChildren(dom.downloadsPopoverBody);
    dom.downloadsBadge.hidden = !isDownloading;

    if (!isDownloading) {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "No active downloads.";
      dom.downloadsPopoverBody.appendChild(note);
      return;
    }

    const label = document.createElement("div");
    label.className = "mono";
    label.style.fontSize = "11.5px";
    label.textContent = (dl.model_id || "Model") + " · " + progressText;
    dom.downloadsPopoverBody.appendChild(label);

    const track = document.createElement("div");
    track.className = "progress-track";
    const fill = document.createElement("div");
    fill.className = "progress-fill";
    fill.style.width = Math.min(100, Number(dl.percent || 0)) + "%";
    track.appendChild(fill);
    dom.downloadsPopoverBody.appendChild(track);

    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "stop-btn";
    cancelBtn.textContent = "Cancel";
    cancelBtn.addEventListener("click", cancelModelDownload);
    dom.downloadsPopoverBody.appendChild(cancelBtn);
  }

  function renderModelSwitcher(models, activeId) {
    clearChildren(dom.modelSwitcherList);
    const installed = models.filter((m) => m.installed);
    if (!installed.length) {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "No local models installed yet.";
      dom.modelSwitcherList.appendChild(note);
      return;
    }

    installed.forEach((m) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "popover-option" + (m.id === activeId ? " is-active" : "");
      btn.textContent = m.name + " (" + m.size_label + ")";
      btn.addEventListener("click", () => selectLocalModel(m.id));
      dom.modelSwitcherList.appendChild(btn);
    });
  }

  function matchesModelFilters(model) {
    if (state.modelsTab === "installed" && !model.installed) {
      return false;
    }
    if (state.categoryFilter !== "all") {
      const modelCategory = String(model.category || "mainstream").toLowerCase();
      if (modelCategory !== state.categoryFilter) {
        return false;
      }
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
    if (state.capFilter === "coding" && !caps.coding) {
      return false;
    }
    if (state.capFilter === "reasoning" && !caps.reasoning) {
      return false;
    }
    return true;
  }

  function sortModels(list) {
    const copy = list.slice();
    if (state.modelSort === "smallest") {
      copy.sort((a, b) => Number(a.size_gb || 0) - Number(b.size_gb || 0));
    } else if (state.modelSort === "largest") {
      copy.sort((a, b) => Number(b.size_gb || 0) - Number(a.size_gb || 0));
    } else {
      copy.sort((a, b) => Number(Boolean(b.recommended)) - Number(Boolean(a.recommended)));
    }
    return copy;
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
      tag.textContent = "Tools";
      tag.title = "Agent & tools";
      titleRow.appendChild(tag);
    }
    if (caps.vision) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "Vision";
      tag.title = "Vision";
      titleRow.appendChild(tag);
    }
    if (caps.coding) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "Code";
      tag.title = "Coding";
      titleRow.appendChild(tag);
    }
    if (caps.reasoning) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "Reason";
      tag.title = "Reasoning";
      titleRow.appendChild(tag);
    }
    if (caps.cpu_friendly) {
      const tag = document.createElement("span");
      tag.className = "cap-tag";
      tag.textContent = "CPU";
      tag.title = "No GPU required";
      titleRow.appendChild(tag);
    }
    if (String(model.category || "").toLowerCase() === "unfiltered") {
      const tag = document.createElement("span");
      tag.className = "cap-tag unfiltered-tag";
      tag.textContent = "Unfiltered";
      tag.title = "Community abliterated or uncensored open-weight model";
      titleRow.appendChild(tag);
    }

    const infoBtn = document.createElement("button");
    infoBtn.type = "button";
    infoBtn.className = "micro-btn";
    infoBtn.textContent = "i";
    infoBtn.title = "Model details";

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
    sizePill.textContent = model.size_gb ? Number(model.size_gb).toFixed(2) + " GB" : model.size_label;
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
      dlBtn.textContent = "Get";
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
      } else {
        const dlPill = document.createElement("span");
        dlPill.className = "meta-pill";
        dlPill.textContent = (item.downloads || 0) + " downloads";
        meta.appendChild(dlPill);
      }
      card.appendChild(meta);

      if (payload.source === "huggingface") {
        const filesBox = document.createElement("div");
        filesBox.style.display = "flex";
        filesBox.style.flexDirection = "column";
        filesBox.style.gap = "6px";
        card.appendChild(filesBox);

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
            clearChildren(filesBox);
            (resp.files || []).slice(0, 6).forEach((f) => {
              const row = document.createElement("div");
              row.className = "kv-row";
              const fname = document.createElement("span");
              fname.className = "mono muted-note";
              fname.textContent = f.filename;
              const dlBtn = document.createElement("button");
              dlBtn.type = "button";
              dlBtn.className = "primary-btn";
              dlBtn.textContent = "Get";
              dlBtn.addEventListener("click", () =>
                startModelDownload({ repo: item.repo, filename: f.filename })
              );
              row.appendChild(fname);
              row.appendChild(dlBtn);
              filesBox.appendChild(row);
            });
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
    if (data.hardware) {
      renderHardwareUi(data.hardware);
    } else if (state.hardwareData) {
      renderHardwareUi(state.hardwareData);
    }
    const models = Array.isArray(data.models) ? data.models : [];
    const dl = data.download || {};
    const isDownloading = dl.status === "downloading" || dl.status === "cancelling";
    const installedCount = models.filter((m) => m.installed).length;
    const recommended = models.find((m) => m.id === data.recommended_model) || models[0];
    const activeModelObj = models.find((m) => m.id === data.active_model);

    dom.tabInstalledBtn.textContent = "Installed (" + installedCount + ")";
    if (activeModelObj) {
      dom.composerModelText.textContent = activeModelObj.name;
      dom.emptyModelName.textContent = activeModelObj.name;
    } else if (data.active_model === null) {
      dom.composerModelText.textContent = "No local model";
      dom.emptyModelName.textContent = "No local model active";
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
      .join(" · ");

    renderDownloadsPopover(dl, isDownloading, progressText);
    renderModelSwitcher(models, data.active_model);

    const shouldShowSetup =
      !state.setupDismissed &&
      (isDownloading || (installedCount === 0 && !data.has_hosted_provider));
    dom.setupBanner.hidden = !shouldShowSetup;
    if (recommended) {
      dom.setupTitle.textContent = isDownloading
        ? "Downloading " + (dl.model_id || recommended.name)
        : "No local model installed";
      dom.setupDesc.textContent =
        "Recommended for this PC: " + recommended.name + " (" + recommended.size_label + ")";
      dom.setupDownloadBtn.textContent = "Get " + recommended.name;
      dom.setupDownloadBtn.dataset.modelId = recommended.id;
    }
    dom.setupDownloadBtn.hidden = isDownloading;
    dom.setupCancelBtn.hidden = !isDownloading;
    dom.setupProgressWrap.hidden = !isDownloading;
    dom.setupProgressBar.style.width = Math.min(100, Number(dl.percent || 0)) + "%";
    dom.setupProgressText.textContent = progressText;

    dom.modelsProgressWrap.hidden = !isDownloading;
    dom.modelsProgressLabel.textContent = "Downloading " + (dl.model_id || "") + " · " + progressText;
    dom.modelsProgressBar.style.width = Math.min(100, Number(dl.percent || 0)) + "%";

    if (state.searchSource !== "catalog" && state.remoteSearchResults) {
      renderRemoteSearchResults(state.remoteSearchResults);
    } else {
      clearChildren(dom.modelsGrid);
      const visible = sortModels(models.filter(matchesModelFilters));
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

  function setModelsTab(nextTab) {
    state.modelsTab = nextTab;
    state.searchSource = "catalog";
    dom.modelSearchSource.value = "catalog";
    state.remoteSearchResults = null;
    dom.tabGetNewBtn.classList.toggle("is-active", nextTab === "catalog");
    dom.tabInstalledBtn.classList.toggle("is-active", nextTab === "installed");
    dom.railChatModelsBtn.classList.toggle("is-active", nextTab === "catalog");
    dom.railInstalledBtn.classList.toggle("is-active", nextTab === "installed");
    renderModelsUi(state.modelsData);
  }

  dom.topTabs.forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab || "chat"));
  });

  dom.toggleSidebarBtn.addEventListener("click", () => {
    const collapsed = dom.chatTabView.classList.toggle("sidebar-collapsed");
    dom.newChatBtn.textContent = collapsed ? "+" : "+ New Chat";
  });

  dom.themeToggleBtn.addEventListener("click", () => {
    const next = state.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    saveSettingsPayload({ accent_theme: next }, true);
  });

  dom.downloadsBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const opening = dom.downloadsPopover.hidden;
    closeAllPopovers(dom.downloadsPopover);
    dom.downloadsPopover.hidden = !opening;
  });

  dom.personaBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const opening = dom.personaPopover.hidden;
    closeAllPopovers(dom.personaPopover);
    dom.personaPopover.hidden = !opening;
  });

  dom.samplingBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const opening = dom.samplingPopover.hidden;
    closeAllPopovers(dom.samplingPopover);
    dom.samplingPopover.hidden = !opening;
  });

  dom.modelSwitcherBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const opening = dom.modelSwitcherPopover.hidden;
    closeAllPopovers(dom.modelSwitcherPopover);
    dom.modelSwitcherPopover.hidden = !opening;
  });

  document.addEventListener("click", () => closeAllPopovers());
  [dom.downloadsPopover, dom.personaPopover, dom.samplingPopover, dom.modelSwitcherPopover].forEach(
    (pop) => {
      pop.addEventListener("click", (event) => event.stopPropagation());
    }
  );

  dom.personaOptions.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.persona = btn.dataset.persona || "Helpful";
      state.mode = btn.dataset.mode || "normal";
      dom.personaLabel.textContent = state.persona;
      dom.personaOptions.forEach((o) => o.classList.toggle("is-active", o === btn));
      closeAllPopovers();
    });
  });

  dom.popTempSlider.addEventListener("input", () => {
    dom.popTempVal.textContent = Number(dom.popTempSlider.value).toFixed(2);
  });

  dom.popResetSamplingBtn.addEventListener("click", () => {
    state.temperature = 0.1;
    state.topP = 0.95;
    state.maxTokens = 2048;
    dom.popTopP.value = "0.95";
    dom.popMaxTokens.value = "2048";
    updateContextAndSamplingLabels();
  });

  dom.popApplySamplingBtn.addEventListener("click", async () => {
    state.temperature = Number(dom.popTempSlider.value);
    state.topP = Number(dom.popTopP.value || 0.95);
    state.maxTokens = parseInt(dom.popMaxTokens.value || "2048", 10);
    updateContextAndSamplingLabels();
    await saveSettingsPayload({ temperature: state.temperature }, true);
    closeAllPopovers();
  });

  dom.unloadModelBtn.addEventListener("click", unloadLocalModel);
  dom.openModelsFromSwitcherBtn.addEventListener("click", () => switchTab("models"));

  dom.sidebarChatModeBtn.addEventListener("click", () => setSidebarMode("normal"));
  dom.sidebarAgentModeBtn.addEventListener("click", () => setSidebarMode("agent"));
  dom.sidebarCodeModeBtn.addEventListener("click", () => setSidebarMode("code"));
  dom.composerAgentBtn.addEventListener("click", () => setAgentMode(!state.agentActive));

  dom.codePermAskBtn.addEventListener("click", () => setCodePermissionMode("ask"));
  dom.codePermAutoBtn.addEventListener("click", () => setCodePermissionMode("auto"));
  dom.codeSmallModelBtn.addEventListener("click", () => {
    state.codeSmallModel = !state.codeSmallModel;
    dom.codeSmallModelBtn.setAttribute("aria-pressed", String(state.codeSmallModel));
    dom.codeSmallModelBtn.classList.toggle("is-active", state.codeSmallModel);
  });
  dom.codeSelectFolderBtn.addEventListener("click", selectCodeFolder);
  dom.codeFolderSubmitBtn.addEventListener("click", () => openCodeWorkspace(dom.codeFolderInput.value));
  dom.codeFolderCancelBtn.addEventListener("click", () => {
    dom.codeFolderBar.hidden = true;
  });
  dom.codeFolderInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      openCodeWorkspace(dom.codeFolderInput.value);
    }
  });
  dom.codeTreeRefreshBtn.addEventListener("click", refreshCodeTree);
  dom.codePreviewCloseBtn.addEventListener("click", () => {
    dom.codeFilePreview.hidden = true;
    state.codeActiveFile = null;
    renderCodeTree();
  });

  dom.newChatBtn.addEventListener("click", createNewChat);
  dom.dismissErrorBtn.addEventListener("click", hideError);
  dom.privateToggleBtn.addEventListener("click", () => setPrivateMode(!state.privateMode));
  dom.exportChatBtn.addEventListener("click", exportConversationsJson);
  dom.exportBackupBtn.addEventListener("click", exportConversationsJson);
  if (dom.importBackupBtn && dom.importBackupInput) {
    dom.importBackupBtn.addEventListener("click", () => {
      dom.importBackupInput.click();
    });
    dom.importBackupInput.addEventListener("change", () => {
      const file = dom.importBackupInput.files && dom.importBackupInput.files[0];
      importBackupFile(file);
      dom.importBackupInput.value = "";
    });
  }

  dom.conversationSearch.addEventListener("input", () => {
    state.filterQuery = dom.conversationSearch.value;
    renderConversations();
  });

  dom.voiceToggleBtn.addEventListener("click", () => {
    state.voiceEnabled = !state.voiceEnabled;
    dom.voiceToggleBtn.setAttribute("aria-pressed", String(state.voiceEnabled));
    dom.voiceLabel.textContent = state.voiceEnabled ? "Mic on" : "Mic";
    dom.voiceTabEnableToggle.checked = state.voiceEnabled;
  });

  dom.voiceTabEnableToggle.addEventListener("change", () => {
    state.voiceEnabled = dom.voiceTabEnableToggle.checked;
    dom.voiceToggleBtn.setAttribute("aria-pressed", String(state.voiceEnabled));
    dom.voiceLabel.textContent = state.voiceEnabled ? "Mic on" : "Mic";
    saveSettingsPayload({ voice_enabled: state.voiceEnabled }, true);
  });

  dom.voiceTestSpeakBtn.addEventListener("click", async () => {
    dom.voiceTestResult.textContent = "Speaking...";
    try {
      const resp = await apiJson("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: dom.voiceTestInput.value || "HelxAI ready.", blocking: false }),
      });
      dom.voiceTestResult.textContent = "TTS status: " + (resp.status || "ok");
    } catch (err) {
      dom.voiceTestResult.textContent = "TTS error: " + err.message;
    }
  });

  dom.sttTestBtn.addEventListener("click", async () => {
    dom.sttTestResult.textContent = "Testing...";
    try {
      const resp = await apiJson("/api/stt", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transcript: dom.sttTestInput.value || "hello helx" }),
      });
      dom.sttTestResult.textContent = "Transcript: " + (resp.text || resp.transcript || "ok");
    } catch (err) {
      dom.sttTestResult.textContent = "STT error: " + err.message;
    }
  });

  function syncThinkUi() {
    const thinkOn = state.thinkingMode !== "off";
    state.thinkingEnabled = thinkOn;
    if (dom.thinkToggleBtn) {
      dom.thinkToggleBtn.setAttribute("aria-pressed", String(thinkOn));
      dom.thinkToggleBtn.classList.toggle("is-active", thinkOn);
    }
    if (dom.thinkLevelSelect) {
      dom.thinkLevelSelect.disabled = !thinkOn;
      dom.thinkLevelSelect.value = state.lastActiveThinkingMode || "auto";
    }
  }

  dom.thinkToggleBtn.addEventListener("click", () => {
    if (state.thinkingMode === "off") {
      state.thinkingMode = state.lastActiveThinkingMode || "auto";
    } else {
      state.lastActiveThinkingMode = state.thinkingMode;
      state.thinkingMode = "off";
    }
    syncThinkUi();
  });

  if (dom.thinkLevelSelect) {
    dom.thinkLevelSelect.addEventListener("change", () => {
      const level = dom.thinkLevelSelect.value || "auto";
      state.lastActiveThinkingMode = level;
      state.thinkingMode = level;
      syncThinkUi();
    });
  }

  dom.promptInput.addEventListener("input", () => {
    resizeTextarea();
    updateSlashMenu();
  });
  dom.promptInput.addEventListener("keydown", (event) => {
    if (state.slashMenuOpen && state.slashFiltered.length) {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        state.slashIndex = (state.slashIndex + 1) % state.slashFiltered.length;
        renderSlashMenu();
        return;
      }
      if (event.key === "ArrowUp") {
        event.preventDefault();
        state.slashIndex =
          (state.slashIndex - 1 + state.slashFiltered.length) % state.slashFiltered.length;
        renderSlashMenu();
        return;
      }
      if (event.key === "Tab" || (event.key === "Enter" && !event.shiftKey)) {
        event.preventDefault();
        applySlashCommand(state.slashFiltered[state.slashIndex]);
        return;
      }
      if (event.key === "Escape") {
        event.preventDefault();
        closeSlashMenu();
        return;
      }
    }
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(dom.promptInput.value);
    }
  });
  dom.promptInput.addEventListener("blur", () => {
    window.setTimeout(() => closeSlashMenu(), 120);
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
  dom.setupManageBtn.addEventListener("click", () => switchTab("models"));
  dom.dismissSetupBtn.addEventListener("click", () => {
    state.setupDismissed = true;
    dom.setupBanner.hidden = true;
  });

  dom.tabGetNewBtn.addEventListener("click", () => setModelsTab("catalog"));
  dom.tabInstalledBtn.addEventListener("click", () => setModelsTab("installed"));
  dom.railChatModelsBtn.addEventListener("click", () => setModelsTab("catalog"));
  dom.railInstalledBtn.addEventListener("click", () => setModelsTab("installed"));

  dom.modelSortSelect.addEventListener("change", () => {
    state.modelSort = dom.modelSortSelect.value;
    renderModelsUi(state.modelsData);
  });

  dom.categoryFilterButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      state.categoryFilter = btn.dataset.category || "all";
      dom.categoryFilterButtons.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-selected", String(active));
      });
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

  async function importLocalGgufPath(rawPath) {
    const cleaned = String(rawPath || "").trim();
    if (!cleaned) {
      if (dom.importGgufStatusNote) {
        dom.importGgufStatusNote.textContent = "Select or paste a local .gguf file path first.";
      }
      return;
    }
    if (dom.importGgufStatusNote) {
      dom.importGgufStatusNote.textContent = "Importing local GGUF...";
    }
    try {
      const data = await apiJson("/api/models/import-local", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path: cleaned }),
      });
      state.modelsData = data;
      renderModelsUi(data);
      populateCompareTargets();
      if (dom.importLocalPathInput) {
        dom.importLocalPathInput.value = "";
      }
      if (dom.importGgufStatusNote) {
        const imported = data.imported_model || {};
        dom.importGgufStatusNote.textContent =
          "Imported " + (imported.name || cleaned) + " (referenced in place).";
      }
    } catch (err) {
      if (dom.importGgufStatusNote) {
        dom.importGgufStatusNote.textContent = "Import failed: " + err.message;
      }
    }
  }

  dom.importGgufToggleBtn.addEventListener("click", () => {
    dom.importGgufBar.hidden = !dom.importGgufBar.hidden;
  });
  dom.importGgufCloseBtn.addEventListener("click", () => {
    dom.importGgufBar.hidden = true;
  });
  if (dom.pickLocalGgufBtn) {
    dom.pickLocalGgufBtn.addEventListener("click", async () => {
      dom.pickLocalGgufBtn.disabled = true;
      if (dom.importGgufStatusNote) {
        dom.importGgufStatusNote.textContent = "Opening file picker...";
      }
      try {
        const picked = await apiJson("/api/models/pick-file", { method: "POST" });
        if (picked && !picked.cancelled && picked.path) {
          if (dom.importLocalPathInput) {
            dom.importLocalPathInput.value = picked.path;
          }
          await importLocalGgufPath(picked.path);
        } else if (dom.importGgufStatusNote) {
          dom.importGgufStatusNote.textContent = "File selection cancelled.";
        }
      } catch (err) {
        if (dom.importGgufStatusNote) {
          dom.importGgufStatusNote.textContent = "File picker failed: " + err.message;
        }
      } finally {
        dom.pickLocalGgufBtn.disabled = false;
      }
    });
  }
  if (dom.importLocalGgufBtn) {
    dom.importLocalGgufBtn.addEventListener("click", () => {
      importLocalGgufPath(dom.importLocalPathInput ? dom.importLocalPathInput.value : "");
    });
  }
  dom.importGgufSubmitBtn.addEventListener("click", () => {
    const repo = dom.importRepoInput.value.trim();
    const filename = dom.importFileInput.value.trim();
    if (!repo || !filename) {
      showError("Enter both a Hugging Face repo and a .gguf filename.");
      return;
    }
    dom.importGgufBar.hidden = true;
    startModelDownload({ repo, filename });
  });

  dom.settingsCatButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchSettingsTab(btn.dataset.settingsTab || "general"));
  });

  dom.saveSettingsBtn.addEventListener("click", saveSettingsFromForm);
  dom.resetSettingsBtn.addEventListener("click", () => {
    saveSettingsPayload(
      {
        accent_theme: "dark",
        compact_mode: false,
        temperature: 0.1,
        top_k: 50,
        repeat_penalty: 1.1,
        context_limit: 8192,
        default_private: false,
        preferred_backend: "auto",
        search_provider: "auto",
        thinking_enabled: true,
        voice_enabled: true,
      },
      false
    );
  });

  dom.redetectHwBtn.addEventListener("click", refreshHardware);
  if (dom.modelsInstallRuntimeBtn) {
    dom.modelsInstallRuntimeBtn.addEventListener("click", startRuntimeInstall);
  }
  if (dom.modelsCancelRuntimeBtn) {
    dom.modelsCancelRuntimeBtn.addEventListener("click", cancelRuntimeInstall);
  }
  if (dom.settingsInstallRuntimeBtn) {
    dom.settingsInstallRuntimeBtn.addEventListener("click", startRuntimeInstall);
  }
  if (dom.settingsCancelRuntimeBtn) {
    dom.settingsCancelRuntimeBtn.addEventListener("click", cancelRuntimeInstall);
  }

  dom.runHealthCheckBtn.addEventListener("click", async () => {
    dom.healthCheckResult.textContent = "Checking...";
    try {
      const health = await apiJson("/api/health");
      const status = await apiJson("/api/status");
      dom.healthCheckResult.textContent =
        "Health: " + (health.status || "ok") + " · Model: " + (status.model || "ready");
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
        "Server: " + (status.status || "ok") + " · " + ollamaState;
    } catch (err) {
      dom.backendTestResult.textContent = "Test failed: " + err.message;
    }
  });

  function populateCompareTargets() {
    const defaults = ["local", "ollama", "groq", "openrouter", "cloudflare"];
    const models = (state.modelsData && Array.isArray(state.modelsData.models)) ? state.modelsData.models : [];
    const options = [];
    models.filter((m) => m.installed).forEach((m) => {
      options.push({ value: m.id, label: m.name + " (local)" });
    });
    defaults.forEach((name) => {
      if (!options.some((o) => o.value === name)) {
        options.push({ value: name, label: name });
      }
    });
    [dom.compareTargetA, dom.compareTargetB].forEach((selectEl, idx) => {
      const prev = selectEl.value;
      clearChildren(selectEl);
      options.forEach((opt) => {
        const option = document.createElement("option");
        option.value = opt.value;
        option.textContent = opt.label;
        selectEl.appendChild(option);
      });
      if (prev && options.some((o) => o.value === prev)) {
        selectEl.value = prev;
      } else if (options[idx]) {
        selectEl.value = options[idx].value;
      }
    });
  }

  function renderCompareMetrics(container, item) {
    clearChildren(container);
    if (!item) {
      return;
    }
    const badges = [
      item.latency_ms + " ms",
      item.tokens + " tok",
      item.tokens_per_sec + " tok/s",
    ];
    badges.forEach((label) => {
      const pill = document.createElement("span");
      pill.className = "meta-pill";
      pill.textContent = label;
      container.appendChild(pill);
    });
  }

  async function runCompareArena(event) {
    event.preventDefault();
    const prompt = dom.comparePromptInput.value.trim();
    if (!prompt) {
      dom.compareStatusNote.textContent = "Enter a prompt first.";
      return;
    }
    const targets = [dom.compareTargetA.value || "local", dom.compareTargetB.value || "ollama"];
    dom.compareRunBtn.disabled = true;
    dom.compareStatusNote.textContent = "Running both targets concurrently...";
    renderSafeMarkdown(dom.compareOutputA, "Running...");
    renderSafeMarkdown(dom.compareOutputB, "Running...");
    clearChildren(dom.compareMetricsA);
    clearChildren(dom.compareMetricsB);
    try { 
      const data = await apiJson("/api/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, targets }),
      });
      const results = Array.isArray(data.results) ? data.results : [];
      const left = results[0];
      const right = results[1];
      renderCompareMetrics(dom.compareMetricsA, left);
      renderCompareMetrics(dom.compareMetricsB, right);
      renderSafeMarkdown(dom.compareOutputA, (left && (left.error ? "Error: " + left.error : left.response)) || "");
      renderSafeMarkdown(dom.compareOutputB, (right && (right.error ? "Error: " + right.error : right.response)) || "");
      dom.compareStatusNote.textContent = "Comparison complete.";
    } catch (err) {
      dom.compareStatusNote.textContent = "Compare failed: " + err.message;
      renderSafeMarkdown(dom.compareOutputA, "Error: " + err.message);
      renderSafeMarkdown(dom.compareOutputB, "Error: " + err.message);
    } finally {
      dom.compareRunBtn.disabled = false;
    }
  }

  function renderBenchmarkRun(run) {
    clearChildren(dom.benchKpiRow);
    clearChildren(dom.benchPromptsList);
    if (!run) {
      const note = document.createElement("span");
      note.className = "muted-note";
      note.textContent = "No benchmark runs recorded yet.";
      dom.benchPromptsList.appendChild(note);
      return;
    }
    const kpis = [
      { label: "Avg TTFT", value: run.avg_ttft_ms + " ms" },
      { label: "Avg Latency", value: run.avg_latency_ms + " ms" },
      { label: "Avg Speed", value: run.avg_tokens_per_sec + " tok/s" },
      { label: "RAM Free", value: run.ram_available_gb + " / " + run.ram_total_gb + " GB" },
    ];
    kpis.forEach((kpi) => {
      const card = document.createElement("div");
      card.className = "bench-kpi-card";
      const lbl = document.createElement("span");
      lbl.className = "bench-kpi-label";
      lbl.textContent = kpi.label;
      const val = document.createElement("span");
      val.className = "bench-kpi-value";
      val.textContent = kpi.value;
      card.appendChild(lbl);
      card.appendChild(val);
      dom.benchKpiRow.appendChild(card);
    });

    (run.prompts || []).forEach((item) => {
      const row = document.createElement("div");
      row.className = "kv-row";
      const name = document.createElement("span");
      name.className = "kv-key";
      name.textContent = item.label || item.id;
      const metrics = document.createElement("span");
      metrics.className = "mono";
      metrics.textContent =
        "TTFT " + item.ttft_ms + " ms · Total " + item.latency_ms + " ms · " + item.tokens_per_sec + " tok/s";
      row.appendChild(name);
      row.appendChild(metrics);
      dom.benchPromptsList.appendChild(row);
    });
  }

  function renderBenchmarkHistoryTable(history) {
    clearChildren(dom.benchHistoryBody);
    if (!history || !history.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "muted-note";
      td.textContent = "No saved benchmark runs yet.";
      tr.appendChild(td);
      dom.benchHistoryBody.appendChild(tr);
      return;
    }
    history.forEach((entry) => {
      const tr = document.createElement("tr");
      const cols = [
        String(entry.timestamp || "").slice(0, 19).replace("T", " "),
        entry.model || "local",
        entry.avg_ttft_ms + " ms",
        entry.avg_latency_ms + " ms",
        entry.avg_tokens_per_sec + " tok/s",
        entry.ram_available_gb + " GB RAM / " + (entry.vram_gb || 0) + " GB VRAM",
      ];
      cols.forEach((val, idx) => {
        const td = document.createElement("td");
        if (idx !== 1) {
          td.className = "mono";
        }
        td.textContent = val;
        tr.appendChild(td);
      });
      dom.benchHistoryBody.appendChild(tr);
    });
  }

  async function refreshBenchmarkHistory() {
    try {
      const data = await apiJson("/api/benchmark/history");
      const hw = data.hardware || {};
      const gpu = hw.gpu || {};
      const ram = hw.ram || {};
      dom.benchHardwareSummary.textContent =
        (gpu.available ? gpu.name + " (" + gpu.vram_gb + " GB VRAM)" : "CPU only") +
        " · " +
        (ram.total_gb || 0) +
        " GB RAM";
      const history = Array.isArray(data.history) ? data.history : [];
      renderBenchmarkRun(history[0] || null);
      renderBenchmarkHistoryTable(history);
    } catch (err) {
      dom.benchStatusText.textContent = "Load failed: " + err.message;
    }
  }

  async function runLocalBenchmark() {
    dom.benchRunBtn.disabled = true;
    dom.benchStatusText.textContent = "Running 3 deterministic prompts...";
    try {
      const data = await apiJson("/api/benchmark/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      renderBenchmarkRun(data.run || null);
      renderBenchmarkHistoryTable(data.history || []);
      dom.benchStatusText.textContent = "Completed";
    } catch (err) {
      dom.benchStatusText.textContent = "Benchmark failed: " + err.message;
    } finally {
      dom.benchRunBtn.disabled = false;
    }
  }

  function renderQrMatrixSvg(container, matrix) {
    clearChildren(container);
    if (!Array.isArray(matrix) || !matrix.length) {
      return;
    }
    const svgNs = "http" + "://www.w3.org/2000/svg";
    const quiet = 2;
    const size = matrix.length;
    const total = size + quiet * 2;
    const svg = document.createElementNS(svgNs, "svg");
    svg.setAttribute("viewBox", "0 0 " + total + " " + total);
    svg.setAttribute("width", "172");
    svg.setAttribute("height", "172");
    svg.setAttribute("shape-rendering", "crispEdges");

    const bg = document.createElementNS(svgNs, "rect");
    bg.setAttribute("width", String(total));
    bg.setAttribute("height", String(total));
    bg.setAttribute("fill", "#ffffff");
    svg.appendChild(bg);

    for (let r = 0; r < size; r += 1) {
      const row = matrix[r];
      for (let c = 0; c < row.length; c += 1) {
        if (row[c]) {
          const cell = document.createElementNS(svgNs, "rect");
          cell.setAttribute("x", String(c + quiet));
          cell.setAttribute("y", String(r + quiet));
          cell.setAttribute("width", "1");
          cell.setAttribute("height", "1");
          cell.setAttribute("fill", "#111827");
          svg.appendChild(cell);
        }
      }
    }
    container.appendChild(svg);
  }

  function renderRemoteStatus(status) {
    const active = Boolean(status && status.active);
    dom.remoteStatusBadge.textContent = active
      ? "ON (" + (status.lan_ip || "LAN") + ":" + (status.port || 0) + ")"
      : "OFF (127.0.0.1 only)";
    dom.remoteStartBtn.hidden = active;
    dom.remoteStopBtn.hidden = !active;
    dom.remoteActivePanel.hidden = !active;
    if (active) {
      dom.remoteUrlText.textContent = status.url || "";
      dom.remotePinText.textContent = status.pin || "------";
      renderQrMatrixSvg(dom.remoteQrBox, status.qr_matrix || []);
    } else {
      dom.remoteUrlText.textContent = "";
      dom.remotePinText.textContent = "";
      clearChildren(dom.remoteQrBox);
    }
  }

  async function refreshRemoteStatus() {
    try {
      const status = await apiJson("/api/remote/status");
      renderRemoteStatus(status);
    } catch (_err) {
      renderRemoteStatus({ active: false });
    }
  }

  dom.compareForm.addEventListener("submit", runCompareArena);
  dom.benchRunBtn.addEventListener("click", runLocalBenchmark);

  dom.remoteStartBtn.addEventListener("click", async () => {
    dom.remoteStartBtn.disabled = true;
    try {
      const status = await apiJson("/api/remote/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      renderRemoteStatus(status);
    } catch (err) {
      showError("Could not start remote access: " + err.message);
    } finally {
      dom.remoteStartBtn.disabled = false;
    }
  });

  dom.remoteStopBtn.addEventListener("click", async () => {
    dom.remoteStopBtn.disabled = true;
    try {
      const status = await apiJson("/api/remote/stop", { method: "POST" });
      renderRemoteStatus(status);
    } catch (err) {
      showError("Could not stop remote access: " + err.message);
    } finally {
      dom.remoteStopBtn.disabled = false;
    }
  });

  dom.remotePairBtn.addEventListener("click", async () => {
    const pin = dom.remotePairPinInput.value.trim();
    dom.remotePairResult.textContent = "Pairing...";
    try {
      await apiJson("/api/remote/pair", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin }),
      });
      dom.remotePairResult.textContent = "Paired successfully. Session cookie set.";
    } catch (err) {
      dom.remotePairResult.textContent = "Pairing failed: " + err.message;
    }
  });

  async function refreshAllState() {
    if (state.refreshing) {
      return;
    }
    state.refreshing = true;
    if (dom.refreshAppBtn) {
      dom.refreshAppBtn.classList.add("is-spinning");
    }
    const startedAt = Date.now();
    try {
      await Promise.allSettled([
        refreshStatus(),
        refreshModels().then(() => populateCompareTargets()),
        loadConversations(),
        refreshHardware(),
        refreshSettings(),
      ]);
    } finally {
      const elapsed = Date.now() - startedAt;
      const remaining = Math.max(0, 350 - elapsed);
      window.setTimeout(() => {
        if (dom.refreshAppBtn) {
          dom.refreshAppBtn.classList.remove("is-spinning");
        }
        state.refreshing = false;
      }, remaining);
    }
  }

  if (dom.refreshAppBtn) {
    dom.refreshAppBtn.addEventListener("click", () => {
      refreshAllState();
    });
  }
  if (dom.toggleInspectorBtn) {
    dom.toggleInspectorBtn.addEventListener("click", () => {
      setInspectorOpen(!state.inspectorOpen, true);
    });
  }
  if (dom.closeInspectorBtn) {
    dom.closeInspectorBtn.addEventListener("click", () => {
      setInspectorOpen(false, true);
    });
  }
  if (dom.docsToggleBtn) {
    dom.docsToggleBtn.addEventListener("click", () => {
      setDocsDrawerOpen(!state.docsOpen);
    });
  }
  if (dom.closeDocsDrawerBtn) {
    dom.closeDocsDrawerBtn.addEventListener("click", () => {
      setDocsDrawerOpen(false);
    });
  }
  if (dom.docsBrowseBtn && dom.docsFileInput) {
    dom.docsBrowseBtn.addEventListener("click", () => {
      dom.docsFileInput.click();
    });
    dom.docsFileInput.addEventListener("change", () => {
      ingestDocFiles(dom.docsFileInput.files);
      dom.docsFileInput.value = "";
    });
  }
  if (dom.docsDropZone) {
    dom.docsDropZone.addEventListener("dragover", (event) => {
      event.preventDefault();
      dom.docsDropZone.classList.add("is-dragover");
    });
    dom.docsDropZone.addEventListener("dragleave", () => {
      dom.docsDropZone.classList.remove("is-dragover");
    });
    dom.docsDropZone.addEventListener("drop", (event) => {
      event.preventDefault();
      dom.docsDropZone.classList.remove("is-dragover");
      if (event.dataTransfer && event.dataTransfer.files) {
        ingestDocFiles(event.dataTransfer.files);
      }
    });
  }
  if (dom.clearDocsBtn) {
    dom.clearDocsBtn.addEventListener("click", () => {
      state.attachedDocs = [];
      if (dom.docsStatusNote) {
        dom.docsStatusNote.textContent = "No documents attached.";
      }
      renderDocsDrawer();
    });
  }
  renderDocsDrawer();

  document.addEventListener("keydown", (event) => {
    const key = (event.key || "").toLowerCase();
    const mod = event.ctrlKey || event.metaKey;

    if (event.key === "F5" || (mod && key === "r")) {
      event.preventDefault();
      if (event.shiftKey) {
        window.location.reload();
      } else {
        refreshAllState();
      }
      return;
    }

    if (mod && key === "i") {
      event.preventDefault();
      setInspectorOpen(!state.inspectorOpen, true);
    }
  });

  try {
    const savedTheme = window.localStorage.getItem("helxai_theme");
    if (savedTheme === "light" || savedTheme === "dark") {
      applyTheme(savedTheme);
    }
    const savedInspector = window.localStorage.getItem("helxai_inspector_open");
    setInspectorOpen(savedInspector === "1", false);
  } catch (_err) {
    setInspectorOpen(false, false);
  }

  function renderMcpPopover() {
    if (!dom.mcpBadgeCount || !dom.mcpPopoverBody) {
      return;
    }
    const servers = Array.isArray(state.mcpServers) ? state.mcpServers : [];
    const totalTools = servers.reduce(
      (sum, srv) => sum + Number(srv.tool_count || (Array.isArray(srv.tools) ? srv.tools.length : 0)),
      0
    );
    dom.mcpBadgeCount.textContent = String(totalTools);
    clearChildren(dom.mcpPopoverBody);
    if (!servers.length) {
      const note = document.createElement("div");
      note.className = "muted-note";
      note.textContent = "No MCP servers configured.";
      dom.mcpPopoverBody.appendChild(note);
      return;
    }
    servers.forEach((srv) => {
      const row = document.createElement("div");
      row.className = "kv-row";
      const name = document.createElement("span");
      name.className = "kv-key";
      name.textContent = srv.name || srv.id;
      const meta = document.createElement("span");
      meta.className = "mono";
      const count = Number(srv.tool_count || (Array.isArray(srv.tools) ? srv.tools.length : 0));
      meta.textContent = count + " tools · " + (srv.status || "untested");
      row.appendChild(name);
      row.appendChild(meta);
      dom.mcpPopoverBody.appendChild(row);
    });
  }

  function renderMcpServersPanel() {
    if (!dom.mcpServersList) {
      return;
    }
    clearChildren(dom.mcpServersList);
    const servers = Array.isArray(state.mcpServers) ? state.mcpServers : [];
    if (!servers.length) {
      const empty = document.createElement("div");
      empty.className = "muted-note";
      empty.textContent = "No MCP servers added yet.";
      dom.mcpServersList.appendChild(empty);
      return;
    }
    servers.forEach((srv) => {
      const row = document.createElement("div");
      row.className = "mcp-server-row";

      const head = document.createElement("div");
      head.className = "mcp-server-head";

      const title = document.createElement("strong");
      title.textContent = srv.name || srv.id;
      head.appendChild(title);

      const badge = document.createElement("span");
      badge.className = "meta-pill";
      badge.textContent = (srv.transport || "stdio").toUpperCase() + " · " + (srv.approval_mode || "ask");
      head.appendChild(badge);

      const isEnabled = srv.enabled !== false;
      const status = document.createElement("span");
      status.className = "muted-note";
      status.textContent =
        (isEnabled ? srv.status || "untested" : "disabled") +
        " (" +
        Number(srv.tool_count || 0) +
        " tools)";
      head.appendChild(status);

      const actions = document.createElement("div");
      actions.className = "mcp-form-actions";

      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.className = "secondary-btn compact";
      toggleBtn.textContent = isEnabled ? "Disable" : "Enable";
      toggleBtn.addEventListener("click", async () => {
        toggleBtn.disabled = true;
        try {
          const payload = {
            id: srv.id,
            name: srv.name || srv.id,
            transport: srv.transport || "stdio",
            enabled: !isEnabled,
            approval_mode: srv.approval_mode || "ask",
          };
          if (payload.transport === "http") {
            payload.url = srv.url || "";
          } else {
            payload.command = srv.command || "";
            payload.args = Array.isArray(srv.args) ? srv.args : [];
            payload.env = srv.env && typeof srv.env === "object" ? srv.env : {};
          }
          await apiJson("/api/mcp/servers", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          if (dom.mcpStatusNote) {
            dom.mcpStatusNote.textContent =
              (srv.name || srv.id) + (isEnabled ? " disabled." : " enabled.");
          }
          await refreshMcpServers();
        } catch (err) {
          if (dom.mcpStatusNote) {
            dom.mcpStatusNote.textContent = "Update failed: " + err.message;
          }
        } finally {
          toggleBtn.disabled = false;
        }
      });
      actions.appendChild(toggleBtn);

      const testBtn = document.createElement("button");
      testBtn.type = "button";
      testBtn.className = "secondary-btn compact";
      testBtn.textContent = "Test";
      testBtn.addEventListener("click", async () => {
        testBtn.disabled = true;
        if (dom.mcpStatusNote) {
          dom.mcpStatusNote.textContent = "Testing " + (srv.name || srv.id) + "...";
        }
        try {
          const resp = await apiJson("/api/mcp/servers/" + encodeURIComponent(srv.id) + "/test", {
            method: "POST",
          });
          if (dom.mcpStatusNote) {
            dom.mcpStatusNote.textContent =
              (srv.name || srv.id) + ": " + (resp.ok ? resp.tool_count + " tools found" : resp.error || "failed");
          }
          await refreshMcpServers();
        } catch (err) {
          if (dom.mcpStatusNote) {
            dom.mcpStatusNote.textContent = "Test failed: " + err.message;
          }
        } finally {
          testBtn.disabled = false;
        }
      });

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "secondary-btn compact danger-outline";
      removeBtn.textContent = "Remove";
      removeBtn.addEventListener("click", async () => {
        removeBtn.disabled = true;
        try {
          await apiJson("/api/mcp/servers/" + encodeURIComponent(srv.id), { method: "DELETE" });
          if (dom.mcpStatusNote) {
            dom.mcpStatusNote.textContent = "Removed " + (srv.name || srv.id) + ".";
          }
          await refreshMcpServers();
        } catch (err) {
          if (dom.mcpStatusNote) {
            dom.mcpStatusNote.textContent = "Remove failed: " + err.message;
          }
        } finally {
          removeBtn.disabled = false;
        }
      });

      actions.appendChild(testBtn);
      actions.appendChild(removeBtn);
      head.appendChild(actions);
      row.appendChild(head);

      const tools = Array.isArray(srv.tools) ? srv.tools : [];
      if (tools.length) {
        const list = document.createElement("div");
        list.className = "mcp-tools-list";
        tools.forEach((tool) => {
          const pill = document.createElement("span");
          pill.className = "meta-pill";
          pill.textContent = tool.name || String(tool);
          if (tool.description) {
            pill.title = tool.description;
          }
          list.appendChild(pill);
        });
        row.appendChild(list);
      }

      dom.mcpServersList.appendChild(row);
    });
  }

  async function refreshMcpServers() {
    try {
      const data = await apiJson("/api/mcp/servers");
      state.mcpServers = Array.isArray(data.servers) ? data.servers : [];
    } catch (_err) {
      state.mcpServers = [];
    }
    renderMcpPopover();
    renderMcpServersPanel();
  }

  function syncMcpTransportFields() {
    const isHttp = dom.mcpServerTransport && dom.mcpServerTransport.value === "http";
    if (dom.mcpCmdField) {
      dom.mcpCmdField.hidden = Boolean(isHttp);
    }
    if (dom.mcpArgsField) {
      dom.mcpArgsField.hidden = Boolean(isHttp);
    }
    if (dom.mcpUrlField) {
      dom.mcpUrlField.hidden = !isHttp;
    }
  }

  if (dom.mcpBadgeBtn && dom.mcpPopover) {
    dom.mcpBadgeBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      const willOpen = dom.mcpPopover.hidden;
      closeAllPopovers();
      dom.mcpPopover.hidden = !willOpen;
      if (willOpen) {
        refreshMcpServers();
      }
    });
  }

  if (dom.openMcpSettingsBtn) {
    dom.openMcpSettingsBtn.addEventListener("click", () => {
      closeAllPopovers();
      switchTab("settings");
      if (typeof switchSettingsSection === "function") {
        switchSettingsSection("agent");
      }
    });
  }

  if (dom.mcpServerTransport) {
    dom.mcpServerTransport.addEventListener("change", syncMcpTransportFields);
    syncMcpTransportFields();
  }

  if (dom.mcpAddForm) {
    dom.mcpAddForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const transport = (dom.mcpServerTransport && dom.mcpServerTransport.value) || "stdio";
      const payload = {
        name: dom.mcpServerName ? dom.mcpServerName.value.trim() : "",
        transport,
        approval_mode: dom.mcpServerApproval ? dom.mcpServerApproval.value : "ask",
      };
      if (transport === "stdio") {
        payload.command = dom.mcpServerCommand ? dom.mcpServerCommand.value.trim() : "";
        const rawArgs = dom.mcpServerArgs ? dom.mcpServerArgs.value.trim() : "";
        payload.args = rawArgs ? rawArgs.split(/\s+/) : [];
      } else {
        payload.url = dom.mcpServerUrl ? dom.mcpServerUrl.value.trim() : "";
      }
      if (dom.mcpStatusNote) {
        dom.mcpStatusNote.textContent = "Saving MCP server...";
      }
      try {
        await apiJson("/api/mcp/servers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        dom.mcpAddForm.reset();
        syncMcpTransportFields();
        if (dom.mcpStatusNote) {
          dom.mcpStatusNote.textContent = "Saved MCP server.";
        }
        await refreshMcpServers();
      } catch (err) {
        if (dom.mcpStatusNote) {
          dom.mcpStatusNote.textContent = "Could not save MCP server: " + err.message;
        }
      }
    });
  }

  if (dom.checkUpdatesBtn) {
    dom.checkUpdatesBtn.addEventListener("click", async () => {
      dom.checkUpdatesBtn.disabled = true;
      if (dom.updatesStatusNote) {
        dom.updatesStatusNote.textContent = "Checking GitHub Releases...";
      }
      if (dom.updatesLinkWrap) {
        clearChildren(dom.updatesLinkWrap);
      }
      try {
        const data = await apiJson("/api/updates/check");
        if (data.error) {
          if (dom.updatesStatusNote) {
            dom.updatesStatusNote.textContent =
              "v" + (data.current_version || "0.2.0") + ": " + data.error;
          }
        } else if (data.update_available) {
          if (dom.updatesStatusNote) {
            dom.updatesStatusNote.textContent =
              "Update available: v" +
              data.latest_version +
              " (current v" +
              (data.current_version || "0.2.0") +
              ")";
          }
          const url = String(data.release_url || "");
          if (
            dom.updatesLinkWrap &&
            url.startsWith("https://github.com/PrimordialHelix/HelxAi")
          ) {
            const link = document.createElement("a");
            link.href = url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.className = "ghost-btn";
            link.textContent = "Open release notes on GitHub";
            dom.updatesLinkWrap.appendChild(link);
          }
        } else if (dom.updatesStatusNote) {
          dom.updatesStatusNote.textContent =
            "Up to date (v" + (data.current_version || "0.2.0") + ").";
        }
      } catch (err) {
        if (dom.updatesStatusNote) {
          dom.updatesStatusNote.textContent = "Update check failed: " + err.message;
        }
      } finally {
        dom.checkUpdatesBtn.disabled = false;
      }
    });
  }

  refreshStatus();
  refreshVoiceStatus();
  refreshHardware();
  refreshRuntimeStatus();
  refreshMcpServers();
  refreshSettings().then(() => {
    if (
      state.settingsData &&
      state.settingsData.settings &&
      state.settingsData.settings.default_private
    ) {
      setPrivateMode(true);
    }
  });
  refreshModels().then(() => populateCompareTargets());
  loadConversations();
})();
