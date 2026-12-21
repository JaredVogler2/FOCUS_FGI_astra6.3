"use strict";

// The hosted synthetic review is stateless. Keep the validated trial inputs
// in this tab. No server-side cross-visitor journal or production credentials.
const reviewTab = (() => {
  const mount = new URL(".", location.href).pathname;
  const key = "focus.fgi.review.v1" + (mount === "/" ? "" : "@" + mount);
  let enabled = false;
  let journal = [];
  let saving = false;
  let invalid = false;
  function enable() {
    if (enabled) return;
    enabled = true;
    let raw;
    try {
      raw = sessionStorage.getItem(key);
    } catch {
      // Blocked storage still permits a trial up to the next page reload.
      return;
    }
    if (raw === null) return;
    try {
      if (raw.length > 16384) throw Error();
      const saved = JSON.parse(raw);
      if (!Array.isArray(saved) || saved.length > 32) throw Error();
      journal = saved;
    } catch {
      invalid = true;
    }
  }
  function reset() {
    if (saving || !confirm("Clear this tab’s demo feedback and handoffs?"))
      return;
    save([]);
    location.reload();
  }
  async function restore(panel, shift) {
    if (!invalid && !journal.length) return [[], []];
    try {
      if (invalid) throw Error();
      const state = await request("state", undefined, shift);
      if (!Array.isArray(state.reviews) || !Array.isArray(state.handoffs))
        throw Error();
      return [state.reviews, state.handoffs];
    } catch {
      // Keep the original bytes until the visitor confirms a reset. Never
      // display a partial ledger or interpret an unreachable trial as empty.
      panel.innerHTML = `<section class="card empty" id="trialProblem" role="alert">
        <h2>We couldn’t restore your saved trial</h2>
        <p>Your feedback and handoffs are still in this tab. Retry to keep them, or reset this trial to start over.</p>
        <button type="button" class="btn primary" id="retryTrial">Retry</button>
        <button type="button" class="btn" id="resetTrial">Reset trial</button>
      </section>`;
      panel.querySelector("#retryTrial").onclick = () => location.reload();
      panel.querySelector("#resetTrial").onclick = reset;
      panel.querySelector("#retryTrial").focus();
      return null;
    }
  }
  function save(list) {
    journal = list;
    try {
      if (list.length) sessionStorage.setItem(key, JSON.stringify(list));
      else sessionStorage.removeItem(key);
    } catch {
      toast("Browser storage is off. This trial ends when the page reloads.");
    }
  }
  function handles(path, body) {
    if (!enabled) return false;
    const resource = path.split("?")[0];
    return body
      ? ["reviews", "handoffs"].includes(resource)
      : journal.length > 0 &&
          ["tracker", "reviews", "handoffs", "priorities", "events"].includes(
            resource,
          );
  }
  async function request(path, body, shift) {
    if (body && saving) throw Error("Finish the preceding change first.");
    if (body) saving = true;
    try {
      const response = await fetch("./api/v1/demo-journal", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ journal, shift, path, body }),
      });
      const reply = await response.json();
      if (!response.ok) throw Error(reply.error || "Trial unavailable");
      if (body) {
        if (!reply.event) throw Error("Unconfirmed demo change.");
        save([...journal, reply.event]);
      }
      return reply.value;
    } finally {
      if (body) saving = false;
    }
  }
  function notice(panel) {
    if (!enabled) return;
    const form = panel.querySelector("#report,#reply,#handoff,#ask");
    if (!form) return;
    const note = document.createElement("aside");
    note.className = "previewNotice";
    note.textContent =
      form.id === "ask"
        ? "Synthetic demo. Use example jobs and parts only."
        : "Demo only · Feedback and handoffs stay in this tab. Use synthetic examples.";
    if (journal.length && form.id !== "ask") {
      const clear = document.createElement("button");
      clear.className = "plain";
      clear.type = "button";
      clear.textContent = "Reset trial";
      clear.onclick = reset;
      note.append(clear);
    }
    form.before(note);
  }
  return {
    enable,
    restore,
    handles,
    request,
    notice,
    get enabled() {
      return enabled;
    },
  };
})();
