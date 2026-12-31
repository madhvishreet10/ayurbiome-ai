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
const studyKey = "ayurbiome.questions.v1";
const fields = ["level", "language", "format", "goal"];
const prefs = storage(prefKey),
  saved = storage(chatKey);
$("remember").checked = !!prefs;
$("saveChats").checked = !!saved;
function applyPreferences(values) {
  for (const field of fields) {
    const select = $(field);
    select.value = values?.[field] ?? "";
    if (select.selectedIndex === -1) select.selectedIndex = 0;
  }
}
applyPreferences(prefs);
const choices = () =>
  Object.fromEntries(fields.map((key) => [key, $(key).value]));
let chats = Array.isArray(saved) ? saved : [],
  current = chats[0] || [],
  pending;
function savePreferences() {
  storage(prefKey, $("remember").checked ? choices() : null);
}
function saveChats() {
  storage(chatKey, $("saveChats").checked ? chats : null);
}
for (const id of ["remember", ...fields]) $(id).onchange = savePreferences;
$("saveChats").onchange = saveChats;
window.addEventListener("storage", (e) => {
  if (!e.key || e.key === prefKey) {
    const values = storage(prefKey);
    if ($("remember").checked) applyPreferences(values);
    $("remember").checked = !!values;
  }
  if ((!e.key || e.key === chatKey) && $("saveChats").checked) {
    // Never overwrite another tab's deletion or discard an unsent draft.
    $("saveChats").checked = false;
    const draft = $("question").value;
    const latest = storage(chatKey);
    chats = Array.isArray(latest) ? latest : [];
    openChat(chats[0] || []);
    $("question").value = draft;
    $("askStatus").textContent =
      "History changed in another tab. Saving paused here.";
  }
  if (!e.key || e.key === studyKey) studyList();
});
function studyList() {
  const list = $("studyList");
  list.replaceChildren();
  const questions = storage(studyKey) || [];
  if (!questions.length) node(list, "p", "No saved questions yet.");
  for (const q of questions) {
    const row = node(list, "div", null, "studyRow");
    node(row, "button", q, "secondary").onclick = () => {
      $("settings").close();
      openChat();
      $("question").value = q;
    };
    node(row, "button", "Forget").onclick = () => {
      const updated = (storage(studyKey) || []).filter((x) => x !== q);
      storage(studyKey, updated.length ? updated : null);
      studyList();
    };
  }
}
$("drawer").open = innerWidth > 760;
$("preferences").onclick = () => {
  studyList();
  $("settings").showModal();
};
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
  if (!turn.social) {
    const actions = node(article, "div", null, "learningActions");
    const save = node(
      actions,
      "button",
      "Save question on this browser",
      "secondary",
    );
    save.onclick = () => {
      const items = storage(studyKey) || [];
      if (!items.includes(turn.question))
        storage(studyKey, [turn.question, ...items]);
      if (storage(studyKey)?.includes(turn.question))
        $("askStatus").textContent = "Saved in Preferences & memory.";
    };
    if (turn === current.at(-1)) {
      for (const [label, question] of [
        ["Simplify", "Explain it more simply"],
        ["Go deeper", "Go deeper"],
        ["Check evidence", "What about the evidence?"],
      ]) {
        node(actions, "button", label, "secondary").onclick = () => {
          if (!pending) {
            $("question").value = question;
            $("question").focus();
          }
        };
      }
    }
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
  const last = chat.at(-1);
  if (last?.plant) {
    selectedPlant = last.plant;
    $("graphStatus").textContent = last.plantName;
    $("graph").textContent =
      "Plant restored for chat. Select it in search to reload the graph.";
    showPlant();
  }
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
  saveChats();
};
$("erase").onclick = () => {
  chats = [];
  $("remember").checked = $("saveChats").checked = false;
  applyPreferences(null);
  $("settings").close();
  openChat();
  saveChats();
  savePreferences();
  storage(studyKey, null);
  studyList();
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
  const plant = selectedPlant || "";
  const plantName = selectedPlant ? $("graphStatus").textContent : "";
  const controller = (pending = new AbortController());
  const timeout = setTimeout(() => controller.abort(), 90000);
  $("ask").disabled = $("question").readOnly = true;
  $("failure").textContent = "";
  $("askStatus").textContent = "Retrieving evidence…";
  const turns = current.filter((t) => !t.social);
  const recent = turns.slice(-3);
  // Keep the topic when several consecutive messages only request another explanation.
  const topic = turns.findLast((t) => !t.continuation);
  if (topic && recent.every((t) => t.continuation)) recent[0] = topic;
  const history = recent.flatMap((t) => [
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
        plant,
        ...choices(),
      }),
    });
    if (pending !== controller) return;
    if (typeof result.answer !== "string" || !result.answer.trim())
      throw new Error();
    current.push({
      plantName,
      plant,
      question,
      answer: result.answer,
      sources: result.sources || [],
      social: !!result.social,
      continuation: !!result.continuation,
    });
    chats = [current, ...chats.filter((c) => c !== current)];
    $("question").value = "";
    render();
    if ($("saveChats").checked) saveChats();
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
openChat(current);
