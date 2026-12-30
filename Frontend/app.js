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
      while (i < lines.length) {
        if (!lines[i].trim()) {
          let j = i;
          while (j < lines.length && !lines[j].trim()) j++;
          if (j < lines.length && lines[j].trim().startsWith("|")) { i = j; continue; }
          break;
        }
        if (!lines[i].trim().startsWith("|")) break;
        rows.push(parseRow(lines[i++]));
      }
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

function renderFoodCards(foods) {
  const container = $("sec-local_food");
  container.innerHTML = "";
  if (!Array.isArray(foods) || !foods.length) {
    container.innerHTML = `<p class="food-empty">No local food recommendations available for this destination.</p>`;
    return;
  }
  const makePlaceholder = () => {
    const box = document.createElement("div");
    box.className = "food-placeholder";
    box.setAttribute("aria-hidden", "true");
    box.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"/><path d="M7 2v20"/><path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"/></svg>`;
    return box;
  };
  for (const item of foods) {
    const card = document.createElement("div");
    card.className = "food-card";
    if (item.image && String(item.image).startsWith("https://")) {
      const img = document.createElement("img");
      img.className = "food-img";
      img.src = item.image;
      img.alt = item.name || "Local dish";
      img.loading = "lazy";
      img.referrerPolicy = "no-referrer";
      img.addEventListener("error", () => img.replaceWith(makePlaceholder()));
      card.appendChild(img);
    } else {
      card.appendChild(makePlaceholder());
    }
    const body = document.createElement("div");
    body.className = "food-body";
    const tag = document.createElement("span");
    tag.className = "food-type";
    tag.textContent = item.type || "Local Speciality";
    const name = document.createElement("h4");
    name.textContent = item.name || "";
    const desc = document.createElement("p");
    desc.textContent = item.description || "";
    body.append(tag, name, desc);
    card.appendChild(body);
    container.appendChild(card);
  }
}

const stripMd = (s) => String(s || "").replace(/\*\*|__|\*|`/g, "").replace(/<br\s*\/?>/gi, " ").trim();
const formatINR = (n) => `₹${Math.round(n).toLocaleString("en-IN")}`;
const parseMoney = (s) => { const m = String(s || "").replace(/,/g, "").match(/(-?\d+(?:\.\d+)?)/); return m ? Number(m[1]) : null; };

async function loadWikiPhoto(targetEl, query, imgClass, alt, onFail) {
  const url = `https://en.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch=${encodeURIComponent(query)}&gsrlimit=1&prop=pageimages&pithumbsize=640&format=json&origin=*`;
  try {
    const res = await fetch(url);
    if (!res.ok) return;
    const pages = (await res.json())?.query?.pages || {};
    const thumb = Object.values(pages)[0]?.thumbnail?.source;
    if (typeof thumb === "string" && thumb.startsWith("https://")) {
      const img = document.createElement("img");
      img.className = imgClass;
      img.src = thumb;
      img.alt = alt;
      img.loading = "lazy";
      img.referrerPolicy = "no-referrer";
      img.addEventListener("error", () => { if (onFail) onFail(img); });
      targetEl.replaceWith(img);
    }
  } catch { /* keep placeholder */ }
}

function makePinPlaceholder(cls) {
  const box = document.createElement("div");
  box.className = cls;
  box.setAttribute("aria-hidden", "true");
  box.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>`;
  return box;
}

function renderHeroPolaroid(destination) {
  const wrap = $("heroPolaroidFrame");
  wrap.innerHTML = "";
  const ph = makePinPlaceholder("polaroid-placeholder");
  wrap.appendChild(ph);
  $("polaroidCaption").textContent = destination;
  loadWikiPhoto(ph, `${destination} landmark`, "polaroid-img", destination, (img) => img.replaceWith(makePinPlaceholder("polaroid-placeholder")));
}

function renderDestinations(md, destination) {
  const container = $("sec-destinations");
  const lines = (md || "").replace(/\r\n?/g, "\n").split("\n");
  const items = [];
  const notes = [];
  let zone = "";

  for (let i = 0; i < lines.length; ) {
    const t = lines[i].trim();
    if (!t || /^---+$/.test(t)) { i++; continue; }
    const heading = t.match(/^#{1,4}\s+(.+)$/);
    if (heading) {
      zone = stripMd(heading[1]).replace(/^\d+[.)]\s*/, "").replace(/^[\p{Emoji}\uFE0F\u20E3\s]+/u, "").trim();
      i++; continue;
    }
    if (isTable(lines, i)) {
      const cols = parseRow(t).map((c) => stripMd(c).replace(/<[^>]+>/g, "").toLowerCase());
      const iName = Math.max(0, cols.findIndex((c) => /name|attraction|place/.test(c)));
      const iZone = cols.findIndex((c) => /area|zone|region|island|location/.test(c));
      const iCat = cols.findIndex((c) => /type|cat/.test(c));
      const iDesc = cols.findIndex((c) => /desc|about|highlight|summary/.test(c));
      const iDur = cols.findIndex((c) => /time|dur|hour|visit/.test(c));
      i += 2;
      while (i < lines.length) {
        if (!lines[i].trim()) {
          let j = i;
          while (j < lines.length && !lines[j].trim()) j++;
          if (j < lines.length && lines[j].trim().startsWith("|")) { i = j; continue; }
          break;
        }
        if (!lines[i].trim().startsWith("|")) break;
        const rawCells = lines[i++].trim().replace(/^\||\|$/g, "").split("|").map(stripMd);
        if (rawCells[iName]) {
          items.push({
            name: rawCells[iName],
            zone: iZone >= 0 && rawCells[iZone] ? rawCells[iZone] : zone,
            cat: iCat >= 0 ? rawCells[iCat] || "" : "",
            description: iDesc >= 0 ? rawCells[iDesc] || "" : "",
            duration: iDur >= 0 ? rawCells[iDur] || "" : "",
          });
        }
      }
      continue;
    }
    const bullet = t.match(/^(?:[-*•]|\d+\.)\s+\*\*(.+?)\*\*\s*(?:[—–:-]\s*(.+))?$/);
    if (bullet && !/verify|note|tip|remember|opening hour/i.test(bullet[1])) {
      items.push({ name: stripMd(bullet[1]), zone, cat: "", description: stripMd(bullet[2] || ""), duration: "" });
      i++; continue;
    }
    if (/verify|note|remember|opening hour/i.test(t) && t.length < 240) notes.push(stripMd(t));
    i++;
  }

  if (items.length < 2) {
    container.innerHTML = renderMarkdown(md);
    return;
  }

  const pinSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>`;
  const clockSvg = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`;

  container.innerHTML = "";
  const grid = document.createElement("div");
  grid.className = "dest-grid";
  for (const item of items) {
    const card = document.createElement("div");
    card.className = "dest-card";

    const head = document.createElement("div");
    head.className = "dest-head";
    const icon = document.createElement("span");
    icon.className = "dest-pin";
    icon.innerHTML = pinSvg;
    const h4 = document.createElement("h4");
    h4.textContent = item.name;
    head.append(icon, h4);
    card.appendChild(head);

    if (item.zone || item.duration || item.cat) {
      const meta = document.createElement("div");
      meta.className = "dest-meta";
      if (item.zone) {
        const z = document.createElement("span");
        z.className = "meta-chip zone";
        z.textContent = item.zone;
        meta.appendChild(z);
      }
      if (item.cat) {
        const c = document.createElement("span");
        c.className = "meta-chip";
        c.textContent = item.cat;
        meta.appendChild(c);
      }
      if (item.duration) {
        const d = document.createElement("span");
        d.className = "meta-chip time";
        d.innerHTML = `${clockSvg}<span></span>`;
        d.querySelector("span").textContent = item.duration;
        meta.appendChild(d);
      }
      card.appendChild(meta);
    }

    if (item.description) {
      const p = document.createElement("p");
      p.className = "dest-desc";
      p.textContent = item.description;
      card.appendChild(p);
    }
    grid.appendChild(card);
  }
  container.appendChild(grid);
  if (notes.length) {
    const fn = document.createElement("p");
    fn.className = "section-footnote";
    fn.textContent = notes[0];
    container.appendChild(fn);
  }
}

function renderBudget(md) {
  const container = $("sec-budget_plan");
  const findVal = (re) => { const m = (md || "").match(re); return m ? parseMoney(m[1]) : null; };
  const userBudget = findVal(/^-\s*\**User's total budget:\**\s*₹?([\d,]+)/im);
  const totalEst = findVal(/^-\s*\**(?:Total estimated expenses|Minimum realistic estimated amount):\**\s*₹?([\d,]+)/im);
  const remaining = findVal(/^-\s*\**Remaining budget:\**\s*₹?([\d,]+)/im);
  const shortfall = findVal(/^-\s*\**Additional budget needed:\**\s*₹?([\d,]+)/im);
  const perPerson = findVal(/^-\s*\**Cost per person[^\n:]*:\**\s*₹?([\d,]+)/im);
  const infeasible = /Budget Too Low|Not Feasible/i.test(md || "");

  if (totalEst === null) {
    container.innerHTML = renderMarkdown(md);
    return;
  }

  const lines = (md || "").replace(/\r\n?/g, "\n").split("\n");
  const tableLines = lines.filter((l) => l.trim().startsWith("|")).join("\n");
  const warnHtml = infeasible ? `<div class="budget-warning">${lines.filter((l) => l.trim().startsWith(">")).map((l, i) => i === 0 ? `<strong>${stripMd(l.replace(/^>\s?/, ""))}</strong>` : `<div>${inline(l.trim().replace(/^>\s?/, ""))}</div>`).join("")}</div>` : "";
  const iconWallet = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12M6 8h12M6 13l8.5 8M6 13h3a4.5 4.5 0 0 0 0-9"/></svg>`;
  const iconCalc = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 10h8M8 14h2M14 14h2M8 18h2M14 18h2"/></svg>`;
  const iconUsers = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></svg>`;
  const iconCheck = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>`;
  const thirdLabel = infeasible ? "Additional Needed" : "Remaining Budget";
  const thirdVal = infeasible ? formatINR(shortfall ?? 0) : formatINR(remaining ?? 0);
  const badgeHtml = infeasible ? `<span class="budget-pill warn">Over Budget</span>` : `<span class="budget-pill">Within Budget</span>`;

  container.innerHTML = `
    ${warnHtml}
    <div class="budget-kpis">
      <div class="budget-kpi">
        <div class="kpi-top">${iconWallet}<span>Total Budget</span></div>
        <div class="kpi-num">${userBudget !== null ? formatINR(userBudget) : "—"}</div>
      </div>
      <div class="budget-kpi">
        <div class="kpi-top">${iconCalc}<span>${infeasible ? "Min. Realistic" : "Estimated Expenses"}</span></div>
        <div class="kpi-num">${formatINR(totalEst)}</div>
      </div>
      <div class="budget-kpi">
        <div class="kpi-top">${iconUsers}<span>Cost Per Person</span></div>
        <div class="kpi-num">${perPerson !== null ? formatINR(perPerson) : "—"}</div>
      </div>
      <div class="budget-kpi ${infeasible ? "" : "highlight"}">
        <div class="kpi-top">${iconCheck}<span>${thirdLabel}</span></div>
        <div class="kpi-num">${thirdVal}</div>
        ${badgeHtml}
      </div>
    </div>
    ${renderMarkdown(tableLines)}
    <p class="budget-footnote">All amounts are rough estimates in Indian Rupees (₹), not verified live prices.</p>
  `;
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

$("backHomeBtn").addEventListener("click", () => {
  $("errorBox").classList.add("hidden");
  $("planOutput").classList.add("hidden");
  $("emptyState").classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
});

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
    renderHeroPolaroid(t.destination);
    renderDestinations(data.destinations, t.destination);
    renderBudget(data.budget_plan);
    $("sec-itinerary").innerHTML = renderMarkdown(data.itinerary);
    renderFoodCards(data.local_food);
    setActiveTab("all");
    $("loadingState").classList.add("hidden");
    $("planOutput").classList.remove("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    $("loadingState").classList.add("hidden");
    $("emptyState").classList.remove("hidden");
    showError(err.message);
  } finally {
    $("submitBtn").disabled = false;
  }
});
