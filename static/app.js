const result = document.querySelector("#result");
const summaryMeta = document.querySelector("#summaryMeta");
const health = document.querySelector("#health");
const rtEvents = document.querySelector("#rtEvents");
const reportsList = document.querySelector("#reportsList");
const audioFileInput = document.querySelector("#audioFile");
const dropzone = document.querySelector("#dropzone");
const fileName = document.querySelector("#fileName");
let currentMeetingId = null;

async function requestJson(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `HTTP ${response.status}`);
  }
  return data;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderReport(report) {
  const healthData = report.meeting_health || {};
  const todos = report.todo_list || [];
  const topics = report.topic_timeline || [];
  const network = report.interaction_network || {};
  const speakerSentiments = report.speaker_sentiments || {};
  const speakerAliases = report.speaker_aliases || {};
  const identitySuggestions = report.speaker_identity_suggestions || [];
  const transcript = report.transcript || [];
  currentMeetingId = (report.audio_path || "").split(/[\\/]/).pop()?.replace(/\.[^.]+$/, "") || null;
  markActiveReport();

  summaryMeta.textContent = report.audio_path || "Analiz tamamlandı";
  result.classList.remove("empty");
  result.innerHTML = `
    ${renderExportActions(currentMeetingId)}
    ${report.model_summary ? `<section class="primary-summary"><h3>Toplantı Özeti</h3><p>${escapeHtml(report.model_summary)}</p></section>` : ""}
    ${!report.model_summary && report.model_summary_status ? `<p class="note">Model özeti durumu: ${escapeHtml(report.model_summary_status)}</p>` : ""}
    <h3>To-Do List</h3>
    <div class="todo-list">${todos.map((todo) => renderTodoItem(todo, speakerAliases)).join("") || "<div class=\"note\">Bulunamadı.</div>"}</div>
    <details class="report-section" open>
      <summary>Yönetici Özeti</summary>
      <ul class="list">${(report.executive_summary || []).map((item) => `<li>[${item.time}] ${escapeHtml(item.text)}</li>`).join("") || "<li>Bulunamadı.</li>"}</ul>
    </details>
    <div class="metric-grid">
      <div class="metric"><strong>${healthData.health_score ?? 0}</strong><span>Dinamik sinyali</span></div>
      <div class="metric"><strong>${healthData.speaker_count ?? 0}</strong><span>Konuşmacı</span></div>
      <div class="metric"><strong>${todos.length}</strong><span>To-do</span></div>
      <div class="metric"><strong>${topics.length}</strong><span>Konu</span></div>
    </div>
    <details class="report-section">
      <summary>Konuşmacılar ve Kimlik Önerileri</summary>
      <h3>Konuşmacı Duyguları</h3>
      ${renderSpeakerAliasEditor(speakerSentiments, speakerAliases)}
      <h3>Konuşmacı Kimlik Önerileri</h3>
      ${renderSpeakerIdentitySuggestions(identitySuggestions, speakerAliases)}
    </details>
    <details class="report-section">
      <summary>Grafikler ve Konu Zaman Çizelgesi</summary>
    <div class="dashboard-grid">
      <section class="dash-block">
        <h3>Konuşmacı Dağılımı</h3>
        ${renderSpeakerBars(healthData.speaker_share_percent || {}, speakerAliases)}
      </section>
      <section class="dash-block">
        <h3>Etkileşim Grafiği</h3>
        ${renderInteractionGraph(network, speakerAliases)}
      </section>
      <section class="dash-block wide-block">
        <h3>Konu Zaman Çizelgesi</h3>
        ${renderTopicTimeline(topics)}
      </section>
    </div>
      <h3>Etkileşim</h3>
      <div>Dominant konuşmacı: ${escapeHtml(displaySpeaker(network.dominant_speaker || "Bulunamadı", speakerAliases))}</div>
    </details>
    <details class="report-section">
      <summary>Döküm</summary>
      ${renderTranscript(transcript, speakerAliases)}
    </details>
  `;
}

function renderExportActions(meetingId) {
  if (!meetingId) {
    return "";
  }

  return `
    <div class="export-actions">
      <a href="/api/reports/${encodeURIComponent(meetingId)}/export/md">Markdown indir</a>
      <a href="/api/reports/${encodeURIComponent(meetingId)}/export/json">JSON indir</a>
    </div>
  `;
}

function displaySpeaker(speaker, aliases = {}) {
  return aliases[speaker] || speaker;
}

function renderSpeakerAliasEditor(speakerSentiments, aliases) {
  const speakers = Object.keys(speakerSentiments);
  if (!speakers.length) {
    return `<div class="note">Konuşmacı bulunamadı.</div>`;
  }

  return `
    <div class="speaker-alias-list">
      ${speakers.map((speaker) => `
        <div class="speaker-alias-item">
          <div>
            <strong>${escapeHtml(displaySpeaker(speaker, aliases))}</strong>
            <span>${escapeHtml(speaker)} | ${escapeHtml(speakerSentiments[speaker])}</span>
          </div>
          <input class="speaker-alias-input" data-speaker="${escapeHtml(speaker)}" value="${escapeHtml(aliases[speaker] || "")}" placeholder="İsim ver" />
          <button class="speaker-alias-save" data-speaker="${escapeHtml(speaker)}" type="button">Kaydet</button>
        </div>
      `).join("")}
    </div>
  `;
}

function renderSpeakerIdentitySuggestions(suggestions, aliases) {
  const pending = suggestions.filter((suggestion) => suggestion.status === "pending");
  const history = suggestions.filter((suggestion) => suggestion.status !== "pending").slice(0, 4);

  return `
    <div class="identity-actions">
      <button class="speaker-identity-process" type="button">Kimlik önerilerini güncelle</button>
      <span class="note">Geçmiş isimlendirilmiş ses profilleriyle karşılaştırır.</span>
    </div>
    <div class="identity-list">
      ${pending.map((suggestion) => renderIdentitySuggestion(suggestion, aliases)).join("") || "<div class=\"note\">Bekleyen öneri yok. Önce bir konuşmacıya isim verip sonraki toplantıyı işle.</div>"}
      ${history.length ? `<div class="identity-history">${history.map((suggestion) => `
        <span>${escapeHtml(suggestion.speaker_label)} -> ${escapeHtml(suggestion.suggested_name)} (${escapeHtml(suggestion.status)}, %${Math.round(Number(suggestion.score || 0) * 100)})</span>
      `).join("")}</div>` : ""}
    </div>
  `;
}

function renderIdentitySuggestion(suggestion, aliases) {
  const score = Math.round(Number(suggestion.score || 0) * 100);
  const currentName = displaySpeaker(suggestion.speaker_label, aliases);
  return `
    <div class="identity-item">
      <div>
        <strong>${escapeHtml(currentName)} için olası eşleşme: ${escapeHtml(suggestion.suggested_name)}</strong>
        <span>${escapeHtml(suggestion.speaker_label)} | güven: %${score}</span>
      </div>
      <button class="identity-accept" data-suggestion-id="${escapeHtml(suggestion.id)}" type="button">Eşleştir</button>
    </div>
  `;
}

function renderTodoItem(todo, aliases = {}) {
  return `
    <div class="todo-item">
      <div>
        <strong>${escapeHtml(todo.id)} | ${escapeHtml(todo.priority)} | ${escapeHtml(displaySpeaker(todo.owner, aliases))}</strong>
        <span>${escapeHtml(cleanTodoTask(todo.task))}</span>
      </div>
      <select class="todo-status" data-todo-id="${escapeHtml(todo.id)}">
        ${["open", "done", "ignored"].map((status) => `
          <option value="${status}" ${todo.status === status ? "selected" : ""}>${status}</option>
        `).join("")}
      </select>
    </div>
  `;
}

function cleanTodoTask(task) {
  const text = String(task || "").trim();
  const lower = text.toLocaleLowerCase("tr-TR");
  if (lower.includes("şikayet talebinizi oluşturdum") || lower.includes("şikayet talebi")) {
    return "Şikayet kaydı oluşturuldu.";
  }
  if (lower.includes("talebinizi oluşturuyorum") || lower.includes("talep oluştur")) {
    return "Talep kaydı oluşturulacak.";
  }
  if (lower.includes("müdahale sağlanacak")) {
    return "İlgili ekip müdahale sağlayacak.";
  }
  if (lower.includes("müdahale talep") || lower.includes("talep edilmektedir")) {
    return "Müdahale talebi ilgili ekibe iletilecek.";
  }
  return text;
}

function renderSpeakerBars(speakerShare, aliases = {}) {
  const entries = Object.entries(speakerShare);
  if (!entries.length) {
    return `<div class="note">Konuşmacı dağılımı yok.</div>`;
  }

  return `
    <div class="bar-list">
      ${entries.map(([speaker, percent]) => `
        <div class="bar-row">
          <div class="bar-label">${escapeHtml(displaySpeaker(speaker, aliases))}</div>
          <div class="bar-track"><div class="bar-fill" style="width:${Number(percent) || 0}%"></div></div>
          <div class="bar-value">%${escapeHtml(percent)}</div>
        </div>
      `).join("")}
    </div>
  `;
}

function renderInteractionGraph(network, aliases = {}) {
  const nodes = Object.keys(network.nodes || {});
  const edges = network.edges || [];
  if (!nodes.length) {
    return `<div class="note">Etkileşim verisi yok.</div>`;
  }

  const width = 520;
  const height = 260;
  const centerX = width / 2;
  const centerY = height / 2;
  const radius = Math.min(width, height) / 2 - 52;
  const positions = {};

  nodes.forEach((node, index) => {
    const angle = (2 * Math.PI * index) / nodes.length - Math.PI / 2;
    positions[node] = {
      x: centerX + radius * Math.cos(angle),
      y: centerY + radius * Math.sin(angle),
    };
  });

  const edgeMarkup = edges.map((edge) => {
    const source = positions[edge.source];
    const target = positions[edge.target];
    if (!source || !target) return "";
    const width = Math.max(1.5, Math.min(8, edge.turn_transitions));
    const color = edge.fast_transitions > 0 ? "#b42318" : "#667085";
    const midX = (source.x + target.x) / 2;
    const midY = (source.y + target.y) / 2;
    return `
      <line x1="${source.x}" y1="${source.y}" x2="${target.x}" y2="${target.y}" stroke="${color}" stroke-width="${width}" stroke-opacity="0.72" />
      <text x="${midX}" y="${midY - 6}" text-anchor="middle" class="graph-edge-label">${edge.turn_transitions}/${edge.fast_transitions}</text>
    `;
  }).join("");

  const nodeMarkup = nodes.map((node) => {
    const pos = positions[node];
    const stats = network.nodes[node] || {};
    const size = Math.max(18, Math.min(42, 18 + (stats.talk_time_seconds || 0) / 8));
    const isDominant = node === network.dominant_speaker;
    const label = displaySpeaker(node, aliases);
    return `
      <circle cx="${pos.x}" cy="${pos.y}" r="${size}" class="${isDominant ? "graph-node dominant" : "graph-node"}" />
      <text x="${pos.x}" y="${pos.y + 4}" text-anchor="middle" class="graph-node-label">${escapeHtml(shortSpeakerLabel(label))}</text>
    `;
  }).join("");

  return `
    <svg class="interaction-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Konuşmacı etkileşim grafiği">
      ${edgeMarkup}
      ${nodeMarkup}
    </svg>
    <div class="legend">
      <span><i class="legend-line normal"></i> geçiş</span>
      <span><i class="legend-line fast"></i> hızlı geçiş</span>
      <span>etiket: toplam/hızlı</span>
    </div>
  `;
}

function shortSpeakerLabel(label) {
  if (!label) return "";
  if (label.startsWith("SPEAKER_")) return label.replace("SPEAKER_", "S");
  return label.length > 12 ? `${label.slice(0, 11)}.` : label;
}

function renderTranscript(transcript, aliases = {}) {
  if (!transcript.length) {
    return `<div class="note">Döküm yok.</div>`;
  }

  return `
    <div class="transcript-list">
      ${transcript.map((segment) => `
        <div class="transcript-item">
          <div class="transcript-meta">
            <strong>${escapeHtml(displaySpeaker(segment.speaker, aliases))}</strong>
            <span>${escapeHtml(formatSeconds(segment.start))} - ${escapeHtml(formatSeconds(segment.end))}</span>
          </div>
          <div class="transcript-text">${escapeHtml(segment.text)}</div>
        </div>
      `).join("")}
    </div>
  `;
}

function formatSeconds(value) {
  const seconds = Math.max(0, Math.floor(Number(value) || 0));
  const minutes = Math.floor(seconds / 60);
  const remainder = seconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(remainder).padStart(2, "0")}`;
}

function renderTopicTimeline(topics) {
  if (!topics.length) {
    return `<div class="note">Konu zaman çizelgesi yok.</div>`;
  }

  return `
    <div class="topic-timeline">
      ${topics.map((topic) => `
        <div class="topic-item">
          <div class="topic-time">${escapeHtml(topic.start)} - ${escapeHtml(topic.end)}</div>
          <div class="topic-title">${escapeHtml(topic.title)}</div>
          <div class="topic-keywords">${(topic.keywords || []).map(escapeHtml).join(", ")}</div>
        </div>
      `).join("")}
    </div>
  `;
}

function renderReports(reports) {
  reportsList.innerHTML = reports.map((report) => {
    const meetingId = (report.meeting || "").split(/[\\/]/).pop()?.replace(/\.[^.]+$/, "");
    return `
      <button class="report-item ${meetingId === currentMeetingId ? "active" : ""}" data-meeting-id="${escapeHtml(meetingId)}">
        <strong>${escapeHtml(meetingId || report.meeting)}</strong>
        <span>${report.speaker_count} konuşmacı | skor ${report.health_score} | ${report.todo_count} todo | ${report.topic_count} konu</span>
      </button>
    `;
  }).join("") || `<div class="note">Henüz rapor yok.</div>`;

  reportsList.querySelectorAll(".report-item").forEach((button) => {
    button.addEventListener("click", async () => {
      try {
        const report = await requestJson(`/api/reports/${encodeURIComponent(button.dataset.meetingId)}`);
        renderReport(report);
      } catch (error) {
        showError(error);
      }
    });
  });
  markActiveReport();
}

async function refreshReports({ autoOpenLatest = false } = {}) {
  try {
    const reports = await requestJson("/api/reports");
    renderReports(reports);
    if (autoOpenLatest && !currentMeetingId && reports.length) {
      const first = reports[0];
      const meetingId = first.meeting_id || (first.meeting || "").split(/[\\/]/).pop()?.replace(/\.[^.]+$/, "");
      if (meetingId) {
        const report = await requestJson(`/api/reports/${encodeURIComponent(meetingId)}`);
        renderReport(report);
      }
    }
  } catch {
    reportsList.innerHTML = `<div class="error">Raporlar yüklenemedi.</div>`;
  }
}

function markActiveReport() {
  reportsList.querySelectorAll(".report-item").forEach((button) => {
    button.classList.toggle("active", button.dataset.meetingId === currentMeetingId);
  });
}

result.addEventListener("change", async (event) => {
  if (!event.target.classList.contains("todo-status") || !currentMeetingId) {
    return;
  }

  try {
    await requestJson(
      `/api/reports/${encodeURIComponent(currentMeetingId)}/todos/${encodeURIComponent(event.target.dataset.todoId)}/status`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: event.target.value }),
      }
    );
  } catch (error) {
    showError(error);
  }
});

result.addEventListener("click", async (event) => {
  if (!currentMeetingId) {
    return;
  }

  if (event.target.classList.contains("speaker-identity-process")) {
    try {
      event.target.disabled = true;
      event.target.textContent = "İşleniyor...";
      const data = await requestJson(
        `/api/reports/${encodeURIComponent(currentMeetingId)}/speaker-identity/process`,
        { method: "POST" }
      );
      renderReport(data.report);
    } catch (error) {
      showError(error);
    }
    return;
  }

  if (event.target.classList.contains("identity-accept")) {
    try {
      const data = await requestJson(
        `/api/reports/${encodeURIComponent(currentMeetingId)}/speaker-identity/suggestions/${encodeURIComponent(event.target.dataset.suggestionId)}/accept`,
        { method: "POST" }
      );
      renderReport(data.report);
    } catch (error) {
      showError(error);
    }
    return;
  }

  if (!event.target.classList.contains("speaker-alias-save")) {
    return;
  }

  const speaker = event.target.dataset.speaker;
  const input = result.querySelector(`.speaker-alias-input[data-speaker="${CSS.escape(speaker)}"]`);
  const displayName = input?.value.trim();
  if (!displayName) {
    showError("Konuşmacı adı boş olamaz.");
    return;
  }

  try {
    await requestJson(
      `/api/reports/${encodeURIComponent(currentMeetingId)}/speakers/${encodeURIComponent(speaker)}/alias`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_name: displayName }),
      }
    );
    const report = await requestJson(`/api/reports/${encodeURIComponent(currentMeetingId)}`);
    renderReport(report);
  } catch (error) {
    showError(error);
  }
});

function renderSearch(data) {
  summaryMeta.textContent = "Arama sonucu";
  result.classList.remove("empty");
  result.innerHTML = `
    <p>${escapeHtml(data.answer)}</p>
    <ul class="list">
      ${(data.sources || []).map((source) => `
        <li><strong>${source.score}</strong> | ${escapeHtml(source.meeting)} [${source.time}] ${escapeHtml(source.speaker)}: ${escapeHtml(source.text)}${renderSourceMeta(source)}</li>
      `).join("") || "<li>Kaynak bulunamadı.</li>"}
    </ul>
  `;
}

function renderSourceMeta(source) {
  const todoStatuses = source.todo_statuses || [];
  const parts = [];
  if (todoStatuses.length) parts.push(`todo: ${todoStatuses.join(", ")}`);
  if (source.indexed_at) parts.push(`index: ${source.indexed_at.slice(0, 10)}`);
  return parts.length ? ` <span class="source-meta">(${escapeHtml(parts.join(" | "))})</span>` : "";
}

function showError(error) {
  result.classList.remove("empty");
  result.innerHTML = `<div class="error">${escapeHtml(error.message || error)}</div>`;
}

function renderAnalysisLoading(fileName) {
  result.classList.remove("empty");
  result.innerHTML = `
    <div class="loading-card">
      <strong>${escapeHtml(fileName)} analiz ediliyor</strong>
      <span>Bu işlem model yükleme ve ses uzunluğuna göre biraz sürebilir.</span>
      <ol>
        <li>Ses dosyası hazırlanıyor</li>
        <li>Konuşmacılar ayrıştırılıyor</li>
        <li>Metin dökümü çıkarılıyor</li>
        <li>Özet ve to-do list oluşturuluyor</li>
        <li>Rapor kaydediliyor</li>
      </ol>
    </div>
  `;
}

function updateSelectedFileName() {
  const file = audioFileInput.files?.[0];
  fileName.textContent = file ? file.name : "Henüz dosya seçilmedi";
}

audioFileInput.addEventListener("change", updateSelectedFileName);

["dragenter", "dragover"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.add("dragging");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.remove("dragging");
  });
});

dropzone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files?.[0];
  if (!file) {
    return;
  }
  if (file.type && !file.type.startsWith("audio/")) {
    showError("Lütfen bir ses dosyası seç.");
    return;
  }

  const transfer = new DataTransfer();
  transfer.items.add(file);
  audioFileInput.files = transfer.files;
  updateSelectedFileName();
});

document.querySelector("#uploadForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const submitButton = event.target.querySelector("button[type='submit']");
  const file = audioFileInput.files[0];
  if (!file) {
    showError("Ses dosyası seç.");
    return;
  }

  const formData = new FormData();
  formData.append("file", file);
  summaryMeta.textContent = "Analiz çalışıyor...";
  renderAnalysisLoading(file.name);
  if (submitButton) {
    submitButton.disabled = true;
    submitButton.textContent = "Analiz ediliyor...";
  }

  try {
    const data = await requestJson("/api/analyze", {
      method: "POST",
      body: formData,
    });
    renderReport(data.report);
    await refreshReports();
  } catch (error) {
    showError(error);
  } finally {
    if (submitButton) {
      submitButton.disabled = false;
      submitButton.textContent = "Analiz Et";
    }
  }
});

document.querySelector("#searchBtn").addEventListener("click", async () => {
  const q = document.querySelector("#searchInput").value.trim();
  const backend = document.querySelector("#backend").value;
  const meetingFilter = document.querySelector("#meetingFilter").value.trim();
  const speakerFilter = document.querySelector("#speakerFilter").value.trim();
  const todoStatusFilter = document.querySelector("#todoStatusFilter").value;
  const dateFromFilter = document.querySelector("#dateFromFilter").value;
  const dateToFilter = document.querySelector("#dateToFilter").value;
  if (!q) {
    showError("Arama metni gir.");
    return;
  }

  try {
    const params = new URLSearchParams({ q, backend });
    if (meetingFilter) params.set("meeting_id", meetingFilter);
    if (speakerFilter) params.set("speaker", speakerFilter);
    if (todoStatusFilter) params.set("todo_status", todoStatusFilter);
    if (dateFromFilter) params.set("date_from", `${dateFromFilter}T00:00:00Z`);
    if (dateToFilter) params.set("date_to", `${dateToFilter}T23:59:59Z`);
    const data = await requestJson(`/api/search?${params.toString()}`);
    renderSearch(data);
  } catch (error) {
    showError(error);
  }
});

document.querySelector("#localIndexBtn").addEventListener("click", async () => {
  try {
    const data = await requestJson("/api/index/local", { method: "POST" });
    result.innerHTML = `Local index hazır: ${data.segment_count} segment`;
  } catch (error) {
    showError(error);
  }
});

document.querySelector("#elasticIndexBtn").addEventListener("click", async () => {
  try {
    const data = await requestJson("/api/index/elastic", { method: "POST" });
    result.innerHTML = `Elastic index hazır: ${data.report_count} rapor, ${data.segment_count} segment`;
  } catch (error) {
    showError(error);
  }
});

document.querySelector("#rtSendBtn").addEventListener("click", async () => {
  const meetingId = document.querySelector("#rtMeeting").value.trim();
  const payload = {
    start: Date.now() / 1000,
    end: Date.now() / 1000 + 3,
    speaker: document.querySelector("#rtSpeaker").value.trim(),
    text: document.querySelector("#rtText").value.trim(),
    sentiment: "N/A",
  };

  try {
    const data = await requestJson(`/api/realtime/${encodeURIComponent(meetingId)}/segment`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    rtEvents.innerHTML = `
      <div>Segment eklendi: ${escapeHtml(data.segment.speaker)} - ${escapeHtml(data.segment.text)}</div>
      <ul class="list">
        ${(data.events || []).map((event) => `<li>${event.type}: ${escapeHtml(event.todo.owner)} - ${escapeHtml(event.todo.task)}</li>`).join("") || "<li>Yeni event yok.</li>"}
      </ul>
    `;
  } catch (error) {
    rtEvents.innerHTML = `<div class="error">${escapeHtml(error.message)}</div>`;
  }
});

requestJson("/api/health")
  .then((data) => {
    health.innerHTML = `
      API ${escapeHtml(data.status)} |
      Elastic <span class="${data.elastic_status === "ok" ? "ok" : "error"}">${escapeHtml(data.elastic_status)}</span>
    `;
  })
  .catch(() => {
    health.textContent = "API unavailable";
  });

refreshReports({ autoOpenLatest: true });
