// Talks only to the orchestrator (/run, /trace) + each agent's card/health.
const ORCH = "http://localhost:8000";
const AGENTS = [
  { name: "OrchestratorAgent", url: "http://localhost:8000" },
  { name: "EnrichmentAgent",   url: "http://localhost:8001" },
  { name: "ScoringAgent",      url: "http://localhost:8002" },
  { name: "ActionAgent",       url: "http://localhost:8003" },
];

const $ = (id) => document.getElementById(id);

// ---------- roster ----------
async function loadRoster() {
  const host = $("roster");
  host.innerHTML = "";
  for (const a of AGENTS) {
    const el = document.createElement("div");
    el.className = "agent-card";
    el.innerHTML = `
      <div class="top">
        <span class="name">${a.name}</span>
        <span class="dot" id="dot-${a.name}"></span>
      </div>
      <div class="role" id="role-${a.name}">…</div>
      <div class="skills" id="skills-${a.name}"></div>`;
    host.appendChild(el);
    try {
      const card = await (await fetch(`${a.url}/.well-known/agent.json`)).json();
      $(`role-${a.name}`).textContent = card.role;
      $(`skills-${a.name}`).textContent =
        (card.skills || []).map((s) => s.name).join(" · ");
      const h = await (await fetch(`${a.url}/health`)).json();
      $(`dot-${a.name}`).className = "dot " + (h.status === "ok" ? "up" : "down");
    } catch (e) {
      $(`role-${a.name}`).textContent = "offline";
      $(`dot-${a.name}`).className = "dot down";
    }
  }
}

// ---------- examples ----------
let SAMPLES = null;
async function loadSamples() {
  try { SAMPLES = await (await fetch("tests/sample_leads.json")).json(); }
  catch (e) { SAMPLES = null; }
}
function fill(lead) {
  $("f-name").value = lead.name || "";
  $("f-email").value = lead.email || "";
  $("f-company").value = lead.company || "";
  $("f-usecase").value = lead.use_case || "";
}
const QUALIFIED = {
  name: "Dana Reyes", email: "dana.reyes@northwind-logistics.com",
  company: "Northwind Logistics",
  use_case: "Automate carrier dispatch across 400 trucks; budget approved this quarter.",
};
const NURTURE = {
  name: "Sam Lee", email: "sam.lee92@gmail.com",
  company: "Sam's Side Project", use_case: "just looking around",
};

// ---------- run ----------
$("run").addEventListener("click", run);
$("ex-q").addEventListener("click", () => fill((SAMPLES && SAMPLES.qualified) || QUALIFIED));
$("ex-n").addEventListener("click", () => fill((SAMPLES && SAMPLES.nurture) || NURTURE));

async function run() {
  const lead = {
    name: $("f-name").value, email: $("f-email").value,
    company: $("f-company").value, use_case: $("f-usecase").value,
  };
  $("run").disabled = true;
  $("status").textContent = "running…";
  $("results").classList.remove("hidden");
  $("flow").innerHTML = "";
  $("fork").classList.add("hidden");
  $("decision").innerHTML = '<span class="muted">waiting for decision…</span>';

  try {
    const resp = await fetch(`${ORCH}/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(lead),
    });
    const data = await resp.json();
    await poll(data.context_id);
  } catch (e) {
    $("status").textContent = "error: " + e.message;
  } finally {
    $("run").disabled = false;
  }
}

async function poll(contextId) {
  // Poll /trace every 400ms; render incrementally until completed.
  for (let i = 0; i < 60; i++) {
    const t = await (await fetch(`${ORCH}/trace/${contextId}`)).json();
    render(t);
    if (t.state === "completed") {
      $("status").textContent = `done · ${contextId}`;
      return;
    }
    await new Promise((r) => setTimeout(r, 400));
  }
}

// ---------- rendering ----------
function render(t) {
  renderMetrics(t.metrics);
  renderFlow(t.hops || []);
  if (t.result) {
    renderFork(t.result.branch_taken);
    renderDecision(t.result);
  }
}

function renderMetrics(m) {
  if (!m) return;
  const items = [
    ["agents", m.agents], ["A2A msgs", m.a2a_messages],
    ["MCP calls", m.mcp_calls], ["Groq tokens", m.groq_tokens],
    ["branch", m.branch_taken || "—"], ["total ms", m.total_ms],
  ];
  $("metrics").innerHTML = items.map(([k, v]) =>
    `<div class="metric"><div class="v">${v}</div><div class="k">${k}</div></div>`
  ).join("");
}

function renderFlow(hops) {
  $("flow").innerHTML = hops.map((h) => {
    const cls = h.type === "a2a" ? "a2a" : "mcp";
    return `<div class="hop ${cls}">
      <div class="seq">${h.seq}</div>
      <div class="body">
        <div class="route">${h.src} → ${h.dst} · ${h.op}</div>
        <div class="summary">${h.summary || ""}</div>
      </div>
      <div class="lat">${h.latency_ms ?? "—"} ms</div>
    </div>`;
  }).join("");
}

function renderFork(branch) {
  if (!branch) return;
  const fork = $("fork");
  fork.classList.remove("hidden");
  const q = branch === "qualified";
  fork.innerHTML = `
    <div class="branch taken ${q ? "" : "skipped"}">
      <div class="glyph">▸ Demo</div>
      <div class="label">qualified path</div>
      ${q ? "" : '<div class="note">skipped — 0 cost</div>'}
    </div>
    <div class="branch ${q ? "skipped" : "taken nurture"}">
      <div class="glyph">▸ Nurture</div>
      <div class="label">nurture path</div>
      ${q ? '<div class="note">skipped — 0 cost</div>' : ""}
    </div>`;
}

function renderDecision(result) {
  const d = result.decision || {};
  const q = result.branch_taken === "qualified";
  const composite = d.composite_score ?? 0;
  const threshold = d.threshold ?? 70;
  const ar = result.action_result || {};

  let detail;
  if (q) {
    detail = `demo_id: ${ar.demo_id || "—"}
assigned AE: ${ar.assigned_ae || "—"}
proposed slots: ${(ar.proposed_slots || []).join(", ")}`;
  } else {
    detail = `nurture_id: ${ar.nurture_id || "—"}
sequence: ${ar.sequence || "—"}
re-score on: ${ar.rescore_on || "—"}`;
  }

  $("decision").innerHTML = `
    <div class="verdict">
      <span class="badge ${q ? "qualified" : "nurture"}">${result.branch_taken}</span>
      <div class="scorebar ${q ? "" : "nurture"}">
        <div class="track">
          <div class="fill" style="width:${composite}%"></div>
          <div class="thresh" style="left:${threshold}%"></div>
        </div>
        <div class="nums">composite ${composite} · fit ${d.fit_score ?? "—"} · intent ${d.intent_score ?? "—"} · threshold ${threshold}</div>
      </div>
    </div>
    <div class="rationale">${d.rationale || ""}</div>
    <div class="result-detail">${detail}</div>`;
}

// ---------- boot ----------
loadSamples();
loadRoster();
fill(QUALIFIED);
