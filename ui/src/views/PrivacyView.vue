<!-- ui/src/views/PrivacyView.vue -->
<!--
  The privacy notice (GDPR articles 13 and 14: what is stored, why, where,
  for how long, and the user's rights). Public: readable before signing in.

  Keep it true: the periods below come from the backend settings
  (TANKIQ_INACTIVE_ACCOUNT_DAYS, TANKIQ_SESSION_DAYS), the backup service
  (BACKUP_KEEP_DAYS) and the log limits in docker-compose.yml. Change this page
  when you change them.
-->
<template>
  <article class="privacy panel rise">
    <router-link to="/" class="privacy__back">
      <ArrowLeft :size="16" aria-hidden="true" />Back to TankIQ
    </router-link>

    <h1 class="privacy__title">Privacy notice</h1>
    <p class="privacy__updated">Last updated: {{ LAST_UPDATED }}</p>

    <p class="privacy__summary">
      TankIQ stores only what it needs to log your driving: your account, your cars and their
      fill-ups or charges. There are no ads, no tracking, no analytics and no third-party services,
      and nothing is sold or shared. You can download or delete your data yourself at any time.
    </p>

    <nav class="privacy__toc" aria-label="On this page">
      <p class="privacy__toc-title">On this page</p>
      <ol>
        <li><a href="#who-is-responsible">Who is responsible</a></li>
        <li><a href="#what-is-stored-and-why">What is stored, and why</a></li>
        <li><a href="#photos-you-scan">Photos you scan</a></li>
        <li><a href="#where-it-is-kept">Where it is kept</a></li>
        <li><a href="#how-long-it-is-kept">How long it is kept</a></li>
        <li><a href="#cookies-and-browser-storage">Cookies and browser storage</a></li>
        <li><a href="#the-demo-account">The demo account</a></li>
        <li><a href="#your-rights">Your rights</a></li>
        <li><a href="#security">Security</a></li>
        <li><a href="#changes-to-this-notice">Changes to this notice</a></li>
      </ol>
    </nav>

    <h2 id="who-is-responsible">Who is responsible</h2>
    <p>
      This installation of TankIQ is run by its operator, who is responsible for your data (the
      "controller" under the GDPR). TankIQ is an open-source project; for privacy questions and
      requests, open an issue at
      <a :href="CONTACT_URL" rel="noopener">{{ CONTACT_URL.replace('https://', '') }}</a>. Issues
      are public, so do not write personal details in them; ask for a private way to continue if you
      need one.
    </p>

    <h2 id="what-is-stored-and-why">What is stored, and why</h2>
    <div class="privacy__table-wrap">
      <table class="table privacy__table">
        <thead>
          <tr>
            <th scope="col">Data</th>
            <th scope="col">Why</th>
            <th scope="col">Legal basis</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>
              <strong>Account:</strong> username, email, password (only as a one-way Argon2id hash,
              never the password itself), when the account was created and last used
            </td>
            <td>To sign you in and keep your entries yours</td>
            <td>Providing the service you signed up for (Art. 6(1)(b))</td>
          </tr>
          <tr>
            <td>
              <strong>Fill-ups and charges:</strong> date, litres or kWh, price per litre or kWh,
              distance, odometer reading (if you enter one) and your notes
            </td>
            <td>This is the service: your log and its statistics</td>
            <td>Providing the service (Art. 6(1)(b))</td>
          </tr>
          <tr>
            <td>
              <strong>Your cars:</strong> the name you give each, and the units and currency you
              choose for it; each fill-up records which car it belongs to
            </td>
            <td>Showing your numbers the way you read them, and each car's log on its own</td>
            <td>Providing the service (Art. 6(1)(b))</td>
          </tr>
          <tr>
            <td>
              <strong>Sign-in session:</strong> a random token in a cookie; the server keeps only a
              hash of it and its expiry time
            </td>
            <td>To keep you signed in between pages and visits</td>
            <td>Providing the service (Art. 6(1)(b))</td>
          </tr>
          <tr>
            <td>
              <strong>Server logs:</strong> time, requested address, result, browser type, and your
              IP address with its last part removed (e.g. 203.0.113.0)
            </td>
            <td>To keep the service running and secure, and to find faults</td>
            <td>Legitimate interest in a working, secure service (Art. 6(1)(f))</td>
          </tr>
          <tr>
            <td>
              <strong>Request counters:</strong> your full IP address, in memory only, for at most
              an hour
            </td>
            <td>To limit how often anyone can try passwords or send requests</td>
            <td>Legitimate interest in security (Art. 6(1)(f))</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>Notes are free text: please do not write anything in them that you would not want stored.</p>

    <h2 id="photos-you-scan">Photos you scan</h2>
    <p>
      Instead of typing a fill-up, you can photograph the receipt or the pump's screen, and the trip
      meter. A receipt can show where you were and when, and sometimes part of a card number, so:
    </p>
    <ul>
      <li>
        <strong>A photo is used only to fill in the form</strong> you are adding, for you. Nothing
        is saved until you check the numbers and press Save, exactly as when you type them.
      </li>
      <li>
        <strong>Photos are not stored.</strong> A photo is held in the server's memory while it is
        read, a second or two, and is gone when the numbers are sent back. It is not written to
        disk, the database, the logs or the backups, and neither are the numbers read from it.
      </li>
      <li>
        <strong>Your phone's details stay on your phone.</strong> Before a photo is sent, your
        browser makes a smaller copy of it; the copy leaves out what phones store in a photo, such
        as the location and the phone model.
      </li>
      <li>
        <strong>No one else reads it.</strong> Photos are read on this installation's own server,
        not by an outside service.
      </li>
      <li>
        <strong>Limits:</strong> only signed-in users can scan, up to 30 photos an hour. To count
        them, the server keeps the times of your scans (never the photos) in memory for an hour.
      </li>
    </ul>

    <h2 id="where-it-is-kept">Where it is kept</h2>
    <p>
      In a database on the server that runs this installation, with backups on the same server. The
      pages load nothing from other websites (no external fonts, scripts or images), and no data is
      sent to anyone else.
    </p>

    <h2 id="how-long-it-is-kept">How long it is kept</h2>
    <ul>
      <li>
        <strong>Account and entries:</strong> until you delete them. Accounts not used for
        <strong>2 years</strong> are deleted automatically, with their entries. TankIQ sends no
        emails, so there is no warning first: sign in once in a while to keep your account.
      </li>
      <li>
        <strong>Deleted data</strong> is removed from the database at once, and from the backups
        within <strong>7 days</strong>, when the oldest backup is deleted.
      </li>
      <li>
        <strong>Sign-in sessions</strong> end when you sign out, or 7 days after you last used
        TankIQ. Changing your password ends your sessions in other browsers.
      </li>
      <li>
        <strong>Server logs</strong> are limited in size (30 MB per service); the oldest lines are
        overwritten, usually within weeks. Rare error messages in them can include a full IP
        address.
      </li>
    </ul>

    <h2 id="cookies-and-browser-storage">Cookies and browser storage</h2>
    <p>
      TankIQ sets one cookie, <code>tankiq_session</code>, which keeps you signed in. It is strictly
      necessary for the service, so it needs no consent banner; it cannot be read by page scripts
      and is not sent to other websites. Your dark-mode choice is saved in your browser only and
      never sent to the server. Which of your cars you last chose to see is saved there too, so the
      app opens on it next time. There are no other cookies.
    </p>
    <p>
      To open quickly and to be installable as an app, TankIQ keeps its own files (the page, its
      code, fonts and icons) in your browser. These contain nothing about you; your fill-ups are
      always loaded from the server and are not kept on the device.
    </p>

    <h2 id="the-demo-account">The demo account</h2>
    <p>
      "Try the demo" signs you in to an account shared by every visitor. Anything you enter there is
      visible to other visitors until the demo data is put back: when nobody has opened the demo for
      30 minutes, and at least once a day. Do not enter personal information in the demo. The demo
      cannot scan photos.
    </p>

    <h2 id="your-rights">Your rights</h2>
    <ul>
      <li>
        <strong>See and take your data</strong> (access, portability):
        <em>Account → Download my data</em> gives you everything stored about you as a JSON file.
      </li>
      <li>
        <strong>Correct it</strong> (rectification): edit any entry on the Log page; change your
        email on the Account page.
      </li>
      <li>
        <strong>Delete it</strong> (erasure): <em>Account → Delete all entries</em> or
        <em>Delete account</em>.
      </li>
      <li>
        <strong>Restrict or object</strong> to processing: contact the operator as described above.
      </li>
      <li>
        <strong>Complain</strong> to the data protection authority in your country if you think your
        data is handled wrongly.
      </li>
    </ul>

    <h2 id="security">Security</h2>
    <p>
      Passwords are stored only as Argon2id hashes. Sessions use a cookie that page scripts cannot
      read, and the database keeps only a hash of each session token. Every user sees only their own
      entries. Requests from other websites are refused, sign-in attempts are limited, and deleting
      entries or the account asks for the password again.
    </p>

    <h2 id="changes-to-this-notice">Changes to this notice</h2>
    <p>Changes are published on this page, with a new date at the top.</p>
  </article>
</template>

<script setup lang="ts">
import { ArrowLeft } from 'lucide-vue-next';

/** Where privacy questions and requests go. */
const CONTACT_URL = 'https://github.com/yoav-es/tank_iq/issues';
const LAST_UPDATED = '10 December 2026';
</script>

<style scoped>
.privacy {
  width: min(100%, 46rem);
  margin: 0 auto var(--space-xl);
  padding: var(--space-xl) 40px;
  border-radius: 18px;
  line-height: var(--line-height-relaxed);
}

.privacy__back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 36px;
  font-weight: 600;
  color: var(--color-accent-text);
  text-decoration: none;
}

.privacy__back:hover {
  text-decoration: underline;
}

.privacy__title {
  margin: var(--space-sm) 0 0;
  font-size: var(--font-size-2xl);
  letter-spacing: -0.02em;
  color: var(--color-text);
}

.privacy__updated {
  margin: 0 0 var(--space-lg);
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.privacy__summary {
  margin: 0;
  padding: var(--space-md) var(--space-lg);
  border-left: 4px solid var(--color-accent);
  border-radius: 10px;
  background: var(--color-tint);
}

/* Contents: the sections as links */
.privacy__toc {
  margin: var(--space-lg) 0;
  padding: var(--space-md) var(--space-lg);
  border: 1px solid var(--color-line);
  border-radius: 12px;
}

.privacy__toc-title {
  margin: 0 0 var(--space-xs);
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: var(--color-muted);
}

.privacy__toc ol {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
  gap: 2px var(--space-lg);
  margin: 0;
  padding-left: 1.25rem;
}

.privacy h2 {
  margin: var(--space-xl) 0 var(--space-sm);
  font-size: var(--font-size-lg);
  color: var(--color-text);
  scroll-margin-top: var(--space-lg);
}

.privacy ul {
  padding-left: var(--space-lg);
}

.privacy li {
  margin-bottom: var(--space-sm);
}

.privacy a {
  color: var(--color-accent-text);
}

.privacy__table-wrap {
  overflow-x: auto;
  border: 1px solid var(--color-line);
  border-radius: 12px;
}

.privacy__table {
  margin: 0;
  border-bottom: 0;
  font-size: var(--font-size-md);
  line-height: var(--line-height-normal);
}

.privacy__table th {
  background: var(--color-raised);
  font-size: var(--font-size-xs);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--color-muted);
}

.privacy__table td {
  vertical-align: top;
}

.privacy__table tbody tr:last-child td {
  border-bottom: 0;
}

@media (max-width: 768px) {
  .privacy {
    padding: var(--space-md);
  }
}
</style>
