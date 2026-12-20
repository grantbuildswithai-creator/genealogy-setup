/* Ask Michael's Lore — Frontend Client */

(() => {
  const loginView = document.getElementById("login-view");
  const appView = document.getElementById("app-view");
  const loginForm = document.getElementById("login-form");
  const passcodeInput = document.getElementById("passcode-input");
  const loginBtn = document.getElementById("login-btn");
  const loginError = document.getElementById("login-error");

  const includeLivingToggle = document.getElementById("include-living-toggle");
  const privacyToggleLabel = document.getElementById("privacy-toggle-label");
  const privacyLabelText = document.getElementById("privacy-label-text");
  const webSearchToggle = document.getElementById("web-search-toggle");
  const webSearchToggleLabel = document.getElementById("web-search-toggle-label");
  const webSearchLabelText = document.getElementById("web-search-label-text");
  const modeButtons = document.querySelectorAll(".mode-btn");
  const newChatBtn = document.getElementById("new-chat-btn");
  const logoutBtn = document.getElementById("logout-btn");

  const chatScroll = document.getElementById("chat-scroll");
  const welcomePanel = document.getElementById("welcome-panel");
  const starterChips = document.getElementById("starter-chips");
  const messagesEl = document.getElementById("messages");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const sendBtn = document.getElementById("send-btn");

  const lightboxModal = document.getElementById("lightbox-modal");
  const lightboxImg = document.getElementById("lightbox-img");
  const lightboxTitle = document.getElementById("lightbox-title");
  const lightboxCaption = document.getElementById("lightbox-caption");
  const lightboxVisionBtn = document.getElementById("lightbox-vision-btn");

  const deckModal = document.getElementById("deck-modal");
  const deckViewerTitle = document.getElementById("deck-viewer-title");
  const deckSlideCounter = document.getElementById("deck-slide-counter");
  const deckDownloadLink = document.getElementById("deck-download-link");
  const deckStage = document.getElementById("deck-stage");
  const deckNotesPanel = document.getElementById("deck-notes-panel");
  const deckNotesText = document.getElementById("deck-notes-text");
  const deckNotesToggle = document.getElementById("deck-notes-toggle");
  const deckPrevBtn = document.getElementById("deck-prev-btn");
  const deckNextBtn = document.getElementById("deck-next-btn");

  let conversationHistory = [];
  let isBusy = false;
  let currentModelMode = "fast";
  let activeLightboxItem = null;
  let activeDeck = null;
  let activeSlideIndex = 0;

  /* ---------- Utilities ---------- */
  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderInlineMarkdown(text) {
    let s = escapeHtml(text);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    return s;
  }

  function renderSafeMarkdown(md) {
    const lines = String(md ?? "").replace(/\r\n/g, "\n").split("\n");
    const html = [];
    let inUl = false;
    let inOl = false;
    let tableRows = [];

    const closeLists = () => {
      if (inUl) { html.push("</ul>"); inUl = false; }
      if (inOl) { html.push("</ol>"); inOl = false; }
    };

    const flushTable = () => {
      if (!tableRows.length) return;
      html.push("<table>");
      tableRows.forEach((row, idx) => {
        const cells = row.split("|").map((c) => c.trim()).filter((_, i, arr) => !(i === 0 && arr[0] === "") && !(i === arr.length - 1 && arr[arr.length - 1] === ""));
        if (idx === 1 && cells.every((c) => /^:?-{2,}:?$/.test(c))) return;
        const tag = idx === 0 ? "th" : "td";
        html.push("<tr>" + cells.map((c) => `<${tag}>${renderInlineMarkdown(c)}</${tag}>`).join("") + "</tr>");
      });
      html.push("</table>");
      tableRows = [];
    };

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (line.startsWith("|") && line.endsWith("|")) {
        closeLists();
        tableRows.push(line);
        continue;
      }
      flushTable();

      if (!line) {
        closeLists();
        continue;
      }

      const hMatch = line.match(/^(#{1,3})\s+(.*)$/);
      if (hMatch) {
        closeLists();
        const level = hMatch[1].length;
        html.push(`<h${level}>${renderInlineMarkdown(hMatch[2])}</h${level}>`);
        continue;
      }

      if (line.startsWith("> ")) {
        closeLists();
        html.push(`<blockquote>${renderInlineMarkdown(line.slice(2))}</blockquote>`);
        continue;
      }

      const ulMatch = line.match(/^[-*•]\s+(.*)$/);
      if (ulMatch) {
        if (inOl) { html.push("</ol>"); inOl = false; }
        if (!inUl) { html.push("<ul>"); inUl = true; }
        html.push(`<li>${renderInlineMarkdown(ulMatch[1])}</li>`);
        continue;
      }

      const olMatch = line.match(/^\d+\.\s+(.*)$/);
      if (olMatch) {
        if (inUl) { html.push("</ul>"); inUl = false; }
        if (!inOl) { html.push("<ol>"); inOl = true; }
        html.push(`<li>${renderInlineMarkdown(olMatch[1])}</li>`);
        continue;
      }

      closeLists();
      html.push(`<p>${renderInlineMarkdown(line)}</p>`);
    }

    flushTable();
    closeLists();
    return html.join("\n");
  }

  function showView(authenticated) {
    if (authenticated) {
      loginView.classList.add("hidden");
      appView.classList.remove("hidden");
      chatInput.focus();
    } else {
      appView.classList.add("hidden");
      loginView.classList.remove("hidden");
      passcodeInput.focus();
    }
  }

  function updatePrivacyLabel() {
    const on = includeLivingToggle.checked;
    privacyToggleLabel.classList.toggle("living-on", on);
    privacyLabelText.textContent = on
      ? "Include living relatives"
      : "Deceased ancestors only (default)";
  }

  function updateWebSearchLabel() {
    const on = Boolean(webSearchToggle && webSearchToggle.checked);
    if (webSearchToggleLabel) {
      webSearchToggleLabel.classList.toggle("web-on", on);
    }
    if (webSearchLabelText) {
      webSearchLabelText.textContent = on ? "Web search: On" : "Web search: Off";
    }
  }

  /* ---------- Modals ---------- */
  function openLightbox(item) {
    activeLightboxItem = item;
    lightboxImg.src = item.image_url;
    lightboxImg.alt = item.full_name || "Archival image";
    const years = [item.birth_year, item.death_year].filter(Boolean).join("–");
    lightboxTitle.textContent = years ? `${item.full_name} (${years})` : (item.full_name || "Archival record");
    lightboxCaption.textContent = item.description || `${item.tree_id} / ${item.media_handle}`;
    lightboxModal.classList.remove("hidden");
  }

  function closeModal(id) {
    const el = document.getElementById(id);
    if (el) el.classList.add("hidden");
  }

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  lightboxVisionBtn.addEventListener("click", () => {
    if (!activeLightboxItem) return;
    const item = activeLightboxItem;
    closeModal("lightbox-modal");
    triggerVisionRequest(item);
  });

  function triggerVisionRequest(item) {
    const label = item.full_name ? ` (${item.full_name})` : "";
    const prompt = `Please inspect image ${item.tree_id}/${item.media_handle}${label} using Gemini Vision: transcribe any legible handwriting or printed text, and describe what is shown in the image.`;
    sendMessage(prompt);
  }

  /* ---------- Slideshow Preview ---------- */
  function openDeckPreview(deck) {
    activeDeck = deck;
    activeSlideIndex = 0;
    deckViewerTitle.textContent = deck.title || "Presentation";
    deckDownloadLink.href = deck.download_url;
    deckNotesPanel.classList.add("hidden");
    renderCurrentSlide();
    deckModal.classList.remove("hidden");
  }

  function renderCurrentSlide() {
    if (!activeDeck || !activeDeck.slides || !activeDeck.slides.length) return;
    const slides = activeDeck.slides;
    activeSlideIndex = Math.max(0, Math.min(slides.length - 1, activeSlideIndex));
    const slide = slides[activeSlideIndex];
    deckSlideCounter.textContent = `${activeSlideIndex + 1} / ${slides.length}`;
    deckPrevBtn.disabled = activeSlideIndex === 0;
    deckNextBtn.disabled = activeSlideIndex === slides.length - 1;
    deckNotesText.textContent = slide.speaker_notes || "No speaker notes for this slide.";

    const layout = (slide.layout || "bullets").toLowerCase();
    const canvas = document.createElement("div");
    canvas.className = "slide-canvas" + (layout === "title" ? " slide-title-layout" : "");

    const bulletsHtml = (slide.bullets || []).length
      ? `<ul class="slide-bullets">${slide.bullets.map((b) => `<li>${escapeHtml(b)}</li>`).join("")}</ul>`
      : "";

    if (layout === "title") {
      canvas.innerHTML = `
        <div>
          <p class="eyebrow" style="color:#d4b886">MICHAEL'S LORE · FAMILY ARCHIVE</p>
          <h2>${escapeHtml(slide.heading || activeDeck.title)}</h2>
          <div class="slide-rule"></div>
          <p class="slide-sub">${escapeHtml(slide.subheading || activeDeck.subtitle || "")}</p>
        </div>
      `;
    } else if (layout === "photo") {
      const mref = slide.media_ref || {};
      const imgHtml = mref.image_url
        ? `<img src="${escapeHtml(mref.image_url)}" alt="${escapeHtml(mref.caption || slide.heading)}" />`
        : `<p style="color:#6e7685;padding:2rem 0">[Archival photo]</p>`;
      canvas.innerHTML = `
        <div>
          <h2>${escapeHtml(slide.heading)}</h2>
          ${slide.subheading ? `<p class="slide-sub">${escapeHtml(slide.subheading)}</p>` : ""}
          <div class="slide-rule"></div>
        </div>
        <div class="slide-two-col">
          <div>${bulletsHtml}</div>
          <div class="slide-photo-frame">
            ${imgHtml}
            ${mref.caption ? `<div class="slide-photo-caption">${escapeHtml(mref.caption)}</div>` : ""}
          </div>
        </div>
        <div class="slide-citation">${escapeHtml(slide.citation || "Michael's Lore · Grounded in Family Archive")}</div>
      `;
    } else if (layout === "stats") {
      const statsHtml = (slide.stats || [])
        .map(
          (st) => `
            <div class="slide-stat-box">
              <div class="slide-stat-val">${escapeHtml(st.value)}</div>
              <div class="slide-stat-lbl">${escapeHtml(st.label)}</div>
            </div>`
        )
        .join("");
      canvas.innerHTML = `
        <div>
          <h2>${escapeHtml(slide.heading)}</h2>
          ${slide.subheading ? `<p class="slide-sub">${escapeHtml(slide.subheading)}</p>` : ""}
          <div class="slide-rule"></div>
        </div>
        <div>
          <div class="slide-stats-row">${statsHtml}</div>
          ${bulletsHtml}
        </div>
        <div class="slide-citation">${escapeHtml(slide.citation || "Michael's Lore · Grounded in Family Archive")}</div>
      `;
    } else if (layout === "chart" && slide.chart_figure) {
      const plotId = `slide-plot-${Date.now()}`;
      canvas.innerHTML = `
        <div>
          <h2>${escapeHtml(slide.heading)}</h2>
          ${slide.subheading ? `<p class="slide-sub">${escapeHtml(slide.subheading)}</p>` : ""}
          <div class="slide-rule"></div>
        </div>
        <div class="${bulletsHtml ? "slide-two-col" : ""}">
          <div id="${plotId}" style="width:100%;height:280px"></div>
          ${bulletsHtml ? `<div>${bulletsHtml}</div>` : ""}
        </div>
        <div class="slide-citation">${escapeHtml(slide.citation || "Michael's Lore · Grounded in Family Archive")}</div>
      `;
      deckStage.innerHTML = "";
      deckStage.appendChild(canvas);
      if (window.Plotly) {
        window.Plotly.newPlot(plotId, slide.chart_figure.data, {
          ...slide.chart_figure.layout,
          height: 270,
          margin: { t: 40, r: 16, b: 40, l: 48 },
        }, { responsive: true, displayModeBar: false });
      }
      return;
    } else {
      canvas.innerHTML = `
        <div>
          <h2>${escapeHtml(slide.heading)}</h2>
          ${slide.subheading ? `<p class="slide-sub">${escapeHtml(slide.subheading)}</p>` : ""}
          <div class="slide-rule"></div>
        </div>
        <div style="flex:1">${bulletsHtml}</div>
        <div class="slide-citation">${escapeHtml(slide.citation || "Michael's Lore · Grounded in Family Archive")}</div>
      `;
    }

    deckStage.innerHTML = "";
    deckStage.appendChild(canvas);
  }

  deckPrevBtn.addEventListener("click", () => { activeSlideIndex--; renderCurrentSlide(); });
  deckNextBtn.addEventListener("click", () => { activeSlideIndex++; renderCurrentSlide(); });
  deckNotesToggle.addEventListener("click", () => deckNotesPanel.classList.toggle("hidden"));

  document.addEventListener("keydown", (ev) => {
    if (!deckModal.classList.contains("hidden")) {
      if (ev.key === "ArrowRight") { activeSlideIndex++; renderCurrentSlide(); }
      else if (ev.key === "ArrowLeft") { activeSlideIndex--; renderCurrentSlide(); }
      else if (ev.key.toLowerCase() === "n") { deckNotesPanel.classList.toggle("hidden"); }
      else if (ev.key === "Escape") { closeModal("deck-modal"); }
    } else if (!lightboxModal.classList.contains("hidden") && ev.key === "Escape") {
      closeModal("lightbox-modal");
    }
  });

  /* ---------- Chat Rendering ---------- */
  function appendUserBubble(text) {
    welcomePanel.classList.add("hidden");
    const wrap = document.createElement("article");
    wrap.className = "msg msg-user";
    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = text;
    wrap.appendChild(bubble);
    messagesEl.appendChild(wrap);
    chatScroll.scrollTop = chatScroll.scrollHeight;
  }

  function appendThinkingBubble() {
    const wrap = document.createElement("article");
    wrap.className = "msg msg-assistant";
    wrap.innerHTML = `
      <div class="msg-bubble">
        <div class="thinking-pill">
          <span class="spinner" aria-hidden="true"></span>
          <span>Searching the family archive &amp; verifying records…</span>
        </div>
      </div>
    `;
    messagesEl.appendChild(wrap);
    chatScroll.scrollTop = chatScroll.scrollHeight;
    return wrap;
  }

  function renderAssistantPayload(targetEl, payload) {
    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";

    // 1. Markdown Narrative
    const mdDiv = document.createElement("div");
    mdDiv.className = "md-body";
    mdDiv.innerHTML = renderSafeMarkdown(payload.answer_markdown || "");
    bubble.appendChild(mdDiv);

    // 2. Interactive Plotly Charts
    const charts = payload.charts || [];
    charts.forEach((ch, idx) => {
      const card = document.createElement("div");
      card.className = "chart-card";
      const plotDiv = document.createElement("div");
      const plotId = `chart-${Date.now()}-${idx}-${Math.random().toString(36).slice(2, 6)}`;
      plotDiv.id = plotId;
      plotDiv.className = "chart-plot";
      card.appendChild(plotDiv);

      const actions = document.createElement("div");
      actions.className = "chart-actions";
      const dlBtn = document.createElement("button");
      dlBtn.type = "button";
      dlBtn.className = "btn-ghost";
      dlBtn.textContent = "Download Chart PNG";
      dlBtn.addEventListener("click", () => {
        if (window.Plotly) {
          window.Plotly.downloadImage(plotDiv, {
            format: "png",
            width: 1200,
            height: 700,
            filename: (ch.title || "michaels-lore-chart").toLowerCase().replace(/[^a-z0-9]+/g, "-"),
          });
        }
      });
      actions.appendChild(dlBtn);
      card.appendChild(actions);
      bubble.appendChild(card);

      requestAnimationFrame(() => {
        if (window.Plotly && ch.figure) {
          window.Plotly.newPlot(plotDiv, ch.figure.data, ch.figure.layout, {
            responsive: true,
            displaylogo: false,
            modeBarButtonsToRemove: ["lasso2d", "select2d"],
          });
        }
      });
    });

    // 3. Real Ancestor Photo Gallery
    const media = payload.media || [];
    if (media.length) {
      const gallery = document.createElement("div");
      gallery.className = "media-gallery";
      media.forEach((item) => {
        const card = document.createElement("div");
        card.className = "media-card";

        const thumbWrap = document.createElement("div");
        thumbWrap.className = "media-thumb-wrap";
        const img = document.createElement("img");
        img.src = item.image_url;
        img.loading = "lazy";
        img.alt = item.full_name || "Archival photo";
        thumbWrap.appendChild(img);
        thumbWrap.addEventListener("click", () => openLightbox(item));

        const meta = document.createElement("div");
        meta.className = "media-meta";

        const nameEl = document.createElement("div");
        nameEl.className = "media-name";
        const years = [item.birth_year, item.death_year].filter(Boolean).join("–");
        nameEl.textContent = years ? `${item.full_name} (${years})` : (item.full_name || "Archival Record");

        const descEl = document.createElement("div");
        descEl.className = "media-desc";
        descEl.textContent = item.description || item.event_type || "Archival image";

        const visionBtn = document.createElement("button");
        visionBtn.type = "button";
        visionBtn.className = "media-vision-btn";
        visionBtn.textContent = "Ask Gemini to read/describe";
        visionBtn.addEventListener("click", () => triggerVisionRequest(item));

        meta.append(nameEl, descEl, visionBtn);
        card.append(thumbWrap, meta);
        gallery.appendChild(card);
      });
      bubble.appendChild(gallery);
    }

    // 4. Slideshow / .pptx Deck Card
    if (payload.deck) {
      const deck = payload.deck;
      const card = document.createElement("div");
      card.className = "deck-card";
      card.innerHTML = `
        <div>
          <h4>${escapeHtml(deck.title || "Family Presentation")}</h4>
          <p>${escapeHtml(deck.subtitle || "")} · ${deck.slide_count || (deck.slides || []).length} slides</p>
        </div>
      `;
      const actions = document.createElement("div");
      actions.className = "deck-card-actions";

      const previewBtn = document.createElement("button");
      previewBtn.type = "button";
      previewBtn.className = "btn-ghost-light";
      previewBtn.textContent = "Preview Slideshow";
      previewBtn.addEventListener("click", () => openDeckPreview(deck));

      const dlLink = document.createElement("a");
      dlLink.className = "btn-primary";
      dlLink.href = deck.download_url;
      dlLink.download = "";
      dlLink.textContent = "Download .pptx (Google Slides)";

      actions.append(previewBtn, dlLink);
      card.appendChild(actions);
      bubble.appendChild(card);
    }

    // 5. Collapsible Sources & SQL Transparency
    const queries = payload.sql_queries || [];
    const webSources = payload.web_sources || [];
    const modelBadge = payload.model_mode === "deep" ? "Deep Research" : "Fast";
    if (queries.length || webSources.length || payload.model_used) {
      const details = document.createElement("details");
      details.className = "sql-disclosure";
      const summary = document.createElement("summary");
      const parts = [];
      if (queries.length) {
        parts.push(`${queries.length} verified archive ${queries.length === 1 ? "query" : "queries"}`);
      }
      if (webSources.length) {
        parts.push(`${webSources.length} web ${webSources.length === 1 ? "source" : "sources"}`);
      }
      if (!parts.length) {
        parts.push("archive response");
      }
      parts.push(modelBadge);
      summary.textContent = `Sources & SQL (${parts.join(" · ")})`;
      details.appendChild(summary);

      queries.forEach((q) => {
        const box = document.createElement("div");
        box.className = "sql-item";
        box.innerHTML = `
          <div><strong>${escapeHtml(q.description || "Archive query")}</strong> · ${q.row_count} rows${q.truncated ? " (capped)" : ""}</div>
          <pre>${escapeHtml(q.sql || "")}</pre>
        `;
        details.appendChild(box);
      });

      webSources.forEach((ws) => {
        const rawUrl = String(ws.url || "").trim();
        if (!/^https?:\/\//i.test(rawUrl)) return;
        const box = document.createElement("div");
        box.className = "web-source-item";
        const link = document.createElement("a");
        link.href = rawUrl;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = ws.title || rawUrl;
        const label = document.createElement("span");
        label.textContent = ws.query ? `Web search (${ws.query}): ` : "Web source: ";
        box.append(label, link);
        details.appendChild(box);
      });

      bubble.appendChild(details);
    }

    targetEl.innerHTML = "";
    targetEl.appendChild(bubble);
    chatScroll.scrollTop = chatScroll.scrollHeight;
  }

  async function sendMessage(text) {
    const trimmed = String(text || "").trim();
    if (!trimmed || isBusy) return;

    isBusy = true;
    sendBtn.disabled = true;
    chatInput.value = "";
    chatInput.style.height = "auto";

    appendUserBubble(trimmed);
    const thinkingEl = appendThinkingBubble();

    try {
      const resp = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          history: conversationHistory.slice(-10),
          include_living: includeLivingToggle.checked,
          model_mode: currentModelMode,
          allow_web_search: Boolean(webSearchToggle && webSearchToggle.checked),
        }),
      });

      if (resp.status === 401) {
        thinkingEl.remove();
        showView(false);
        return;
      }

      const rawText = await resp.text();
      let data = null;
      try {
        data = rawText ? JSON.parse(rawText) : null;
      } catch {
        data = null;
      }

      if (!resp.ok) {
        if (resp.status === 504 || /upstream request timeout/i.test(rawText)) {
          throw new Error(
            "That request took too long and timed out. Try a narrower question or switch to Fast mode."
          );
        }
        throw new Error((data && data.detail) || `Request failed (${resp.status})`);
      }

      if (!data) {
        throw new Error("Received an unexpected empty or non-JSON response from the server.");
      }

      renderAssistantPayload(thinkingEl, data);
      conversationHistory.push({ role: "user", content: trimmed });
      conversationHistory.push({ role: "assistant", content: data.answer_markdown || "" });
    } catch (err) {
      renderAssistantPayload(thinkingEl, {
        answer_markdown: `**Something went wrong:** ${err.message || "Unable to reach the archive."}`,
      });
    } finally {
      isBusy = false;
      sendBtn.disabled = false;
      chatInput.focus();
    }
  }

  /* ---------- Event Listeners ---------- */
  loginForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    loginError.classList.add("hidden");
    loginBtn.disabled = true;
    try {
      const resp = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ passcode: passcodeInput.value }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        loginError.textContent = data.detail || "Unable to sign in.";
        loginError.classList.remove("hidden");
        return;
      }
      passcodeInput.value = "";
      showView(true);
    } catch {
      loginError.textContent = "Network error while signing in.";
      loginError.classList.remove("hidden");
    } finally {
      loginBtn.disabled = false;
    }
  });

  logoutBtn.addEventListener("click", async () => {
    await fetch("/api/logout", { method: "POST" });
    conversationHistory = [];
    messagesEl.innerHTML = "";
    welcomePanel.classList.remove("hidden");
    showView(false);
  });

  newChatBtn.addEventListener("click", () => {
    conversationHistory = [];
    messagesEl.innerHTML = "";
    welcomePanel.classList.remove("hidden");
    chatInput.focus();
  });

  includeLivingToggle.addEventListener("change", updatePrivacyLabel);
  if (webSearchToggle) {
    webSearchToggle.addEventListener("change", updateWebSearchLabel);
  }

  modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      currentModelMode = btn.dataset.modelMode === "deep" ? "deep" : "fast";
      modeButtons.forEach((b) => b.classList.toggle("active", b === btn));
    });
  });

  starterChips.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => sendMessage(chip.dataset.prompt));
  });

  chatForm.addEventListener("submit", (ev) => {
    ev.preventDefault();
    sendMessage(chatInput.value);
  });

  chatInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      sendMessage(chatInput.value);
    }
  });

  chatInput.addEventListener("input", () => {
    chatInput.style.height = "auto";
    chatInput.style.height = `${Math.min(chatInput.scrollHeight, 140)}px`;
  });

  /* ---------- Bootstrap Session ---------- */
  async function init() {
    updatePrivacyLabel();
    updateWebSearchLabel();
    try {
      const resp = await fetch("/api/session");
      const data = await resp.json();
      showView(Boolean(data.authenticated));
    } catch {
      showView(false);
    }
  }

  init();
})();
