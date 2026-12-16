/* TripWise 4.0 M1.9 CSRF double-submit header for same-origin state-changing fetch */
(function () {
  const COOKIE = "tw_csrf";
  const READ_METHODS = ["GET", "HEAD", "OPTIONS"];
  function readCookie(name) {
    try {
      const parts = String(document.cookie || "").split(";");
      for (const part of parts) {
        const idx = part.indexOf("=");
        if (idx < 0) continue;
        if (part.slice(0, idx).trim() === name) return decodeURIComponent(part.slice(idx + 1).trim());
      }
    } catch (_) {}
    return "";
  }
  if (typeof window.fetch !== "function") return;
  const nativeFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    try {
      const opts = init ? Object.assign({}, init) : {};
      const method = String(opts.method || (input && input.method) || "GET").toUpperCase();
      if (!READ_METHODS.includes(method)) {
        const token = readCookie(COOKIE);
        if (token) {
          const headers = new Headers(opts.headers || (input && input.headers) || {});
          if (!headers.has("X-CSRF-Token")) headers.set("X-CSRF-Token", token);
          opts.headers = headers;
        }
      }
      return nativeFetch(input, opts);
    } catch (_) {
      return nativeFetch(input, init);
    }
  };
})();
