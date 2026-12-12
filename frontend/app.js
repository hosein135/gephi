const state = {
  circuits: [],
  current: "c17",
  graph: null,
  cam: { x: 40, y: 40, k: 1 },
  drag: null,
};

const canvas = document.getElementById("schematic");
const ctx = canvas.getContext("2d");
const colors = {
  input: "#1d4e89",
  gate: "#b8432f",
  output: "#0f766e",
  wire: "#a8a29e",
  label: "#44403c",
};

function themeColors() {
  const dark = document.documentElement.getAttribute("data-theme") === "dark";
  colors.input = dark ? "#60a5fa" : "#1d4e89";
  colors.gate = dark ? "#e35d48" : "#b8432f";
  colors.output = dark ? "#2dd4bf" : "#0f766e";
  colors.wire = dark ? "#78716c" : "#a8a29e";
  colors.label = dark ? "#e7e5e4" : "#44403c";
}

function readTheme() {
  let theme = "light";
  try {
    const stored = localStorage.getItem("gephi-ic-theme");
    if (stored === "dark" || stored === "light") theme = stored;
    else if (window.matchMedia("(prefers-color-scheme: dark)").matches) theme = "dark";
  } catch {
    theme = "light";
  }
  document.documentElement.setAttribute("data-theme", theme);
  document.getElementById("theme").textContent = theme === "dark" ? "Light mode" : "Dark mode";
  themeColors();
}

function layoutGraph(graph) {
  const columns = new Map();
  for (const node of graph.nodes) {
    const rank = node.rank || 0;
    if (!columns.has(rank)) columns.set(rank, []);
    columns.get(rank).push(node);
  }
  const placed = new Map();
  for (const [rank, column] of columns) {
    column.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
    column.forEach((node, index) => {
      placed.set(node.name, { ...node, x: rank * 150, y: index * 36 });
    });
  }
  return placed;
}

function resize() {
  const rect = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, Math.floor(rect.width * ratio));
  canvas.height = Math.max(1, Math.floor(rect.height * ratio));
  draw();
}

function draw() {
  if (!state.graph) return;
  themeColors();
  const ratio = window.devicePixelRatio || 1;
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  const width = canvas.width / ratio;
  const height = canvas.height / ratio;
  ctx.clearRect(0, 0, width, height);
  const placed = state.placed;
  ctx.save();
  ctx.translate(state.cam.x, state.cam.y);
  ctx.scale(state.cam.k, state.cam.k);
  ctx.lineWidth = 1.2;
  ctx.strokeStyle = colors.wire;
  for (const link of state.graph.links) {
    const source = placed.get(link.source);
    const target = placed.get(link.target);
    if (!source || !target) continue;
    ctx.beginPath();
    ctx.moveTo(source.x, source.y);
    ctx.lineTo(target.x, target.y);
    ctx.stroke();
  }
  for (const node of placed.values()) {
    ctx.beginPath();
    ctx.fillStyle = colors[node.kind] || colors.gate;
    ctx.arc(node.x, node.y, node.kind === "gate" ? 5 : 6.5, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = colors.label;
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.textAlign = "center";
  const labelBudget = placed.size > 250 ? 0 : placed.size;
  if (labelBudget) {
    for (const node of placed.values()) {
      const text = node.gate ? `${node.name} ${node.gate}` : node.name;
      ctx.fillText(text, node.x, node.y - 10);
    }
  }
  ctx.restore();
}

function showCircuit(circuit) {
  document.getElementById("title").textContent = `${circuit.name} · ${circuit.function}`;
  document.getElementById("blurb").textContent =
    `${circuit.n_inputs} inputs, ${circuit.n_outputs} outputs, ${circuit.n_gates} gates, ${circuit.n_wires} wires. ${circuit.role}.`;
  for (const row of document.querySelectorAll("#rows tr")) {
    row.classList.toggle("active", row.dataset.name === circuit.name);
  }
}

async function loadGraph(name) {
  state.current = name;
  const response = await fetch(`/api/graph?name=${encodeURIComponent(name)}`);
  const body = await response.json();
  if (!response.ok) {
    document.getElementById("status").textContent = body.error || "Could not load the netlist.";
    return;
  }
  state.graph = body;
  state.placed = layoutGraph(body);
  state.cam = { x: 48, y: 48, k: body.nodes.length > 800 ? 0.45 : 1 };
  showCircuit(body.circuit);
  draw();
}

function renderTable() {
  const body = document.getElementById("rows");
  body.replaceChildren();
  for (const circuit of state.circuits) {
    const row = document.createElement("tr");
    row.dataset.name = circuit.name;
    row.innerHTML = `<td>${circuit.name}</td><td>${circuit.function}</td><td>${circuit.n_gates}</td>`;
    row.addEventListener("click", () => {
      loadGraph(circuit.name).catch((error) => {
        document.getElementById("status").textContent = error.message;
      });
    });
    body.appendChild(row);
  }
}

async function openGephi(name) {
  const note = document.getElementById("gephi-note");
  note.textContent = "Starting Gephi…";
  const response = await fetch(`/api/gephi?name=${encodeURIComponent(name)}`);
  const body = await response.json();
  note.textContent = body.ok ? "Gephi is opening this graph." : body.error || "Gephi did not start.";
}

canvas.addEventListener("pointerdown", (event) => {
  state.drag = { x: event.clientX, y: event.clientY, camX: state.cam.x, camY: state.cam.y };
});
window.addEventListener("pointerup", () => {
  state.drag = null;
});
window.addEventListener("pointermove", (event) => {
  if (!state.drag) return;
  state.cam.x = state.drag.camX + event.clientX - state.drag.x;
  state.cam.y = state.drag.camY + event.clientY - state.drag.y;
  draw();
});
canvas.addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const next = state.cam.k * (event.deltaY > 0 ? 0.9 : 1.1);
    state.cam.k = Math.min(3, Math.max(0.15, next));
    draw();
  },
  { passive: false },
);

document.getElementById("open-gephi").addEventListener("click", () => {
  openGephi(state.current).catch((error) => {
    document.getElementById("gephi-note").textContent = error.message;
  });
});
document.getElementById("open-catalog").addEventListener("click", () => {
  openGephi("iscas85-catalog").catch((error) => {
    document.getElementById("gephi-note").textContent = error.message;
  });
});
document.getElementById("theme").addEventListener("click", () => {
  const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  try {
    localStorage.setItem("gephi-ic-theme", next);
  } catch {
    /* private mode */
  }
  document.getElementById("theme").textContent = next === "dark" ? "Light mode" : "Dark mode";
  draw();
});
window.addEventListener("resize", resize);

readTheme();
fetch("/api/circuits")
  .then((response) => response.json())
  .then(async (body) => {
    state.circuits = body.circuits;
    renderTable();
    document.getElementById("status").textContent = `${body.circuits.length} ISCAS'85 circuits`;
    await loadGraph("c17");
    resize();
  })
  .catch((error) => {
    document.getElementById("status").textContent = error.message;
  });
