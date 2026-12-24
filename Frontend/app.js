const $ = (id) => document.getElementById(id);
const HTML_ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const inline = (s) =>
  s.replace(/[&<>"']/g, (c) => HTML_ESC[c])
    .replace(/&lt;br\s*\/?&gt;/gi, "<br />")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
const isTable = (lines, i) =>
  i + 1 < lines.length && lines[i].trim().startsWith("|") && /^\|?[\s:|-]+\|/.test(lines[i + 1].trim());
const parseRow = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));

function renderMarkdown(md) {
  const lines = (md || "").replace(/\r\n?/g, "\n").split("\n");
  const html = [];
  for (let i = 0; i < lines.length; ) {
    const t = lines[i].trim();
    if (!t) { i++; continue; }
    const h = t.match(/^(#{1,4})\s+(.+)$/);
    if (h) { const lvl = Math.min(h[1].length + 1, 5); html.push(`<h${lvl}>${inline(h[2])}</h${lvl}>`); i++; continue; }
    if (/^---+$/.test(t)) { html.push("<hr />"); i++; continue; }
    if (isTable(lines, i)) {
      const headers = parseRow(t); i += 2;
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rows.push(parseRow(lines[i++]));
      html.push(`<div class="table-wrap"><table><thead><tr>${headers.map((x) => `<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
      continue;
    }
    if (t.startsWith(">")) {
      const q = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) q.push(inline(lines[i++].trim().replace(/^>\s?/, "")));
      html.push(`<blockquote>${q.join("<br />")}</blockquote>`);
      continue;
    }
    const list = /^[-*•]\s+/.test(t) ? [/^[-*•]\s+/, "ul"] : /^\d+\.\s+/.test(t) ? [/^\d+\.\s+/, "ol"] : null;
    if (list) {
      const items = [];
      while (i < lines.length && list[0].test(lines[i].trim())) items.push(`<li>${inline(lines[i++].trim().replace(list[0], ""))}</li>`);
      html.push(`<${list[1]}>${items.join("")}</${list[1]}>`);
      continue;
    }
    const p = [];
    while (i < lines.length && lines[i].trim() && !isTable(lines, i) && !/^(#{1,4}\s+|[-*•]\s+|\d+\.\s+|>\s?|---+$)/.test(lines[i].trim())) p.push(inline(lines[i++].trim()));
    if (p.length) html.push(`<p>${p.join("<br />")}</p>`);
  }
  return html.join("");
}

function showError(msg) {
  $("errorBox").textContent = msg;
  $("errorBox").classList.remove("hidden");
}

function setActiveTab(target) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.target === target));
  document.querySelectorAll(".result-card").forEach((c) => c.classList.toggle("hidden", target !== "all" && c.dataset.section !== target));
}

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => setActiveTab(b.dataset.target)));

$("tripForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("errorBox").classList.add("hidden");
  const payload = {
    destination: $("destination").value.trim(),
    starting_location: $("starting_location").value.trim(),
    days: Number($("days").value),
    travellers: Number($("travellers").value),
    budget: $("budget").value.trim(),
  };
  if (!payload.destination || !payload.starting_location || !payload.budget)
    return showError("Please fill in destination, starting location, and total budget.");
  if (!Number.isInteger(payload.days) || payload.days < 1 || payload.days > 30)
    return showError("Number of days must be a whole number between 1 and 30.");
  if (!Number.isInteger(payload.travellers) || payload.travellers < 1 || payload.travellers > 20)
    return showError("Number of travellers must be a whole number between 1 and 20.");

  $("submitBtn").disabled = true;
  $("emptyState").classList.add("hidden");
  $("planOutput").classList.add("hidden");
  $("loadingState").classList.remove("hidden");

  try {
    const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Could not generate travel plan.");
    const t = data.trip;
    $("tripTitle").textContent = `${t.starting_location} → ${t.destination}`;
    $("tripMeta").textContent = `${t.days} day(s) · ${t.travellers} traveller(s) · Budget: ${t.budget}`;
    for (const k of ["destinations", "budget_plan", "itinerary", "hotels", "travel_tips"])
      $(`sec-${k}`).innerHTML = renderMarkdown(data[k]);
    setActiveTab("all");
    $("loadingState").classList.add("hidden");
    $("planOutput").classList.remove("hidden");
  } catch (err) {
    $("loadingState").classList.add("hidden");
    $("emptyState").classList.remove("hidden");
    showError(err.message);
  } finally {
    $("submitBtn").disabled = false;
  }
});
