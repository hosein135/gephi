const state = {
  circuits: [],
  current: "c17",
};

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
}

function showCircuit(circuit) {
  const catalog = circuit.name === "iscas85-catalog";
  document.getElementById("title").textContent = catalog
    ? "ISCAS'85 catalog"
    : `${circuit.name} · ${circuit.function}`;
  document.getElementById("blurb").textContent = catalog
    ? "The eleven circuits grouped by the block they implement. Pick a circuit in the table to open its netlist."
    : `${circuit.n_inputs} inputs, ${circuit.n_outputs} outputs, ${circuit.n_gates} gates, ${circuit.n_wires} wires. ${circuit.role}.`;
  for (const row of document.querySelectorAll("#rows tr")) {
    row.classList.toggle("active", row.dataset.name === circuit.name);
  }
}

function openInLite(name) {
  const file = new URL(`/gexf/${name}.gexf`, window.location.origin).href;
  document.getElementById("lite").src = `/gephi-lite/?file=${encodeURIComponent(file)}`;
}

function selectCircuit(name) {
  state.current = name;
  if (name === "iscas85-catalog") {
    showCircuit({ name });
  } else {
    const circuit = state.circuits.find((item) => item.name === name);
    if (circuit) showCircuit(circuit);
  }
  openInLite(name);
}

function renderTable() {
  const body = document.getElementById("rows");
  body.replaceChildren();
  for (const circuit of state.circuits) {
    const row = document.createElement("tr");
    row.dataset.name = circuit.name;
    row.innerHTML = `<td>${circuit.name}</td><td>${circuit.function}</td><td>${circuit.n_gates}</td>`;
    row.addEventListener("click", () => selectCircuit(circuit.name));
    body.appendChild(row);
  }
}

document.getElementById("open-catalog").addEventListener("click", () => {
  selectCircuit("iscas85-catalog");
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
});

readTheme();
fetch("/api/circuits")
  .then((response) => response.json())
  .then((body) => {
    state.circuits = body.circuits;
    renderTable();
    document.getElementById("status").textContent = `${body.circuits.length} ISCAS'85 circuits`;
    selectCircuit("c17");
  })
  .catch((error) => {
    document.getElementById("status").textContent = error.message;
  });
