(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const KEY = "mb_slip_v1";
  let legs = JSON.parse(localStorage.getItem(KEY) || "[]");
  const uid = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now() + "-" + Math.random().toString(16).slice(2));
  const legId = l => l.q ? "q" + l.q : ["d", l.ev, l.player, l.stat, l.line, l.side].join("|");
  const dec = a => a > 0 ? 1 + a / 100 : 1 + 100 / -a;
  const am = d => d <= 1 ? null : (d >= 2 ? Math.round((d - 1) * 100) : Math.round(-100 / (d - 1)));
  const fmt = a => a == null ? "—" : (a > 0 ? "+" + a : "" + a);
  const pct = p => p == null ? "—" : (p * 100).toFixed(1) + "%";
  const save = () => { localStorage.setItem(KEY, JSON.stringify(legs)); render(); };
  const slip = $("#slip"), scrim = $("#scrim");
  const open = () => { slip.classList.add("open"); scrim.classList.add("open"); slip.setAttribute("aria-hidden", "false"); };
  const close = () => { slip.classList.remove("open"); scrim.classList.remove("open"); slip.setAttribute("aria-hidden", "true"); };
  $("#slipFab").onclick = open; $("#slipClose").onclick = close; scrim.onclick = close;
  $("#slipClear").onclick = () => { legs = []; save(); };
  const st = $("#openSettings"); if (st) st.onclick = () => $("#settings").showModal();

  function toggle(leg) {
    const id = legId(leg), i = legs.findIndex(l => legId(l) === id);
    if (i >= 0) legs.splice(i, 1);
    else {
      // one side per market per game: replace conflicting leg from same quote group is left to user; just add
      if (legs.length && (leg.kind === "dabble") !== (legs[0].kind === "dabble")) { legs = []; flash("Started a new slip: Dabble entries can't mix with sportsbook/Kalshi lines."); }
      legs.push(leg);
    }
    save(); if (i < 0) open();
  }
  document.addEventListener("click", ev => {
    const b = ev.target.closest("[data-leg]"); if (b) { ev.preventDefault(); toggle(JSON.parse(b.dataset.leg)); return; }
    const t = ev.target.closest("[data-toggle]");
    if (t) { const m = $(".more", t.closest(".game")); m.hidden = !m.hidden; t.textContent = m.hidden ? "More lines ▾" : "Hide lines ▴"; }
  });
  document.addEventListener("change", ev => { if (ev.target.matches("[data-tech]")) ev.target.closest(".more").classList.toggle("showtech", ev.target.checked); });

  function flash(msg, cls = "") { const m = $("#slipMsg"); m.textContent = msg; m.className = "slipmsg " + cls; }

  function calc() {
    const n = legs.length, dab = n && legs[0].kind === "dabble";
    const games = new Set(legs.map(l => l.ev)); const same = games.size < n;
    const nvs = legs.map(l => l.nv); const fair = nvs.every(v => v != null) && n ? nvs.reduce((a, b) => a * b, 1) : null;
    const mp = legs.map(l => l.model); const model = mp.every(v => v != null) && n ? mp.reduce((a, b) => a * b, 1) : null;
    let auto = null; if (!dab && n) auto = am(legs.reduce((a, l) => a * dec(l.price), 1));
    return { n, dab, same, fair, model, auto };
  }
  function render() {
    $("#slipCount").textContent = legs.length;
    $$("[data-leg]").forEach(b => b.classList.toggle("sel", legs.some(l => legId(l) === legId(JSON.parse(b.dataset.leg)))));
    const c = calc(), f = $("#slipForm");
    $("#slipMode").textContent = !c.n ? "Tap any price to add it" : c.dab ? (c.n > 1 ? `Dabble ${c.n}-pick entry` : "Dabble pick") : (c.n > 1 ? `${c.n}-leg parlay` : "Single");
    $("#slipLegs").innerHTML = c.n ? legs.map((l, i) => `<div class=leg><div><div class=lt>${esc(l.title)}</div><div class=muted>${esc(l.sub)} · fair ${pct(l.nv)}</div></div><div class=lp>${l.price != null ? fmt(l.price) : ""}</div><button class=rm data-rm="${i}" aria-label=Remove>✕</button></div>`).join("")
      : `<div class="empty sm">Your slip is empty. Tap a price on any game, a Kalshi contract, or a player prop.</div>`;
    $$("[data-rm]").forEach(b => b.onclick = () => { legs.splice(+b.dataset.rm, 1); save(); });
    $("#priceWrap").style.display = (!c.dab && c.n > 1) ? "" : "none";
    $("#payoutWrap").style.display = c.dab ? "" : "none";
    if (!c.dab && c.n > 1) f.price.placeholder = fmt(c.auto) + " (auto)";
    const stake = +f.stake.value || 0;
    let odds = !c.dab ? (c.n > 1 ? (+f.price.value || c.auto) : (c.n ? legs[0].price : null)) : null;
    const mult = c.dab ? (+f.payout.value || null) : (odds != null ? dec(odds) : null);
    const edge = c.fair != null && mult ? c.fair * mult - 1 : null;
    const ret = mult ? stake * mult : null;
    $("#slipCalc").innerHTML = c.n ? `<div class=ci><div class=ck>${c.dab ? "Payout" : "Odds"}</div><div class=cv>${c.dab ? (mult ? mult + "×" : "enter multiplier") : fmt(odds)}</div></div>
      <div class=ci><div class=ck>To return</div><div class=cv>${ret ? "$" + ret.toFixed(2) : "—"}</div></div>
      <div class=ci><div class=ck>Fair probability (no-vig)</div><div class=cv>${pct(c.fair)}</div></div>
      <div class=ci><div class=ck>Implied edge</div><div class=cv style="color:${edge == null ? "" : edge > 0 ? "var(--ok)" : "var(--bad)"}">${edge == null ? "—" : (edge * 100 >= 0 ? "+" : "") + (edge * 100).toFixed(1) + "%"}</div></div>
      ${c.same ? `<div class=warnrow>⚠ Same-game legs are usually correlated, so the fair probability shown may be off.</div>` : ""}` : "";
    $("#slipSubmit").disabled = !c.n;
    $("#slipSubmit").textContent = c.n > 1 ? (c.dab ? "Log Dabble entry" : "Log parlay") : "Log pick";
  }
  const esc = s => String(s ?? "").replace(/[&<>"]/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  $("#slipForm").addEventListener("input", render);
  let idem = uid();
  $("#slipForm").onsubmit = async ev => {
    ev.preventDefault(); const f = ev.target, c = calc();
    const body = { idem_key: idem, decision: f.decision.value, stake: f.stake.value, notes: f.notes.value, price: c.n > 1 && !c.dab ? f.price.value : "", payout: f.payout.value,
      legs: legs.map(l => l.q ? { q: l.q } : { event_id: l.ev, player: l.player, stat: l.stat, line: l.line, side: l.side }) };
    $("#slipSubmit").disabled = true;
    try {
      const r = await (await fetch("/slip", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })).json();
      if (r.status === "ok") { legs = []; idem = uid(); save(); location.href = "/ledger?msg=" + encodeURIComponent(r.msg); }
      else { flash(r.msg, r.status === "duplicate" ? "" : "err"); if (r.status === "duplicate") idem = uid(); }
    } catch (e) { flash("Network error: " + e, "err"); }
    $("#slipSubmit").disabled = false;
  };
  // props filters
  const ps = $("#psearch"); let statF = "";
  const filt = () => { const q = (ps?.value || "").toLowerCase(); $$(".prop").forEach(p => p.style.display = (!q || p.dataset.player.includes(q)) && (!statF || p.dataset.stat === statF) ? "" : "none"); };
  if (ps) ps.addEventListener("input", filt);
  $$(".fchip").forEach(b => b.onclick = () => { $$(".fchip").forEach(x => x.classList.remove("on")); b.classList.add("on"); statF = b.dataset.stat; filt(); });
  const cp = $("#customPick");
  if (cp) cp.onsubmit = ev => { ev.preventDefault(); const f = ev.target, d = cp.dataset; const lab = f.side.value === "over" ? "More" : "Less";
    toggle({ kind: "dabble", ev: d.ev, league: d.league, start: d.start, player: f.player.value.trim(), stat: f.stat.value, line: +f.line.value, side: f.side.value,
      title: `${f.player.value.trim()} ${lab} ${f.line.value} ${f.stat.options[f.stat.selectedIndex].text}`, sub: d.game + " · Dabble", price: null, nv: null, model: null }); f.reset(); };
  $$("[data-ticket]").forEach(b => b.onclick = () => {
    legs = JSON.parse(b.dataset.ticket); save(); open();
  });
  render();
  if (location.hash === "#slip") open();
  // demo helper for screenshots: #pick=0,5 clicks the Nth price buttons on the page
  const m = location.hash.match(/^#pick=([\d,]+)/);
  if (m) { legs = []; const bs = $$(".grid [data-leg], .kalrow [data-leg], .prop [data-leg]"); m[1].split(",").forEach(i => bs[+i] && legs.push(JSON.parse(bs[+i].dataset.leg))); save(); open(); }
})();

// Click a column heading to sort the stored picks locally.
document.querySelectorAll('table.edge-sort').forEach(table => {
  table.querySelectorAll('thead th').forEach((th, index) => {
    th.style.cursor = 'pointer'; th.tabIndex = 0;
    const sort = () => {
      const ascending = th.dataset.direction !== 'asc';
      th.dataset.direction = ascending ? 'asc' : 'desc';
      const value = row => row.cells[index]?.textContent.trim() || '';
      const numeric = text => Number(text.replace(/[%+$,]/g, ''));
      Array.from(table.tBodies[0].rows).sort((a,b) => {
        const x=value(a), y=value(b), nx=numeric(x), ny=numeric(y);
        const delta=x && y && Number.isFinite(nx) && Number.isFinite(ny) ? nx-ny : x.localeCompare(y);
        return ascending ? delta : -delta;
      }).forEach(row => table.tBodies[0].appendChild(row));
    };
    th.addEventListener('click', sort);
    th.addEventListener('keydown', event => { if (event.key === 'Enter') sort(); });
  });
});
// Shared presentation controls. Data remains server-owned.
(() => {
  const drawer = document.getElementById('drawer'), content = document.getElementById('drawerContent');
  let previousFocus;
  function openDrawer(trigger) {
    const source = document.getElementById(trigger.dataset.drawer);
    if (!source || !drawer) return;
    previousFocus = trigger;
    content.replaceChildren(source.tagName === 'TEMPLATE' ? source.content.cloneNode(true) : source.cloneNode(true));
    content.querySelectorAll('[hidden]').forEach(n => n.hidden = false);
    drawer.showModal(); drawer.querySelector('button').focus();
  }
  document.addEventListener('click', e => {
    const trigger = e.target.closest('[data-drawer]');
    if (trigger) openDrawer(trigger);
    if (e.target.closest('[data-close-drawer]')) drawer.close();
    if (e.target === drawer) { const r=drawer.getBoundingClientRect(); if(e.clientX<r.left||e.clientY<r.top) drawer.close(); }
  });
  document.addEventListener('keydown', e => {
    if(e.key==='Enter' && e.target.matches('[data-drawer]')) { e.preventDefault(); openDrawer(e.target); }
    if(e.key==='Tab' && drawer?.open) {
      const nodes=[...drawer.querySelectorAll('button,a[href],input,select,textarea,[tabindex="0"]')];
      const first=nodes[0],last=nodes[nodes.length-1];
      if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}
      else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}
    }
  });
  drawer?.addEventListener('close',()=>previousFocus?.focus());
  document.querySelectorAll('table.sortable').forEach(table => {
    const header=table.tHead?.rows[0] || table.rows[0];
    if(!table.tHead && header) { const head=table.createTHead(); head.append(header); }
    [...(header?.cells || [])].forEach((th,index)=>{
      th.tabIndex=0;
      const sort=()=>{
        const asc=th.getAttribute('aria-sort')!=='ascending';
        [...header.cells].forEach(h=>h.removeAttribute('aria-sort'));
        th.setAttribute('aria-sort',asc?'ascending':'descending');
        const val=row=>row.cells[index]?.textContent.trim()||'';
        const missing=v=>!v||/^(—|missing|unsupported|unavailable)/i.test(v);
        const number=v=>Number.parseFloat(v.replace(/[$,%]/g,''));
        [...table.tBodies[0].rows].sort((a,b)=>{
          const x=val(a),y=val(b);
          if(missing(x)||missing(y))return Number(missing(x))-Number(missing(y));
          const nx=number(x),ny=number(y);
          const d=Number.isFinite(nx)&&Number.isFinite(ny)?nx-ny:x.localeCompare(y);
          return asc?d:-d;
        }).forEach(row=>table.tBodies[0].append(row));
      };
      th.addEventListener('click',sort);th.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();sort();}});
    });
  });
  function filter(id){
    const table=document.getElementById(id);if(!table)return;
    const controls=[...document.querySelectorAll('[data-filter-for],[data-search-for]')].filter(n=>(n.dataset.filterFor||n.dataset.searchFor)===id);
    const groups=[...document.querySelectorAll('[data-chipfilter]')].filter(n=>n.dataset.chipfilter===id);
    let shown=0;
    [...table.tBodies[0].rows].forEach(row=>{
      row.hidden=!controls.every(n=>(n.dataset.searchFor?row.textContent:row.cells[+n.dataset.col]?.textContent||'').toLowerCase().includes(n.value.toLowerCase()))||!groups.every(g=>{const on=g.querySelector('.on');return !on||!on.dataset.value||(row.cells[+g.dataset.col]?.textContent.trim()===on.dataset.value);});
      if(!row.hidden)shown++;
    });
    let count=document.querySelector('[data-count-for="'+id+'"]');if(!count){count=document.createElement('p');count.className='muted';count.dataset.countFor=id;table.parentElement.before(count);}count.textContent=shown+' shown';
  }
  document.querySelectorAll('[data-filter-for],[data-search-for]').forEach(n=>{n.addEventListener('input',()=>filter(n.dataset.filterFor||n.dataset.searchFor));});
  document.querySelectorAll('[data-chipfilter]').forEach(g=>g.addEventListener('click',e=>{const chip=e.target.closest('[data-value]');if(!chip)return;e.preventDefault();g.querySelectorAll('.on').forEach(n=>n.classList.remove('on'));chip.classList.add('on');filter(g.dataset.chipfilter);}));
  document.querySelectorAll('[data-all-columns]').forEach(n=>n.addEventListener('change',()=>n.closest('label').nextElementSibling.classList.toggle('all-columns',n.checked)));
  document.querySelectorAll('table').forEach(table=>{
    const heads=[...(table.tHead?.rows[0]?.cells||table.rows[0]?.cells||[])].map(h=>h.textContent.trim());
    [...(table.tBodies[0]?.rows||[])].forEach(row=>[...row.cells].forEach((cell,i)=>{
      const text=cell.textContent.trim(),head=heads[i]||'';
      if(/^(Paper EV|EV\/|Edge)/.test(head)&&/^[+$−\-\d]/.test(text)){const v=parseFloat(text.replace(/[$%]/g,''));if(Number.isFinite(v))cell.classList.add(v>0?'pos':v<0?'neg':'muted');}
      if(/^Model %$/.test(head)&&/^\d+(\.\d+)?%$/.test(text)){const bar=document.createElement('span');bar.className='prob-bar';const fill=document.createElement('i');fill.style.width=Math.max(0,Math.min(100,parseFloat(text)))+'%';bar.append(fill);cell.append(bar);}
    }));
  });
})();
// Right-align numeric cells in any table lacking explicit alignment.
document.querySelectorAll('table').forEach(t=>{[...(t.tBodies[0]?.rows||[])].forEach(r=>[...r.cells].forEach((c,i)=>{if(i===0||c.classList.contains('n'))return;const x=c.textContent.trim();if(/^[+\-−$]?\$?\d[\d,]*(\.\d+)?(%|x|×)?$/.test(x)||/^[+\-−]\$?\d/.test(x)){c.classList.add('n');const h=(t.tHead?.rows[0]||t.rows[0])?.cells[i];if(h&&h!==c)h.classList.add('n');}}));});
// Deep link: /picks#drawer=<template id> opens that leg's detail drawer.
(()=>{const m=location.hash.match(/^#drawer=(.+)$/);if(!m)return;const t=document.querySelector('[data-drawer="'+CSS.escape(decodeURIComponent(m[1]))+'"]');if(t)t.click();})();
// Collapse the long filter panel on phones; chips stay visible.
if(matchMedia('(max-width:899px)').matches)document.querySelectorAll('details.more-filters').forEach(d=>d.open=false);
