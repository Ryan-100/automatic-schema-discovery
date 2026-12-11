/* Lit2DB Reactive Frontend Controller (SSE + Persistent State) */

const state = {
  config: null,
  projects: [],
  activeProjectId: localStorage.getItem("lit2db_active_project") || null,
  detail: null,
  dbTables: [],
  selectedDbTable: null,
  eventSource: null,
  logsExpanded: false,
};

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let val = Number(bytes);
  while (val >= 1024 && i < units.length - 1) {
    val /= 1024;
    i += 1;
  }
  return `${val.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function toast(message, kind = "info") {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = message;
  $("toast-container").appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const msg = (data && data.detail) || (data && data.error) || (typeof data === "string" ? data : `HTTP ${res.status}`);
    throw new Error(msg);
  }
  return data;
}

// ------------------------------------------------------------------
// Config & Quota UI
// ------------------------------------------------------------------
async function loadConfig() {
  state.config = await apiFetch("/api/config");
  renderConfigAndQuota(state.config, state.config.quota);
}

function renderConfigAndQuota(cfg, quota) {
  if (cfg) {
    const dot = $("api-status-dot");
    dot.classList.toggle("ok", Boolean(cfg.api_key_configured));
    $("api-status-label").textContent = cfg.api_key_configured
      ? `API Ready (${cfg.model})`
      : "Set API Key";
    $("settings-key-status").textContent = cfg.api_key_configured
      ? `Configured (${cfg.api_key_masked})`
      : "Not set";
    $("settings-base-url").value = cfg.base_url || "";
    $("settings-model").value = cfg.model || "";
  }
  if (quota) {
    const pct = Math.min(100, (quota.used / Math.max(1, quota.limit)) * 100);
    $("quota-text").textContent = `${quota.used} / ${quota.limit}`;
    $("quota-bar").style.width = `${pct}%`;
    $("quota-bar").style.background = quota.remaining === 0 ? "var(--danger)" : pct > 80 ? "var(--warn)" : "var(--primary)";
    $("quota-remaining-note").textContent =
      quota.remaining === 0
        ? "Demo extraction limit reached"
        : `${quota.remaining} paper extraction slot(s) remaining`;
  }
}

// ------------------------------------------------------------------
// Projects List & Selection
// ------------------------------------------------------------------
async function loadProjects() {
  const data = await apiFetch("/api/projects");
  state.projects = data.projects || [];
  renderConfigAndQuota(null, data.quota);
  renderProjectList();

  if (state.activeProjectId && state.projects.some((p) => p.project_id === state.activeProjectId)) {
    await selectProject(state.activeProjectId);
  } else if (state.projects.length > 0) {
    await selectProject(state.projects[0].project_id);
  } else {
    state.activeProjectId = null;
    state.detail = null;
    $("empty-state").classList.remove("hidden");
    $("workspace-view").classList.add("hidden");
  }
}

function renderProjectList() {
  const box = $("project-list");
  if (!state.projects.length) {
    box.innerHTML = `<div class="empty-hint">No projects yet. Click "+ New Research Project" to begin.</div>`;
    return;
  }
  box.innerHTML = state.projects
    .map((p) => {
      const active = p.project_id === state.activeProjectId ? "active" : "";
      const dbBadge = p.db_ready ? `${p.db_total_rows} rows` : p.has_schema ? `${p.schema_table_count} tables` : "Draft";
      return `
        <div class="project-item ${active}" data-project-id="${escapeHtml(p.project_id)}">
          <div class="project-item-title">${escapeHtml(p.name)}</div>
          <div class="project-item-meta">
            <span>${p.paper_count} PDF(s)</span>
            <span>&middot;</span>
            <span>${escapeHtml(dbBadge)}</span>
          </div>
        </div>`;
    })
    .join("");

  box.querySelectorAll(".project-item").forEach((el) => {
    el.addEventListener("click", () => selectProject(el.dataset.projectId));
  });
}

async function selectProject(projectId) {
  state.activeProjectId = projectId;
  localStorage.setItem("lit2db_active_project", projectId);
  renderProjectList();
  await refreshActiveProject();
  connectSSE(projectId);
}

async function refreshActiveProject() {
  if (!state.activeProjectId) return;
  const detail = await apiFetch(`/api/projects/${state.activeProjectId}`);
  state.detail = detail;
  renderConfigAndQuota(null, detail.quota);
  $("empty-state").classList.add("hidden");
  $("workspace-view").classList.remove("hidden");

  renderWorkspaceHeader(detail.project);
  renderStepper(detail);
  renderPapers(detail.papers || []);
  renderSchema(detail.schema);
  renderQaHistory(detail.qa_history || []);
  renderLatestJob((detail.jobs && detail.jobs[0]) || null);

  if (detail.project.db_ready) {
    await loadDbTables();
  } else {
    state.dbTables = [];
    renderDbTables();
  }
}

function renderWorkspaceHeader(proj) {
  $("proj-name-input").value = proj.name || "";
  $("proj-question-input").value = proj.question || "";
}

function renderStepper(detail) {
  const proj = detail.project;
  const papers = detail.papers || [];
  const latestJob = (detail.jobs && detail.jobs[0]) || null;
  const running = latestJob && latestJob.status === "running";

  $("step-1-meta").textContent = `${papers.length}`;
  $("step-1").className = `step-chip ${papers.length > 0 ? "done" : ""}`;

  $("step-2-meta").textContent = proj.has_schema ? `${proj.schema_table_count} tables` : "Not run";
  $("step-2").className = `step-chip ${running && latestJob.stage === "stage1" ? "active" : proj.has_schema ? "done" : ""}`;

  $("step-3-meta").textContent = proj.db_ready ? `${proj.db_paper_count}/${papers.length} papers` : "Not built";
  $("step-3").className = `step-chip ${running && latestJob.stage === "stage2" ? "active" : proj.db_ready ? "done" : ""}`;

  const qaCount = (detail.qa_history || []).length;
  $("step-4-meta").textContent = `${qaCount}`;
  $("step-4").className = `step-chip ${running && latestJob.stage === "stage3" ? "active" : qaCount > 0 ? "done" : ""}`;

  const unextracted = papers.some((p) => p.status !== "extracted");
  $("btn-run-stage1").disabled = Boolean(running || papers.length === 0);
  $("btn-run-stage2").disabled = Boolean(running || !proj.has_schema || papers.length === 0);
  $("btn-run-stage2").textContent =
    proj.db_ready && unextracted ? "Resume Stage 2: Extract Remaining" : "Run Stage 2: Extract Papers";
  $("btn-cancel-job").classList.toggle("hidden", !running);
  $("btn-ask-qa").disabled = Boolean(running || !proj.db_ready);
  $("qa-inline-hint").textContent = proj.db_ready
    ? `Database ready: ${proj.db_paper_count} paper(s), ${proj.db_total_rows} rows, ${proj.db_fk_errors} FK errors.`
    : "Complete Stage 1 and Stage 2 before asking questions.";
}

// ------------------------------------------------------------------
// SSE Reactive Streaming
// ------------------------------------------------------------------
function connectSSE(projectId) {
  if (state.eventSource) {
    state.eventSource.close();
    state.eventSource = null;
  }
  const es = new EventSource(`/api/projects/${projectId}/events`);
  state.eventSource = es;

  es.addEventListener("job_update", (ev) => {
    const job = JSON.parse(ev.data);
    renderLatestJob(job);
    if (job.detail && job.detail.quota) {
      renderConfigAndQuota(null, job.detail.quota);
    }
    if (job.stage === "stage2" && job.detail && job.detail.active_paper) {
      refreshPapersOnly();
    }
  });

  es.addEventListener("job_completed", async (ev) => {
    const payload = JSON.parse(ev.data);
    renderLatestJob(payload.job);
    toast(payload.job.current_action || "Stage completed!", "success");
    await refreshActiveProject();
    await loadProjectsListSilent();
  });

  es.addEventListener("job_failed", async (ev) => {
    const payload = JSON.parse(ev.data);
    renderLatestJob(payload.job);
    toast(payload.error || "Job stopped.", "error");
    await refreshActiveProject();
    await loadProjectsListSilent();
  });

  es.addEventListener("state_refresh", async (ev) => {
    const payload = JSON.parse(ev.data);
    if (payload.quota) renderConfigAndQuota(null, payload.quota);
  });
}

async function loadProjectsListSilent() {
  const data = await apiFetch("/api/projects");
  state.projects = data.projects || [];
  renderConfigAndQuota(null, data.quota);
  renderProjectList();
}

async function refreshPapersOnly() {
  if (!state.activeProjectId) return;
  try {
    const detail = await apiFetch(`/api/projects/${state.activeProjectId}`);
    state.detail = detail;
    renderPapers(detail.papers || []);
  } catch (_) {}
}

function renderLatestJob(job) {
  const banner = $("activity-banner");
  if (!job) {
    banner.classList.add("hidden");
    return;
  }
  banner.classList.remove("hidden", "failed", "completed");
  const status = (job.status || "running").toLowerCase();
  if (status === "failed" || status === "cancelled" || status === "interrupted") {
    banner.classList.add("failed");
  } else if (status === "completed") {
    banner.classList.add("completed");
  }

  $("activity-spinner").classList.toggle("hidden", status !== "running");
  const badge = $("activity-badge");
  badge.textContent = `${(job.stage || "").toUpperCase()} · ${status.toUpperCase()}`;
  badge.className = `badge ${
    status === "running" ? "badge-info" : status === "completed" ? "badge-ok" : "badge-err"
  }`;
  $("activity-text").textContent = job.current_action || "Processing...";
  const pct = Math.round(Number(job.progress || 0));
  $("activity-pct").textContent = `${pct}%`;
  $("activity-progress-fill").style.width = `${pct}%`;

  const logsBox = $("activity-logs");
  const logs = job.logs || [];
  if (logs.length) {
    logsBox.innerHTML = logs
      .map((l) => `<div class="log-line">[${escapeHtml((l.ts || "").slice(11, 19))}] ${escapeHtml(l.msg)}</div>`)
      .join("");
    logsBox.scrollTop = logsBox.scrollHeight;
  } else {
    logsBox.innerHTML = `<div class="log-line">No log entries yet.</div>`;
  }
  logsBox.classList.toggle("hidden", !state.logsExpanded);
  $("btn-cancel-job").classList.toggle("hidden", status !== "running");
}

// ------------------------------------------------------------------
// Papers Rendering & Upload
// ------------------------------------------------------------------
function statusBadgeHtml(status, err) {
  const map = {
    uploaded: ["badge-neutral", "Pending"],
    extracting: ["badge-info", "Extracting..."],
    extracted: ["badge-ok", "Extracted"],
    quota_blocked: ["badge-warn", "Quota Limit"],
    failed: ["badge-err", "Failed"],
  };
  const [cls, label] = map[status] || ["badge-neutral", status || "Unknown"];
  const titleAttr = err ? ` title="${escapeHtml(err)}"` : "";
  return `<span class="badge ${cls}"${titleAttr}>${escapeHtml(label)}</span>`;
}

function renderPapers(papers) {
  $("papers-count-label").textContent = String(papers.length);
  const extractedCount = papers.filter((p) => p.status === "extracted").length;
  $("papers-summary-meta").textContent = papers.length
    ? `${extractedCount} extracted · ${papers.length - extractedCount} pending/other`
    : "";

  const tbody = $("papers-tbody");
  if (!papers.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-cell">No PDFs uploaded yet. Drop files above to start.</td></tr>`;
    return;
  }
  tbody.innerHTML = papers
    .map(
      (p) => `
      <tr>
        <td>
          <strong>${escapeHtml(p.filename)}</strong>
          ${p.last_error ? `<div class="panel-meta" style="color:var(--danger)">${escapeHtml(p.last_error)}</div>` : ""}
        </td>
        <td>${p.page_count}</td>
        <td>${formatBytes(p.size_bytes)}</td>
        <td>${statusBadgeHtml(p.status, p.last_error)}</td>
        <td>${p.extracted_rows || 0}</td>
        <td class="text-right">
          <button class="btn btn-ghost btn-xs" data-view-pdf="${escapeHtml(p.paper_id)}" data-pdf-name="${escapeHtml(p.filename)}">View PDF</button>
          <button class="btn btn-danger-ghost btn-xs" data-del-paper="${escapeHtml(p.paper_id)}">Remove</button>
        </td>
      </tr>`
    )
    .join("");

  tbody.querySelectorAll("[data-view-pdf]").forEach((btn) => {
    btn.addEventListener("click", () => {
      $("pdf-modal-title").textContent = btn.dataset.pdfName;
      $("pdf-iframe").src = `/api/projects/${state.activeProjectId}/papers/${btn.dataset.viewPdf}/pdf`;
      openModal("modal-pdf");
    });
  });

  tbody.querySelectorAll("[data-del-paper]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!confirm("Remove this PDF from the project? Note: removing a paper does not refund global extraction quota.")) return;
      try {
        await apiFetch(`/api/projects/${state.activeProjectId}/papers/${btn.dataset.delPaper}`, { method: "DELETE" });
        toast("Paper removed.", "info");
        await refreshActiveProject();
        await loadProjectsListSilent();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}

async function handleFileUpload(fileList) {
  if (!state.activeProjectId || !fileList || !fileList.length) return;
  const form = new FormData();
  for (const f of fileList) form.append("files", f);

  const fb = $("upload-feedback");
  fb.classList.add("hidden");
  toast(`Uploading ${fileList.length} file(s)...`, "info");

  try {
    const res = await apiFetch(`/api/projects/${state.activeProjectId}/papers`, { method: "POST", body: form });
    const msgs = [];
    if (res.added.length) msgs.push(`Added ${res.added.length} PDF(s).`);
    if (res.duplicates.length) msgs.push(`Skipped ${res.duplicates.length} duplicate(s).`);
    if (res.rejected.length) {
      msgs.push(`Rejected ${res.rejected.length}: ` + res.rejected.map((r) => `${r.filename} (${r.reason})`).join("; "));
      fb.textContent = msgs.join(" ");
      fb.classList.remove("hidden");
    } else {
      toast(msgs.join(" ") || "Upload complete.", "success");
    }
    await refreshActiveProject();
    await loadProjectsListSilent();
  } catch (err) {
    toast(err.message, "error");
  }
}

// ------------------------------------------------------------------
// Schema Explorer
// ------------------------------------------------------------------
function renderSchema(schemaDoc) {
  const cards = $("schema-cards");
  const notesBox = $("schema-notes-box");
  const rawEl = $("schema-raw-json");
  const dlBtn = $("btn-download-schema");
  const toggleBtn = $("btn-toggle-schema-json");

  if (!schemaDoc || !schemaDoc.schema || !schemaDoc.schema.tables) {
    $("schema-meta").textContent = "Run Stage 1 to infer tables, columns, units, and foreign keys.";
    cards.innerHTML = `<div class="empty-card">No schema discovered yet. Upload PDFs and click "Run Stage 1: Discover Schema".</div>`;
    notesBox.classList.add("hidden");
    rawEl.classList.add("hidden");
    dlBtn.classList.add("hidden");
    toggleBtn.classList.add("hidden");
    return;
  }

  const tables = schemaDoc.schema.tables;
  const tableNames = Object.keys(tables);
  $("schema-meta").textContent = `${tableNames.length} tables · ${(schemaDoc.schema.relationships || []).length} relationships · Model: ${schemaDoc.model || "unknown"} (${schemaDoc.elapsed_seconds || 0}s)`;
  dlBtn.href = `/api/projects/${state.activeProjectId}/schema/download`;
  dlBtn.classList.remove("hidden");
  toggleBtn.classList.remove("hidden");
  rawEl.textContent = JSON.stringify(schemaDoc, null, 2);

  const notes = schemaDoc.schema.schema_notes || [];
  if (notes.length) {
    notesBox.innerHTML = `<strong>Schema Modeling Notes</strong><ul>${notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul>`;
    notesBox.classList.remove("hidden");
  } else {
    notesBox.classList.add("hidden");
  }

  cards.innerHTML = tableNames
    .map((tname) => {
      const t = tables[tname];
      const pk = (t.primary_key && t.primary_key.name) || "";
      const colsHtml = Object.entries(t.columns || {})
        .map(([cname, cdef]) => {
          const isPk = cname === pk;
          const isFk = cdef.type === "reference";
          const typeLabel = isFk
            ? `&rarr; ${escapeHtml(cdef.references || "ref")}`
            : escapeHtml(cdef.type || "text") + (cdef.unit ? ` [${escapeHtml(cdef.unit)}]` : "");
          return `
            <div class="col-row">
              <span class="col-name">${escapeHtml(cname)}${isPk ? ' <span class="badge badge-info">PK</span>' : ""}</span>
              <span class="col-type ${isFk ? "col-fk" : ""}">${typeLabel}</span>
            </div>`;
        })
        .join("");
      return `
        <div class="schema-card">
          <div class="schema-card-head">
            <span class="schema-card-title">${escapeHtml(tname)}</span>
            <span class="badge badge-neutral">${Object.keys(t.columns || {}).length} cols</span>
          </div>
          <div class="schema-card-desc">${escapeHtml(t.description || "")}</div>
          ${colsHtml}
        </div>`;
    })
    .join("");
}

// ------------------------------------------------------------------
// Database & SQL Console
// ------------------------------------------------------------------
async function loadDbTables() {
  if (!state.activeProjectId) return;
  const data = await apiFetch(`/api/projects/${state.activeProjectId}/db/tables`);
  state.dbTables = data.tables || [];
  renderDbTables();
}

function renderDbTables() {
  const proj = state.detail && state.detail.project;
  const dl = $("btn-download-db");
  const listEl = $("db-table-list");

  if (!proj || !proj.db_ready || !state.dbTables.length) {
    $("db-meta").textContent = "Run Stage 2 to populate SQLite records from your uploaded PDFs.";
    dl.classList.add("hidden");
    listEl.innerHTML = `<div class="empty-hint">No populated tables yet.</div>`;
    $("db-preview-wrap").innerHTML = `<div class="empty-cell">No database populated yet.</div>`;
    return;
  }

  $("db-meta").textContent = `${proj.db_paper_count} paper(s) · ${proj.db_total_rows} total rows · ${proj.db_fk_errors} foreign-key errors`;
  dl.href = `/api/projects/${state.activeProjectId}/db/download`;
  dl.classList.remove("hidden");

  if (!state.selectedDbTable || !state.dbTables.some((t) => t.name === state.selectedDbTable)) {
    state.selectedDbTable = state.dbTables[0].name;
  }

  listEl.innerHTML = state.dbTables
    .map(
      (t) => `
      <button class="db-table-btn ${t.name === state.selectedDbTable ? "active" : ""}" data-tbl="${escapeHtml(t.name)}">
        <span>${escapeHtml(t.name)}</span>
        <span class="badge badge-neutral">${t.row_count}</span>
      </button>`
    )
    .join("");

  listEl.querySelectorAll(".db-table-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedDbTable = btn.dataset.tbl;
      renderDbTables();
      previewTable(state.selectedDbTable);
    });
  });

  previewTable(state.selectedDbTable);
}

async function previewTable(tableName) {
  if (!tableName || !state.activeProjectId) return;
  const data = await apiFetch(`/api/projects/${state.activeProjectId}/db/table/${encodeURIComponent(tableName)}?limit=40`);
  $("db-preview-title").textContent = tableName;
  $("db-preview-meta").textContent = `Showing ${data.rows.length} of ${data.total_rows} row(s)`;
  $("db-preview-wrap").innerHTML = renderSimpleTable(data.columns, data.rows);
}

function renderSimpleTable(columns, rows) {
  if (!columns || !columns.length) return `<div class="empty-cell">No columns returned.</div>`;
  if (!rows || !rows.length) return `<div class="empty-cell">0 rows returned.</div>`;
  const thead = `<tr>${columns.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr>`;
  const tbody = rows
    .map(
      (r) =>
        `<tr>${columns
          .map((c) => `<td>${r[c] === null || r[c] === undefined ? '<span style="color:#94a3b8">NULL</span>' : escapeHtml(r[c])}</td>`)
          .join("")}</tr>`
    )
    .join("");
  return `<table class="data-table"><thead>${thead}</thead><tbody>${tbody}</tbody></table>`;
}

async function runCustomSql() {
  const sql = $("sql-input").value.trim();
  if (!sql) return;
  $("sql-status").textContent = "Running...";
  try {
    const res = await apiFetch(`/api/projects/${state.activeProjectId}/db/sql`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql }),
    });
    $("sql-status").textContent = `${res.rows.length} row(s)${res.truncated ? " (capped)" : ""}`;
    $("sql-result-wrap").innerHTML = renderSimpleTable(res.columns, res.rows);
  } catch (err) {
    $("sql-status").textContent = "";
    $("sql-result-wrap").innerHTML = `<div class="inline-alert">${escapeHtml(err.message)}</div>`;
  }
}

// ------------------------------------------------------------------
// Grounded Q&A History Rendering
// ------------------------------------------------------------------
function renderQaHistory(items) {
  const box = $("qa-history-list");
  if (!items.length) {
    box.innerHTML = `<div class="empty-card">No questions asked yet. Populate the SQLite database, then ask a scientific question above.</div>`;
    return;
  }

  box.innerHTML = items
    .map((qa) => {
      const gc = qa.grounding_check || {};
      const passed = Boolean(gc.checks_passed);
      const badgeCls = passed ? "badge-ok" : "badge-warn";
      const badgeTxt = passed
        ? `Verified (${gc.claims_verified || 0}/${gc.claims_total || 0} claims)`
        : `Needs Review (${gc.claims_verified || 0}/${gc.claims_total || 0} verified)`;

      const claimsHtml = (qa.claims || [])
        .map((c) => {
          const evChips = (c.evidence || [])
            .map((e) => {
              const loc = e.empty_result
                ? `${e.query_id}: empty result`
                : e.no_match
                ? `${e.query_id}: no match`
                : `${e.query_id}[${e.row_index}].${e.column}`;
              const val = e.resolved_value !== undefined ? ` = ${String(e.resolved_value).slice(0, 80)}` : "";
              return `<span class="ev-chip">${escapeHtml(loc + val)}</span>`;
            })
            .join("");
          return `
            <div class="claim-item">
              <div class="claim-top">
                <span class="badge ${c.support_type === "direct" ? "badge-info" : "badge-warn"}">${escapeHtml(c.support_type || "direct")}</span>
                <span class="badge ${c.verified ? "badge-ok" : "badge-err"}">${c.verified ? "Cited" : "Unverified"}</span>
              </div>
              <div class="claim-text">${escapeHtml(c.claim || "")}</div>
              ${c.reasoning ? `<div class="claim-reason">${escapeHtml(c.reasoning)}</div>` : ""}
              ${evChips ? `<div class="claim-evidence">${evChips}</div>` : ""}
            </div>`;
        })
        .join("");

      const limHtml =
        qa.limitations && qa.limitations.length
          ? `<div class="qa-limitations"><strong>Limitations:</strong> ${qa.limitations.map(escapeHtml).join(" · ")}</div>`
          : "";

      const queries = qa.query_results || [];
      const traceHtml = queries.length
        ? `<details class="sql-trace">
             <summary>Inspect ${queries.length} Executed SQL Query Trace(s)</summary>
             ${queries
               .map(
                 (q) => `
                 <div style="margin-top:8px">
                   <div><strong>${escapeHtml(q.query_id)}</strong> (${(q.rows || []).length} rows)</div>
                   <pre class="code-block" style="padding:8px;margin:4px 0">${escapeHtml(q.sql)}</pre>
                 </div>`
               )
               .join("")}
           </details>`
        : "";

      return `
        <article class="qa-card">
          <div class="qa-card-head">
            <div>
              <div class="qa-question">${escapeHtml(qa.question)}</div>
              <div class="panel-meta">${escapeHtml(qa.model)} · ${qa.elapsed_seconds}s · ${escapeHtml((qa.created_at || "").replace("T", " ").slice(0, 19))} UTC</div>
            </div>
            <span class="badge ${badgeCls}">${escapeHtml(badgeTxt)}</span>
          </div>
          <div class="claim-list">${claimsHtml}</div>
          ${limHtml}
          ${traceHtml}
        </article>`;
    })
    .join("");
}

// ------------------------------------------------------------------
// Modals & Event Wiring
// ------------------------------------------------------------------
function openModal(id) {
  $(id).classList.remove("hidden");
}
function closeModal(id) {
  $(id).classList.add("hidden");
  if (id === "modal-pdf") $("pdf-iframe").src = "about:blank";
}

function bindEvents() {
  document.querySelectorAll("[data-close]").forEach((el) => {
    el.addEventListener("click", () => closeModal(el.dataset.close));
  });

  $("btn-new-project").addEventListener("click", () => {
    $("new-proj-name").value = "";
    $("new-proj-question").value = "";
    openModal("modal-new-project");
    $("new-proj-name").focus();
  });
  $("btn-welcome-new").addEventListener("click", () => $("btn-new-project").click());

  $("form-new-project").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: $("new-proj-name").value.trim(),
          question: $("new-proj-question").value.trim(),
        }),
      });
      closeModal("modal-new-project");
      toast("Project created!", "success");
      state.activeProjectId = res.project.project_id;
      await loadProjects();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btn-save-project").addEventListener("click", async () => {
    if (!state.activeProjectId) return;
    try {
      await apiFetch(`/api/projects/${state.activeProjectId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: $("proj-name-input").value.trim(),
          question: $("proj-question-input").value.trim(),
        }),
      });
      $("save-indicator").textContent = "Saved";
      setTimeout(() => ($("save-indicator").textContent = ""), 1800);
      await loadProjectsListSilent();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btn-delete-project").addEventListener("click", async () => {
    if (!state.activeProjectId) return;
    if (!confirm("Delete this project and its extracted database? Note: global extraction quota (100 papers) is not refunded.")) return;
    try {
      await apiFetch(`/api/projects/${state.activeProjectId}`, { method: "DELETE" });
      toast("Project deleted.", "info");
      state.activeProjectId = null;
      localStorage.removeItem("lit2db_active_project");
      await loadProjects();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // Tabs
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      $(`tab-${tab.dataset.tab}`).classList.add("active");
    });
  });

  // Drop zone
  const dz = $("drop-zone");
  const fileInput = $("pdf-file-input");
  $("btn-browse-pdfs").addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  dz.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length) handleFileUpload(fileInput.files);
    fileInput.value = "";
  });
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files);
  });

  // Pipeline buttons
  $("btn-run-stage1").addEventListener("click", async () => {
    try {
      const res = await apiFetch(`/api/projects/${state.activeProjectId}/stage1`, { method: "POST" });
      renderLatestJob(res.job);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btn-run-stage2").addEventListener("click", async () => {
    try {
      const res = await apiFetch(`/api/projects/${state.activeProjectId}/stage2`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ concurrency: 3 }),
      });
      renderLatestJob(res.job);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btn-cancel-job").addEventListener("click", async () => {
    try {
      await apiFetch(`/api/projects/${state.activeProjectId}/cancel`, { method: "POST" });
      toast("Cancellation requested...", "info");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  $("btn-toggle-logs").addEventListener("click", () => {
    state.logsExpanded = !state.logsExpanded;
    $("activity-logs").classList.toggle("hidden", !state.logsExpanded);
  });

  $("btn-toggle-schema-json").addEventListener("click", () => {
    const raw = $("schema-raw-json");
    const cards = $("schema-cards");
    const showRaw = raw.classList.contains("hidden");
    raw.classList.toggle("hidden", !showRaw);
    cards.classList.toggle("hidden", showRaw);
    $("btn-toggle-schema-json").textContent = showRaw ? "Card View" : "Raw JSON";
  });

  $("btn-run-sql").addEventListener("click", runCustomSql);
  $("sql-input").addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") runCustomSql();
  });

  $("btn-ask-qa").addEventListener("click", async () => {
    const question = $("qa-input").value.trim();
    if (!question) return;
    try {
      const res = await apiFetch(`/api/projects/${state.activeProjectId}/qa`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      $("qa-input").value = "";
      renderLatestJob(res.job);
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // Settings Modal
  $("btn-open-settings").addEventListener("click", async () => {
    await loadConfig();
    $("settings-api-key").value = "";
    openModal("modal-settings");
  });

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = btn.dataset.preset;
      if (p === "orion") {
        $("settings-base-url").value = "https://api.orion.cmkl.ai/v1";
        $("settings-model").value = "Qwen 3.8-27B";
      } else if (p === "openai") {
        $("settings-base-url").value = "https://api.openai.com/v1";
        $("settings-model").value = "gpt-4o-mini";
      } else if (p === "openrouter") {
        $("settings-base-url").value = "https://openrouter.ai/api/v1";
        $("settings-model").value = "qwen/qwen-2.5-72b-instruct";
      }
    });
  });

  $("form-settings").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = await apiFetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          api_key: $("settings-api-key").value.trim() || null,
          base_url: $("settings-base-url").value.trim(),
          model: $("settings-model").value.trim(),
        }),
      });
      state.config = data;
      renderConfigAndQuota(data, data.quota);
      closeModal("modal-settings");
      toast("Runtime API settings updated.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

(async function init() {
  bindEvents();
  try {
    await loadConfig();
    await loadProjects();
  } catch (err) {
    toast(`Failed to initialize app: ${err.message}`, "error");
  }
})();
