"use strict";

// This page is self-contained. A chapter hash selects a time in the video,
// never a role, a live record or a request to the scheduling service.
(() => {
  const $ = (id) => document.getElementById(id);
  const video = $("video");
  const links = [...document.querySelectorAll(".cue")];
  const picker = $("pick");
  const start = $("startFilm");
  const starts = links.map((link) => Number(link.dataset.seconds));
  let selected = -1;
  let pending = null;
  let unavailable = false;
  let retry;

  function mode(show) {
    $("segments").classList.toggle("compact", !show);
    $("textMode").setAttribute("aria-pressed", String(show));
    $("listMode").setAttribute("aria-pressed", String(!show));
  }
  function active(i) {
    if (selected === i) return;
    links[selected]?.removeAttribute("aria-current");
    selected = i;
    links[i].setAttribute("aria-current", "step");
    picker.selectedIndex = i;
    $("previous").disabled = i === 0;
    $("next").disabled = i === links.length - 1;
    if (!start.hidden && !video.ended) {
      start.querySelector("span").textContent = i
        ? "Play chapter"
        : "Play walkthrough";
    }
  }
  function sync() {
    if (pending !== null) return;
    let i = 0;
    while (i + 1 < starts.length && starts[i + 1] <= video.currentTime + 0.015)
      i++;
    active(i);
  }
  function revealPlayer() {
    const stage = video.getBoundingClientRect();
    if (stage.top < 0 || stage.bottom > window.innerHeight) {
      video.scrollIntoView({ block: "center", behavior: "instant" });
    }
  }
  function failure() {
    clearTimeout(retry);
    unavailable = true;
    pending = null;
    video.controls = true;
    start.hidden = true;
    $("alert").hidden = false;
    $("alert").querySelector("p").textContent =
      "This browser couldn't play the recording.";
    mode(true);
  }
  function checkChapterStart() {
    // A fast jump can leave WebKit waiting on the first decoded frame even
    // with the chapter already in memory. Seeking again can leave the same
    // decoder stuck. Restart it once, only for a requested, buffered chapter.
    clearTimeout(retry);
    const target = starts[selected];
    retry = setTimeout(() => {
      const now = video.currentTime;
      if (
        document.hidden ||
        video.paused ||
        video.ended ||
        video.error ||
        video.seeking ||
        video.readyState !== 2 ||
        Math.abs(now - target) > 0.1
      )
        return;
      for (let i = 0; i < video.buffered.length; i++) {
        if (
          video.buffered.start(i) <= target &&
          video.buffered.end(i) > target + 1
        ) {
          const speed = video.playbackRate;
          pending = selected;
          video.load();
          video.playbackRate = speed;
          requestPlayback();
          return;
        }
      }
    }, 2000);
  }
  function play() {
    if (unavailable) return;
    revealPlayer();
    start.classList.add("resume");
    if (video.ended) {
      video.currentTime = 0;
      active(0);
    }
    start.hidden = true;
    video.preload = "auto";
    video.controls = true;
    checkChapterStart();
    requestPlayback();
  }
  function requestPlayback() {
    video.play().catch((error) => {
      if (error.name === "AbortError") return;
      if (error.name === "NotSupportedError" || video.error) return failure();
      // A phone may require another explicit play gesture after a seek.
      if (video.paused) start.hidden = false;
    });
  }
  function seek(i, run) {
    if (!links[i]) return;
    start.classList.add("resume");
    active(i);
    if (unavailable) {
      mode(true);
      links[i].scrollIntoView({ block: "start" });
      return;
    }
    // Interrupt the old chapter before starting another in the same gesture.
    if (run && !video.paused) video.pause();
    if (video.readyState === 0) {
      pending = i;
    } else {
      pending = null;
      video.currentTime = starts[i];
    }
    if (!run) return;
    if (location.hash !== links[i].hash)
      history.replaceState(null, "", links[i].hash);
    play();
  }
  function fromLink() {
    const i = links.findIndex((item) => item.hash === location.hash);
    if (i >= 0) seek(i, false);
    else if (selected < 0) active(0);
  }
  function bindChapter(link, i) {
    link.addEventListener("click", (e) => {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      seek(i, true);
    });
  }
  for (const [i, link] of links.entries()) {
    const label = link.querySelector(".title").textContent;
    picker.add(new Option(`${i + 1}. ${label}`, String(i)));
    bindChapter(link, i);
  }
  const quick = document.querySelector(".quick");
  for (const link of quick.querySelectorAll("a")) {
    bindChapter(
      link,
      links.findIndex((cue) => cue.hash === link.hash),
    );
  }
  quick.hidden = false;
  video.addEventListener("loadedmetadata", () => {
    if (pending !== null) seek(pending, false);
  });
  video.addEventListener("timeupdate", sync);
  video.addEventListener("seeked", sync);
  video.addEventListener("play", () => {
    start.hidden = true;
    video.controls = true;
  });
  video.addEventListener("ended", () => {
    video.controls = false;
    start.hidden = false;
    start.querySelector("span").textContent = "Play again";
  });
  video.addEventListener("error", failure);
  start.addEventListener("click", play);
  picker.addEventListener("change", () => seek(picker.selectedIndex, true));
  $("previous").addEventListener("click", () => seek(selected - 1, true));
  $("next").addEventListener("click", () => seek(selected + 1, true));
  $("rate").addEventListener("change", () => {
    video.playbackRate = Number($("rate").value);
  });
  video.addEventListener("ratechange", () => {
    if (
      [...$("rate").options].some((o) => Number(o.value) === video.playbackRate)
    )
      $("rate").value = String(video.playbackRate);
  });
  $("readInstead").addEventListener("click", () => {
    mode(true);
  });
  $("listMode").addEventListener("click", () => mode(false));
  $("textMode").addEventListener("click", () => mode(true));
  window.addEventListener("hashchange", fromLink);
  fromLink();
  mode(false);
  document.querySelector(".controls").hidden = false;
  document.querySelector(".tabs").hidden = false;
  if (video.error || !video.canPlayType("video/mp4")) return failure();
  video.controls = false;
  start.hidden = false;
  if (selected > 0) start.querySelector("span").textContent = "Play chapter";
})();
