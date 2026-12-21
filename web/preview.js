"use strict";

// The hosted synthetic review is stateless. Keep the validated trial inputs
// in this tab. No server-side cross-visitor journal or production credentials.
const reviewTab = (() => {
  const key = "focus.fgi.review.v1";
  let enabled = false;
  let journal = [];
  let saving = false;
  function enable() {
    if (enabled) return;
    enabled = true;
    try {
      const saved = JSON.parse(sessionStorage.getItem(key) || "[]");
      if (Array.isArray(saved) && saved.length <= 32) journal = saved;
    } catch {
      // With blocked storage the trial is still usable until a page reload.
      journal = [];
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
      const response = await fetch("/api/v1/demo-journal", {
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
      const reset = document.createElement("button");
      reset.className = "plain";
      reset.type = "button";
      reset.textContent = "Reset trial";
      reset.onclick = () => {
        if (
          !saving &&
          confirm("Clear this tab’s demo feedback and handoffs?")
        ) {
          save([]);
          location.reload();
        }
      };
      note.append(reset);
    }
    form.before(note);
  }
  return {
    enable,
    handles,
    request,
    notice,
    get enabled() {
      return enabled;
    },
  };
})();
