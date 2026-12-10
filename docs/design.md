# TankIQ: design notes

This document describes how TankIQ looks and works, and why: what the interface was like, what was wrong with it, which options were considered and what was decided. It began as the plan for the redesign in phase 3 and the record of how it was built (each page below has screenshots of the result). Later sections record the steps after it, phase 4 (more than one car, electric cars) and the ideas for later (section 10), with the decisions made along the way.

- **Stack:** Vue 3, TypeScript, Pinia and Chart.js, built with Vite. Styles are plain CSS with custom properties (design tokens) in [`ui/src/main.css`](../ui/src/main.css).
- **Status:** the redesign is built. Done: the colours (A2, version 2.1.0), the buttons (A3, version 2.2.0), type, numbers and icons (A4, version 2.3.0), the automated accessibility check (A5, version 2.3.1), the layout with a phone menu (B1, version 2.4.0), the Log page (B2, version 2.5.0), the Dashboard (B3, version 2.6.0), Statistics (B4, version 2.7.0) and Account, Login and Privacy (B5, version 2.8.0): every page now follows the design.

---

## Contents

1. [Where the design started](#1-where-the-design-started)
2. [What was wrong](#2-what-was-wrong)
3. [Process](#3-process)
4. [Decisions](#4-decisions)
5. [The design system](#5-the-design-system)
6. [Pages](#6-pages)
7. [Accessibility](#7-accessibility)
8. [Implementation plan](#8-implementation-plan)
9. [Phase 4](#9-phase-4)
10. [Future development options](#10-future-development-options)
11. [Phase 5: receipt scanning](#11-phase-5-receipt-scanning)

---

## 1. Where the design started

Before the redesign, TankIQ had a working, consistent layout: a sidebar, a footer, cards and tables, with a light and a dark theme. It used about 50 CSS custom properties, so the colours were already in one place. But the look had never been designed as a whole; it had grown page by page.

![The Log page before the redesign](images/before-after/after-log.png)

*The Log page before the redesign: each row has a solid green Edit and a solid red Delete button.*

---

## 2. What was wrong

The interface was reviewed page by page in both themes, on a laptop (1366 px) and a phone (390 px) screen, and the main colour pairs were measured against [WCAG 2.2](https://www.w3.org/TR/WCAG22/#contrast-minimum), the accessibility standard. Normal text needs a contrast of at least **4.5:1** and borders of fields at least **3:1**.

### Contrast

| Element | Contrast | Result |
|---|---|---|
| White text on the green buttons (Edit, Try the demo, active menu item) | 2.5:1 | Fails |
| White text on the blue buttons (Add Entry, Monthly) | 3.7:1 | Fails |
| White text on the pale blue Sign in button | 2.1:1 | Fails, and looks disabled |
| Green "TankIQ" logo on the light sidebar | 2.3:1 | Fails |
| Dark mode: card border against the card | 1.0:1 | Invisible |
| Dark mode: input field against the card | 1.2:1 | Fields barely visible |
| White text on the red Delete button | 4.8:1 | Passes |

### Other problems

- **No main colour.** Green and blue both acted as the main colour: the logo, active menu item, Edit and Sign out were green; Add Entry, Monthly/Yearly and Sign in were blue. Both were the default colours of the Tailwind CSS palette, so the app looked like a template.
- **No order of importance between buttons.** In the Log, every row had a solid green and a solid red button: 20 bright buttons on one screen, and red, which means danger, everywhere.
- **Dark mode was an afterthought:** borders disappeared, the footer turned a muddy grey.
- **Numbers not formatted:** "74078.0 km", "34270.00 ₪", and the shekel sign rendered as a tiny box.
- **The same emoji (📊) as the icon of every page.**
- **On a phone, the whole sidebar came first**, so the user scrolled past the menu before reaching the form. That's the main use case: logging a fill-up at the pump.

---

## 3. Process

1. **Audit:** screenshots of every page in both themes and both sizes, and contrast measured for every main colour pair (section 2).
2. **Framework check:** before redesigning, Vue was compared with React and Angular, because a redesign rewrites every page anyway and would be the cheapest moment to switch (decision 1).
3. **Directions:** three colour directions were mocked up on the same screens (Dashboard and Log, laptop and phone), each with light and dark versions, and every colour pair checked for contrast before it was used.
4. **Review rounds** on the mockup, each one changing the design:

| Round | Feedback | Change |
|---|---|---|
| 1 | Choose a direction | Teal, over blue and amber |
| 2 | "What about the dark colour scheme?" | Dark mode was only behind a toggle; added a full row of dark screens next to the light ones |
| 3 | White is dominant | Background changed from white to grey with a hint of green; the most important number moved onto a deep-teal tile; teal added to the active menu item, chart fill and efficiency tags |
| 4 | "Looks a bit bare bones" | Motion added: load-in, chart drawing, count-up numbers, hover and press feedback, smooth theme switch, confirmation messages |
| 5 | A faded background picture, a wheel or fuel icon | A large teal wheel outline behind the content, in both modes |
| 6 | The wheel is invisible | Opacity raised from 7% to 16% |
| 7 | Move the wheel up | Centred vertically, partly off the right edge |

---

## 4. Decisions

### 1. Stay with Vue

React and Angular were compared with staying on Vue. React has the largest job market and the largest choice of ready-made, accessible components; Angular fits large enterprise apps. Nothing in TankIQ needs either, and Vue does the same with less code. The project's focus is on the backend, data, security and operations, so the weeks a rewrite would take are spent there instead. **Decision: stay with Vue.**

### 2. Borrow proven colours rather than invent them

Design is not the author's background, so the colours are based on [Radix Colors](https://www.radix-ui.com/colors) (its teal and its green-tinted greys): scales designed so that the text and background steps pass contrast in light and dark mode. A few steps were darkened where a pair measured just under the limit. The components stay TankIQ's own: no component library (PrimeVue, Naive UI) and no Tailwind, which would have added a large dependency or meant rewriting all the CSS.

### 3. Teal

| Direction | Feel | Main button text (light / dark) | |
|---|---|---|---|
| **Teal** | Calm, efficient | 5.2:1 / 6.7:1 | **Chosen** |
| Blue | Trusted, like a banking app | 4.8:1 / 8.1:1 | |
| Amber | Fuel, car dashboard | 7.2:1 / 11.0:1 (dark text on amber) | |

Teal is close to the green the app already used, so it keeps the identity, and it suggests efficiency and saving. Unlike the old green, it is dark enough for white text.

### 4. Less white

A plain white page with white cards felt empty. The page background is a very light grey with a hint of green (`#f4f7f6`), so white cards stand out from it. A deep teal (`#0d3d38`) carries the most important number on each page.

### 5. Motion, with a purpose

Every effect shows a change or a result: content arriving, a value being added, a theme switching. All effects are short (at most about 1.5 seconds) and switched off for people who ask their system for less motion.

### 6. A wheel in the background

A large, faded wheel outline behind the content gives the app character without competing with the data. A wheel was chosen over a fuel pump because the logo already shows a pump, and because a wheel fits any car, which also suits the electric cars added in 3.0.0.

---

## 5. The design system

### Colours

| Token | Light | Dark | Used for |
|---|---|---|---|
| Background | `#f4f7f6` | `#101211` | Page |
| Surface | `#ffffff` | `#171918` | Cards, sidebar, fields |
| Raised | `#eef1f0` | `#202221` | Table header, hover, segmented control |
| Line | `#dfe3e2` | `#2b2f2d` | Card borders, dividers |
| Field border | `#868e8b` (3.4:1) | `#6a716e` (3.5:1) | Input and select borders |
| Text | `#1a211e` (15.2:1) | `#eceeed` (16.1:1) | Body text |
| Muted text | `#5f6563` (5.5:1) | `#adb5b2` (8.4:1) | Labels, notes |
| Accent | `#0b7a6d` | `#2bc4ad` | Main buttons, chart line |
| Text on accent | `#ffffff` (5.2:1) | `#0d2d2a` (6.7:1) | Main button labels |
| Accent text | `#00695c` (6.1:1) | `#0bd8b6` (7.8:1) | Links, active menu item |
| Tint | `#e0f8f3` | `#10302b` | Selected item, chart fill, good-efficiency tag |
| Deep teal | `#0d3d38` | `#0f3b35` | Key number tile, logo, messages |
| Danger | `#ce2c31` (5.2:1) | `#ff9592` (8.4:1) | Delete account, errors |

Contrast is measured against the background the colour is used on.

### Type

- **Inter** for all text, with tabular figures (`font-variant-numeric: tabular-nums`) so numbers line up in columns.
- **Space Grotesk** only for the TankIQ name.
- Both fonts are bundled with the app rather than loaded from Google Fonts, so a visit sends nothing to a third party (a browser test checks that no page loads anything from another site).
- Icons come from [Lucide](https://lucide.dev): one set of line icons, of which only the ones used are bundled.
- Numbers are formatted for the reader: "74,078 km", "₪34,270", "16.2 km/L".

### Buttons

| Kind | Looks like | Used for |
|---|---|---|
| Primary | Solid teal | The one main action on a screen: Add fill-up, Sign in, Save |
| Secondary | Outlined | Other actions: Import, Export, Cancel, Sign out |
| Ghost | Text or icon only | Repeated, quiet actions: Edit and Delete on each row, View all |
| Danger | Solid red | Only the last step of something that cannot be undone |
| Disabled | Grey with a dashed border | Never looks like a pale primary button |

Every button is at least 44 px tall (the usual touch target on phones; 40 px in table rows and the sidebar, still well above the 24 px WCAG 2.2 asks for) and has visible hover, press and keyboard-focus states. A choice between views, such as Monthly and Yearly, is a segmented control rather than a row of buttons.

### Motion

| Effect | What happens |
|---|---|
| Cards rise in | On load, cards fade up one after another (0.55 s each, 60 ms apart) |
| Chart draws itself | The line traces left to right, then the latest point pops in |
| Numbers count up | Dashboard totals count from zero on load |
| Hover and press | Cards lift, buttons brighten and press down, table rows highlight |
| Smooth theme switch | Colours fade between light and dark; the sun or moon icon spins in |
| Feedback | A message slides in after adding or deleting, with Undo for deletes; a new row glows briefly |

All of it is CSS transitions and keyframes plus one `requestAnimationFrame` count-up: no animation library. A `prefers-reduced-motion` rule turns it all off.

---

## 6. Pages

- **Layout (done, 2.4.0):** sidebar on a laptop; on a phone, a **menu bar at the bottom** so the content comes first. The footer is removed: the version and the Privacy link move to the bottom of the sidebar, and the theme switch becomes a sun/moon button in the page header.

  ![The new layout on a laptop: sidebar with the signed-in user, version and Privacy link at the bottom; the theme button at the top right; the faded wheel behind the content](images/design/b1-laptop.png)

  ![The new layout on a phone: logo, theme button and Sign out at the top, the menu at the bottom](images/design/b1-phone.png)

  On a phone the top bar holds the logo, the theme button and Sign out, and the version and Privacy link sit at the end of each page. The sign-in page has its own theme button and the Privacy link, which used to be in the footer. A signed-in user who opens the privacy notice now keeps the menu.
- **Dashboard (done, 2.6.0):** a greeting, the average efficiency on a deep-teal tile with a small trend line, three stat tiles (number large, label small), the efficiency chart with your average as a dashed line, and the three latest fill-ups.

  ![The Dashboard on a laptop: greeting, the latest month's efficiency on a deep-teal tile, three stat tiles, the chart of the last 12 months with a dashed average line, and the three latest fill-ups](images/design/b3-laptop.png)

  ![The same in dark mode](images/design/b3-laptop-dark.png)

  ![The Dashboard on a phone](images/design/b3-phone.png)

  Decisions made while building it:
  - **The key number is the latest month** (or year), compared in words with your average (or the year before): "0.7 km/L better than your average". An arrow shows the direction, but the words carry the meaning.
  - **The chart shows the last 12 months**, not every month since the first fill-up: about 100 points did not fit, and the full history is on the Statistics page. The yearly view still shows every year.
  - **The chart is described in words** for screen readers: period, highest, lowest, latest and your average.
  - **Tiles say something about the number:** "since November 2017", "₪331 a month on average", "₪7.02 in November 2025". "Best month" and "Trips logged" were dropped as tiles; the number of fill-ups is in the line under the greeting.
  - **Motion:** the cards rise in one after another, the numbers count up, the small trend line draws itself. All of it is off for people who ask their system for less motion, and the accessibility check waits for it to finish before measuring contrast.
- **Log (done, 2.5.0):** the new fill-up form in one card with a large Add fill-up button; a table with numbers aligned right, efficiency as a tag (teal when better than your average) and quiet Edit and Delete icons. On a phone, cards instead of the table.

  ![The Log on a laptop: the New fill-up card, then search, sort and the table with efficiency tags and pencil and bin icons](images/design/b2-laptop.png)

  ![The Log on a phone: Add fill-up button and one card per fill-up](images/design/b2-phone.png)

  Decisions made while building it:
  - **Editing happens in a dialog**, not in the table row. The same dialog works on a phone, where a row has no room for five fields, and on a phone it also holds the new fill-up form, so the list comes right after one large button.
  - **The form starts empty and dated today**, instead of showing "0" in every field: a fill-up is usually logged at the pump, on the day.
  - **The efficiency tag says it in words too:** screen readers hear "16.7 km/L, better than your average", so colour is not the only signal.
  - **Sorting is one list of useful orders** (newest, oldest, best or lowest efficiency, highest cost, longest distance) instead of a field and a direction.
  - Import and Export moved to the page header; the CSV format is explained under the list.
- **Deleting (done, 2.5.0):** no confirmation box for a single fill-up; it is deleted at once with an **Undo** message, which stays 8 seconds. Undo adds the fill-up back. Red and a confirmation stay for what cannot be undone (deleting all entries or the account).

  ![After a delete: a message at the top right with Undo](images/design/b2-undo.png)
- **Statistics (done, 2.7.0):** a report for one year or one month. The view and the period are in the page header; the period's figures, the summary sentence and the insights are in one card; then the charts.

  ![Statistics on a laptop: "2025 at a glance" with four figures, the summary and insights, then the efficiency chart with the average line](images/design/b4-laptop.png)

  ![A monthly report in dark mode: one bar per fill-up](images/design/b4-laptop-dark-monthly.png)

  ![Statistics on a phone](images/design/b4-phone.png)

  Decisions made while building it:
  - **Periods by name:** "November 2025" in the list instead of "2025-11", and chart labels "Jan" or "5 Nov".
  - **One card per question,** with the heading on the card instead of a second title inside the chart. Cost and distance sit side by side on a laptop.
  - **A year is a line, a month is bars:** a year's months form a trend; a month's few fill-ups are separate events.
  - **The sentence and the insights agree.** Before, the sentence said "efficiency was higher than in an average year" while the insight below said "close to average": the sentence counted any difference, the insight allowed 10%. Within 10% the sentence now says "slightly higher".
  - **Every chart is described in words** for screen readers (highest and lowest point, and for efficiency your average).
- **Account, Login and Privacy (done, 2.8.0)** follow the same system.

  ![The sign-in page: logo, name and a one-line description above the card, the wheel behind it](images/design/b5-login.png)

  ![The sign-in page in dark mode](images/design/b5-login-dark.png)

  ![The Account page: the same page header and cards as the other pages](images/design/b5-account.png)

  ![The privacy notice with a list of its sections](images/design/b5-privacy.png)

  Decisions made while building them:
  - **One message area for the whole app:** the slide-in message from the Log (with Undo) is now shared, so Account confirms "Password changed" the same way, and a message survives moving to another page.
  - **Every field is 44 px tall** with its label above it, on every page; 16 px text keeps phones from zooming in when a field is tapped.
  - **Errors and notices** under a form share one style, with an icon, so they do not rely on colour alone.
  - **Page titles have no icon:** the menu next to them already shows it, and only some pages had one.
  - **The privacy notice got a list of its sections** and a clearer back link; its wording is unchanged.

---

## 7. Accessibility

- All text passes WCAG AA contrast (4.5:1) in both modes, and field borders pass 3:1 (tables above).
- Icon-only buttons have labels for screen readers ("Delete fill-up of 6 Dec 2026"); decorative pictures, such as the background wheel, are hidden from them.
- Every action is a real `<button>` or link, reachable with the keyboard and with a visible focus ring.
- Colour is never the only signal: an efficiency tag shows the number too.
- Motion respects `prefers-reduced-motion`.
- An automated check ([axe-core](https://github.com/dequelabs/axe-core) in the Playwright tests, [`ui/e2e/accessibility.spec.ts`](../ui/e2e/accessibility.spec.ts)) scans every page in both themes against WCAG 2.2 A and AA, so CI fails if a later change breaks contrast or labels. Its first run found two fields without a name for screen readers: the period list on Statistics and the CSV file field on Log. Both are fixed.
- Automatic checks find only part of the problems (about a third, by common estimates); keyboard use and screen-reader reading still need checking by hand.

---

## 8. Implementation plan

Each step is its own version with screenshots before and after.

| Step | What | Version |
|---|---|---|
| A2 | Colour tokens for both themes in `main.css`; no fixed colours left in components (print styles keep black ink) | 2.1.0, done |
| A3 | Button system, focus states, theme switch button | 2.2.0, done |
| A4 | Type, number formatting, an icon set instead of emoji | 2.3.0, done |
| A5 | Accessibility check in CI | 2.3.1, done |
| B1 | Layout: sidebar, phone menu at the bottom, theme button, wheel background; footer removed | 2.4.0, done |
| B2 | Log: form card, table with tags and icon buttons, cards on a phone, edit dialog, delete with Undo | 2.5.0, done |
| B3 | Dashboard: key number tile with trend line, stat tiles, 12-month chart with average line, recent fill-ups, motion | 2.6.0, done |
| B4 | Statistics: period in the header, summary card with figures and insights, chart cards with descriptions | 2.7.0, done |
| B5 | Account, Login and Privacy; shared messages, fields and notices | 2.8.0, done |

Phase 3 is finished (tag `phase-3`, 2.12.3). The steps below, odometer entry, the installable app, and units and currency, were built on this design. Offline mode (C2) is parked; see the end of this section.

### Units and currency (D2, 2.11.0)

A "Your car" card on the Account page: a name, and the units every page shows and every form takes. Distance in kilometres or miles; fuel in liters, US or UK gallons; efficiency as km/L, L/100 km or mpg (US or UK); and a currency from a list of 25.

Decisions made while building it:
- **Fill-ups are stored in km, liters and price per liter, always** (since 3.0.0: `amount` in the car's base unit, litres or kWh, and `price_per_unit`; see E2). The vehicle only says how to show and take them, and the frontend converts at the edge (`ui/src/utils/units.ts`, the only file that does unit maths). Switching to miles rewrites nothing, so switching back is exact and the API, CSV files and statistics stay in one system.
- **Comparisons stay on the stored km/L** (since 3.0.0: `km_per_unit`, km/L or km/kWh). "Better than your average", best month, sorting by efficiency and the insights are all decided in km/L, where higher is always better; only the number shown changes. So L/100 km, where the lower number is the better one, came out right without special cases, and the Dashboard says "better than" or "worse than" instead of "below". This is the groundwork for electric cars (kWh/100 km).
- **The currency is a label;** amounts are never converted (there are no exchange rates in a fuel log). Symbols are the short local ones ("$", "€", "₪"), not British English's "US$".
- **A vehicle table, one per account at the time** (superseded: more than one car and linked entries came with E1 in 2.13.0, and the `/vehicle` endpoint was replaced by `/vehicles` and removed in 3.0.0).
- **The form takes values in the user's units** and converts on saving. Editing a fill-up shows it rounded to what the fields take (0.1 mi, 0.01 gal), so saving it unchanged in miles or gallons can move a stored value by that rounding; in km and liters nothing moves. Undo after a delete restores the stored values directly, without converting.
- **The server's odometer messages use the user's distance unit** ("higher than 10,000 mi"); the input limits are converted for the browser's own checks.
- **The demo's units are put back** with its data (for the first visitor after 30 idle minutes, and daily), so one visitor switching to miles does not leave it that way for the next.

### Installable app (C1, 2.10.0)

TankIQ is a PWA: a web app manifest says what the installed app is called, which icons it uses and that it opens in its own window; a service worker keeps the app's files on the device so it opens at once. Built with `vite-plugin-pwa` (Workbox), which writes both at build time.

Decisions made while building it:
- **Only the app's own files are cached, never the API.** The numbers on screen always come from the server, so an installed app cannot show an old log or let two devices disagree. Using it offline would be step C2.
- **A new version takes over as soon as the browser finds it, and the page reloads onto it** (`autoUpdate`, `skipWaiting`, `clientsClaim`, and `src/serviceWorker.ts`). Right after opening, the page reloads at once; later (an open page checks every hour), it switches at the next move to another page, so nothing being typed is lost. No "reload to update" prompt. Until 3.1.1 `skipWaiting` was missing, so a new version waited until every TankIQ tab was closed, and open pages kept running the old app: after 3.0.0 renamed the entry fields, that old app showed empty values and charts at 0 against the new server. The fix was tested by installing one build in a browser, deploying the next, and opening the page once.
- **The service worker is registered by the app's own code** (`virtual:pwa-register`), not an inline script, because the content security policy allows only scripts from this site. The policy itself did not change: `default-src 'self'` already covers the manifest and the worker.
- **nginx sends `no-cache` for `index.html`, the service worker and the manifest,** so a new version is found on the next visit, and a year of caching for the hashed files in `/assets/`. It uses `expires` rather than `add_header`, which in a location block would drop the security headers.
- **Icons are drawn from the logo by a script** (`ui/scripts/make-icons.mjs`): the fuel pump in white on deep teal, at 192 and 512 px, a maskable one with the pump inside the area Android never crops, and a 180 px one for the iPhone home screen. The status bar takes the same deep teal.
- **Fonts: only the Latin subsets are stored ahead;** the other alphabets load only if a page needs them.
- **For trying it on a phone,** an opt-in `tunnel` service gives a temporary HTTPS address, and `TANKIQ_TRUSTED_ORIGINS` can now be set from `.env` so sign-in works from that address.
- **Sharing is one command** (2.10.1–2.10.2): `scripts/share.ps1` starts the tunnel, reads its address from the tunnel's log with a regular expression, allows sign-in from it, prints it, copies it to the clipboard and draws it as a QR code to scan with the phone camera. Enter undoes both. The QR code comes from `qrencode` in a throwaway Alpine container (nothing to install) and is drawn in black and white half blocks, two rows of squares per line, so it scans on dark and light terminals; it was checked square by square against `qrencode`'s own output.
- **It only works while this computer is on,** and the address changes each run, so an installed app has to be opened again from the new address. A permanent link needs deployment.

### Odometer entry (D1, 2.9.0)

An optional "Odometer" field before the distance (labelled in the car's distance unit since D2, "Odometer (km)" or "(mi)"), in the new fill-up card and the edit dialog. With a reading, the distance may stay empty (its placeholder then says "Automatic"); the server works it out as this reading minus the latest earlier one, less the distance of any fill-ups logged in between without a reading (they already hold part of it; fixed in 3.1.6, before that they were counted twice). If those already add up to more than the readings show, the distance is asked for. The Log shows the reading in small text under the date ("at 84,620 km"), and on a phone in the card's second line.

Decisions made while building it:
- **The server works the distance out, not the browser,** so the rule lives in one place and any client gets the same answer. It sees all readings; the page only sees what it has loaded.
- **Readings must go up with the date.** A reading lower than an earlier one, or higher than a later one, is refused with both readings named. Two fill-ups on the same day are ordered by when they were added.
- **The first reading needs a distance:** there is nothing before it to subtract. A gap of more than one tank's range (5,000 km) asks for the distance too, because a fill-up is probably missing.
- **A distance is worked out once, when saved.** Editing or deleting another fill-up later does not change it: no stored number changes without the user touching that fill-up.
- **A typed distance wins** over the readings (for example after a trip-meter reset or a missed fill-up).
- **CSV import and export** have an `odometer` column since 3.1.7, before the notes (an outside review found that an export and import lost the readings); files without it still import. Imported rows need a distance. The JSON account export includes the readings.
- **Kilometres only at first;** readings follow the car's distance unit since D2 (2.11.0).

### Parked: offline mode (C2)

The installed app already opens without a network (its files are cached), but the fill-ups come from the server, so offline it shows no data and cannot add any. Offline mode would keep the last data loaded on the device and queue new fill-ups to send later, with a message when the server refuses one (the odometer checks run there).

It is parked because it needs a fixed address. The phone treats every address as a separate app with its own storage, and the share script's address changes on each run, so a fill-up queued under one address would never reach the next. With TankIQ run locally, the server being off is also the usual reason the app is "offline", and no client-side queue fixes that. Offline mode is worth building together with hosting or a named tunnel on a domain.

## 9. Phase 4

Phase 4 turns "one person, one petrol car" into "one person, any number of cars". Built: more than one car (E1) and electric cars (E2). Comparing cars (E3) was decided against; see the end of this section.

### More than one car (E1, 2.13.0–2.14.0)

An account has up to 10 cars, and every fill-up belongs to one. A Car menu, under the logo (in the phone's top bar), chooses the car every page shows; the Account page edits the shown car, adds one ("Add a car") and deletes it (Danger zone, with the password).

Decisions made while building it:
- **The picker appears only with a second car.** An account with one car, the demo included, looks exactly as before.
- **Entry routes take `?vehicle_id=`, and default to the first car.** Clients from before (and the old `/vehicle` routes, deprecated then and removed in 3.0.0) kept working unchanged, so this was a minor version, not a major one.
- **The database refuses an entry on another user's car.** An entry's `(vehicle_id, user_id)` is a foreign key to `(vehicles.id, vehicles.user_id)`, so the rule holds even for code that skips the repository. The repository is scoped to user and car as well, and another user's car is a 404, like one that does not exist.
- **Existing data moved in three steps** (migration 0009): add the column, link every entry to its user's first car (creating the default car where there was none), then make it required.
- **Odometer readings are per car,** and their messages use that car's distance unit.
- **The last car cannot be deleted:** every page needs a car to show. Deleting a car deletes its fill-ups, so it asks for the password, like deleting all entries.
- **The chosen car is remembered in the browser** (only its id, used only if it is one of the signed-in user's cars), so a reload opens on it.
- **Undo after a delete puts the fill-up back on its own car,** even if another car is shown by then.
- **A new car copies the shown car's units** and is called "Car 2" (3, ...), with its name selected to type over: most households use one set of units.

### Electric cars (E2, 3.0.0)

A car runs on fuel or electricity, chosen on the Account page ("Runs on"). An electric car logs charges in kWh, shows kWh/100 km, km/kWh or mi/kWh, and every page says "charge" where a fuel car says "fill-up".

Decisions made while building it:
- **Generic fields, filled in by the car.** An entry stores an `amount`, a `price_per_unit` and gets a `km_per_unit`; the car's energy says what the unit is (litres or kWh). The names `liters` and `price_per_liter` are gone from the database (migration 0010 renames the columns, so no value changes), the API and CSV export. The alternative, separate `kwh` columns next to `liters`, would have left half the columns empty on every row and every statistic with two versions.
- **One object per kind of energy** (`app/energy.py`, mirrored in `ui/src/utils/units.ts`). Each holds its base unit, its limits (200 L or 250 kWh per entry), its words ("fill-up", "charge") and the units that suit it. The service, the validation and the pages ask the car's energy type instead of testing `if electric` in many places, so a third kind (hydrogen, say) is one new object.
- **The kind of a car is fixed once it has entries.** Changing it would silently turn 40 L into 40 kWh. An empty car can change freely; otherwise the answer is "add another car".
- **Limits in two layers.** The request model checks the largest limit of any kind (it does not know the car yet); the service then checks the car's own limit, so 220 is refused on a fuel car and accepted on an electric one. Bulk import skips rows over the car's limit and says why.
- **Old clients were removed, not kept.** This is a portfolio project with one client, the app itself, so 3.0.0 breaks the API on purpose: the old field names and the deprecated `/vehicle` routes are gone, with no aliases left behind. CSV import still reads files exported before 3.0 (same columns, old header), because those are the user's own files, not a client.

- **The demo has both kinds** (3.1.0): its first car is the petrol one, so the demo opens as before, and the Car menu shows an electric car with a year of charges. Most are at home at the night rate and about one in five at a fast charger, so the price chart shows why charging at home matters. The daily reset empties the first car before resetting it, since a visitor may have emptied it and made it electric, and a car's kind can only change while it is empty.

**How this would be done with real outside clients.** Removing fields in one release is only reasonable when you own every client. With apps in users' phones or other teams calling the API, the change would be rolled out as *expand, migrate, contract*:
1. **Expand:** add `amount` and `price_per_unit` next to `liters` and `price_per_liter`; accept either on input and return both.
2. **Migrate:** mark the old fields and routes deprecated (in the OpenAPI schema, and with `Deprecation` and `Sunset` response headers giving the removal date), log which clients still use them, and tell their owners.
3. **Contract:** remove the old names only after the sunset date, once the logs show no one uses them.

The other common route is a versioned API: keep `/v1` frozen with the old fields and put the new shape in `/v2`, retiring `/v1` on a published date. Expand-migrate-contract suits small changes like a rename; a version suits a change in meaning, which this one partly is (an amount is no longer always litres).

### Decided against: comparing cars (E3)

E3 would have put the user's cars side by side. Efficiency cannot be compared across kinds (km/L and kWh/100 km measure different things), so the comparison would have been cost per km. It was dropped: TankIQ is for personal use, and someone with two cars mostly wants to know what each one costs, not to rank them. Cost per km is kept as an option for each car's own statistics (section 10).

### Exact money (3.2.0)

Amounts and prices were stored as floats, which cannot hold most decimal fractions exactly: 39.23 is kept as 39.229999…, and 30.5 L at 7.97 came to 243.08499999999998, which rounded to 243.08 while the pump printed 243.09. An outside review flagged it, as any backend reviewer would.

Decisions made while building it:
- **Exact where the value is written down, float where it is measured.** `amount` and `price_per_unit` are NUMERIC in the database and `Decimal` in Python, and a total is rounded to the agora half up, like a till. Distance, the odometer and efficiency stay floats: they are measurements, and their error is far below the float's.
- **The API still sends plain JSON numbers.** By default, Pydantic sends a `Decimal` as text (`"7.70"`) so nothing on the way can change it. The browser reads every JSON number as a float anyway, so text would only have moved the conversion into the frontend. The exact part is the storage and the sums, where the rounding happens.
- **No stored value changed.** Migration 0011 converts each float to the shortest decimal that is the same number, so 39.23 stays 39.23, with no fixed scale and so no rounding. New input is kept to a millionth of a unit: finer digits are only conversion noise (10 US gallons arrive as 37.854117840000004 L).

## 10. Future development options

Ideas that fit TankIQ but are not planned. Each would be its own step, planned and approved before it is built.

### Year in review

A year-end report on one's own data, in the style of a music app's "wrapped": a few full-screen cards to step through, offered on the Dashboard in December and January and kept for past years.
- **Backend:** one route, e.g. `GET /stats/year-in-review?year=2026`, worked out in the database. Candidates: distance as a trip ("Tel Aviv to Paris and back"), money spent, the cheapest and dearest fill-up or charge, the best and busiest month, the longest gap between entries, this year against last year, CO₂ for a fuel car, and, for an electric car, what the same distance would have cost in petrol at that year's prices.
- **Frontend:** the cards, with the motion the app already has (and none for users who ask for reduced motion).
- **Demo:** it has three years of data, so it would show 2024 to 2026.

### Cost per km

One more figure on each car's Statistics: money spent divided by distance. It is the one number that means the same for a fuel car and an electric one.

### Offline mode (C2)

Parked until there is a fixed address (hosting, or a named tunnel on a domain); see section 8.

### Hosting and accounts

Hosting, sign-up and password reset are frozen for now: TankIQ runs locally, and accounts are created from the command line.

**Before a real deployment** (from the security review of December 2026; none of these matters on one computer with the occasional tunnel):
- **HTTPS everywhere:** session cookies marked `Secure` (with the `__Host-` prefix), and HSTS in nginx.
- **Containers:** `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`, a `pids_limit`, and read-only file systems (with tmpfs where needed) for the backend and nginx too, not only the reader.
- **Database:** the app connects as a role that owns its tables and nothing more, not as the superuser the PostgreSQL image creates; migrations can keep the owner role.
- **Secrets:** the database password as a Docker secret (a file) rather than an environment variable, which `docker inspect` shows.
- **Backups:** encrypted, and a copy kept off the machine.
- **Supply chain:** base images pinned by digest (Dependabot keeps those up to date too), `--require-hashes` for pip, `persist-credentials: false` on checkout, and a `trivy config` step for the Dockerfiles and Compose file.
- **Host check:** refuse requests whose `Host` is not the site's own (DNS rebinding).

### A private demo per visitor

Each "Try the demo" would get its own temporary copy of the demo data, deleted a few hours later, with a cap on how many exist at once. Visitors would then never see each other's changes. Today one shared demo is put back after 30 quiet minutes, which is enough while the app is not public. A separate demo database was also considered and set aside: real users are already kept apart by every query being scoped to its user, and two databases would double the migrations and the configuration.

### Not planned: social features

Friends, comparing results with other users and sharing reports are out of scope. TankIQ stays a personal app.

## 11. Phase 5: receipt scanning

Typing at the pump is the main reason people stop logging. Phase 5 lets the user photograph the receipt instead: the app reads it and fills in the form, and the user checks it and saves. It was the flagship feature of the original plan.

### The flow

1. **Fuel:** photograph the receipt, photograph the pump's screen, or enter manually.
2. **Trip meter:** photograph the trip meter, or enter manually.
3. **Check and save:** the usual form opens filled in, with the fields the reader was unsure of highlighted. Nothing is saved until the user confirms, exactly like a typed entry.

Each input has its own photo. A first idea was one photo with the receipt held beside the trip meter; the sample photos showed that the dashboard around the receipt (chrome rings touching it, warning lights as red as the trip meter) makes both harder to read, and a separate photo of each costs the user one tap.

An electric car's step 1 reads a charging receipt or charger screen in kWh (not built yet: scanning is offered for fuel cars only).

In the app (step 10), **Scan photos** on the Log page opens these steps in a dialog. A number the reader is not sure of is left empty, highlighted with "Not read from the photo: please type it in", rather than filled in as a guess: a wrong number that looks filled in is easy to save without noticing. When nothing at all is read from a photo, the step stays open to try another photo or type it in. The backend's `POST /scan/{kind}` passes the photo to the reader service, a separate container with no published port, and checks its answer; the app converts the litres, km and price per litre it returns into the car's units. The phone's photo picker offers the camera and the gallery alike, so a photo taken at the pump can be logged later.

### Reading the photo

The reader lives in `reader/`, with its own Docker image, tests, measuring scripts and results ([reader/README.md](../reader/README.md)). It runs on TankIQ's own server.

- **Receipt: Tesseract**, the open-source OCR engine, with its Hebrew and English language data, on the receipt cut out of the photo and straightened with OpenCV (the tilt is measured from the lines of text, and the receipt read at three angles, since a hand-held receipt is tilted and bent). TankIQ's own code then finds the fields in the text, and a cross-check decides which numbers are right: litres × price per litre, rounded to the agorot, is the total. The check also corrects the misread seen most (the printer's zero, which has a dot in it, read as 8). When nothing adds up, the reader says so instead of guessing, and the fields are left empty to type in. Working the price out from litres and total alone was tried and dropped: on new photos it was mostly wrong, because one of the two numbers was misread.
- **Pump screen and trip meter: a 7-segment reader.** Tesseract is trained on printed fonts and reads neither display. A 7-segment digit is simpler: once a digit is found, checking which of its seven segments are lit says which digit it is. The reader finds rows of equal-height digits, straightens italic ones, and picks the nearest digit pattern; how clearly that digit beat the runner-up marks unsure digits. It was written for one car and one pump: drawn displays of other styles (scripts/stress.py) are mostly not read, and a different layout can still mislead it, so a learned digit model was added beside it.
- **Displays: a small neural network checks the 7-segment reader.** It reads a whole row of digits at once (a CNN with CTC, trained in PyTorch on drawn rows only, and run in the service through OpenCV as a 1.4 MB ONNX file, with no PyTorch). It reads drawn displays of every style, but when it is wrong it is wrong for a whole style and fully confident. So it never answers alone: it confirms the 7-segment reader, or corrects one digit of a number that reader also found, and a pump reading counts only when litres × price = total. On the sample photos display numbers went from 25 to 28 right, with no wrong answers (see the reader's README).

Alternatives considered: cloud receipt services (AWS Textract, Azure Document Intelligence, Google Document AI), cloud vision models (Claude and others) and local vision models. Tesseract and OpenCV were chosen for this version because they are free, the photo never leaves the server, the reader can be measured and tested in CI, and they are common requirements in document-processing and computer-vision work. The reader sits behind an interface (the Strategy pattern, as with the energy types), so another reader can be added later without changing the rest.

### Data protection policy for photos

Decided before any code that touches a photo. A receipt can show a card number, a station and a time, which together say where someone was and when.

1. **One purpose.** A photo is used only to suggest the fields of the entry being added, for the signed-in user who sent it.
2. **Never stored.** The photo is held in memory for the one request that reads it. It is not written to disk (nginx keeps the upload in memory, and Tesseract reads it from its input stream, not from a temporary file), the database, logs or backups, and it is gone when the answer is sent.
3. **The text read from it is not kept either.** Only the values the user confirms are saved, as an ordinary entry. Neither the photo nor the recognised text is logged, including in error messages.
4. **Metadata never arrives.** Phones store the GPS location, the phone model and the time in a photo. The browser redraws the photo to shrink it before upload, which leaves the metadata behind, so the server never receives it; the server ignores any that comes anyway.
5. **No third party.** Reading happens on TankIQ's own server. A cloud reader, if ever added, would be opt-in, named in the privacy notice, and covered by an agreement with that provider.
6. **Limits.** Only signed-in users can scan, with a per-user limit on top of the rate limits; not the shared demo account, which anyone can open. Photos are limited in size and type, and in pixel count, so a crafted image cannot exhaust the server's memory; the reader reads at most two at a time and stops Tesseract after 10 seconds.
7. **Transparency.** The privacy notice says what scanning does with a photo, in these terms.
8. **Sample photos.** The photos the reader is measured on stay out of the repository (`reader/data/` is ignored by git): even with the card lines covered, a receipt shows a station, a date and a time. Card numbers are covered by hand with a solid box (a blur can sometimes be undone), and each photo is cleaned of metadata by `reader/scripts/add_photos.py`, which also checks that nothing is left. The reader's tests use drawn digits and text with real misreads instead, so CI needs no photos. Publishing sample photos would first need the time and any card number, plate or name covered.
