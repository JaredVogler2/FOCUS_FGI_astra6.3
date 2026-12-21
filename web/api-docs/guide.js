"use strict";
(() => {
  const one = (q) => document.querySelector(q);
  const all = (q) => Array.from(document.querySelectorAll(q));
  const find = one("#find");
  const cards = all(".record");
  const filters = all("[data-filter]");
  const menu = one(".mobile");
  let messageTimeout;
  function tell(text) {
    one("#toast").textContent = text;
    clearTimeout(messageTimeout);
    messageTimeout = setTimeout(() => (one("#toast").textContent = ""), 3200);
  }
  const normalize = (s) =>
    s
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  // Separate adjacent elements and match word prefixes. "ETRAC" must not
  // match "retract", even inside a collapsed record.
  const words = cards.map((card) => {
    const tree = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
    const tokens = [];
    while (tree.nextNode()) tokens.push(tree.currentNode.textContent);
    return " " + normalize(tokens.join(" "));
  });
  function visible() {
    return cards.filter((c) => !c.hidden);
  }
  function expandedLabel() {
    const button = one("#expand");
    if (!button) return;
    const items = visible();
    button.disabled = !items.length;
    button.textContent =
      items.length && items.every((item) => item.open)
        ? "Collapse results"
        : "Expand results";
  }
  function search() {
    const terms = normalize(find.value).split(" ").filter(Boolean);
    const selected = filters.filter((filter) => filter.value);
    cards.forEach((card, i) => {
      card.hidden = !(
        terms.every((t) => words[i].includes(" " + t)) &&
        selected.every(
          (filter) => card.dataset[filter.dataset.filter] === filter.value,
        )
      );
    });
    const shown = visible();
    one("#empty").hidden = !!shown.length;
    one("#count").textContent =
      `${shown.length} of ${cards.length} ${cards[0].dataset.layer === "GET" ? "operations" : "records"}`;
    expandedLabel();
  }
  function clear() {
    if (!find) return;
    find.value = "";
    filters.forEach((f) => (f.value = ""));
    search();
  }
  if (find) {
    find.addEventListener("input", search);
    filters.forEach((f) => f.addEventListener("change", search));
    one("#clear").addEventListener("click", () => {
      clear();
      find.focus();
    });
    one("#expand").addEventListener("click", () => {
      const items = visible();
      const state = items.some((c) => !c.open);
      items.forEach((c) => (c.open = state));
      expandedLabel();
    });
    cards.forEach((c) => c.addEventListener("toggle", expandedLabel));
    all("[data-pick]").forEach((button) =>
      button.addEventListener("click", () => {
        clear();
        one('[data-filter="layer"]').value = button.dataset.pick;
        search();
        one(".filters").scrollIntoView();
        find.focus({ preventScroll: true });
      }),
    );
    search();
  }
  function reveal() {
    if (!location.hash) return;
    const el = document.getElementById(location.hash.substring(1));
    if (!el) return;
    if (el.matches("details")) {
      if (el.hidden) clear();
      el.open = true;
    }
    requestAnimationFrame(() => el.scrollIntoView({ block: "start" }));
  }
  menu.querySelectorAll("a").forEach((a) =>
    a.addEventListener("click", () => {
      menu.open = false;
    }),
  );
  window.addEventListener("hashchange", reveal);
  window.addEventListener("pageshow", reveal);
  all("[data-copy]").forEach((b) =>
    b.addEventListener("click", async () => {
      const code = b.closest(".example").querySelector("code");
      try {
        await navigator.clipboard.writeText(code.textContent);
        tell("Copied");
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const s = getSelection();
        s.removeAllRanges();
        s.addRange(range);
        tell("Text selected. Use Copy on your device.");
      }
    }),
  );
  const steps = all(".step");
  const buttons = steps.map((item, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = item.querySelector("h3").textContent;
    item.id = "step-" + i;
    b.setAttribute("aria-controls", item.id);
    b.addEventListener("click", () => choose(i));
    one("#steps").append(b);
    return b;
  });
  function choose(index) {
    steps.forEach((step, i) => {
      step.hidden = i !== index;
      buttons[i].classList.toggle("active", i === index);
      buttons[i].setAttribute("aria-pressed", String(i === index));
    });
  }
  choose(0);
  one("[data-print]").addEventListener("click", () => window.print());
  let wasClosed = [];
  window.addEventListener("beforeprint", () => {
    wasClosed = all("main details:not([open])").filter((d) => !d.hidden);
    wasClosed.forEach((d) => (d.open = true));
  });
  window.addEventListener("afterprint", () =>
    wasClosed.forEach((d) => (d.open = false)),
  );
})();
