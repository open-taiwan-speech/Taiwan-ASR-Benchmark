// Access gate of the hosted Taiwan ASR Benchmark report (hosted/README.md).
//
// Cloudflare Pages runs this before every request to the project, on every hostname and deployment
// URL, static files included. Without the session cookie only the sign-in page, its script and
// robots.txt answer; everything else gets 401. The session cookie carries its expiry and an HMAC of it
// under the access key, so a copied cookie stops working after MAX_AGE, and changing the key
// (python -m hosted key) signs everyone out at once. With no key configured, nothing is
// served. The key arrives only in a POST body; the sign-in link carries it in the URL fragment, which
// browsers never send to a server.

const COOKIE = 'twasr_session';
const SIGN_IN = '/__signin';
const SIGN_OUT = '/__signout';
const SCRIPT = '/__signin.js';
const MAX_AGE = 30 * 24 * 3600;

const HEADERS = {
  'Content-Security-Policy':
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; media-src 'self' blob:; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
  'X-Robots-Tag': 'noindex, nofollow, noarchive',
  'Referrer-Policy': 'no-referrer',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Cross-Origin-Opener-Policy': 'same-origin',
  'Cross-Origin-Resource-Policy': 'same-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
  'Strict-Transport-Security': 'max-age=31536000',
};

const PAGE = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow, noarchive"><title>Taiwan ASR Benchmark: sign in</title>
<style>body{font:16px/1.5 system-ui,sans-serif;max-width:34rem;margin:12vh auto;padding:0 1rem;color:#1d1d1f}
input{font:inherit;width:100%;box-sizing:border-box;padding:.5rem;margin:.5rem 0}button{font:inherit;padding:.4rem 1rem}
.bad{color:#b3261e}.small{color:#555;font-size:.9rem}</style></head><body>
<h1>Taiwan ASR Benchmark full report</h1>
<p>This report is restricted to its owner. 本報告僅限擁有者存取。</p>
{{MESSAGE}}
<form method="post" action="${SIGN_IN}"><label>Access key 存取金鑰<input type="password" name="key" autocomplete="current-password" required></label>
<button type="submit">Sign in 登入</button></form>
<p class="small">The audio and captions belong to their broadcasters (PTS, Hakka TV, TaiwanPlus). 音檔與字幕屬於各電視台。</p>
<script src="${SCRIPT}"></script></body></html>`;

// Fills in and submits the form when the page was opened with #key=..., then drops the key from the address bar.
// Any other fragment, such as #clip/<id> carried over the redirect to sign-in, goes on the form's action: the
// browser keeps it on the redirect back to /, so the reader lands where they were going.
const SIGN_IN_SCRIPT = `(function () {
  var form = document.querySelector('form');
  var found = /^#key=([A-Za-z0-9_-]+)$/.exec(location.hash);
  if (!found) {
    if (/^#[A-Za-z0-9/_.-]+$/.test(location.hash)) form.action = '${SIGN_IN}' + location.hash;
    return;
  }
  history.replaceState(null, '', location.pathname);
  document.querySelector('input[name=key]').value = found[1];
  form.submit();
})();`;

function respond(body, status, extra = {}) {
  return new Response(body, { status, headers: { ...HEADERS, 'Cache-Control': 'no-store', ...extra } });
}

function signInPage(status, message) {
  const note = message ? `<p class="bad">${message}</p>` : '';
  return respond(PAGE.replace('{{MESSAGE}}', note), status, { 'Content-Type': 'text/html; charset=utf-8' });
}

async function hmac(key, text) {
  const raw = new TextEncoder().encode(key);
  const cryptoKey = await crypto.subtle.importKey('raw', raw, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', cryptoKey, new TextEncoder().encode(text)));
}

function base64url(bytes) {
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

// Compares two strings in time that does not depend on where they differ.
async function same(a, b) {
  const [x, y] = await Promise.all([hmac('twasr-compare', a), hmac('twasr-compare', b)]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

async function session(key, expires) {
  return `${expires}.${base64url(await hmac(key, `twasr-report-session-2:${expires}`))}`;
}

// A session is `<expiry in Unix seconds>.<HMAC of it under the key>`, valid until that expiry.
async function signedIn(presented, key) {
  const found = /^(\d{10})\.[A-Za-z0-9_-]{43}$/.exec(presented || '');
  if (!found) return false;
  const expires = Number(found[1]);
  const now = Date.now() / 1000;
  if (expires <= now || expires > now + MAX_AGE + 60) return false;
  return same(presented, await session(key, expires));
}

function cookie(request, name) {
  for (const part of (request.headers.get('Cookie') || '').split(';')) {
    const [key, ...value] = part.trim().split('=');
    if (key === name) return value.join('=');
  }
  return null;
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const key = env.TWASR_ACCESS_KEY;
  if (!key || key.length < 32) return respond('This report is not configured.', 503, { 'Content-Type': 'text/plain; charset=utf-8' });

  if (url.pathname === '/robots.txt') return respond('User-agent: *\nDisallow: /\n', 200, { 'Content-Type': 'text/plain; charset=utf-8' });
  if (url.pathname === SCRIPT) return respond(SIGN_IN_SCRIPT, 200, { 'Content-Type': 'text/javascript; charset=utf-8' });
  if (url.pathname === SIGN_OUT) {
    return respond(null, 303, { Location: SIGN_IN, 'Set-Cookie': `${COOKIE}=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0` });
  }
  if (url.pathname === SIGN_IN) {
    if (request.method !== 'POST') return signInPage(200, '');
    const form = await request.formData().catch(() => null);
    const given = form ? String(form.get('key') || '') : '';
    if (!(await same(given, key))) return signInPage(401, 'That key is not right. 金鑰不正確。');
    const expires = Math.floor(Date.now() / 1000) + MAX_AGE;
    const set = `${COOKIE}=${await session(key, expires)}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=${MAX_AGE}`;
    return respond(null, 303, { Location: '/', 'Set-Cookie': set });
  }

  if (!(await signedIn(cookie(request, COOKIE), key))) {
    const page = request.method === 'GET' && (url.pathname === '/' || url.pathname.endsWith('.html'));
    if (page) return respond(null, 302, { Location: SIGN_IN });
    return respond('Sign in required.', 401, { 'Content-Type': 'text/plain; charset=utf-8' });
  }

  const response = await context.next();
  const headers = new Headers(response.headers);
  headers.delete('Access-Control-Allow-Origin'); // Pages adds `*` to static files; the report is read only by its own pages
  for (const [name, value] of Object.entries(HEADERS)) headers.set(name, value);
  const audio = response.status === 200 && url.pathname.startsWith('/audio/') && url.pathname.endsWith('.flac');
  headers.set('Cache-Control', audio ? 'private, max-age=86400' : 'private, no-cache');
  if (audio) headers.set('Content-Type', 'audio/flac');
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
}
