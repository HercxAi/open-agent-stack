const log = document.getElementById("log");
const form = document.getElementById("composer");
const input = document.getElementById("message");
const agentSelect = document.getElementById("agent");
let sessionId = null;

function addBubble(who, text, kind) {
  const node = document.createElement("article");
  node.className = `bubble ${kind || ""}`;
  node.innerHTML = `<span class="who"></span><div></div>`;
  node.querySelector(".who").textContent = who;
  node.querySelector("div").textContent = text;
  log.appendChild(node);
  node.scrollIntoView({ behavior: "smooth", block: "end" });
}

async function loadAgents() {
  const response = await fetch("/agents");
  const agents = await response.json();
  agentSelect.innerHTML = "";
  for (const agent of agents) {
    const option = document.createElement("option");
    option.value = agent.name;
    option.textContent = `${agent.name} — ${agent.description}`;
    agentSelect.appendChild(option);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  addBubble("you", message, "user");
  input.value = "";
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      agent: agentSelect.value,
      session_id: sessionId,
    }),
  });
  const data = await response.json();
  sessionId = data.session_id;
  addBubble(data.agent || "agent", data.content || data.detail || "No response");
});

loadAgents().catch((error) => addBubble("system", String(error)));
