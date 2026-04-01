/* ============================================================
   script.js — ACO TSP Lab Frontend
   Communicates with Flask backend at BASE_URL
   ============================================================ */

// ── Config ───────────────────────────────────────────────────
// Change this if your Flask server runs on a different port/host
const BASE_URL = "http://localhost:5000";

// ── Sample matrices ──────────────────────────────────────────
// Pre-built examples the user can load with one click.
const SAMPLES = {
  4: `0, 2, 9, 10
1, 0, 6, 4
15, 7, 0, 8
6, 3, 12, 0`,

  5: `0, 10, 8, 9, 7
10, 0, 5, 5, 6
8, 5, 0, 4, 8
9, 5, 4, 0, 2
7, 6, 8, 2, 0`
};

// ── Load a sample matrix into the textarea ───────────────────
function loadSample(n) {
  document.getElementById("matrixInput").value = SAMPLES[n] || SAMPLES[4];
}

// ── Clear the textarea ───────────────────────────────────────
function clearMatrix() {
  document.getElementById("matrixInput").value = "";
}

// ── Parse the textarea into a 2D array ──────────────────────
function parseMatrix() {
  const text = document.getElementById("matrixInput").value.trim();
  if (!text) throw new Error("Distance matrix is empty.");

  const rows = text.split("\n").map(row =>
    row.split(",").map(v => {
      const n = parseFloat(v.trim());
      if (isNaN(n)) throw new Error(`Non-numeric value: "${v.trim()}"`);
      return n;
    })
  );

  const size = rows.length;
  rows.forEach((row, i) => {
    if (row.length !== size)
      throw new Error(`Row ${i + 1} has ${row.length} columns; expected ${size}.`);
  });

  return rows;
}

// ── Read all input parameters ────────────────────────────────
function getParams() {
  return {
    distance_matrix: parseMatrix(),
    num_ants:   parseInt(document.getElementById("numAnts").value),
    iterations: parseInt(document.getElementById("iterations").value),
    alpha:      parseFloat(document.getElementById("alpha").value),
    beta:       parseFloat(document.getElementById("beta").value),
    rho:        parseFloat(document.getElementById("rho").value),
    Q:          parseFloat(document.getElementById("Q").value),
  };
}

// ── Loading state helpers ─────────────────────────────────────
function setLoading(btnId, isLoading) {
  const btn = document.getElementById(btnId);
  btn.disabled = isLoading;
  btn.classList.toggle("loading", isLoading);
}

function disableAll(flag) {
  ["btnAS", "btnMMAS", "btnBoth"].forEach(id => {
    document.getElementById(id).disabled = flag;
  });
}

// ── Show / hide error ────────────────────────────────────────
function showError(msg) {
  const box = document.getElementById("errorBox");
  document.getElementById("errorMsg").textContent = msg;
  box.hidden = false;
}

function clearError() {
  document.getElementById("errorBox").hidden = true;
}

// ── Show results section ──────────────────────────────────────
function showResultsSection() {
  const sec = document.getElementById("resultsSection");
  sec.hidden = false;
  sec.scrollIntoView({ behavior: "smooth", block: "start" });
}

// ── Build path pill HTML ──────────────────────────────────────
// Converts [0, 2, 3, 1] → "City 0 → City 2 → City 3 → City 1 → City 0"
function buildPathPills(path) {
  if (!Array.isArray(path) || path.length === 0) return "—";

  const pills = path.map(c =>
    `<span class="path-pill">City ${c}</span>`
  );

  // Interleave arrows
  const parts = [];
  pills.forEach((pill, i) => {
    parts.push(pill);
    if (i < pills.length - 1) parts.push(`<span class="arrow-pill">→</span>`);
  });
  // Return to start
  parts.push(`<span class="arrow-pill">→</span>`);
  parts.push(`<span class="path-pill">City ${path[0]}</span>`);

  return `<div class="path-pills">${parts.join("")}</div>`;
}

// ── Render one result block ───────────────────────────────────
function renderBlock(data, cssClass) {
  const label = data.algorithm || "Result";
  const dot   = cssClass.includes("as") ? "🔴" : "🟢";

  return `
    <div class="result-block ${cssClass}">
      <div class="result-algo-tag">
        <span class="result-dot"></span>
        ${label}
      </div>

      <div class="result-row">
        <span class="result-key">Best Distance</span>
        <span class="result-val big">${data.best_distance ?? "—"}</span>
      </div>

      <div class="result-row">
        <span class="result-key">Best Path</span>
        ${buildPathPills(data.best_path)}
      </div>

      <div class="result-row">
        <span class="result-key">Execution Time</span>
        <span class="result-val">${
          data.execution_time != null
            ? data.execution_time.toFixed(5) + " s"
            : "—"
        }</span>
      </div>
    </div>
  `;
}

// ── Render comparison banner (shown when both run) ────────────
function renderComparison(asData, mmasData) {
  const banner = document.getElementById("compareBanner");

  const asCost   = asData.best_distance;
  const mmasCost = mmasData.best_distance;
  const asTime   = asData.execution_time;
  const mmasTime = mmasData.execution_time;

  let cls, title, body;

  if (asCost === mmasCost) {
    cls   = "tie";
    title = "🤝 Tie! Both found the same optimal cost.";
    body  = `AS: ${asCost} (${asTime.toFixed(5)}s) &nbsp;|&nbsp; MMAS: ${mmasCost} (${mmasTime.toFixed(5)}s)`;
  } else if (asCost < mmasCost) {
    cls   = "as-wins";
    title = "🔴 Ant System found a better path!";
    body  = `AS cost: <strong>${asCost}</strong> vs MMAS cost: ${mmasCost} — Difference: ${(mmasCost - asCost).toFixed(2)}`;
  } else {
    cls   = "mmas-wins";
    title = "🟢 Max-Min Ant System found a better path!";
    body  = `MMAS cost: <strong>${mmasCost}</strong> vs AS cost: ${asCost} — Difference: ${(asCost - mmasCost).toFixed(2)}`;
  }

  banner.className = `compare-banner ${cls}`;
  banner.innerHTML = `<strong>${title}</strong>${body}`;
  banner.hidden = false;
}

// ── POST to a backend endpoint ────────────────────────────────
async function callAPI(endpoint, payload) {
  const response = await fetch(`${BASE_URL}${endpoint}`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify(payload),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.error || data.message || `Server error ${response.status}`);
  }

  return data;
}

// ── RUN ANT SYSTEM ────────────────────────────────────────────
async function runAS() {
  clearError();
  document.getElementById("compareBanner").hidden = true;

  let payload;
  try { payload = getParams(); } catch (e) {
    showResultsSection();
    showError(e.message);
    return;
  }

  setLoading("btnAS", true);
  disableAll(true);

  try {
    const data = await callAPI("/solve-as", payload);

    const grid = document.getElementById("resultsGrid");
    grid.className = "results-grid";
    grid.innerHTML = renderBlock(data, "result-block as-block");

    showResultsSection();

  } catch (e) {
    showResultsSection();
    showError("Request failed: " + e.message);
  } finally {
    setLoading("btnAS", false);
    disableAll(false);
  }
}

// ── RUN MAX-MIN ANT SYSTEM ────────────────────────────────────
async function runMMAS() {
  clearError();
  document.getElementById("compareBanner").hidden = true;

  let payload;
  try { payload = getParams(); } catch (e) {
    showResultsSection();
    showError(e.message);
    return;
  }

  setLoading("btnMMAS", true);
  disableAll(true);

  try {
    const data = await callAPI("/solve-mmas", payload);

    const grid = document.getElementById("resultsGrid");
    grid.className = "results-grid";
    grid.innerHTML = renderBlock(data, "result-block mmas-block");

    showResultsSection();

  } catch (e) {
    showResultsSection();
    showError("Request failed: " + e.message);
  } finally {
    setLoading("btnMMAS", false);
    disableAll(false);
  }
}

// ── RUN BOTH (parallel, side-by-side comparison) ─────────────
async function runBoth() {
  clearError();
  document.getElementById("compareBanner").hidden = true;

  let payload;
  try { payload = getParams(); } catch (e) {
    showResultsSection();
    showError(e.message);
    return;
  }

  setLoading("btnBoth", true);
  disableAll(true);

  try {
    // Fire both requests simultaneously using Promise.all
    const [asData, mmasData] = await Promise.all([
      callAPI("/solve-as",   payload),
      callAPI("/solve-mmas", payload),
    ]);

    const grid = document.getElementById("resultsGrid");
    grid.className = "results-grid two-col";
    grid.innerHTML =
      renderBlock(asData,   "result-block as-block") +
      renderBlock(mmasData, "result-block mmas-block");

    // Show comparison banner
    renderComparison(asData, mmasData);
    showResultsSection();

  } catch (e) {
    showResultsSection();
    showError("Request failed: " + e.message);
  } finally {
    setLoading("btnBoth", false);
    disableAll(false);
  }
}
