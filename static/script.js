const form = document.getElementById("chatForm");
const agent = document.getElementById("agent");
const input = document.getElementById("message");
const messages = document.getElementById("messages");
const button = form.querySelector("button");
const newChatBtn = document.getElementById("newChatBtn");

// Historial visual independiente por agente
const histories = {
  agente1: [],
  agente2: []
};

function renderHistory(agentKey) {
  messages.replaceChildren();
  const items = histories[agentKey] || [];
  for (const entry of items) {
    const item = document.createElement("div");
    item.className = "message " + entry.type;
    item.textContent = entry.text;
    messages.appendChild(item);
  }
  messages.scrollTop = messages.scrollHeight;
}

function addMessage(text, type, agentKey = agent.value) {
  histories[agentKey].push({ text, type });
  if (agentKey === agent.value) {
    const item = document.createElement("div");
    item.className = "message " + type;
    item.textContent = text;
    messages.appendChild(item);
    messages.scrollTop = messages.scrollHeight;
  }
}

// Al cambiar de agente, muestra su historial propio sin borrar el del otro agente
agent.addEventListener("change", () => {
  renderHistory(agent.value);
  input.focus();
});

// Botón "Nueva conversación": reinicia contexto en el backend y limpia el chat actual
newChatBtn.addEventListener("click", async () => {
  const currentAgent = agent.value;
  newChatBtn.disabled = true;
  try {
    const response = await fetch("/api/reset", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ agent: currentAgent })
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "No se pudo reiniciar la conversación");
    }
    histories[currentAgent] = [];
    renderHistory(currentAgent);
    addMessage("Nueva conversación iniciada. Se reinició el contexto de este agente.", "bot", currentAgent);
  } catch (error) {
    addMessage(error.message, "bot", currentAgent);
  } finally {
    newChatBtn.disabled = false;
    input.focus();
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const currentAgent = agent.value;
  const message = input.value.trim();
  if (!message) return;

  addMessage(message, "user", currentAgent);
  input.value = "";
  button.disabled = true;

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        agent: currentAgent,
        message: message
      })
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Error del servidor");
    }
    addMessage(data.reply, "bot", currentAgent);
  } catch (error) {
    addMessage(error.message, "bot", currentAgent);
  } finally {
    button.disabled = false;
    input.focus();
  }
});