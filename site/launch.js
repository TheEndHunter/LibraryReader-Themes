/* Browsers do not expose a reliable installed-protocol-handler check.
   Try the native link on a genuine click; only auto-download when the page
   stayed visible and focused. Never infer success from a visibility change. */
(() => {
  "use strict";
  let pending = null;
  function statusFor(link, message) {
    const status = link.closest("article")?.querySelector(".launch-status");
    if (status) status.textContent = message;
  }
  function cancelFallback(message) {
    if (!pending) return;
    clearTimeout(pending.timer);
    if (message) statusFor(pending.link, message);
    pending = null;
  }
  const uncertain = "If LibraryReader did not open, choose Download theme below.";
  window.addEventListener("blur", () => cancelFallback(uncertain));
  window.addEventListener("pagehide", () => cancelFallback());
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "visible") cancelFallback(uncertain);
  });
  document.querySelectorAll("a.app-link[data-download]").forEach(link => {
    link.addEventListener("click", event => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
          event.metaKey || event.shiftKey || event.altKey) return;
      cancelFallback(uncertain);
      const article = link.closest("article");
      const download = article?.querySelector("a.download[download]");
      if (!download || download.getAttribute("href") !== link.dataset.download) return;
      // Let the normal anchor activation invoke libread://. Do not use a
      // hidden iframe, background launch, user-agent sniffing or repeated tries.
      statusFor(link, "Opening LibraryReader…");
      const request = { link, timer: null };
      pending = request;
      request.timer = setTimeout(() => {
        if (pending !== request) return;
        pending = null;
        if (document.visibilityState === "visible" && document.hasFocus()) {
          statusFor(link, "If the app did not open, a package download has been requested. You can also download it manually.");
          download.click();
        } else {
          statusFor(link, uncertain);
        }
      }, 3000);
    });
  });
  // An explicit download must not be followed by a second timer download.
  document.querySelectorAll("a.download[download]").forEach(link => {
    link.addEventListener("click", () => cancelFallback());
  });
  const copy = document.getElementById("copy-catalog");
  const field = document.getElementById("catalog-url");
  const copyStatus = document.getElementById("copy-status");
  if (copy && field && copyStatus) {
    copy.hidden = false;
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(field.value);
        copyStatus.textContent = "Repository URL copied.";
      } catch {
        field.focus();
        field.select();
        copyStatus.textContent = "Select and copy the repository URL manually.";
      }
    });
  }
})();
