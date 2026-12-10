/*
 * The simple QR code page (?simply=qr)
 * Loaded in the head without defer, so the hidden parts never show first.
 * assets/app.css hides them. assets/app.js and assets/stats.js read the same
 * attribute. This changes what is shown; it is not a security control.
 */
(() => {
  "use strict";

  const values = new URLSearchParams(window.location.search).getAll("simply");
  if (values.length === 1 && values[0] === "qr") document.documentElement.dataset.simply = "qr";
})();
