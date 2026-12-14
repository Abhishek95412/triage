/* Interactive, local-browser-only GitHub Pages prototype. No filesystem or server access. */
(() => {
  "use strict";

  const STORAGE_KEY = "forensiscan-prototype-v1";
  const SEED_STATE = {
    selectedCaseId: "FS-2026-014",
    inventory: { document: 38, archive: 21, executable: 8, other: 20 },
    cases: [
      {
        id: "FS-2026-014",
        name: "Northwind laptop review",
        examiner: "A. Bhat",
        folder: "C:\\Evidence\\NW-Laptop-01",
        description: "Initial review of acquired workstation files.",
        created: "2026-12-10T09:30:00Z",
        lastScan: "2026-12-14T16:42:00Z",
        status: "complete",
        fileCount: 48,
      },
      {
        id: "FS-2026-013",
        name: "Finance share triage",
        examiner: "M. Chen",
        folder: "D:\\Cases\\FIN-Share",
        description: "Triage of a selected finance department share.",
        created: "2026-12-08T11:10:00Z",
        lastScan: "2026-12-13T13:05:00Z",
        status: "complete",
        fileCount: 23,
      },
      {
        id: "FS-2026-012",
        name: "Endpoint collection",
        examiner: "A. Bhat",
        folder: "C:\\Evidence\\Endpoint-22",
        description: "Small endpoint collection awaiting final review.",
        created: "2026-12-04T08:15:00Z",
        lastScan: "2026-12-12T10:24:00Z",
        status: "complete",
        fileCount: 16,
      },
    ],
    findings: [
      {
        id: "DEMO-F-0141",
        caseId: "FS-2026-014",
        name: "update_service.exe",
        extension: ".exe",
        path: "C:\\Evidence\\NW-Laptop-01\\ProgramData\\update_service.exe",
        category: "executable",
        size: 284672,
        modified: "2026-12-13T18:24:00Z",
        hash: "DEMO-HASH-0141",
        score: 100,
        reasons: ["Modified within the configured recent window (weight 0.45).", "Selected file type: executable (weight 0.55)."],
        status: "needs_review",
        notes: "",
      },
      {
        id: "DEMO-F-0142",
        caseId: "FS-2026-014",
        name: "Network_Notes.docx",
        extension: ".docx",
        path: "C:\\Evidence\\NW-Laptop-01\\Users\\Analyst\\Documents\\Network_Notes.docx",
        category: "document",
        size: 52608,
        modified: "2026-12-11T09:42:00Z",
        hash: "DEMO-HASH-0142",
        score: 100,
        reasons: ["Modified within the configured recent window (weight 0.45).", "Selected file type: document (weight 0.55)."],
        status: "needs_review",
        notes: "",
      },
      {
        id: "DEMO-F-0143",
        caseId: "FS-2026-014",
        name: "Device_Inventory.zip",
        extension: ".zip",
        path: "C:\\Evidence\\NW-Laptop-01\\Archive\\Device_Inventory.zip",
        category: "archive",
        size: 1842021,
        modified: "2026-10-28T15:10:00Z",
        hash: "DEMO-HASH-0143",
        score: 55,
        reasons: ["Not modified within the configured recent window (weight 0.45).", "Selected file type: archive (weight 0.55)."],
        status: "relevant",
        notes: "Retained for comparison with the device inventory.",
      },
      {
        id: "DEMO-F-0144",
        caseId: "FS-2026-014",
        name: "screen_capture.jpg",
        extension: ".jpg",
        path: "C:\\Evidence\\NW-Laptop-01\\Users\\Analyst\\Pictures\\screen_capture.jpg",
        category: "other",
        size: 409821,
        modified: "2026-12-12T12:06:00Z",
        hash: "DEMO-HASH-0144",
        score: 45,
        reasons: ["Modified within the configured recent window (weight 0.45).", "File type is not in the selected review set (weight 0.55)."],
        status: "needs_review",
        notes: "",
      },
      {
        id: "DEMO-F-0131",
        caseId: "FS-2026-013",
        name: "Invoice_Summary.pdf",
        extension: ".pdf",
        path: "D:\\Cases\\FIN-Share\\Archive\\Invoice_Summary.pdf",
        category: "document",
        size: 18422,
        modified: "2026-09-04T08:50:00Z",
        hash: "DEMO-HASH-0131",
        score: 55,
        reasons: ["Not modified within the configured recent window (weight 0.45).", "Selected file type: document (weight 0.55)."],
        status: "not_relevant",
        notes: "Routine historical invoice; no further action.",
      },
      {
        id: "DEMO-F-0121",
        caseId: "FS-2026-012",
        name: "meeting_audio.wav",
        extension: ".wav",
        path: "C:\\Evidence\\Endpoint-22\\Media\\meeting_audio.wav",
        category: "other",
        size: 2403140,
        modified: "2026-07-14T14:00:00Z",
        hash: "DEMO-HASH-0121",
        score: 0,
        reasons: ["Not modified within the configured recent window (weight 0.45).", "File type is not in the selected review set (weight 0.55)."],
        status: "needs_review",
        notes: "",
      },
    ],
  };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  let state = loadState();
  let activeView = "dashboard";

  function cloneSeed() {
    return JSON.parse(JSON.stringify(SEED_STATE));
  }

  function loadState() {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (!saved) return cloneSeed();
      const parsed = JSON.parse(saved);
      if (!Array.isArray(parsed.cases) || !Array.isArray(parsed.findings) || !parsed.inventory) {
        return cloneSeed();
      }
      if (!parsed.cases.some((item) => item.id === parsed.selectedCaseId)) {
        parsed.selectedCaseId = parsed.cases[0]?.id ?? "";
      }
      return parsed;
    } catch {
      return cloneSeed();
    }
  }

  function saveState() {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      toast("Browser storage is unavailable. Changes may not persist after reload.", "warning");
    }
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function activeCase() {
    return state.cases.find((item) => item.id === state.selectedCaseId) ?? state.cases[0] ?? null;
  }

  function caseFindings(caseId = state.selectedCaseId) {
    return state.findings.filter((item) => item.caseId === caseId);
  }

  function caseNeedsReview(caseId) {
    return caseFindings(caseId).filter((item) => item.status === "needs_review").length;
  }

  function formatDate(value, options = {}) {
    if (!value) return "Not scanned";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Not scanned";
    return new Intl.DateTimeFormat("en-US", options.dateOnly
      ? { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }
      : { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }).format(date);
  }

  function formatBytes(size) {
    if (size < 1024) return `${size} B`;
    if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
    return `${(size / (1024 * 1024)).toFixed(1)} MB`;
  }

  function categoryLabel(category) {
    return category === "other" ? "Other" : category[0].toUpperCase() + category.slice(1);
  }

  function statusLabel(status) {
    return {
      needs_review: "Needs review",
      relevant: "Relevant",
      not_relevant: "Not relevant",
      complete: "Complete",
      pending: "Not scanned",
    }[status] ?? status;
  }

  function statusPill(status) {
    return element("span", `status-pill ${status}`, statusLabel(status));
  }

  function scorePill(score) {
    const tone = score >= 80 ? "" : score >= 40 ? "medium" : "low";
    return element("span", `priority-score ${tone}`, String(score));
  }

  function fileIcon(extension) {
    const node = element("span", "file-icon");
    const className = extension === ".exe" || extension === ".dll" || extension === ".msi"
      ? "exe"
      : [".doc", ".docx", ".pdf", ".xls", ".xlsx"].includes(extension)
        ? "doc"
        : [".zip", ".rar", ".7z", ".tar", ".gz"].includes(extension)
          ? "zip"
          : "other";
    node.classList.add(className);
    node.textContent = extension ? extension.slice(1, 4).toUpperCase() : "FILE";
    return node;
  }

  function makeFileCell(item) {
    const cell = element("div", "file-cell");
    const details = element("div", "file-details");
    details.append(element("strong", "", item.name));
    details.append(element("small", "", item.path));
    cell.append(fileIcon(item.extension), details);
    return cell;
  }

  function sortedFindings(items) {
    return [...items].sort((a, b) => b.score - a.score || b.modified.localeCompare(a.modified));
  }

  function renderCasePicker() {
    const picker = $("#case-picker");
    picker.replaceChildren();
    if (!state.cases.length) {
      const option = element("option", "", "No cases");
      option.value = "";
      picker.append(option);
      return;
    }
    state.cases.forEach((item) => {
      const option = element("option", "", `${item.id} · ${item.name}`);
      option.value = item.id;
      option.selected = item.id === state.selectedCaseId;
      picker.append(option);
    });
  }

  function renderMetrics() {
    const totalFiles = state.cases.reduce((sum, item) => sum + item.fileCount, 0);
    const reviewCount = state.findings.filter((item) => item.status === "needs_review").length;
    const recentlyScanned = state.cases.filter((item) => item.status === "complete").length;
    const metrics = [
      { label: "Active cases", value: state.cases.length, icon: "▤", note: "Across this browser demo", style: "" },
      { label: "Files inventoried", value: totalFiles, icon: "▧", note: "Sample inventory records", style: "positive" },
      { label: "Needs examiner review", value: reviewCount, icon: "◎", note: "Unreviewed sample leads", style: "attention" },
      { label: "Completed demo scans", value: recentlyScanned, icon: "✓", note: "Simulated scan sessions", style: "" },
    ];
    const container = $("#dashboard-metrics");
    container.replaceChildren();
    metrics.forEach((item) => {
      const card = element("article", "metric-card");
      card.dataset.icon = item.icon;
      card.append(element("span", "metric-label", item.label));
      card.append(element("strong", "metric-value", String(item.value)));
      const note = element("div", "metric-foot");
      note.append(element("span", item.style, item.style === "positive" ? "●" : item.style === "attention" ? "●" : "·"));
      note.append(document.createTextNode(item.note));
      card.append(note);
      container.append(card);
    });
    $("#case-nav-count").textContent = String(state.cases.length);
    $("#review-nav-count").textContent = String(reviewCount);
    $("#inventory-total").textContent = String(totalFiles);
  }

  function renderCategories() {
    const container = $("#category-bars");
    container.replaceChildren();
    const total = Object.values(state.inventory).reduce((sum, value) => sum + value, 0);
    ["document", "archive", "executable", "other"].forEach((category) => {
      const count = Number(state.inventory[category]) || 0;
      const row = element("div", "category-row");
      row.append(element("span", "category-name", categoryLabel(category)));
      const track = element("div", "category-track");
      const fill = element("div", `category-fill ${category}`);
      fill.style.width = `${total ? Math.max(2, (count / total) * 100) : 0}%`;
      track.append(fill);
      row.append(track, element("span", "category-count", String(count)));
      container.append(row);
    });
  }

  function renderQueue() {
    const queued = state.findings.filter((item) => item.status === "needs_review");
    const high = queued.filter((item) => item.score >= 80).length;
    const standard = queued.filter((item) => item.score >= 40 && item.score < 80).length;
    const complete = state.findings.length - queued.length;
    const rows = [
      { label: "High priority", value: high, tone: "", max: Math.max(queued.length, 1) },
      { label: "Standard review", value: standard, tone: "normal", max: Math.max(queued.length, 1) },
      { label: "Reviewed", value: complete, tone: "done", max: Math.max(state.findings.length, 1) },
    ];
    const container = $("#queue-summary");
    container.replaceChildren();
    rows.forEach((item) => {
      const row = element("div", "queue-row");
      const label = element("span", "queue-label");
      label.append(element("span", `queue-dot ${item.tone}`), document.createTextNode(item.label));
      const track = element("div", "queue-track");
      const fill = element("div", `queue-fill ${item.tone}`);
      fill.style.width = `${Math.min(100, (item.value / item.max) * 100)}%`;
      track.append(fill);
      row.append(label, track, element("span", "queue-value", String(item.value)));
      container.append(row);
    });
  }

  function makeFindingRow(item, includeCase = true) {
    const row = document.createElement("tr");
    const file = document.createElement("td");
    file.append(makeFileCell(item));
    row.append(file);
    if (includeCase) {
      const caseCell = document.createElement("td");
      const owner = state.cases.find((candidate) => candidate.id === item.caseId);
      caseCell.append(element("span", "case-id", owner?.id ?? item.caseId));
      row.append(caseCell);
    }
    const categoryCell = document.createElement("td");
    categoryCell.append(element("span", `category-tag ${item.category}`, categoryLabel(item.category)));
    row.append(categoryCell);
    row.append(element("td", "", formatDate(item.modified)));
    const priorityCell = document.createElement("td");
    priorityCell.append(scorePill(item.score));
    row.append(priorityCell);
    const reviewCell = document.createElement("td");
    reviewCell.append(statusPill(item.status));
    row.append(reviewCell);
    const actionCell = document.createElement("td");
    const action = element("button", "row-action", "Review →");
    action.type = "button";
    action.dataset.reviewFinding = item.id;
    actionCell.append(action);
    row.append(actionCell);
    return row;
  }

  function renderDashboardFindings() {
    const items = sortedFindings(state.findings).slice(0, 5);
    const tbody = $("#dashboard-findings");
    tbody.replaceChildren();
    items.forEach((item) => tbody.append(makeFindingRow(item)));
    $("#dashboard-findings-count").textContent = `${items.length} sample records`;
  }

  function renderDashboard() {
    renderMetrics();
    renderCategories();
    renderQueue();
    renderDashboardFindings();
  }

  function makeCaseRow(item) {
    const row = document.createElement("tr");
    const caseCell = document.createElement("td");
    caseCell.className = "case-name";
    const title = element("button", "case-title-link", item.name);
    title.type = "button";
    title.dataset.openCase = item.id;
    caseCell.append(title, element("span", "case-id", item.id));
    caseCell.append(element("span", "case-description", item.description || "No description provided."));
    row.append(caseCell);
    row.append(element("td", "case-examiner", item.examiner));
    row.append(element("td", "", formatDate(item.lastScan)));
    row.append(element("td", "", String(item.fileCount)));
    row.append(element("td", "", String(caseNeedsReview(item.id))));
    const status = document.createElement("td");
    status.append(statusPill(item.status));
    row.append(status);
    const action = document.createElement("td");
    const button = element("button", "row-action", "Open case →");
    button.type = "button";
    button.dataset.openCase = item.id;
    action.append(button);
    row.append(action);
    return row;
  }

  function renderCases() {
    const query = $("#case-search").value.trim().toLowerCase();
    const items = state.cases.filter((item) =>
      `${item.id} ${item.name} ${item.examiner} ${item.description}`.toLowerCase().includes(query));
    const tbody = $("#cases-table");
    tbody.replaceChildren();
    items.forEach((item) => tbody.append(makeCaseRow(item)));
    $("#case-result-count").textContent = `${items.length} of ${state.cases.length} cases`;
    if (!items.length) {
      const row = document.createElement("tr");
      const cell = element("td", "empty-cell", "No cases match your search.");
      cell.colSpan = 7;
      row.append(cell);
      tbody.append(row);
    }
  }

  function makeReviewCell(item) {
    const cell = element("td", "review-cell");
    const select = element("select", "review-select");
    select.setAttribute("aria-label", `Review status for ${item.name}`);
    [
      ["needs_review", "Needs review"],
      ["relevant", "Relevant"],
      ["not_relevant", "Not relevant"],
    ].forEach(([value, label]) => {
      const option = element("option", "", label);
      option.value = value;
      option.selected = item.status === value;
      select.append(option);
    });
    const notes = element("textarea", "review-notes");
    notes.maxLength = 1000;
    notes.rows = 2;
    notes.placeholder = "Examiner notes…";
    notes.value = item.notes ?? "";
    const save = element("button", "review-save", "Save review");
    save.type = "button";
    save.dataset.saveReview = item.id;
    cell.append(select, notes, save);
    return cell;
  }

  function makeFullFindingRow(item) {
    const row = document.createElement("tr");
    const priority = document.createElement("td");
    priority.append(scorePill(item.score));
    row.append(priority);
    const file = document.createElement("td");
    file.append(makeFileCell(item));
    file.append(element("code", "hash-label", item.hash));
    row.append(file);
    const category = document.createElement("td");
    category.append(element("span", `category-tag ${item.category}`, categoryLabel(item.category)));
    row.append(category);
    row.append(element("td", "", formatDate(item.modified)));
    const reasons = element("ul", "reason-list");
    item.reasons.forEach((reason) => reasons.append(element("li", "", reason)));
    const reasonCell = document.createElement("td");
    reasonCell.append(reasons);
    row.append(reasonCell, makeReviewCell(item));
    return row;
  }

  function filterFindings(items) {
    const query = $("#finding-search").value.trim().toLowerCase();
    const category = $("#type-filter").value;
    const status = $("#status-filter").value;
    const fromDate = $("#date-filter").value;
    const folder = $("#folder-filter").value.trim().toLowerCase();
    return sortedFindings(items).filter((item) => {
      const matchesQuery = !query || `${item.name} ${item.path}`.toLowerCase().includes(query);
      const matchesCategory = !category || item.category === category;
      const matchesStatus = !status || item.status === status;
      const matchesDate = !fromDate || item.modified.slice(0, 10) >= fromDate;
      const matchesFolder = !folder || item.path.toLowerCase().includes(folder);
      return matchesQuery && matchesCategory && matchesStatus && matchesDate && matchesFolder;
    });
  }

  function renderFindings() {
    const selected = activeCase();
    $("#findings-subtitle").textContent = selected
      ? `${selected.id} · ${selected.name} · ${selected.fileCount} files in sample inventory`
      : "Create a demo case to add sample findings.";
    const items = filterFindings(caseFindings());
    const tbody = $("#findings-table");
    tbody.replaceChildren();
    items.forEach((item) => tbody.append(makeFullFindingRow(item)));
    $("#findings-empty").hidden = items.length > 0;
    $("#findings-result-count").textContent = `${items.length} of ${caseFindings().length} findings`;

    const currentFindings = caseFindings();
    const needsReview = currentFindings.filter((item) => item.status === "needs_review").length;
    const reviewed = currentFindings.length - needsReview;
    const highPriority = currentFindings.filter((item) => item.score >= 80).length;
    const metrics = [
      { value: currentFindings.length, label: "Total findings", tone: "blue" },
      { value: needsReview, label: "Needs review", tone: "" },
      { value: reviewed, label: "Examiner reviewed", tone: "green" },
      { value: highPriority, label: "Score 80+", tone: "" },
    ];
    const metricRow = $("#finding-metrics");
    metricRow.replaceChildren();
    metrics.forEach((item) => {
      const chip = element("span", "finding-metric");
      chip.append(element("i", `metric-dot ${item.tone}`), element("strong", "", String(item.value)), document.createTextNode(item.label));
      metricRow.append(chip);
    });
  }

  function renderReports() {
    const selected = activeCase();
    $("#report-case-title").textContent = selected?.name ?? "No active case";
    $("#report-case-meta").textContent = selected
      ? `${selected.id} · ${selected.fileCount} demo files · Last scan ${formatDate(selected.lastScan)}`
      : "Create a demo case to enable report exports.";
    $("#report-csv").disabled = !selected;
    $("#report-print").disabled = !selected;
  }

  function renderAll() {
    $("#overview-date").textContent = new Intl.DateTimeFormat("en-US", {
      weekday: "long",
      month: "long",
      day: "numeric",
      year: "numeric",
    }).format(new Date()).toUpperCase();
    renderCasePicker();
    renderDashboard();
    renderCases();
    renderFindings();
    renderReports();
    showView(activeView, false);
  }

  function showView(name, focus = true) {
    activeView = name;
    $$(".view").forEach((view) => {
      const active = view.id === `view-${name}`;
      view.classList.toggle("active", active);
      view.hidden = !active;
    });
    $$(".nav-link[data-view]").forEach((button) => {
      button.classList.toggle("active", button.dataset.view === name);
    });
    const labels = { dashboard: "Overview", cases: "Cases", findings: "Findings", reports: "Reports" };
    $("#current-page").textContent = labels[name] ?? "Overview";
    $("#sidebar").classList.remove("mobile-open");
    if (focus) window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function toast(message, tone = "") {
    const region = $("#toast-region");
    if (!region) return;
    const node = element("div", `toast ${tone}`, message);
    region.append(node);
    window.setTimeout(() => node.remove(), 3600);
  }

  function openCase(caseId) {
    if (!state.cases.some((item) => item.id === caseId)) return;
    state.selectedCaseId = caseId;
    saveState();
    renderAll();
    showView("findings");
  }

  function openNewCase() {
    $("#new-case-modal").showModal();
  }

  function nextCaseId() {
    const date = new Date();
    const prefix = `FS-${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
    let id = `${prefix}-${String(Math.floor(Math.random() * 900) + 100)}`;
    while (state.cases.some((item) => item.id === id)) {
      id = `${prefix}-${String(Math.floor(Math.random() * 900) + 100)}`;
    }
    return id;
  }

  function createCase(form) {
    const data = new FormData(form);
    const name = String(data.get("case_name") ?? "").trim();
    const examiner = String(data.get("examiner") ?? "").trim();
    if (!name || !examiner) return;
    const now = new Date().toISOString();
    const item = {
      id: nextCaseId(),
      name,
      examiner,
      folder: String(data.get("evidence_path") ?? "").trim() || "Not specified",
      description: String(data.get("description") ?? "").trim() || "No description provided.",
      created: now,
      lastScan: "",
      status: "pending",
      fileCount: 0,
    };
    state.cases.unshift(item);
    state.selectedCaseId = item.id;
    saveState();
    form.reset();
    $("#new-case-modal").close();
    renderAll();
    showView("findings");
    toast("Demo case created. No folder was accessed.");
  }

  function simulateScan() {
    const selected = activeCase();
    if (!selected) {
      toast("Create a demo case first.", "warning");
      return;
    }
    const timestamp = new Date().toISOString();
    const tag = Math.floor(Math.random() * 9000) + 1000;
    const additions = [
      {
        name: `demo_document_${tag}.pdf`,
        extension: ".pdf",
        category: "document",
        score: 100,
        reasons: ["Modified within the configured recent window (weight 0.45).", "Selected file type: document (weight 0.55)."],
      },
      {
        name: `sample_archive_${tag}.zip`,
        extension: ".zip",
        category: "archive",
        score: 55,
        reasons: ["Not modified within the configured recent window (weight 0.45).", "Selected file type: archive (weight 0.55)."],
      },
      {
        name: `recent_note_${tag}.txt`,
        extension: ".txt",
        category: "other",
        score: 45,
        reasons: ["Modified within the configured recent window (weight 0.45).", "File type is not in the selected review set (weight 0.55)."],
      },
    ];
    additions.forEach((item, index) => {
      state.findings.unshift({
        ...item,
        id: `DEMO-${Date.now()}-${index}`,
        caseId: selected.id,
        path: `${selected.folder}\\${item.name}`,
        size: 12345 + index * 4567,
        modified: index === 1 ? "2026-09-18T10:00:00Z" : timestamp,
        hash: `DEMO-HASH-${tag}-${index + 1}`,
        status: "needs_review",
        notes: "",
      });
    });
    selected.fileCount += additions.length;
    selected.lastScan = timestamp;
    selected.status = "complete";
    state.inventory.document += 1;
    state.inventory.archive += 1;
    state.inventory.other += 1;
    saveState();
    renderAll();
    showView("findings");
    toast("Demo scan simulated. No files were opened or hashed.");
  }

  function csvSafe(value) {
    const text = value == null ? "" : String(value);
    return /^[\s]*[=+\-@]/.test(text) ? `'${text}` : text;
  }

  function csvCell(value) {
    return `"${csvSafe(value).replaceAll('"', '""')}"`;
  }

  function downloadCsv() {
    const selected = activeCase();
    if (!selected) return;
    const items = sortedFindings(caseFindings(selected.id));
    const rows = [
      ["ForensiScan prototype report", "DEMO ONLY"],
      ["Case ID", selected.id],
      ["Case name", selected.name],
      ["Examiner", selected.examiner],
      ["Evidence path (display only)", selected.folder],
      ["Report note", "Sample data only. Not a forensic report or evidence."],
      [],
      ["File name", "Extension", "Full path", "Size bytes", "Modified", "Demo hash", "Category", "Priority score", "Reasons", "Review status", "Examiner notes"],
      ...items.map((item) => [
        item.name, item.extension, item.path, item.size, item.modified, item.hash,
        item.category, item.score, item.reasons.join("; "), statusLabel(item.status), item.notes,
      ]),
    ];
    const body = rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
    const blob = new Blob(["\uFEFF", body], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = element("a");
    link.href = url;
    link.download = `${selected.id}-prototype-demo.csv`;
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    toast("Demo CSV downloaded. It contains sample data only.");
  }

  function clearFilters() {
    ["#finding-search", "#type-filter", "#status-filter", "#date-filter", "#folder-filter"].forEach((selector) => {
      $(selector).value = "";
    });
    renderFindings();
  }

  document.addEventListener("click", (event) => {
    const viewButton = event.target.closest("[data-view], [data-navigate]");
    if (viewButton) {
      event.preventDefault();
      showView(viewButton.dataset.view ?? viewButton.dataset.navigate);
      return;
    }
    const openCaseButton = event.target.closest("[data-open-case]");
    if (openCaseButton) {
      openCase(openCaseButton.dataset.openCase);
      return;
    }
    const reviewButton = event.target.closest("[data-review-finding]");
    if (reviewButton) {
      openCase(state.findings.find((item) => item.id === reviewButton.dataset.reviewFinding)?.caseId);
      return;
    }
    const saveButton = event.target.closest("[data-save-review]");
    if (saveButton) {
      const row = saveButton.closest("tr");
      const item = state.findings.find((candidate) => candidate.id === saveButton.dataset.saveReview);
      if (!item) return;
      item.status = $(".review-select", row).value;
      item.notes = $(".review-notes", row).value.trim();
      saveState();
      renderAll();
      showView("findings", false);
      toast("Examiner review saved in this browser.");
      return;
    }
    if (event.target.closest("[data-open-new-case]") || event.target.closest("#open-new-case")) {
      openNewCase();
      return;
    }
    if (event.target.closest(".close-modal")) {
      $("#new-case-modal").close();
      return;
    }
    if (event.target.closest("#run-demo-scan")) {
      simulateScan();
      return;
    }
    if (event.target.closest("#export-findings") || event.target.closest("#report-csv")) {
      downloadCsv();
      return;
    }
    if (event.target.closest("#report-print")) {
      window.print();
      return;
    }
    if (event.target.closest("#clear-filters")) {
      clearFilters();
      return;
    }
    if (event.target.closest("#reset-demo")) {
      if (window.confirm("Reset this browser’s ForensiScan demo data to the original sample records?")) {
        state = cloneSeed();
        saveState();
        renderAll();
        showView("dashboard");
        toast("Demo data reset.");
      }
      return;
    }
    if (event.target.closest("#mobile-menu")) {
      $("#sidebar").classList.toggle("mobile-open");
    }
  });

  $("#new-case-form").addEventListener("submit", (event) => {
    event.preventDefault();
    createCase(event.currentTarget);
  });

  $("#case-picker").addEventListener("change", (event) => {
    state.selectedCaseId = event.target.value;
    saveState();
    renderAll();
  });

  $("#case-search").addEventListener("input", renderCases);
  ["#finding-search", "#type-filter", "#status-filter", "#date-filter", "#folder-filter"].forEach((selector) => {
    $(selector).addEventListener("input", renderFindings);
    $(selector).addEventListener("change", renderFindings);
  });

  renderAll();
})();
