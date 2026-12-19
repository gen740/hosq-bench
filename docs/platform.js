const alternate = document.querySelector(".cpu a:not([aria-current])");
function syncPlatform() {
  if (!alternate) return;
  const target = new URL(alternate.href);
  const controls = document.getElementById("controls");
  if (controls) target.search = new URLSearchParams(new FormData(controls));
  target.hash = location.hash;
  alternate.href = target.href;
}
function showSection() {
  const target = document.getElementById(location.hash.slice(1));
  // Preserve links to the experiments that moved off the ARM64 overview.
  const archive = document.querySelector('a[href="history.html"]');
  const historical = /^#(reader-|follow-|flex-read$|revision$|cpu-by-format$|recheck$|compile$|json-changes$)/;
  if (!target && archive && historical.test(location.hash)) {
    location.replace(archive.href + location.hash);
    return;
  }
  let expanded = false;
  for (let section = target?.closest("details"); section; section = section.parentElement.closest("details")) {
    if (!section.open) {
      section.open = true;
      expanded = true;
    }
  }
  if (expanded) target.scrollIntoView();
  syncPlatform();
}
window.addEventListener("DOMContentLoaded", showSection);
window.addEventListener("hashchange", showSection);
document.getElementById("controls")?.addEventListener("change", syncPlatform);
if (location.protocol === "file:") {
  const scriptUrl = document.currentScript.src;
  for (const a of document.querySelectorAll("a[data-reference]"))
    a.href = new URL("../reference/" + a.dataset.reference, scriptUrl);
}
