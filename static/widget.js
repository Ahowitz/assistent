/*!
 * Kundeassistent widget. Add to any website, just before </body>:
 *   <script src="https://YOUR-SERVER/widget.js" data-client="CLIENT-ID" defer></script>
 * Optional: data-open="true" opens the chat on load.
 */
(function () {
  "use strict";
  var script = document.currentScript || document.querySelector('script[src*="widget.js"][data-client]');
  if (!script || window.__kundeassistent) return;
  window.__kundeassistent = true;

  var CLIENT = script.getAttribute("data-client");
  var API = (script.getAttribute("data-api") || new URL(script.src).origin).replace(/\/$/, "");
  var BASE = API + "/api/" + encodeURIComponent(CLIENT);
  var STORE_KEY = "ka:" + CLIENT;

  var state = load() || { history: [], session: Math.random().toString(36).slice(2, 12), open: false };
  var cfg = null, busy = false;

  function load() { try { return JSON.parse(sessionStorage.getItem(STORE_KEY)); } catch (e) { return null; } }
  function save() { try { sessionStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (e) {} }

  var host = document.createElement("div");
  host.id = "kundeassistent";
  var root = host.attachShadow({ mode: "open" });

  var CSS = '\
:host{all:initial}\
*{box-sizing:border-box;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}\
.launcher{position:fixed;right:20px;bottom:20px;width:60px;height:60px;border-radius:50%;border:none;background:var(--c);color:#fff;cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,.22);display:grid;place-items:center;z-index:2147483000}\
.launcher svg{width:27px;height:27px}\
.panel{position:fixed;right:20px;bottom:92px;width:370px;max-width:calc(100vw - 24px);height:min(580px,calc(100vh - 120px));background:#fff;border-radius:18px;box-shadow:0 18px 50px rgba(0,0,0,.22);display:flex;flex-direction:column;overflow:hidden;z-index:2147483000;color:#2b2724;font-size:14.5px;line-height:1.5}\
.panel[hidden]{display:none}\
.head{background:var(--c);color:#fff;padding:13px 16px;display:flex;align-items:center;gap:10px}\
.head b{display:block;font-size:15px}.head small{opacity:.85;font-size:12px}\
.head button{margin-left:auto;background:none;border:none;color:#fff;font-size:22px;cursor:pointer;line-height:1}\
.msgs{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:9px;background:#faf8f5}\
.m{max-width:86%;padding:9px 12px;border-radius:15px;white-space:pre-wrap;word-wrap:break-word}\
.bot{background:#f0ebe4;align-self:flex-start;border-bottom-left-radius:4px}\
.user{background:var(--c);color:#fff;align-self:flex-end;border-bottom-right-radius:4px}\
.sys{align-self:center;font-size:12px;color:#857a70;text-align:center}\
.act{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;white-space:normal}\
.act a,.act button{border:1px solid var(--c);color:var(--c);background:#fff;border-radius:16px;padding:4px 10px;font-size:13px;cursor:pointer;text-decoration:none}\
.chips{display:flex;flex-wrap:wrap;gap:6px;padding:0 14px 10px;background:#faf8f5}\
.chips button{border:1px solid #e3d9cc;background:#fff;color:#5e554c;border-radius:16px;padding:5px 10px;font-size:12.5px;cursor:pointer}\
form.in{display:flex;gap:8px;padding:10px;border-top:1px solid #eee}\
form.in input{flex:1;border:1px solid #ddd;border-radius:20px;padding:9px 13px;font-size:14.5px;outline:none}\
form.in input:focus{border-color:var(--c)}\
form.in button{width:40px;height:40px;border-radius:50%;border:none;background:var(--c);color:#fff;cursor:pointer;display:grid;place-items:center}\
form.in button:disabled{opacity:.5}\
.note{font-size:11px;color:#8c8178;text-align:center;padding:0 10px 8px}\
.ho{background:#fff;border:1px solid #e6ddd2;border-radius:12px;padding:11px;font-size:13.5px}\
.ho input,.ho textarea{width:100%;margin-top:6px;border:1px solid #ddd;border-radius:8px;padding:7px 9px;font-size:13.5px}\
.ho textarea{height:58px;resize:vertical}\
.ho button{margin-top:8px;background:var(--c);color:#fff;border:none;border-radius:16px;padding:6px 13px;cursor:pointer}\
.dots i{display:inline-block;width:6px;height:6px;margin-right:3px;border-radius:50%;background:#bfb2a3;animation:d 1s infinite}\
.dots i:nth-child(2){animation-delay:.15s}.dots i:nth-child(3){animation-delay:.3s}\
@keyframes d{0%,80%,100%{opacity:.3}40%{opacity:1}}';

  root.innerHTML = '<style>' + CSS + '</style>' +
    '<button class="launcher" aria-label="Åbn chat"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg></button>' +
    '<div class="panel" role="dialog" aria-label="Kundeassistent" hidden>' +
      '<div class="head"><div><b class="title">Assistent</b><small>AI-assistent · svarer med det samme</small></div><button class="close" aria-label="Luk">×</button></div>' +
      '<div class="msgs" aria-live="polite"></div><div class="chips"></div>' +
      '<form class="in"><input aria-label="Dit spørgsmål" placeholder="Skriv dit spørgsmål…" maxlength="1000" autocomplete="off"><button aria-label="Send"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></button></form>' +
      '<div class="note">Du skriver med en AI. Den kan tage fejl, og du kan altid få fat i en medarbejder.</div>' +
    '</div>';

  var $ = function (s) { return root.querySelector(s); };
  var panel = $(".panel"), msgs = $(".msgs"), form = $("form.in"), input = $("form.in input"), sendBtn = $("form.in button");

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function scroll() { msgs.scrollTop = msgs.scrollHeight; }

  function bot(text, meta) {
    meta = meta || {};
    var m = el("div", "m bot", text);
    if (meta.book || meta.handover) {
      var a = el("div", "act");
      if (meta.book && cfg && cfg.bookingUrl) {
        var l = el("a", null, "Book en tid"); l.href = cfg.bookingUrl; l.target = "_blank"; l.rel = "noopener"; a.appendChild(l);
      }
      if (meta.handover) { var h = el("button", null, "Skriv til en medarbejder"); h.onclick = handoverForm; a.appendChild(h); }
      m.appendChild(a);
    }
    msgs.appendChild(m); scroll();
  }
  function user(text) { msgs.appendChild(el("div", "m user", text)); scroll(); }
  function sys(text) { msgs.appendChild(el("div", "m sys", text)); scroll(); }

  function chips() {
    var c = $(".chips"); c.innerHTML = "";
    if (state.history.length || !cfg) return;
    (cfg.starters || []).forEach(function (s) { var b = el("button", null, s); b.onclick = function () { ask(s); }; c.appendChild(b); });
  }

  function render() {
    msgs.innerHTML = "";
    sys("Du skriver med en AI-assistent, ikke et menneske.");
    if (cfg) bot(cfg.greeting);
    state.history.forEach(function (t) { t.role === "user" ? user(t.text) : bot(t.text, t.meta); });
    chips();
  }

  function transcript() {
    return state.history.map(function (t) { return (t.role === "user" ? "Kunde: " : "Assistent: ") + t.text; }).join("\n");
  }

  function handoverForm() {
    var f = el("form", "ho");
    f.innerHTML = '<b>Skriv til en medarbejder</b><br>Vi svarer så hurtigt vi kan.' +
      '<input name="name" required maxlength="100" placeholder="Navn" aria-label="Navn">' +
      '<input name="email" type="email" required maxlength="200" placeholder="E-mail" aria-label="E-mail">' +
      '<textarea name="message" maxlength="3000" placeholder="Hvad drejer det sig om? (skriv ikke CPR- eller helbredsoplysninger)" aria-label="Besked"></textarea>' +
      '<button>Send</button>';
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var btn = f.querySelector("button"); btn.disabled = true;
      post("/handover", { name: f.name.value, email: f.email.value, message: f.message.value, transcript: transcript() })
        .then(function () { f.replaceWith(el("div", "m sys", "Tak! Din besked er sendt til en medarbejder.")); scroll(); })
        .catch(function (err) { btn.disabled = false; sys(err.message || "Beskeden kunne ikke sendes."); });
    });
    msgs.appendChild(f); scroll(); f.querySelector("input").focus();
  }

  function post(path, body) {
    return fetch(BASE + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) throw new Error(j.error || "Der skete en fejl. Prøv igen."); return j; }); });
  }

  function ask(q) {
    q = (q || "").trim();
    if (!q || busy) return;
    busy = true; sendBtn.disabled = true; input.value = "";
    var history = state.history.slice(-6).map(function (t) { return { role: t.role, text: t.text }; });
    state.history.push({ role: "user", text: q }); save(); user(q); chips();
    var t = el("div", "m bot"); t.innerHTML = '<span class="dots"><i></i><i></i><i></i></span>'; msgs.appendChild(t); scroll();
    post("/chat", { message: q, history: history, session: state.session })
      .then(function (r) {
        t.remove();
        var meta = { book: r.book, handover: r.handover };
        state.history.push({ role: "assistant", text: r.answer, meta: meta }); save();
        bot(r.answer, meta);
      })
      .catch(function (err) { t.remove(); bot(err.message || "Der skete en fejl. Prøv igen om lidt.", { handover: true }); })
      .then(function () { busy = false; sendBtn.disabled = false; input.focus(); });
  }

  function setOpen(open) { state.open = open; save(); panel.hidden = !open; if (open) input.focus(); }

  $(".launcher").onclick = function () { setOpen(panel.hidden); };
  $(".close").onclick = function () { setOpen(false); };
  form.addEventListener("submit", function (e) { e.preventDefault(); ask(input.value); });

  fetch(BASE + "/config").then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (c) {
    cfg = c;
    host.style.setProperty("--c", c.color || "#A9673F");
    $(".title").textContent = c.assistantName || c.name;
    document.body.appendChild(host);
    render();
    if (state.open || script.getAttribute("data-open") === "true") setOpen(true);
  }).catch(function () { /* unknown client or domain not allowed: show nothing */ });

  window.Kundeassistent = { open: function () { setOpen(true); }, ask: function (q) { setOpen(true); ask(q); } };
})();
