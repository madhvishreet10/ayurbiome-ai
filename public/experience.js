"use strict";
const prefKey = "ayurbiome.learning.v1",
  chatKey = "ayurbiome.chats.v1";
function storage(key, value) {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(key));
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    $("failure").textContent =
      "Browser storage unavailable or full. Check browser site data to verify saved items.";
  }
}
const prefs = storage(prefKey),
  saved = storage(chatKey);
$("remember").checked = !!prefs;
$("saveChats").checked = !!saved;
if (prefs) {
  $("language").value = prefs.language;
  $("level").value = prefs.level;
}
const choices = () => ({
  language: $("language").value,
  level: $("level").value,
});
let chats = Array.isArray(saved) ? saved : [],
  current = chats[0] || [],
  pending;
function save() {
  storage(prefKey, $("remember").checked ? choices() : null);
  storage(chatKey, $("saveChats").checked ? chats : null);
}
for (const id of ["remember", "saveChats", "language", "level"])
  $(id).onchange = save;
window.addEventListener("storage", (e) => {
  if (!e.key || [prefKey, chatKey].includes(e.key)) location.reload();
});
$("drawer").open = innerWidth > 760;
$("preferences").onclick = () => $("settings").showModal();
$("tools").onclick = () => $("workspace").showModal();
function node(parent, tag, content, cls) {
  const el = document.createElement(tag);
  if (content != null) el.textContent = content;
  if (cls) el.className = cls;
  parent.append(el);
  return el;
}
function renderAnswer(turn) {
  node($("messages"), "div", turn.question, "user");
  if (turn.plantName) node($("messages"), "span", turn.plantName, "tag");
  const article = node($("messages"), "article");
  node(article, "strong", "AyurBiome");
  const prose = node(article, "div");
  prose.append(
    DOMPurify.sanitize(marked.parse(turn.answer), {
      RETURN_DOM_FRAGMENT: true,
      ALLOWED_TAGS: [
        "p",
        "strong",
        "em",
        "del",
        "ul",
        "ol",
        "li",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "h1",
        "h2",
        "h3",
        "h4",
        "blockquote",
        "pre",
        "code",
        "br",
        "hr",
      ],
      ALLOWED_ATTR: [],
      ALLOW_DATA_ATTR: false,
      ALLOW_ARIA_ATTR: false,
    }),
  );
  for (const table of prose.querySelectorAll("table")) {
    const wrap = document.createElement("div");
    wrap.className = "scroll";
    wrap.tabIndex = 0;
    table.replaceWith(wrap);
    wrap.append(table);
  }
  const cards = new Map();
  for (const s of turn.sources) {
    const card = node(article, "details", null, "card");
    const summary = node(
      card,
      "summary",
      ["[" + s.source_id + "]", s.source_name, s.source_identifier]
        .filter(Boolean)
        .join(" "),
    );
    cards.set(s.source_id, { card, summary });
    if (/^https?:\/\/creativecommons\.org\/licenses\//i.test(s.licence_url)) {
      const license = node(card, "a", "View licence");
      license.href = s.licence_url;
      license.target = "_blank";
      license.rel = "noopener noreferrer";
    }
    if (s.original_passage) node(card, "p", s.original_passage, "passage");
    node(
      card,
      "p",
      [s.source_type, s.licence, s.attribution].filter(Boolean).join(" · "),
    );
    if (/^https:\/\//i.test(s.citation_or_url)) {
      const link = node(card, "a", "Open original source");
      link.href = s.citation_or_url;
      link.rel = "noopener noreferrer";
      link.target = "_blank";
    } else if (s.citation_or_url) node(card, "p", s.citation_or_url);
  }
  const walker = document.createTreeWalker(prose, NodeFilter.SHOW_TEXT);
  const texts = [];
  while (walker.nextNode()) texts.push(walker.currentNode);
  for (const t of texts) {
    const fragment = document.createDocumentFragment();
    for (const token of t.data.split(/(\[S\d+\])/)) {
      const ref = /^\[S\d+\]$/.test(token) && cards.get(token.slice(1, -1));
      if (!ref) fragment.append(token);
      else
        node(fragment, "button", token, "cite").onclick = () => {
          ref.card.open = true;
          ref.summary.focus();
        };
    }
    t.replaceWith(fragment);
  }
}
function showPlant() {
  $("focusPlant").replaceChildren();
  if (selectedPlant) {
    const clear = node(
      $("focusPlant"),
      "button",
      $("graphStatus").textContent + " ×",
      "secondary",
    );
    clear.type = "button";
    clear.onclick = clearPlant;
  }
}
function clearPlant() {
  graphVersion++;
  selectedPlant = null;
  $("graphStatus").textContent = "No plant selected";
  $("graph").textContent = "Select a plant to explore linked records.";
  $("evidenceRecords").replaceChildren();
  showPlant();
}
function render() {
  $("threads").replaceChildren();
  $("messages").replaceChildren();
  $("welcome").hidden = !!current.length;
  $("deleteChat").disabled = !current.length;
  if (!chats.length) node($("threads"), "p", "No conversations yet.");
  for (const chat of chats) {
    const button = node($("threads"), "button", chat[0].question);
    button.setAttribute("aria-current", String(current === chat));
    button.onclick = () => openChat(chat);
  }
  current.forEach(renderAnswer);
  $("timeline").scrollTop = $("timeline").scrollHeight;
}
function openChat(chat = []) {
  pending?.abort();
  pending = null;
  current = chat;
  clearPlant();
  $("question").value = "";
  $("ask").disabled = false;
  $("question").readOnly = false;
  $("askStatus").textContent = "";
  $("failure").textContent = "";
  if (innerWidth <= 760) $("drawer").open = false;
  render();
  $("question").focus();
}
$("newChat").onclick = () => openChat();
$("deleteChat").onclick = () => {
  chats = chats.filter((c) => c !== current);
  openChat();
  save();
};
$("erase").onclick = () => {
  chats = [];
  $("remember").checked = $("saveChats").checked = false;
  $("language").selectedIndex = $("level").selectedIndex = 0;
  $("settings").close();
  openChat();
  save();
};
for (const b of $("examples").children)
  b.onclick = () => {
    $("question").value = b.textContent;
    $("question").focus();
  };
$("question").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && innerWidth > 760) {
    e.preventDefault();
    $("composer").requestSubmit();
  }
};
$("composer").onsubmit = async (e) => {
  e.preventDefault();
  const question = $("question").value.trim();
  if (!question || pending) return;
  const plantName = selectedPlant ? $("graphStatus").textContent : "";
  const controller = (pending = new AbortController());
  const timeout = setTimeout(() => controller.abort(), 90000);
  $("ask").disabled = $("question").readOnly = true;
  $("failure").textContent = "";
  $("askStatus").textContent = "Retrieving evidence…";
  const history = current
    .filter((t) => !t.social)
    .slice(-3)
    .flatMap((t) => [
      { role: "user", content: t.question.slice(0, 800) },
      { role: "assistant", content: t.answer.slice(0, 800) },
    ]);
  try {
    const result = await request("/api/ask", {
      method: "POST",
      signal: controller.signal,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        history,
        plant: selectedPlant || "",
        ...choices(),
      }),
    });
    if (pending !== controller) return;
    if (typeof result.answer !== "string" || !result.answer.trim())
      throw new Error();
    current.push({
      plantName,
      question,
      answer: result.answer,
      sources: result.sources || [],
      social: !!result.social,
    });
    chats = [current, ...chats.filter((c) => c !== current)];
    $("question").value = "";
    render();
    if ($("saveChats").checked) storage(chatKey, chats);
    $("askStatus").textContent = "Answer ready";
  } catch {
    if (pending === controller) {
      $("askStatus").textContent = "";
      $("failure").textContent =
        "Could not complete your request. Check the API in Research workspace and send again.";
    }
  } finally {
    clearTimeout(timeout);
    if (pending === controller) {
      pending = null;
      $("ask").disabled = $("question").readOnly = false;
      $("question").focus();
    }
  }
};
render();
