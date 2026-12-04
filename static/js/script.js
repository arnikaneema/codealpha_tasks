/**
 * script.js - Frontend Logic for LinguaAI
 *
 * Handles:
 * - Calling the Flask /api/translate endpoint via fetch()
 * - Character counting & input validation
 * - Language swapping
 * - Copying translated text to clipboard
 * - Text-to-speech playback via the Web Speech API
 * - Persistent translation history using localStorage
 * - Loading states, error banners, and toast notifications
 */

document.addEventListener("DOMContentLoaded", () => {
  // Configuration injected from Flask template
  const MAX_CHARS = (window.LINGUA_CONFIG && window.LINGUA_CONFIG.maxChars) || 2000;
  const HISTORY_STORAGE_KEY = "lingua_ai_translation_history_v1";
  const MAX_HISTORY_ITEMS = 15;
  const RTL_LANGS = new Set(["ar", "ur", "he", "fa"]);

  // DOM Elements
  const sourceLangSelect = document.getElementById("source-lang");
  const targetLangSelect = document.getElementById("target-lang");
  const swapBtn = document.getElementById("swap-btn");
  const sourceText = document.getElementById("source-text");
  const charCounter = document.getElementById("char-counter");
  const clearBtn = document.getElementById("clear-btn");

  const translateBtn = document.getElementById("translate-btn");
  const translateBtnText = document.getElementById("translate-btn-text");
  const btnSpinner = document.getElementById("btn-spinner");

  const outputPlaceholder = document.getElementById("output-placeholder");
  const loadingState = document.getElementById("loading-state");
  const outputText = document.getElementById("output-text");
  const outputCharCount = document.getElementById("output-char-count");
  const providerBadge = document.getElementById("provider-badge");

  const speakBtn = document.getElementById("speak-btn");
  const speakLabel = document.getElementById("speak-label");
  const copyBtn = document.getElementById("copy-btn");
  const copyLabel = document.getElementById("copy-label");

  const errorBanner = document.getElementById("error-banner");
  const errorMessage = document.getElementById("error-message");
  const dismissErrorBtn = document.getElementById("dismiss-error-btn");

  const historyList = document.getElementById("history-list");
  const historyEmpty = document.getElementById("history-empty");
  const historyCountPill = document.getElementById("history-count-pill");
  const navHistoryCount = document.getElementById("nav-history-count");
  const clearHistoryBtn = document.getElementById("clear-history-btn");
  const toastEl = document.getElementById("toast");

  let currentTranslation = "";
  let toastTimeout = null;
  let copyResetTimeout = null;
  let isSpeaking = false;

  // ---------------------------------------------------------------------------
  // Utility Helpers
  // ---------------------------------------------------------------------------

  function showToast(message) {
    toastEl.textContent = message;
    toastEl.classList.add("show");
    clearTimeout(toastTimeout);
    toastTimeout = setTimeout(() => {
      toastEl.classList.remove("show");
    }, 2400);
  }

  function showError(message) {
    errorMessage.textContent = message;
    errorBanner.classList.remove("hidden");
  }

  function hideError() {
    errorBanner.classList.add("hidden");
    errorMessage.textContent = "";
  }

  function getLanguageName(selectEl, code) {
    const option = Array.from(selectEl.options).find((opt) => opt.value === code);
    return option ? option.textContent.trim().split(" (")[0] : code;
  }

  function getSpeechCode(selectEl) {
    const selected = selectEl.options[selectEl.selectedIndex];
    return (selected && selected.dataset.speech) || selectEl.value || "en-US";
  }

  function updateCharCounter() {
    const length = sourceText.value.length;
    charCounter.textContent = `${length.toLocaleString()} / ${MAX_CHARS.toLocaleString()}`;

    charCounter.classList.remove("near-limit", "at-limit");
    if (length >= MAX_CHARS) {
      charCounter.classList.add("at-limit");
    } else if (length >= MAX_CHARS * 0.85) {
      charCounter.classList.add("near-limit");
    }

    const hasAnyContent = length > 0 || currentTranslation.length > 0;
    clearBtn.disabled = !hasAnyContent;
  }

  function setLoading(isLoading) {
    translateBtn.disabled = isLoading;
    swapBtn.disabled = isLoading;

    if (isLoading) {
      btnSpinner.classList.remove("hidden");
      translateBtnText.textContent = "Translating...";
      outputPlaceholder.classList.add("hidden");
      outputText.classList.add("hidden");
      loadingState.classList.remove("hidden");
      speakBtn.disabled = true;
      copyBtn.disabled = true;
    } else {
      btnSpinner.classList.add("hidden");
      translateBtnText.textContent = "Translate Text";
      loadingState.classList.add("hidden");
    }
  }

  function renderOutput(translatedText, targetCode, provider) {
    currentTranslation = translatedText;
    outputPlaceholder.classList.add("hidden");
    outputText.classList.remove("hidden");
    outputText.textContent = translatedText;

    // Support right-to-left display for RTL languages (Arabic, Urdu, Hebrew, Persian)
    outputText.dir = RTL_LANGS.has(targetCode) ? "rtl" : "ltr";

    outputCharCount.textContent = `${translatedText.length.toLocaleString()} chars`;
    if (provider) {
      providerBadge.textContent = `via ${provider}`;
      providerBadge.classList.remove("hidden");
    }

    speakBtn.disabled = false;
    copyBtn.disabled = false;
    clearBtn.disabled = false;
  }

  function resetOutput() {
    currentTranslation = "";
    outputText.textContent = "";
    outputText.classList.add("hidden");
    outputPlaceholder.classList.remove("hidden");
    outputCharCount.textContent = "";
    providerBadge.classList.add("hidden");
    speakBtn.disabled = true;
    copyBtn.disabled = true;
    stopSpeech();
  }

  // ---------------------------------------------------------------------------
  // Text-to-Speech (Web Speech API)
  // ---------------------------------------------------------------------------

  function stopSpeech() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    isSpeaking = false;
    speakBtn.classList.remove("is-speaking");
    speakLabel.textContent = "Listen";
  }

  function speakText(text, langCode) {
    if (!("speechSynthesis" in window)) {
      showError("Text-to-speech is not supported in your current browser.");
      return;
    }

    if (!text) return;

    // Toggle off if already speaking
    if (isSpeaking) {
      stopSpeech();
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = langCode;
    utterance.rate = 0.96;

    // Try selecting a matching voice if available on the device
    const voices = window.speechSynthesis.getVoices();
    const baseLang = langCode.split("-")[0].toLowerCase();
    const matchingVoice =
      voices.find((v) => v.lang.toLowerCase() === langCode.toLowerCase()) ||
      voices.find((v) => v.lang.toLowerCase().startsWith(baseLang));
    if (matchingVoice) {
      utterance.voice = matchingVoice;
    }

    utterance.onstart = () => {
      isSpeaking = true;
      speakBtn.classList.add("is-speaking");
      speakLabel.textContent = "Stop";
    };

    utterance.onend = () => {
      isSpeaking = false;
      speakBtn.classList.remove("is-speaking");
      speakLabel.textContent = "Listen";
    };

    utterance.onerror = () => {
      isSpeaking = false;
      speakBtn.classList.remove("is-speaking");
      speakLabel.textContent = "Listen";
      showToast("Audio playback could not be completed.");
    };

    window.speechSynthesis.speak(utterance);
  }

  // ---------------------------------------------------------------------------
  // Clipboard Copy
  // ---------------------------------------------------------------------------

  async function copyToClipboard(text, triggerButton, labelEl) {
    if (!text) return;

    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
      } else {
        // Fallback for non-HTTPS contexts
        const tempTextarea = document.createElement("textarea");
        tempTextarea.value = text;
        tempTextarea.style.position = "fixed";
        tempTextarea.style.opacity = "0";
        document.body.appendChild(tempTextarea);
        tempTextarea.select();
        document.execCommand("copy");
        document.body.removeChild(tempTextarea);
      }

      showToast("Copied translation to clipboard");

      if (triggerButton && labelEl) {
        triggerButton.classList.add("is-copied");
        labelEl.textContent = "Copied!";
        clearTimeout(copyResetTimeout);
        copyResetTimeout = setTimeout(() => {
          triggerButton.classList.remove("is-copied");
          labelEl.textContent = "Copy";
        }, 1800);
      }
    } catch {
      showError("Could not copy text to clipboard. Please copy it manually.");
    }
  }

  // ---------------------------------------------------------------------------
  // Translation History (localStorage)
  // ---------------------------------------------------------------------------

  function loadHistory() {
    try {
      const raw = localStorage.getItem(HISTORY_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function saveHistory(items) {
    try {
      localStorage.setItem(HISTORY_STORAGE_KEY, JSON.stringify(items));
    } catch {
      // Ignore storage quota issues safely
    }
  }

  function addHistoryItem(entry) {
    const items = loadHistory();
    // Avoid duplicating an identical consecutive translation
    const filtered = items.filter(
      (item) =>
        !(
          item.sourceText === entry.sourceText &&
          item.sourceLang === entry.sourceLang &&
          item.targetLang === entry.targetLang
        )
    );
    filtered.unshift(entry);
    const trimmed = filtered.slice(0, MAX_HISTORY_ITEMS);
    saveHistory(trimmed);
    renderHistory();
  }

  function formatTimestamp(isoString) {
    try {
      const date = new Date(isoString);
      return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch {
      return "";
    }
  }

  function renderHistory() {
    const items = loadHistory();
    historyList.innerHTML = "";

    const count = items.length;
    navHistoryCount.textContent = String(count);
    historyCountPill.textContent = `${count} saved`;

    if (count === 0) {
      historyEmpty.classList.remove("hidden");
      clearHistoryBtn.classList.add("hidden");
      return;
    }

    historyEmpty.classList.add("hidden");
    clearHistoryBtn.classList.remove("hidden");

    items.forEach((item, index) => {
      const li = document.createElement("li");
      li.className = "history-item";

      const topRow = document.createElement("div");
      topRow.className = "history-item-top";

      const pairBadge = document.createElement("span");
      pairBadge.className = "history-pair";
      pairBadge.textContent = `${item.sourceName} \u2192 ${item.targetName}`;

      const timeSpan = document.createElement("span");
      timeSpan.className = "history-time";
      timeSpan.textContent = formatTimestamp(item.createdAt);

      topRow.appendChild(pairBadge);
      topRow.appendChild(timeSpan);

      const textsBox = document.createElement("div");
      textsBox.className = "history-texts";

      const srcP = document.createElement("p");
      srcP.className = "history-source";
      srcP.textContent = item.sourceText;

      const tgtP = document.createElement("p");
      tgtP.className = "history-target";
      tgtP.textContent = item.translatedText;
      if (RTL_LANGS.has(item.targetLang)) {
        tgtP.dir = "rtl";
      }

      textsBox.appendChild(srcP);
      textsBox.appendChild(tgtP);

      const actionsRow = document.createElement("div");
      actionsRow.className = "history-actions";

      const restoreBtn = document.createElement("button");
      restoreBtn.type = "button";
      restoreBtn.className = "history-mini-btn";
      restoreBtn.textContent = "Restore";
      restoreBtn.addEventListener("click", () => {
        sourceLangSelect.value = item.sourceLang;
        targetLangSelect.value = item.targetLang;
        sourceText.value = item.sourceText;
        updateCharCounter();
        renderOutput(item.translatedText, item.targetLang, item.provider);
        hideError();
        window.scrollTo({ top: 0, behavior: "smooth" });
        showToast("Loaded translation from history");
      });

      const copyHistBtn = document.createElement("button");
      copyHistBtn.type = "button";
      copyHistBtn.className = "history-mini-btn";
      copyHistBtn.textContent = "Copy";
      copyHistBtn.addEventListener("click", () => {
        copyToClipboard(item.translatedText);
      });

      const deleteBtn = document.createElement("button");
      deleteBtn.type = "button";
      deleteBtn.className = "history-mini-btn delete-btn";
      deleteBtn.textContent = "Delete";
      deleteBtn.addEventListener("click", () => {
        const updated = loadHistory().filter((_, i) => i !== index);
        saveHistory(updated);
        renderHistory();
      });

      actionsRow.appendChild(restoreBtn);
      actionsRow.appendChild(copyHistBtn);
      actionsRow.appendChild(deleteBtn);

      li.appendChild(topRow);
      li.appendChild(textsBox);
      li.appendChild(actionsRow);
      historyList.appendChild(li);
    });
  }

  // ---------------------------------------------------------------------------
  // Core Translation Request
  // ---------------------------------------------------------------------------

  async function handleTranslate() {
    hideError();
    stopSpeech();

    const text = sourceText.value.trim();
    const sourceLang = sourceLangSelect.value;
    const targetLang = targetLangSelect.value;

    // Client-side validation for empty input
    if (!text) {
      showError("Please enter some text in the source box before translating.");
      sourceText.focus();
      return;
    }

    if (text.length > MAX_CHARS) {
      showError(`Your text exceeds the ${MAX_CHARS}-character limit.`);
      return;
    }

    setLoading(true);

    try {
      const response = await fetch("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          source_lang: sourceLang,
          target_lang: targetLang,
        }),
      });

      let data = {};
      try {
        data = await response.json();
      } catch {
        throw new Error("Received an unexpected response from the server.");
      }

      if (!response.ok) {
        throw new Error(data.error || `Translation failed (HTTP ${response.status}).`);
      }

      renderOutput(data.translated_text, targetLang, data.provider);

      // Save to persistent history
      addHistoryItem({
        sourceText: text,
        translatedText: data.translated_text,
        sourceLang,
        targetLang,
        sourceName: getLanguageName(sourceLangSelect, sourceLang),
        targetName: getLanguageName(targetLangSelect, targetLang),
        provider: data.provider || "",
        createdAt: new Date().toISOString(),
      });

      if (data.note) {
        showToast(data.note);
      }
    } catch (err) {
      // Distinguish network/offline failures from backend API messages
      const isNetworkError =
        err instanceof TypeError &&
        (err.message.includes("fetch") || err.message.includes("NetworkError"));

      const friendlyMessage = isNetworkError
        ? "Network error: Unable to reach the LinguaAI backend server. Make sure Flask is running and check your connection."
        : err.message || "Translation failed. Please try again.";

      showError(friendlyMessage);
      if (!currentTranslation) {
        outputPlaceholder.classList.remove("hidden");
      } else {
        outputText.classList.remove("hidden");
        speakBtn.disabled = false;
        copyBtn.disabled = false;
      }
    } finally {
      setLoading(false);
    }
  }

  // ---------------------------------------------------------------------------
  // Event Listeners
  // ---------------------------------------------------------------------------

  sourceText.addEventListener("input", () => {
    updateCharCounter();
    if (errorBanner && !errorBanner.classList.contains("hidden") && sourceText.value.trim()) {
      hideError();
    }
  });

  // Allow Ctrl+Enter or Cmd+Enter to submit translation quickly
  sourceText.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      handleTranslate();
    }
  });

  translateBtn.addEventListener("click", handleTranslate);

  swapBtn.addEventListener("click", () => {
    hideError();
    stopSpeech();

    const prevSource = sourceLangSelect.value;
    const prevTarget = targetLangSelect.value;

    sourceLangSelect.value = prevTarget;
    targetLangSelect.value = prevSource;
    swapBtn.classList.toggle("rotated");

    // If we already have translated output, move it to source so the user can reverse-translate immediately
    if (currentTranslation) {
      const previousSourceText = sourceText.value;
      sourceText.value = currentTranslation.slice(0, MAX_CHARS);
      if (previousSourceText.trim()) {
        renderOutput(previousSourceText.trim(), targetLangSelect.value, "");
      } else {
        resetOutput();
      }
      updateCharCounter();
    }

    showToast(
      `Swapped to ${getLanguageName(sourceLangSelect, sourceLangSelect.value)} \u2192 ${getLanguageName(targetLangSelect, targetLangSelect.value)}`
    );
  });

  clearBtn.addEventListener("click", () => {
    sourceText.value = "";
    hideError();
    resetOutput();
    updateCharCounter();
    sourceText.focus();
  });

  copyBtn.addEventListener("click", () => {
    copyToClipboard(currentTranslation, copyBtn, copyLabel);
  });

  speakBtn.addEventListener("click", () => {
    const speechLang = getSpeechCode(targetLangSelect);
    speakText(currentTranslation, speechLang);
  });

  dismissErrorBtn.addEventListener("click", hideError);

  clearHistoryBtn.addEventListener("click", () => {
    saveHistory([]);
    renderHistory();
    showToast("Translation history cleared");
  });

  // Preload browser speech voices when ready
  if ("speechSynthesis" in window && typeof window.speechSynthesis.onvoiceschanged !== "undefined") {
    window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
  }

  // Initial setup
  updateCharCounter();
  renderHistory();
});
