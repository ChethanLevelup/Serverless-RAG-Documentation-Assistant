const fileInput    = document.getElementById("file-input");
const processBtn   = document.getElementById("process-btn");
const uploadStatus = document.getElementById("upload-status");
const uploadSec    = document.getElementById("upload-section");
const chatSec      = document.getElementById("chat-section");
const docLabel     = document.getElementById("doc-label");
const chatMessages = document.getElementById("chat-messages");
const askForm      = document.getElementById("ask-form");
const questionIn   = document.getElementById("question-input");
const clearBtn     = document.getElementById("clear-btn");

fileInput.addEventListener("change", () => {
  processBtn.disabled = !fileInput.files.length;
  uploadStatus.textContent = "";
  uploadStatus.className = "";
});

processBtn.addEventListener("click", async () => {
  processBtn.disabled = true;
  status("Extracting text and generating embeddings…", "loading");
  const fd = new FormData();
  fd.append("file", fileInput.files[0]);
  try {
    const r = await fetch("/upload", { method: "POST", body: fd });
    const d = await r.json();
    if (!r.ok) { status(d.error, "error"); processBtn.disabled = false; return; }
    status(d.message, "success");
    uploadSec.classList.add("hidden");
    chatSec.classList.remove("hidden");
    docLabel.textContent = `📄 ${d.doc_name}  •  ${d.page_count} pages  •  ${d.chunk_count} chunks`;
  } catch (e) { status("Network error: " + e.message, "error"); processBtn.disabled = false; }
});

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = questionIn.value.trim();
  if (!q) return;
  addMsg("user", q);
  questionIn.value = "";
  questionIn.disabled = true;
  const tid = addMsg("assistant", "🔍 Thinking…");
  try {
    const r = await fetch("/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q }) });
    const d = await r.json();
    document.getElementById(tid)?.remove();
    addMsg("assistant", r.ok ? d.answer : "⚠️ " + d.error, r.ok ? d.sources : null);
  } catch (e) { document.getElementById(tid)?.remove(); addMsg("assistant", "⚠️ " + e.message); }
  questionIn.disabled = false;
  questionIn.focus();
});

clearBtn.addEventListener("click", async () => {
  await fetch("/clear", { method: "POST" });
  chatMessages.innerHTML = "";
  chatSec.classList.add("hidden");
  uploadSec.classList.remove("hidden");
  fileInput.value = "";
  processBtn.disabled = true;
  uploadStatus.textContent = "";
});

function status(msg, cls) { uploadStatus.textContent = msg; uploadStatus.className = cls || ""; }

let n = 0;
function addMsg(role, text, sources) {
  const id = "m" + n++;
  const div = document.createElement("div");
  div.className = "bubble " + role;
  div.id = id;
  const r = document.createElement("div");
  r.className = "role";
  r.textContent = role === "user" ? "You" : "Assistant";
  div.appendChild(r);
  const b = document.createElement("div");
  b.textContent = text;
  div.appendChild(b);
  if (sources) sources.forEach((s, i) => {
    const d = document.createElement("details");
    d.className = "source";
    d.innerHTML = `<summary>📖 Source ${i+1} · Page ${s.page} (${s.score.toFixed(3)})</summary><p style="margin-top:6px">${s.text}</p>`;
    div.appendChild(d);
  });
  chatMessages.appendChild(div);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return id;
}
