const state = {
  jobs: [],
  filtered: [],
  source: "all",
};

const el = (id) => document.getElementById(id);

function setProgress(value, text) {
  el("progressBar").style.width = `${value}%`;
  el("statusText").textContent = text;
}

function parseKeywords(value) {
  return value
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}

async function uploadResumeIfNeeded() {
  const fileInput = el("resumeFile");
  if (!fileInput.files || !fileInput.files.length) return;
  const form = new FormData();
  form.append("file", fileInput.files[0]);
  const resp = await fetch("/api/resume/upload", { method: "POST", body: form });
  if (!resp.ok) throw new Error((await resp.json()).detail || "Resume upload failed.");
}

async function runScan() {
  setProgress(8, "Uploading resume...");
  await uploadResumeIfNeeded();

  const payload = {
    city: el("city").value.trim() || "Winnipeg",
    days: Number(el("days").value),
    mode: el("mode").value,
    keywords: parseKeywords(el("keywords").value),
  };

  let pulse = 12;
  const timer = setInterval(() => {
    pulse = Math.min(88, pulse + 4);
    setProgress(pulse, `Scanning and scoring... ${pulse}%`);
  }, 260);

  try {
    const resp = await fetch("/api/scan/with-scoring", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    clearInterval(timer);
    if (!resp.ok) throw new Error((await resp.json()).detail || "Scan failed.");
    const data = await resp.json();
    state.jobs = data.jobs || [];
    setProgress(100, `Done. ${state.jobs.length} scored jobs.`);
    applyFilters();
  } catch (err) {
    clearInterval(timer);
    setProgress(0, err.message || "Scan failed.");
  }
}

function scoreClass(score) {
  if (score >= 80) return "good";
  if (score >= 60) return "warn";
  return "mid";
}

function render() {
  const cards = el("cards");
  const summary = el("summary");
  cards.innerHTML = "";

  summary.textContent = `${state.filtered.length} jobs shown | source: ${state.source}`;

  for (const job of state.filtered) {
    const node = document.createElement("article");
    node.className = "card";
    const score = job.score || 0;
    const isApplied = (job.status || "").toLowerCase() === "applied";
    const altLinks = (job.alternate_apply_urls || [])
      .map((u, i) => `<a class=\"alt\" href=\"${u}\" target=\"_blank\" rel=\"noreferrer\">Alt Link ${i + 1}</a>`)
      .join(" ");

    node.innerHTML = `
      <div class="card-head">
        <div>
          <h3 class="card-title">${escapeHtml(job.title)}</h3>
          <p class="card-company">${escapeHtml(job.company)} · ${escapeHtml(job.source)}</p>
          ${isApplied ? `<span class="applied-tag">Applied${job.applied_date ? ` (${escapeHtml(job.applied_date)})` : ""}</span>` : ""}
        </div>
        <div class="score ${scoreClass(score)}">${score}/100<br/>${escapeHtml(job.match_label || "")}</div>
      </div>
      <div class="meta">${escapeHtml(job.location || "Unknown")} · Posted: ${escapeHtml(job.post_date || "Unknown")}</div>
      <strong>Pros</strong>
      <ul class="list">${(job.pros || []).map((p) => `<li>${escapeHtml(p)}</li>`).join("")}</ul>
      <strong>Cons</strong>
      <ul class="list">${(job.cons || []).map((c) => `<li>${escapeHtml(c)}</li>`).join("")}</ul>
      <strong>Action</strong>
      <div>${escapeHtml(job.action || "")}</div>
      <div class="links">
        <a href="${job.apply_url}" target="_blank" rel="noreferrer">Apply</a>
        <a href="#" class="mark-applied-btn ${isApplied ? "disabled" : ""}" data-key="${escapeHtml(job.canonical_key)}">
          ${isApplied ? "Already Applied" : "Mark Applied"}
        </a>
        ${altLinks}
      </div>
    `;
    cards.appendChild(node);
  }
}

function applyFilters() {
  const minScore = Number(el("minScore").value || 40);
  const sortBy = el("sortBy").value;

  let result = [...state.jobs];
  if (state.source !== "all") result = result.filter((j) => j.source === state.source);
  result = result.filter((j) => (j.score || 0) >= minScore);

  if (sortBy === "date") {
    result.sort((a, b) => (b.post_date || "").localeCompare(a.post_date || ""));
  } else {
    result.sort((a, b) => (b.score || 0) - (a.score || 0));
  }

  state.filtered = result;
  render();
}

function escapeHtml(v) {
  return String(v || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function exportCsv() {
  if (!state.filtered.length) return;
  const rows = [
    ["company", "title", "source", "score", "match_label", "location", "post_date", "apply_url"],
    ...state.filtered.map((j) => [j.company, j.title, j.source, j.score || "", j.match_label || "", j.location || "", j.post_date || "", j.apply_url]),
  ];
  const csv = rows
    .map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(","))
    .join("\n");

  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `wjha_jobs_${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

function wireEvents() {
  el("runBtn").addEventListener("click", runScan);
  el("csvBtn").addEventListener("click", exportCsv);
  el("refreshDiscoveryBtn").addEventListener("click", loadDiscovery);
  el("sortBy").addEventListener("change", applyFilters);
  el("minScore").addEventListener("change", applyFilters);

  el("sourceChips").addEventListener("click", (e) => {
    const button = e.target.closest("button[data-source]");
    if (!button) return;
    state.source = button.dataset.source;
    document.querySelectorAll(".chip").forEach((n) => n.classList.remove("active"));
    button.classList.add("active");
    applyFilters();
  });

  el("cards").addEventListener("click", async (e) => {
    const button = e.target.closest(".mark-applied-btn");
    if (!button) return;
    e.preventDefault();
    if (button.classList.contains("disabled")) return;

    const canonicalKey = button.dataset.key;
    if (!canonicalKey) return;

    try {
      const resp = await fetch(`/api/jobs/${encodeURIComponent(canonicalKey)}/apply`, { method: "POST" });
      if (!resp.ok) return;
      const data = await resp.json();
      for (const job of state.jobs) {
        if (job.canonical_key === canonicalKey) {
          job.status = "applied";
          job.applied_date = data.applied_date || null;
        }
      }
      applyFilters();
    } catch (_) {
      // ignore apply update failures
    }
  });
}

async function loadLatest() {
  try {
    const resp = await fetch("/api/jobs/latest?min_score=40&sort_by=score");
    if (!resp.ok) return;
    const data = await resp.json();
    state.jobs = data.jobs || [];
    applyFilters();
  } catch (_) {
    // ignore initial load errors
  }
}

wireEvents();
loadLatest();
loadDiscovery();
setProgress(0, "Idle");

async function loadDiscovery() {
  try {
    const resp = await fetch("/api/discovery/latest");
    if (!resp.ok) return;
    const data = await resp.json();
    const summary = el("discoverySummary");
    const list = el("discoveryList");
    const ts = data.timestamp ? new Date(data.timestamp).toLocaleString() : "n/a";
    summary.textContent = `Total discovered company URLs: ${data.total_discovered} | Last run: ${ts}`;
    list.innerHTML = "";
    const items = data.last_run_new_urls || [];
    if (!items.length) {
      const li = document.createElement("li");
      li.textContent = "No new URLs in last discovery run.";
      list.appendChild(li);
      return;
    }
    for (const u of items.slice(0, 20)) {
      const li = document.createElement("li");
      li.innerHTML = `<a href="${u}" target="_blank" rel="noreferrer">${escapeHtml(u)}</a>`;
      list.appendChild(li);
    }
  } catch (_) {
    // ignore discovery load errors
  }
}
