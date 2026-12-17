# Changelog

All notable changes to Marin Links are documented here.

## Unreleased

- The app can be added to a phone's, tablet's or computer's home screen, and its pages open offline after one visit with a connection.
### Added

- A simple QR code page at `?simply=qr`. It shows only the web address, the logo, and the finished code. The list of allowed websites appears only after one is refused.
- `?simply=qr&dest=any` takes any secure website. Its codes go straight to the website and are not counted in Stats.
- A "Non-Marin links" link at the bottom of "Official Marin County websites" opens the `?dest=any` page, which links back.

### Changed

- Stats charts are drawn by the shell's shared chart code instead of Chart.js. Each chart says its result in a sentence, has a Data table and a readout for the arrow keys, and has Copy, Download and Fullscreen under its heading, in place of the single PNG button. Chart.js is no longer shipped.
- The tests read QR codes back with OpenCV alone. It read every test code that a second reader (pyzbar) did, so pyzbar and the ZBar system library are gone.
- "Which websites can I use?" is now "Official Marin County websites" and sits right below the web address.
- The `?dest=any` page no longer shows the Create and Stats tabs or Length. Its links are always Long.
- The page no longer moves as the form loads: the switched-off Background choice is hidden in the page itself, and the line on the `?dest=any` page is there from the start.
- QR code is now the default Type and comes before Link. Reset returns to it.
- Tracking is in a section that starts closed. It opens by itself when one of its fields needs fixing.

- Update the vendored Marin App Shell to 2.20.0. Every phone, email, file and outside link now shows an icon and words that say what it does, and outside links open in the same tab. `scripts/check.sh` runs `audit-links.py`.
- App Shell 2.11.1: the page no longer jumps as it loads. The status line is written in the page so its messages stay visible.

### Changed

- The copies of shared County data are synced by one script kept in `marin-data` (`python3 ../marin-data/scripts/sync_copies.py .`), and `scripts/check.sh` checks them with it. The three `scripts/sync-*.py` files are gone.
- The Place or site choice is now named Place or facility, to match the names the other Marin apps use for places.
- The Marin Links Server address now lives in `marin.yml` (`services.links-server.url` and `source-path`). `scripts/server_settings.py` copies it to `assets/tracker-config.js` and `security.json`, `scripts/check.sh` fails when they differ, and the tests read it from `marin.yml`.
- `scripts/check.sh` finds Python itself (`PYTHON` overrides), and checks for the browser test packages and Chromium before running, with install commands in the message.
- `tests/browser_app.py` waits for the Short QR panel and the finished update instead of racing it, reads the confirmed Short URL from the page instead of assuming a code, and tries OpenCV's QR reader several ways. The Short integration test no longer needs `cairosvg`; the browser draws the SVG.

### Added

- Place or site now has a list to choose from: every city, town, community, supervisorial district and facility in Marin County, with permanent codes such as `san-rafael`, `marin-district-3` and `civic-center`. "Something else" still lets people type their own. The list comes from the shared data in `marin-data`, and Stats shows the names.
- `tests/requirements.txt` and `.github/workflows/check.yml`, which runs the browser checks on GitHub Actions.
- Eight Content choices, with permanent codes `ct-01` to `ct-08`: Button, Text link, Image or banner, Header, Footer, Email signature, Version A and Version B. Content tells which piece or spot in a source a link was used in, so it does not repeat Source or Channel; whether a link is a QR code is the automatic `via` label.
- The Channel "Print or QR code" is now "Print" (code `ch-05` is unchanged, so past visits still resolve). Whether a link is a QR code is the automatic `via` label, not a Channel.

## 0.2.0 - 2026-10-28

### Added

- Explicit anonymous Short creation for Link, QR code, and **Add many web addresses**, using the Marin Links Server v0.4.5 request and response contract.
- Cryptographically random retry keys. An unchanged retry keeps the same request body and key after a lost response or temporary outage.
- Sequential batch creation with one request at a time, visible progress, per-row results, Stop, safe Retry remaining, Copy all, and CSV export.
- Separate Short URL reports for overall totals and one known Short URL, including privacy suppression and missing-code handling.
- Offline mocked browser coverage for creation, retries, partial batches, rate limits, response validation, Short reports, and decoded PNG and SVG exports.

### Changed

- Long links continue to use the configured root `/?d=` endpoint. Server reports use `/s/api/v1/` routes.
- Capability discovery is treated as guidance. The configured server root remains the trusted base for returned Short URLs.
- The fresh 0.1.0 interface is retained, including Link/QR choices, **Add many web addresses**, Source and Content fields, Send date, and optional Long QR captions.
- CSP, privacy guidance, development notes, and specifications now describe explicit Short creation and the v0.4.5 server contract.
- User-facing Short creation and reporting text uses plain, nontechnical language.

### Fixed

- Typing, previews, tab changes, copying, QR export, and Stats loading never register a Short URL.
- A changed form cannot use an older Short result as the current output. Confirmed prior results remain available separately.
- Temporary or uncertain failures do not receive a new retry key for an unchanged request.
- A `403`, `429`, `503`, or global quota error stops remaining batch requests while preserving completed rows.
- Malformed, foreign-host, or noncanonical server responses are rejected before a URL can be copied or encoded.
- A missing or private one-code report no longer hides the overall Short URL report.
- Frontend channel codes map to the server's `email`, `social`, `print`, `qr`, or `other` values without changing the tracked destination details.

## 0.1.0 - 2026-10-23

### Added

- Starting point copied from Marin QR 0.2.2: the QR code generator, its link checks, and its tests.
- A Link or QR code choice. Both go through the County tracker so visits are counted.
- Create and Stats tabs. Stats shows visits over time, top links, tracking details, and browsers from the tracker.
- A Logo upload and a White or Transparent Background choice for QR codes.
- Channel and campaign name fields under Tracking. They set the standard labels so visits group cleanly on Stats.
- Dropdowns for common tracking values, with "Something else" to type your own.
- Agency dropdown (the County list of agencies and departments, with divisions) and a Campaign dropdown with saved campaigns. Stats can be filtered by agency.
- A Reset button that clears the form.
- A Logo dropdown with the Marin logos read from the Brand Center list (A to Z). New brands show up on their own. A built-in list is used if the Brand Center cannot be reached. Uploading your own logo is switched off for now.
- A "via" label (`qr` or `link`) on every web address, and a "QR codes and links" chart on Stats.
- A send date field that adds the date, such as `261023`, in front of the version label.
- Print help for QR codes: the smallest print width, a note when the code is crowded, and a print size choice (about 300 pixels to the inch) for PNG downloads.
- Many links: paste up to 100 web addresses, get a link for each one, copy them all, or save a CSV.
- Stats: Download CSV and Copy link, which keeps the time, agency, link, and detail choices.
- A master list of agencies, departments, and divisions in `data/agencies.json`, with a schema and a script that checks it and builds the list the page uses.

### Fixed

- The QR code download controls no longer run off the edge of a phone screen.
- The tracking name button now has a name that includes the words shown on it.
- Approved websites include `marinfair.org`, `marincultural.org`, and their subdomains.

### Changed

- Nothing is layered over a QR code logo. Center alignment marks are no longer painted back on top.
- One Download button with a PNG or SVG choice. Copy PNG is removed. Copy link stays.
- Tracking detail names lead with plain words, with the technical name below.
- Removed the tracking example and tracking help text.
