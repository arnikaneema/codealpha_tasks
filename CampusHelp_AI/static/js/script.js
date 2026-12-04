/* CampusHelp AI – Frontend Chat Controller */

(function () {
    "use strict";

    const chatForm = document.getElementById("chat-form");
    const questionInput = document.getElementById("question-input");
    const sendBtn = document.getElementById("send-btn");
    const chatMessages = document.getElementById("chat-messages");
    const emptyState = document.getElementById("empty-state");
    const typingIndicator = document.getElementById("typing-indicator");
    const clearChatBtn = document.getElementById("clear-chat-btn");

    const sidebar = document.getElementById("topics-sidebar");
    const sidebarToggle = document.getElementById("sidebar-toggle");
    const sidebarClose = document.getElementById("sidebar-close");
    const sidebarBackdrop = document.getElementById("sidebar-backdrop");

    let isSending = false;

    function formatTime(date = new Date()) {
        return date.toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
        });
    }

    function scrollToBottom() {
        requestAnimationFrame(() => {
            chatMessages.scrollTo({
                top: chatMessages.scrollHeight,
                behavior: "smooth",
            });
        });
    }

    function setSidebarOpen(open) {
        if (!sidebar || !sidebarBackdrop || !sidebarToggle) return;
        sidebar.classList.toggle("open", open);
        sidebarBackdrop.hidden = !open;
        sidebarToggle.setAttribute("aria-expanded", String(open));
    }

    function hideEmptyState() {
        if (emptyState && !emptyState.hidden) {
            emptyState.hidden = true;
        }
    }

    function resetChat() {
        const rows = chatMessages.querySelectorAll(".message-row");
        rows.forEach((row) => row.remove());
        if (emptyState) {
            emptyState.hidden = false;
        }
        chatMessages.scrollTop = 0;
        questionInput.value = "";
        questionInput.focus();
    }

    function appendUserMessage(text) {
        hideEmptyState();

        const row = document.createElement("div");
        row.className = "message-row user-row";

        const avatar = document.createElement("div");
        avatar.className = "avatar user-avatar";
        avatar.setAttribute("aria-hidden", "true");
        avatar.textContent = "You";

        const bubble = document.createElement("div");
        bubble.className = "message-bubble";

        const body = document.createElement("div");
        body.textContent = text;

        const time = document.createElement("div");
        time.className = "message-time";
        time.textContent = formatTime();

        bubble.appendChild(body);
        bubble.appendChild(time);
        row.appendChild(avatar);
        row.appendChild(bubble);

        chatMessages.appendChild(row);
        scrollToBottom();
    }

    function appendBotMessage(data, isError = false) {
        hideEmptyState();

        const row = document.createElement("div");
        row.className = "message-row bot-row";

        const avatar = document.createElement("div");
        avatar.className = "avatar bot-avatar";
        avatar.setAttribute("aria-hidden", "true");
        avatar.textContent = "AI";

        const bubble = document.createElement("div");
        bubble.className = "message-bubble";

        if (isError) {
            bubble.classList.add("error-bubble");
        } else if (!data.matched) {
            bubble.classList.add("fallback-bubble");
        }

        // Metadata pills (category & similarity score)
        if (!isError) {
            const metaTop = document.createElement("div");
            metaTop.className = "message-meta-top";

            if (data.matched && data.category) {
                const catPill = document.createElement("span");
                catPill.className = "meta-pill meta-category";
                catPill.textContent = data.category;
                metaTop.appendChild(catPill);
            } else {
                const fbPill = document.createElement("span");
                fbPill.className = "meta-pill meta-fallback";
                fbPill.textContent = "No Confident Match";
                metaTop.appendChild(fbPill);
            }

            if (typeof data.similarity_score === "number") {
                const scorePill = document.createElement("span");
                scorePill.className = "meta-pill meta-score";
                const pct = Math.round(data.similarity_score * 100);
                scorePill.textContent = `Similarity: ${data.similarity_score.toFixed(2)} (${pct}%)`;
                metaTop.appendChild(scorePill);
            }

            bubble.appendChild(metaTop);
        }

        const body = document.createElement("div");
        body.textContent = isError
            ? data.error || "Unable to process your request right now."
            : data.answer;
        bubble.appendChild(body);

        if (!isError && data.matched && data.matched_question) {
            const ref = document.createElement("div");
            ref.className = "matched-faq-ref";
            const idPart = data.faq_id ? `${data.faq_id} · ` : "";
            ref.textContent = `Matched FAQ (${idPart}Question): "${data.matched_question}"`;
            bubble.appendChild(ref);
        }

        const time = document.createElement("div");
        time.className = "message-time";
        time.textContent = formatTime();
        bubble.appendChild(time);

        row.appendChild(avatar);
        row.appendChild(bubble);
        chatMessages.appendChild(row);
        scrollToBottom();
    }

    function setLoadingState(loading) {
        isSending = loading;
        sendBtn.disabled = loading;
        typingIndicator.hidden = !loading;
        if (loading) {
            scrollToBottom();
        }
    }

    async function sendQuestion(rawText) {
        const question = rawText.trim();
        if (!question || isSending) {
            if (!question) {
                questionInput.focus();
            }
            return;
        }

        setSidebarOpen(false);
        appendUserMessage(question);
        questionInput.value = "";
        setLoadingState(true);

        try {
            const response = await fetch("/api/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                body: JSON.stringify({ question }),
            });

            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                appendBotMessage(
                    { error: data.error || `Request failed (${response.status}).` },
                    true
                );
                return;
            }

            appendBotMessage(data, false);
        } catch (_err) {
            appendBotMessage(
                { error: "Network error: Could not reach the CampusHelp AI server." },
                true
            );
        } finally {
            setLoadingState(false);
            questionInput.focus();
        }
    }

    // Form submit (handles Send button & Enter key)
    chatForm.addEventListener("submit", (event) => {
        event.preventDefault();
        sendQuestion(questionInput.value);
    });

    // Clear chat
    clearChatBtn.addEventListener("click", resetChat);

    // Suggested question & sidebar topic clicks
    document.addEventListener("click", (event) => {
        const trigger = event.target.closest(".suggestion-trigger");
        if (!trigger) return;
        const q = trigger.getAttribute("data-question");
        if (q) {
            sendQuestion(q);
        }
    });

    // Mobile sidebar controls
    if (sidebarToggle) {
        sidebarToggle.addEventListener("click", () => {
            const isOpen = sidebar.classList.contains("open");
            setSidebarOpen(!isOpen);
        });
    }

    if (sidebarClose) {
        sidebarClose.addEventListener("click", () => setSidebarOpen(false));
    }

    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener("click", () => setSidebarOpen(false));
    }

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            setSidebarOpen(false);
        }
    });
})();
