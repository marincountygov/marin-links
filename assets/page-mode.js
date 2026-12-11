/*
 * Page choices that come in the address
 *   ?simply=qr  the simple QR code page
 *   ?dest=any   any secure website, not only County ones
 * Loaded just before the App Shell, which keeps the page hidden until it has
 * drawn the header, so the parts this hides never show first.
 * assets/app.css hides them. assets/app.js and assets/stats.js read the same
 * attributes. These are public choices, not authentication or access control.
 */
(() => {
  "use strict";

  const parameters = new URLSearchParams(window.location.search);
  // Each one works only when it is there once, with exactly this value.
  const isOn = (name, value) => {
    const values = parameters.getAll(name);
    return values.length === 1 && values[0] === value;
  };
  const page = document.documentElement.dataset;
  if (isOn("simply", "qr")) page.simply = "qr";
  if (isOn("dest", "any")) page.dest = "any";
})();
