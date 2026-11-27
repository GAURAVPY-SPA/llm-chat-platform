const body = document.body;
const form = document.getElementById("ask-form");
const textarea = document.getElementById("prompt");
const askBtn = document.getElementById("ask-btn");

// ================= Markdown answers =================
// Answers arrive as plain text (Markdown). Render them safely if the libraries loaded.
const rawAnswers = new WeakMap();
document.querySelectorAll(".md").forEach((el) => {
  const raw = el.textContent.trim();
  rawAnswers.set(el, raw);
  if (window.marked && window.DOMPurify) {
    el.innerHTML = DOMPurify.sanitize(marked.parse(raw));
    el.classList.add("rendered");
    el.querySelectorAll("a").forEach((a) => {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    });
  }
});

document.querySelectorAll(".copy-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const md = btn.closest(".a").querySelector(".md");
    try {
      await navigator.clipboard.writeText(rawAnswers.get(md) || md.textContent);
      btn.textContent = "Copied";
    } catch {
      btn.textContent = "Copy failed";
    }
    setTimeout(() => (btn.textContent = "Copy"), 1500);
  });
});

// ================= Composer: auto-grow, Enter to send =================
function autoGrow() {
  textarea.style.height = "auto";
  textarea.style.height = textarea.scrollHeight + "px";
}
textarea.addEventListener("input", autoGrow);
autoGrow();

textarea.addEventListener("keydown", (e) => {
  // Enter sends, Shift+Enter makes a new line (ignore while typing with an IME).
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    form.requestSubmit();
  }
});

// Put the cursor at the end (e.g. after an error kept the question).
if (textarea.value) textarea.setSelectionRange(textarea.value.length, textarea.value.length);

// ================= Attachments =================
const fileInput = document.getElementById("file-input");
const fileList = document.getElementById("file-list");
const maxFiles = parseInt(form.dataset.maxFiles, 10);
const maxBytes = parseInt(form.dataset.maxMb, 10) * 1024 * 1024;
const allowed = fileInput.accept.split(",");
let selected = []; // File objects chosen so far (picker, drag & drop and paste combined)

function formatSize(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(0) + " KB";
  return (bytes / 1024 / 1024).toFixed(1) + " MB";
}

function addFiles(files) {
  for (const file of files) {
    const ext = "." + file.name.split(".").pop().toLowerCase();
    if (!allowed.includes(ext)) {
      alert(`"${file.name}" is not a supported file type.`);
      continue;
    }
    if (selected.some((f) => f.name === file.name && f.size === file.size)) continue;
    if (selected.length >= maxFiles) {
      alert(`You can attach up to ${maxFiles} files.`);
      break;
    }
    selected.push(file);
  }
  syncFiles();
}

// Copy `selected` into the real <input type="file"> and redraw the chips.
function syncFiles() {
  const dt = new DataTransfer();
  selected.forEach((f) => dt.items.add(f));
  fileInput.files = dt.files;

  fileList.innerHTML = "";
  selected.forEach((file, i) => {
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = `📎 ${file.name} (${formatSize(file.size)})`;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove";
    remove.title = "Remove";
    remove.textContent = "×";
    remove.addEventListener("click", () => {
      selected.splice(i, 1);
      syncFiles();
    });
    li.append(name, remove);
    fileList.appendChild(li);
  });
}

document.getElementById("attach-btn").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => addFiles(Array.from(fileInput.files)));

// Drag & drop files onto the search box.
["dragenter", "dragover"].forEach((evt) =>
  form.addEventListener(evt, (e) => {
    e.preventDefault();
    form.classList.add("dragging");
  })
);
["dragleave", "drop"].forEach((evt) =>
  form.addEventListener(evt, (e) => {
    e.preventDefault();
    if (evt === "dragleave" && form.contains(e.relatedTarget)) return;
    form.classList.remove("dragging");
  })
);
form.addEventListener("drop", (e) => addFiles(e.dataTransfer.files));

// Paste an image (e.g. a screenshot) straight into the box.
textarea.addEventListener("paste", (e) => {
  const files = Array.from(e.clipboardData.files || []);
  if (files.length) {
    e.preventDefault();
    addFiles(files);
  }
});

// ================= Submit =================
function showPending(question) {
  const slot = document.getElementById("pending-slot");
  if (!slot) return;
  const wrap = document.createElement("div");
  wrap.className = "pending";

  const qRow = document.createElement("div");
  qRow.className = "q-row";
  const bubble = document.createElement("div");
  bubble.className = "q-bubble";
  bubble.textContent = question || "📎 " + selected.map((f) => f.name).join(", ");
  qRow.appendChild(bubble);

  const thinking = document.createElement("div");
  thinking.className = "thinking";
  thinking.innerHTML = '<span class="spark">✦</span> Thinking...';

  wrap.append(qRow, thinking);
  ["w1", "w2", "w3"].forEach((w) => {
    const bar = document.createElement("div");
    bar.className = "shimmer " + w;
    wrap.appendChild(bar);
  });
  slot.replaceChildren(wrap);
  document.querySelector(".suggestions")?.remove();
  wrap.scrollIntoView({ behavior: "smooth", block: "center" });
}

let submitting = false;
form.addEventListener("submit", (e) => {
  if (submitting) {
    e.preventDefault();
    return;
  }
  const question = textarea.value.trim();
  if (!question && selected.length === 0) {
    e.preventDefault();
    textarea.focus();
    return;
  }
  const total = selected.reduce((sum, f) => sum + f.size, 0);
  if (total > maxBytes) {
    e.preventDefault();
    alert(`Attachments are too large (${formatSize(total)}). The limit is ${formatSize(maxBytes)}.`);
    return;
  }
  submitting = true;
  askBtn.disabled = true;
  textarea.readOnly = true;
  showPending(question);
});

// Suggestion chips on the home page: fill the box and send.
document.querySelectorAll(".suggestion").forEach((chip) => {
  chip.addEventListener("click", () => {
    textarea.value = chip.textContent.trim();
    autoGrow();
    form.requestSubmit();
  });
});

// ================= History sidebar (hidden by default) =================
const toggle = document.getElementById("history-toggle");

function setSidebar(open) {
  body.classList.toggle("sidebar-open", open);
  toggle.setAttribute("aria-expanded", String(open));
  if (open) document.getElementById("history-filter")?.focus({ preventScroll: true });
}

toggle.addEventListener("click", () => setSidebar(!body.classList.contains("sidebar-open")));
document.getElementById("sidebar-close").addEventListener("click", () => setSidebar(false));
document.getElementById("backdrop").addEventListener("click", () => setSidebar(false));
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && body.classList.contains("sidebar-open")) setSidebar(false);
});

// Search chats in the sidebar.
const filter = document.getElementById("history-filter");
if (filter) {
  filter.addEventListener("input", () => {
    const term = filter.value.trim().toLowerCase();
    let shown = 0;
    document.querySelectorAll(".conv").forEach((conv) => {
      const match = conv.dataset.search.toLowerCase().includes(term);
      conv.hidden = !match;
      if (match) shown++;
    });
    document.getElementById("no-match").hidden = shown > 0;
  });
}

// Keep the newest answer in view when opening a chat.
if (body.classList.contains("is-chat") && !location.hash) {
  const turns = document.querySelectorAll(".turn");
  turns[turns.length - 1]?.scrollIntoView({ block: "start" });
}
