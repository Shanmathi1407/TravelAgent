const form = document.getElementById("tripForm");
const submitBtn = document.getElementById("submitBtn");
const errorBox = document.getElementById("errorBox");
const emptyState = document.getElementById("emptyState");
const loadingState = document.getElementById("loadingState");
const planOutput = document.getElementById("planOutput");
const tripTitle = document.getElementById("tripTitle");
const tripMeta = document.getElementById("tripMeta");

const HTML_ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const escapeHtml = (s) => s.replace(/[&<>"']/g, (c) => HTML_ESC[c]);

function inlineMarkdown(text) {
  return escapeHtml(text)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function isTableStart(lines, i) {
  return (
    i + 1 < lines.length &&
    lines[i].trim().startsWith("|") &&
    /^\|?[\s:|-]+\|/.test(lines[i + 1].trim())
  );
}

function renderMarkdown(markdown) {
  const lines = (markdown || "").replace(/\r\n?/g, "\n").split("\n");
  const html = [];

  for (let i = 0; i < lines.length; ) {
    const trimmed = lines[i].trim();
    if (!trimmed) { i++; continue; }

    const heading = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      const level = Math.min(heading[1].length + 1, 5);
      html.push(`<h${level}>${inlineMarkdown(heading[2])}</h${level}>`);
      i++; continue;
    }

    if (/^---+$/.test(trimmed)) { html.push("<hr />"); i++; continue; }

    if (isTableStart(lines, i)) {
      const parseRow = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => inlineMarkdown(c.trim()));
      const headers = parseRow(trimmed);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(parseRow(lines[i++]));
      const thead = `<thead><tr>${headers.map((h) => `<th>${h}</th>`).join("")}</tr></thead>`;
      const tbody = `<tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody>`;
      html.push(`<div class="table-wrap"><table>${thead}${tbody}</table></div>`);
      continue;
    }

    if (trimmed.startsWith(">")) {
      const quote = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        quote.push(inlineMarkdown(lines[i++].trim().replace(/^>\s?/, "")));
      }
      html.push(`<blockquote>${quote.join("<br />")}</blockquote>`);
      continue;
    }

    if (/^[-*•]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        items.push(`<li>${inlineMarkdown(lines[i++].trim().replace(/^[-*•]\s+/, ""))}</li>`);
      }
      html.push(`<ul>${items.join("")}</ul>`);
      continue;
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(`<li>${inlineMarkdown(lines[i++].trim().replace(/^\d+\.\s+/, ""))}</li>`);
      }
      html.push(`<ol>${items.join("")}</ol>`);
      continue;
    }

    const para = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !isTableStart(lines, i) &&
      !/^(#{1,4}\s+|[-*•]\s+|\d+\.\s+|>\s?|---+$)/.test(lines[i].trim())
    ) {
      para.push(inlineMarkdown(lines[i++].trim()));
    }
    if (para.length) html.push(`<p>${para.join("<br />")}</p>`);
  }

  return html.join("");
}

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.classList.remove("hidden");
}

function setActiveTab(target) {
  document.querySelectorAll(".tab").forEach((btn) => btn.classList.toggle("active", btn.dataset.target === target));
  document.querySelectorAll(".result-card").forEach((card) => {
    card.classList.toggle("hidden", target !== "all" && card.dataset.section !== target);
  });
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => setActiveTab(btn.dataset.target));
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorBox.classList.add("hidden");

  const payload = {
    destination: document.getElementById("destination").value.trim(),
    starting_location: document.getElementById("starting_location").value.trim(),
    days: Number(document.getElementById("days").value),
    travellers: Number(document.getElementById("travellers").value),
    budget: document.getElementById("budget").value.trim(),
  };

  if (!payload.destination || !payload.starting_location || !payload.budget) {
    showError("Please fill in destination, starting location, and total budget.");
    return;
  }
  if (!Number.isInteger(payload.days) || payload.days < 1 || payload.days > 30) {
    showError("Number of days must be a whole number between 1 and 30.");
    return;
  }
  if (!Number.isInteger(payload.travellers) || payload.travellers < 1 || payload.travellers > 20) {
    showError("Number of travellers must be a whole number between 1 and 20.");
    return;
  }

  submitBtn.disabled = true;
  emptyState.classList.add("hidden");
  planOutput.classList.add("hidden");
  loadingState.classList.remove("hidden");

  try {
    const res = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Could not generate travel plan.");

    const t = data.trip;
    tripTitle.textContent = `${t.starting_location} → ${t.destination}`;
    tripMeta.textContent = `${t.days} day(s) · ${t.travellers} traveller(s) · Budget: ${t.budget}`;

    for (const key of ["destinations", "budget_plan", "itinerary", "hotels", "travel_tips"]) {
      document.getElementById(`sec-${key}`).innerHTML = renderMarkdown(data[key]);
    }

    setActiveTab("all");
    loadingState.classList.add("hidden");
    planOutput.classList.remove("hidden");
  } catch (err) {
    loadingState.classList.add("hidden");
    emptyState.classList.remove("hidden");
    showError(err.message);
  } finally {
    submitBtn.disabled = false;
  }
});
