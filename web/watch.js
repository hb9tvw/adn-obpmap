/* adn-obpmap - "notify me when…" (HB9TVW)
   The visitor lists callsigns and talkgroups; while the map page is open, the browser shows a notification
   when one of them comes on the air on this server (OpenBridge links and its own repeaters/hotspots).
   Everything stays in this browser (localStorage); nothing is sent to the server. */
(function () {
  const KEY = 'obpmap.watch', GAP = 600;                       // the same item notifies at most every 10 minutes
  const T = s => (window.tt ? tt(s) : s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  let list = [];
  try { list = JSON.parse(localStorage.getItem(KEY) || '[]').filter(x => typeof x === 'string'); } catch (e) { list = []; }
  const store = () => { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {} };
  const norm = s => { s = String(s || '').trim().toUpperCase().replace(/\s+/g, ''); const m = s.match(/^TG?(\d{1,8})$/) || s.match(/^(\d{1,8})$/);
    return m ? 'TG' + m[1] : (/^[A-Z0-9/-]{3,12}$/.test(s) ? s : ''); };
  const q = new URLSearchParams(location.search).get('watch');

  const css = document.createElement('style');
  css.textContent = `#wbtn{background:rgba(245,176,65,.1);border:1px solid rgba(245,176,65,.5);color:#f5b041;border-radius:8px;padding:3px 10px;cursor:pointer;font:inherit;font-size:13px}
#wbtn.on{background:rgba(245,176,65,.22)}
#wpan{position:fixed;right:16px;top:90px;z-index:4000;width:min(360px,calc(100vw - 32px));background:#0d1a2e;border:1px solid #2c4466;border-radius:14px;
  padding:14px 16px;box-shadow:0 12px 32px rgba(0,0,0,.55);color:#e3edf8;font-size:13.5px;display:none}
#wpan h3{margin:0 0 6px;font-size:16px}#wpan .n{color:#8aa3bf;font-size:12.5px;line-height:1.45;margin:6px 0}
#wpan form{display:flex;gap:6px;margin:8px 0}#wpan input{flex:1;min-width:0;background:#0b1626;color:#e3edf8;border:1px solid #2c4466;border-radius:8px;padding:6px 10px;font:inherit;text-transform:uppercase}
#wpan button{background:rgba(45,212,191,.1);border:1px solid rgba(45,212,191,.45);color:#2dd4bf;border-radius:8px;padding:5px 10px;cursor:pointer;font:inherit;font-size:13px}
#wpan .chips{display:flex;flex-wrap:wrap;gap:6px}#wpan .chips span{background:#0b1626;border:1px solid #2c4466;border-radius:16px;padding:3px 6px 3px 10px}
#wpan .chips b{cursor:pointer;color:#f87171;margin-left:6px;font-weight:700}#wpan .x{position:absolute;right:10px;top:8px;background:none;border:0;color:#8aa3bf;font-size:18px}
#wtoast{position:fixed;left:50%;top:76px;transform:translateX(-50%);z-index:4001;background:#0b1628;color:#e3edf8;border:1px solid #f5b041;border-radius:10px;
  padding:10px 16px;font-size:14px;box-shadow:0 8px 24px rgba(0,0,0,.5);display:none;max-width:90vw;text-align:center}`;
  document.head.appendChild(css);

  const btn = document.createElement('button'); btn.id = 'wbtn'; btn.type = 'button';
  const tick = document.querySelector('.ticker'); if (tick) { const sp = document.createElement('span'); sp.appendChild(btn); tick.appendChild(sp); } else document.body.appendChild(btn);
  const pan = document.createElement('div'); pan.id = 'wpan'; document.body.appendChild(pan);
  const toast = document.createElement('div'); toast.id = 'wtoast'; document.body.appendChild(toast);
  let tmr = null;
  const show = m => { toast.innerHTML = m; toast.style.display = 'block'; clearTimeout(tmr); tmr = setTimeout(() => toast.style.display = 'none', 8000); };

  function perm() { return 'Notification' in window ? Notification.permission : 'unsupported'; }
  function draw() {
    btn.textContent = '🔔 ' + T('Notify me') + (list.length ? ' · ' + list.length : '');
    btn.className = list.length ? 'on' : '';
    const p = perm();
    pan.innerHTML = '<button class="x" type="button" aria-label="close">×</button><h3>🔔 ' + esc(T('Notify me when…')) + '</h3>' +
      '<div class="n">' + esc(T('Type a callsign or a talkgroup number. While this page is open, your browser tells you when it comes on the air on this server.')) + '</div>' +
      '<form><input placeholder="HB9TVW · 22266" autocomplete="off" spellcheck="false" value="' + esc(q && !list.includes(norm(q)) ? q : '') + '"><button type="submit">' + esc(T('Add')) + '</button></form>' +
      '<div class="chips">' + (list.map(x => '<span>' + esc(x.replace(/^TG/, 'TG ')) + '<b data-x="' + esc(x) + '" title="' + esc(T('Remove')) + '">×</b></span>').join('') || '<span style="border:0;color:#8aa3bf">' + esc(T('Nothing yet.')) + '</span>') + '</div>' +
      '<div class="n">' + esc(p === 'denied' ? T('Notifications are blocked for this site in the browser settings: you will only see a message on the page.') :
        p === 'unsupported' ? T('This browser cannot show notifications: you will only see a message on the page.') : T('At most one notice per item every 10 minutes. Nothing is sent to the server: the list stays in this browser.')) + '</div>';
    pan.querySelector('.x').onclick = () => { pan.style.display = 'none'; };
    pan.querySelector('form').onsubmit = ev => { ev.preventDefault(); const v = norm(pan.querySelector('input').value);
      if (v && !list.includes(v)) { list.push(v); store(); if (perm() === 'default') Notification.requestPermission().then(draw); } draw(); connect(); };
    pan.querySelectorAll('[data-x]').forEach(b => b.onclick = () => { list = list.filter(x => x !== b.dataset.x); store(); draw(); });
  }
  btn.onclick = () => { pan.style.display = pan.style.display === 'block' ? 'none' : 'block'; draw(); };
  draw(); window.addEventListener('load', () => setTimeout(draw, 50));
  if (q) { pan.style.display = 'block'; }

  const last = {}, seen = {};
  function hit(call, tg, sid) {
    const now = Date.now() / 1000;
    if (sid) { if (seen[sid]) return; seen[sid] = now; }
    call = String(call || '').toUpperCase(); tg = String(tg || '').replace(/\D/g, '');
    const key = list.find(x => x === call || (tg && x === 'TG' + tg)); if (!key) return;
    if (now - (last[key] || 0) < GAP) return; last[key] = now;
    const name = (window.OBPMAP_TGN || {})[tg] || '';
    const text = key === call ? call + ' · TG ' + tg + (name ? ' ' + name : '') : 'TG ' + tg + (name ? ' ' + name : '') + ' · ' + call;
    show('🔔 <b>' + esc(text) + '</b>');
    if (perm() !== 'granted') return;
    const title = (key === call ? T('On the air') : T('Talkgroup active')) + ' · ' + ((window.OBPMAP_CONFIG || {}).serverName || 'ADN');
    const opt = {body: text, icon: '/img/logo.png', tag: 'obpmap-' + key, data: {url: location.pathname}};
    (navigator.serviceWorker && navigator.serviceWorker.ready ? navigator.serviceWorker.ready.then(r => r.showNotification(title, opt)) : Promise.reject())
      .catch(() => { try { new Notification(title, opt); } catch (e) {} });
  }
  function walk(x, d) {                         // the server's own repeaters and hotspots (main view of the Monitor)
    if (d > 5 || !x || typeof x !== 'object') return;
    if (x.TS === true && x.TRX === 'RX') { hit(x.CALL, x.TG, 'L' + x.STREAM); return; }
    for (const k in x) walk(x[k], d + 1);
  }
  let ws = null;
  function connect() {
    if (ws || !list.length) return;
    ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
    ws.onopen = () => ws.send('conf,opb,main');
    ws.onmessage = e => {
      if (typeof e.data !== 'string' || !list.length) return;
      let j; try { j = JSON.parse(e.data.slice(1)); } catch (_) { return; }
      const ct = j.ctable || {}, ob = ct.OPENBRIDGES || {};
      for (const n in ob) for (const sid in (ob[n].STREAMS || {})) { const s = ob[n].STREAMS[sid]; hit(s[1], s[2], sid); }
      if (e.data[0] === 'i') walk({M: ct.MASTERS || {}, P: ct.PEERS || {}}, 0);
      const now = Date.now() / 1000; for (const k in seen) if (now - seen[k] > 600) delete seen[k];
    };
    ws.onclose = () => { ws = null; setTimeout(connect, 5000); };
    ws.onerror = () => { try { ws.close(); } catch (_) {} };
  }
  connect();
})();
