const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = t => String(t).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const slug = t => String(t).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const dur = s => s < 9.95 ? s.toFixed(1) + '\u00a0s' : s < 59.5 ? Math.round(s) + '\u00a0s' : Math.floor(Math.round(s) / 60) + '\u00a0min\u00a0' + String(Math.round(s) % 60).padStart(2, '0');
const plural = (n, w) => n + ' ' + w + (n > 1 ? 's' : '');
const saveView = q => { try { history.replaceState(null, '', location.pathname + q) } catch { } };

const tip = $('#tip'), dlg = $('#def');
const show = (text, x, y) => {
  const [head, ...rest] = text.split('\n'), b = document.createElement('b'); b.textContent = head; tip.replaceChildren(b, rest.join('\n')); tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, x + 14)) + 'px'; tip.style.top = (y - h - 14 < 8 ? y + 18 : y - h - 14) + 'px';
};
addEventListener('pointermove', e => { if (e.pointerType === 'touch') return; const m = e.target.closest?.('[data-tip]'); if (m) show(m.dataset.tip, e.clientX, e.clientY); else if (!e.target.closest?.('.chart svg')) tip.hidden = true });
addEventListener('scroll', () => tip.hidden = true, { passive: true });
document.addEventListener('focusin', e => { const m = e.target.matches?.(':focus-visible') && e.target.closest('[data-tip]'); if (m) { const r = m.getBoundingClientRect(); show(m.dataset.tip, r.left, r.top + 8) } else tip.hidden = true });
document.addEventListener('click', e => {
  const a = e.target.closest('a.term'), t = a && document.getElementById('def-' + a.hash.slice(1));
  if (!t) return;
  e.preventDefault(); $('.body', dlg).replaceChildren(t.content.cloneNode(true)); $('.more', dlg).setAttribute('href', a.getAttribute('href')); dlg.showModal();
});
dlg.addEventListener('click', e => { if (e.target === dlg || e.target.closest('button,a')) dlg.close() });

const pct = (a, b) => (b >= a ? '+' : '−') + Math.abs(Math.round((b / a - 1) * 100)) + '%';
const touch = matchMedia('(pointer: coarse)');

/* A list with the look of the page. The select stays the one which holds the value; on a touch screen it opens the list of the system. */
let closeList = () => { };
function pick(sel) {
  const label = sel.closest('.pill'), btn = document.createElement('button'), text = document.createElement('span');
  btn.type = 'button'; btn.className = 'pick'; btn.id = sel.id + '-b'; btn.setAttribute('role', 'combobox'); btn.setAttribute('aria-haspopup', 'listbox'); btn.setAttribute('aria-expanded', 'false');
  const name = label.querySelector('span').textContent; btn.append(text); sel.after(btn);
  const sync = () => { text.textContent = sel.selectedOptions[0]?.textContent || ''; btn.setAttribute('aria-label', name + ': ' + text.textContent); label.classList.toggle('on', !!sel.value && sel.dataset.k !== undefined) };
  const mode = () => { btn.hidden = touch.matches; sel.hidden = !touch.matches }; mode(); touch.addEventListener('change', mode);
  let menu, at = -1, typed = '', typing;
  const close = () => { if (!menu) return; menu.remove(); menu = null; btn.setAttribute('aria-expanded', 'false'); btn.removeAttribute('aria-activedescendant'); label.classList.remove('open'); closeList = () => { } };
  const go = i => {
    at = Math.max(0, Math.min(sel.options.length - 1, i)); [...menu.children].forEach((o, n) => o.classList.toggle('at', n === at));
    const o = menu.children[at]; btn.setAttribute('aria-activedescendant', o.id); if (o.offsetTop < menu.scrollTop) menu.scrollTop = o.offsetTop - 4; else if (o.offsetTop + o.offsetHeight > menu.scrollTop + menu.clientHeight) menu.scrollTop = o.offsetTop + o.offsetHeight - menu.clientHeight + 4;
  };
  const choose = i => { close(); if (sel.selectedIndex !== i) { sel.selectedIndex = i; sel.dispatchEvent(new Event('change', { bubbles: true })) } sync() };
  const open = () => {
    closeList(); menu = document.createElement('ul'); menu.className = 'menu'; menu.id = sel.id + '-l'; menu.setAttribute('role', 'listbox'); menu.setAttribute('aria-label', name); btn.setAttribute('aria-controls', menu.id);
    [...sel.options].forEach((o, i) => { const li = document.createElement('li'); li.id = menu.id + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', i === sel.selectedIndex); li.textContent = o.textContent; li.onpointermove = () => at !== i && go(i); li.onpointerdown = e => e.preventDefault(); li.onclick = e => { e.preventDefault(); e.stopPropagation(); choose(i) }; menu.append(li) });
    document.body.append(menu); const r = label.getBoundingClientRect(), below = innerHeight - r.bottom - 12, up = below < Math.min(menu.scrollHeight, 240) && r.top > below;
    menu.style.minWidth = r.width + 'px'; menu.style.maxHeight = Math.min(400, (up ? r.top - 12 : below)) + 'px'; menu.style.left = Math.max(8, Math.min(r.left, innerWidth - menu.offsetWidth - 8)) + 'px';
    menu.style[up ? 'bottom' : 'top'] = (up ? innerHeight - r.top + 4 : r.bottom + 4) + 'px'; btn.setAttribute('aria-expanded', 'true'); label.classList.add('open'); closeList = close; go(sel.selectedIndex);
  };
  label.addEventListener('click', e => { if (touch.matches) return; e.preventDefault(); if (menu) close(); else { open(); btn.focus() } });
  btn.addEventListener('keydown', e => {
    const k = e.key;
    if (!menu) { if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(k)) { e.preventDefault(); open() } return }
    if (k === 'Tab') return close();
    if (k === 'Escape') close(); else if (k === 'ArrowDown') go(at + 1); else if (k === 'ArrowUp') go(at - 1); else if (k === 'Home') go(0); else if (k === 'End') go(1e3); else if (k === 'Enter' || k === ' ') choose(at);
    else if (k.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) { typed += k.toLowerCase(); clearTimeout(typing); typing = setTimeout(() => typed = '', 700); const i = [...sel.options].findIndex(o => o.textContent.toLowerCase().startsWith(typed)); if (i >= 0) go(i) } else return;
    e.preventDefault();
  });
  btn.addEventListener('blur', () => setTimeout(() => document.activeElement !== btn && close()));
  sel.sync = sync; sel.addEventListener('change', sync); sync();
}
document.addEventListener('pointerdown', e => { if (!e.target.closest?.('.menu,.pill.open')) closeList() }, true);
addEventListener('scroll', e => { if (!e.target.closest?.('.menu')) closeList() }, true); addEventListener('resize', () => closeList());

const AXIS = [2, 20, 60, 120, 180];
function chart(box) {
  const cmp = box.classList.contains('cmp'), data = JSON.parse((cmp ? $('#curves') : $('script', box)).textContent), svg = $('svg', box), mini = box.classList.contains('mini'), sizes = mini ? AXIS.slice(2) : AXIS;
  const num = (v, m) => m === 'wait' ? dur(v) : Math.round(v).toLocaleString('en'), unit = m => m === 'wait' ? '' : ' tok/s', metric = () => box.dataset.m || $('input:checked', box)?.value || 'write';
  let dots = [], xs = [], at = -1;
  const draw = () => {
    const W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
    const m = metric(), L = m === 'wait' ? 52 : 44, R = mini ? 18 : cmp ? (m === 'wait' ? 66 : 54) : 60, T = 14, B = mini ? 26 : 46;
    const every = data.flatMap(s => s.p.flatMap(p => [p[m] || 0, ...(p.all || []).map(q => q[m] || 0)])), max = Math.max(...every), mag = 10 ** Math.floor(Math.log10(max / 4));
    const step = m === 'wait' ? [5, 10, 15, 30, 60, 120, 180, 300, 600].find(x => x * 5 >= max) || 600 : [1, 2, 2.5, 5, 10].map(x => x * mag).find(x => x * 4.6 >= max);
    const top = Math.max(max * (mini ? 1.14 : 1.04), step), from = mini ? 54 : 0, x = k => L + (W - L - R) * (k - from) / (180 - from), y = v => T + (H - T - B) * (1 - v / top);
    let o = ''; dots = []; xs = sizes.map(k => [k, x(k)]);
    for (let v = 0; v <= top; v += step) o += `<path d="M${L} ${y(v)}H${W - (mini ? 0 : R)}" stroke="var(--line)"/><text x="${L - 10}" y="${y(v) + 4}" text-anchor="end">${m === 'wait' ? (v < 60 || v % 60 ? v + ' s' : v / 60 + ' min') : v.toLocaleString('en')}</text>`;
    if (at >= 0) o += `<path d="M${xs[at][1]} ${T}V${H - B}" stroke="var(--line2)"/>`;
    sizes.forEach(k => o += `<text x="${x(k)}" y="${H - B + 20}" text-anchor="middle">${k}K</text>`);
    if (!mini) o += `<text class="ax" x="${(L + W - R) / 2}" y="${H - 4}" text-anchor="middle">Tokens already in the conversation</text>`;
    const ends = [], names = [];
    [...data].sort((a, b) => a.hi - b.hi).forEach(s => {
      const c = s.hi ? `var(--c${s.c})` : 'var(--line2)', p = s.p.filter(q => q[m] != null), have = Object.fromEntries(p.map(q => [q.k, q])); if (!p.length) return;
      let d = '', on = false; sizes.forEach(k => { const q = have[k]; if (q) { d += (on ? 'L' : 'M') + x(k) + ' ' + y(q[m]); on = true } else on = false });
      o += `<path d="${d}" fill="none" stroke="${c}" stroke-width="${s.hi ? 2 : 1.25}" stroke-linejoin="round" ${s.dash ? 'stroke-dasharray="6 4"' : ''}/>`;
      p.forEach(q => {
        const v = (q.all || []).map(r => r[m]).filter(r => r != null); if (v.length > 1 && !mini && Math.abs(y(Math.min(...v)) - y(Math.max(...v))) > 6) o += `<path d="M${x(q.k)} ${y(Math.min(...v))}V${y(Math.max(...v))}" stroke="${c}" stroke-width="1.5" opacity=".7"/>` + v.map(r => `<path d="M${x(q.k) - 4} ${y(r)}h8" stroke="${c}" stroke-width="1.5"/>`).join('');
        dots.push([x(q.k), y(q[m]), s, q, m]); o += `<circle cx="${x(q.k)}" cy="${y(q[m])}" r="${s.hi ? 5 : 2.5}" fill="${c}" ${s.hi ? 'stroke="var(--panel)" stroke-width="2"' : ''}/>`
      });
      if (s.hi) { const q = p.at(-1), first = mini && q.k === 60; if (mini) { const t = `${s.n} ${num(q[m], m)}`, w = t.length * 6.5, at = x(q.k) + (first ? -4 : 4); names.push({ t, w, at, y: y(q[m]) + (s.under ? 21 : -17), start: first, mid: first ? at + w / 2 : at - w / 2 }) } else ends.push([x(q.k) + 10, y(q[m]) + 5, num(q[m], m)]) }
    });
    // Two names at the same place: the upper one moves up.
    names.sort((a, b) => b.y - a.y).forEach((n, i) => {
      names.slice(0, i).forEach(f => { if (Math.abs(f.mid - n.mid) < (f.w + n.w) / 2 && f.y - n.y < 15) n.y = f.y - 15 });
      o += `<text class="end" x="${n.at}" y="${n.y}" text-anchor="${n.start ? 'start' : 'end'}">${esc(n.t)}</text>`
    });
    ends.sort((a, b) => a[1] - b[1]).forEach((e, i) => { const last = ends.slice(0, i).filter(f => Math.abs(f[0] - e[0]) < 50).at(-1); if (last && e[1] - last[1] < 16) e[1] = last[1] + 16; o += `<text class="end" x="${e[0]}" y="${e[1]}">${e[2]}</text>` });
    svg.innerHTML = o;
  };
  const all = (i, px, py) => {
    if (at !== i) { at = i; draw() } const m = metric(), k = sizes[i];
    show(`${k}K in the conversation\n` + data.map(s => { const q = s.p.find(p => p.k === k), v = (q?.all || []).map(r => r[m]).filter(r => r != null); return `${s.n}: ${q?.[m] != null ? num(q[m], m) + unit(m) + (v.length > 1 ? ` (${v.length} sessions${num(Math.min(...v), m) === num(Math.max(...v), m) ? '' : ': ' + num(Math.min(...v), m) + ' to ' + num(Math.max(...v), m)})` : '') : q?.gap || 'not measured'}` }).join('\n'), px, py);
  };
  const off = () => { tip.hidden = true; if (at >= 0) { at = -1; draw() } };
  new ResizeObserver(draw).observe(svg); box.addEventListener('change', draw);
  svg.addEventListener('pointermove', e => {
    const r = svg.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
    if (cmp) { all(xs.reduce((b, q, i) => Math.abs(q[1] - px) < Math.abs(xs[b][1] - px) ? i : b, 0), e.clientX, e.clientY); return }
    let near, d = 40; dots.forEach(q => { const k = Math.hypot(q[0] - px, q[1] - py) - (q[2].hi ? 4 : 0); if (k < d) { d = k; near = q } });
    if (near) show(`${num(near[3][near[4]], near[4])}${unit(near[4])}\n${near[3].k}K in the conversation\n${near[2].t}\n${plural(near[3].n, 'run')} · ${near[2].d}`, e.clientX, e.clientY); else tip.hidden = true;
  });
  svg.addEventListener('pointerleave', off); svg.addEventListener('blur', off);
  if (cmp) svg.addEventListener('keydown', e => { const i = { ArrowRight: at + 1, ArrowLeft: at < 0 ? sizes.length - 1 : at - 1, Home: 0, End: sizes.length - 1 }[e.key]; if (i === undefined) return; e.preventDefault(); if (!xs.length) draw(); if (!xs.length) return; const n = Math.max(0, Math.min(sizes.length - 1, i)), r = svg.getBoundingClientRect(); all(n, r.left + xs[n][1], r.top + 40) });
}

/* The same test with the same setting, several sessions: every result with its date, never an average. */
function again(box, rows, state) {
  const by = {}; rows.forEach(r => {
    const add = (test, unit, v, lo, hi, n, ok) => (by[r.i + '|' + test] ??= { r, test, unit, v: [] }).v.push({ t: r.t, v, lo, hi, n, ok, x: r.t.length > 10 ? Date.parse(r.t.replace(' ', 'T')) : null });
    Object.entries(r.s).forEach(([z, q]) => q[0] && add('Writing at ' + z, 'tok/s', q[0], q[1], q[2], q[3])); Object.entries(r.j).forEach(([k, q]) => q[2] && add('Time for ' + k, '', q[2], q[3], q[4], q[1], `${q[0]}/${q[1]}`));
  });
  const f = (v, u) => u ? (v < 9.95 ? v.toFixed(1) : String(Math.round(v))) : dur(v), list = Object.values(by).filter(g => g.v.length > 1);
  list.forEach(g => { g.v.sort((a, b) => a.t < b.t ? -1 : a.t > b.t ? 1 : 0); const v = g.v.map(q => q.v); g.min = Math.min(...v); g.max = Math.max(...v); g.gap = g.max / g.min; g.dated = g.v.every(q => q.x) });
  list.sort((a, b) => b.gap - a.gap); box.hidden = !list.length; if (!list.length) return;
  const N = 4, W = 190, H = 46;
  $('.ag', box).innerHTML = (state.all ? list : list.slice(0, N)).map(g => {
    let c = ''; if (g.dated) { const a = g.v[0].x, z = g.v.at(-1).x, X = t => 8 + (W - 16) * (t - a) / (z - a || 1), Y = v => 8 + (H - 16) * (1 - v / g.max); c = `<svg width="${W}" height="${H}" aria-hidden="true"><path d="M4 ${H - 4}H${W - 4}" stroke="var(--line2)"/><path d="${g.v.map((q, i) => (i ? 'L' : 'M') + X(q.x) + ' ' + Y(q.v)).join('')}" fill="none" stroke="var(--ink3)" stroke-width="1.5"/>${g.v.map(q => `<circle cx="${X(q.x)}" cy="${Y(q.v)}" r="4" fill="var(--ink)"/>`).join('')}</svg>` }
    return `<div class="agr"><div>${state.one ? `<b>${esc([g.r.w, g.r.d].filter(Boolean).join(', '))}</b><small>${esc([g.unit || g.r.f === 'not noted' ? '' : 'effort ' + g.r.f, g.r.a && g.r.a !== 'pi' && g.r.a !== g.r.e ? 'with ' + g.r.a : '', g.r.o ? 'older tests' : ''].filter(Boolean).join(', '))}</small>` : `<b>${esc(g.r.m)}</b> <span class="g">${esc(g.r.e)}</span><small>${esc([g.r.w, g.r.d, g.unit || g.r.f === 'not noted' ? '' : 'effort ' + g.r.f, g.r.a && g.r.a !== 'pi' && g.r.a !== g.r.e ? 'with ' + g.r.a : ''].filter(Boolean).join(', '))}${g.r.o ? ', older tests' : ''}</small>`}</div><div><span>${esc(g.test)}</span><small>${g.unit || 'median'}</small></div><div class="agc">${c || '<small>order not noted</small>'}</div><ol>${g.v.map(q => `<li${q.n > 1 && q.lo !== q.hi ? ` data-tip="${f(q.lo, g.unit)} to ${f(q.hi, g.unit)}\n${plural(q.n, 'run')} in this session"` : ''}><b>${f(q.v, g.unit)}</b>${q.ok ? ` <span class="g">solved ${q.ok}</span>` : ''}<small>${q.t}</small></li>`).join('')}</ol><div class="agd"><b>${g.dated ? pct(g.v[0].v, g.v.at(-1).v) : f(g.min, g.unit) + ' to ' + f(g.max, g.unit)}</b><small>${g.dated ? 'last against first' : 'lowest and highest'}</small></div>${g.r.y[g.test] ? `<p class="agy">${esc(g.r.y[g.test])}</p>` : ''}</div>`
  }).join('');
  const more = $('.agm', box); more.hidden = list.length <= N; more.textContent = state.all ? 'Show fewer' : `Show all ${list.length}`; more.onclick = () => { state.all = !state.all; again(box, rows, state) };
}

/* One session. Closed: a line of the list. Open: the results, one line each, with the prompt; the settings stay folded. */
function sessionRow(r, view) {
  const w = Object.entries(r.s), j = Object.entries(r.j), speed = view === 'speed', wide = v => v < 9.95 ? v.toFixed(1) : Math.round(v).toLocaleString('en');
  const short = speed ? w.map(([z, q]) => `<span>${esc(z)} <b>${q[0] ? wide(q[0]) : '–'}</b></span>`).join('') + '<span class="g">tok/s</span>' : j.map(([k, q]) => `<span>${esc(k)} <b>${q[0]}/${q[1]}</b>${q[2] ? ' ' + dur(q[2]) : ''}</span>`).join('');
  const apart = (a, b, f) => a != null && f(a) !== f(b) ? `, from ${f(a)} to ${f(b)}` : '', lost = '<span class="g">prompt not kept</span>';
  const line = (key, text) => key ? `<details class="tp" data-p="${key}"><summary>${text}<span class="btn pb">Prompt</span></summary><div class="pp"></div></details>` : `<div class="tp">${text}</div>`;
  const task = ([k, q]) => { const mine = k === 'private tickets'; return line(!r.o && $('#pr-' + slug(k)) && slug(k), `<span class="tn">${mine ? 'private coding tickets' : esc(k)}</span><span class="tv"><b>${q[0]} of ${q[1]} solved</b>${q[2] ? `<span>${q[1] > 1 ? 'median ' : ''}${dur(q[2])}${apart(q[3], q[4], dur)}</span>` : ''}</span>${r.o && !mine ? lost : ''}`) };
  const size = ([z, q]) => `<li><b>${esc(z)}</b>${q[0] ? `<span><b>${wide(q[0])} tok/s</b> writing${apart(q[1], q[2], wide)}</span>` : '<span></span>'}<span>${q[4] ? `${q[4].toLocaleString('en')} tok/s reading` : ''}</span><span>${q[5] ? `${dur(q[5])} before the first word` : ''}</span></li>`;
  const result = speed ? `<ul class="sz">${w.map(size).join('')}</ul>` + line(!r.o && 'speed-test', `<span class="tn">What was sent</span><span class="tv"></span>${r.o ? lost : ''}`) : j.map(task).join('');
  return `<details class="ses"><summary><span class="dt">${r.t.slice(0, 10)}<small>${r.t.slice(11) || 'time not noted'}</small></span><span class="sm"><b>${esc(r.m)}</b> <span class="g">${esc(r.e)}</span><small>${esc([r.w, r.d].filter(Boolean).join(', '))}</small></span>${speed ? '' : `<span class="se"><span class="tag" data-tip="Thinking effort">${esc(r.f)}</span></span>`}<span class="rs">${short}</span><span class="sa">${speed ? '' : 'with ' + esc(r.a)}${r.o ? '<small>older tests</small>' : ''}</span></summary><div class="sd">${result}<details class="fold"><summary>Settings and versions</summary><dl>${r.v.filter(([k]) => !(speed && k === 'Agent')).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl></details><p class="note"><a href="${esc(r.u)}">Every run and the command</a> ${r.id ? `<a href="${r.id}.html">${r.id === 'older-models' ? 'Models tried before' : 'Page of this model'}</a>` : ''}</p></div></details>`;
}
document.addEventListener('toggle', e => {
  const d = e.target, p = d.open && d.matches?.('details.tp') && $('.pp', d), t = p && !p.firstChild && $('#pr-' + d.dataset.p); if (!t) return;
  p.append(t.content.cloneNode(true)); p.insertAdjacentHTML('beforeend', `<p class="note"><a href="tasks.html#${d.dataset.p}">${d.dataset.p === 'speed-test' ? 'About this test' : 'About this task'}</a></p>`);
}, true);

/* The contents on the left follow the reading. A line which was just chosen wins while its part is on the screen. */
let chosen = '';
function spy() {
  const links = $$('.docside nav a'); if (!links.length) return;
  const part = a => document.getElementById(a.hash.slice(1)), seen = a => { const r = part(a)?.getBoundingClientRect(); return r && r.top < innerHeight - 40 && r.bottom > 60 }, end = innerHeight + scrollY >= document.documentElement.scrollHeight - 2, pick = links.find(a => a.hash.slice(1) === chosen);
  const near = pick && part(pick)?.getBoundingClientRect().top, cur = pick && (near >= 0 && near < 130 || end && seen(pick)) ? pick : end && scrollY > 0 ? links.at(-1) : links.filter(a => part(a)?.getBoundingClientRect().top < 130).at(-1) || links[0];
  links.forEach(a => a === cur ? a.setAttribute('aria-current', 'location') : a.removeAttribute('aria-current'));
  const nav = cur.closest('nav'); if (nav.scrollHeight > nav.clientHeight) { const t = cur.offsetTop - nav.offsetTop; if (t < nav.scrollTop || t + cur.offsetHeight > nav.scrollTop + nav.clientHeight) nav.scrollTop = t - nav.clientHeight / 2 }
}
addEventListener('scroll', () => requestAnimationFrame(spy), { passive: true }); addEventListener('resize', spy);
document.addEventListener('click', e => { const a = e.target.closest('.docside a'); if (!a) return; chosen = a.hash.slice(1); if (innerWidth <= 1000) a.closest('details').open = false; requestAnimationFrame(spy) });

const span = (v, f) => { const lo = Math.min(...v), hi = Math.max(...v); return f(lo) === f(hi) ? f(lo) : f(lo) + ' to ' + f(hi) }, round = v => v < 9.95 ? v.toFixed(1) : Math.round(v).toLocaleString('en');

/* What one cell of the grid says of its sessions. Two agents are never summed in one figure: pi first and not named,
   then each other agent under its name, unless the column or the row (`said`) already says it. In the speed view there is
   no agent. */
function cellText(rs, view, z, engine, by) {
  const current = rs.filter(r => !r.o), use = current.length ? current : rs, speed = view === 'speed', of = (list, a) => speed ? list : list.filter(r => r.a === a);
  const agents = speed ? [''] : [...new Set(use.map(r => r.a))].sort((a, b) => (a !== 'pi') - (b !== 'pi') || a.localeCompare(b));
  const groups = agents.map(a => {
    const mine = of(use, a), older = of(rs, a).length - mine.length, last = of(rs, a).map(r => r.t).sort().at(-1); let text;
    if (speed) {
      const g = i => mine.map(r => r.s[z][i]).filter(Boolean), w = g(0), r = g(4), f = g(5);
      text = (w.length ? `<span><b>${span(w, round)}</b> tok/s</span>` : '') + (r.length ? `<span class="d">reads ${span(r, round)}</span>` : '') + (f.length ? `<span class="d">waits ${span(f, dur)}</span>` : '');
    } else {
      const t = {}; mine.forEach(r => Object.entries(r.j).forEach(([k, q]) => { const x = t[k] ??= [0, 0, []]; x[0] += q[0]; x[1] += q[1]; if (q[2]) x[2].push(q[2]) }));
      text = Object.entries(t).map(([k, [a, b, s]]) => `<span>${esc(k)} <b>${a}/${b}</b>${s.length ? ` <span class="g tm">${span(s, dur)}</span>` : ''}</span>`).join('');
    }
    const name = a && a !== 'pi' && a !== engine && by !== 'a' ? `<span class="agent">with ${esc(a)}</span>` : '';
    return `${name}${text}<span class="d">${current.length ? plural(mine.length, 'session') + (older ? `, ${older} older` : '') : plural(mine.length, 'older test')}, <span class="nw">last ${last.slice(0, 10)}</span></span>`;
  }).join('');
  const unshown = speed ? 0 : rs.filter(r => !agents.includes(r.a)).length;
  return groups + (unshown ? `<span class="d">${plural(unshown, 'older test')} with another agent</span>` : '');
}

/* Two views, never mixed: the coding tasks, done by an agent, and the speed tests, sent straight to the model. */
function tested(box, search) {
  const D = JSON.parse($('#lines').textContent), KEYS = { tasks: ['f', 'm', 'e', 'a', 'w', 'k'], speed: ['m', 'e', 'z', 'w', 'k'] }, URLKEY = { f: 'effort', m: 'model', e: 'engine', a: 'agent', w: 'window', k: 'draft', z: 'size' };
  const SORT = { tasks: [['new', 'Newest first'], ['old', 'Oldest first'], ['time', 'Shortest openjarvis']], speed: [['new', 'Newest first'], ['old', 'Oldest first'], ['fast', 'Fastest writing at 60K']] };
  const S = { f: '', m: '', e: '', a: '', w: '', k: '', z: '' }, sort = $('#sort'), read = new URLSearchParams(search), known = k => k === 'f' ? $$('[name=f]', box).map(x => x.value) : [...$('#f-' + k).options].map(o => o.value);
  let view = read.get('view') === 'speed' ? 'speed' : 'tasks', full = false, ag = {}, K, R;
  const setView = v => { view = v; box.dataset.view = v; K = KEYS[v]; Object.keys(S).forEach(k => { if (!K.includes(k)) S[k] = '' }); R = D.r.filter(r => Object.keys(v === 'speed' ? r.s : r.j).length); const had = sort.value; sort.replaceChildren(...SORT[v].map(([a, b]) => new Option(b, a))); sort.value = SORT[v].some(x => x[0] === had) ? had : 'new'; full = false; ag = {} };
  setView(view); $('#tv-' + view).checked = true;
  K.forEach(k => S[k] = known(k).find(v => v && slug(v) === read.get(URLKEY[k])) || '');
  const by0 = $$('[name=by]', box).find(x => slug(x.dataset.n) === read.get('columns')); if (by0) by0.checked = true;
  if ([...sort.options].some(o => o.value === read.get('sort'))) sort.value = read.get('sort');
  const hit = (r, o) => K.every(k => !o[k] || (k === 'z' ? o.z in r.s : r[k] === o[k])), find = o => R.filter(r => hit(r, { ...S, ...o })), settings = rs => new Set(rs.map(r => r.i)).size, last = rs => rs.map(r => r.t).sort().at(-1);
  const soon = o => { const q = { ...S, ...o }; return D.soon.m.includes(q.m) || (D.soon.e && q.e === D.soon.e) || D.soon.a.includes(q.a) };
  const only = o => { const q = { ...S, ...o }, x = D.only[q.e]; return x && q.m && q.m !== x[0] ? x[1] : '' };
  const words = o => [o.m, o.e && 'on ' + o.e, o.f && (o.f === 'not noted' ? 'effort not noted' : 'effort ' + o.f), o.a && 'with ' + o.a, o.z && o.z + ' in the conversation', o.w && o.w + ' window', o.k].filter(Boolean).join(', ');
  const hole = o => {
    const q = { ...S, ...o }; if (only(o)) return only(o); if (soon(o)) return 'to come'; if (view === 'tasks') return 'not tested yet';
    if (q.w && parseInt(q.z) > parseInt(q.w)) return 'does not fit in this window'; const why = !q.w && !q.k && D.gap[q.m + '|' + q.e]?.[q.z]; return (why !== 'not measured' && why) || (R.some(r => r.m === q.m && r.e === q.e) && !R.some(r => r.m === q.m && r.e === q.e && D.z.some(z => z in r.s)) ? 'only texts under 2K' : 'not measured');
  };
  const cell = (o, h, by) => {
    const rs = find(o), d = `data-h="${esc(h)}" data-o="${esc(JSON.stringify(o))}"`;
    if (!rs.length && o.f === 'not noted') return '<span class="cell na"></span>';
    if (!rs.length) return `<button type="button" class="cell no" ${d}>${esc(hole(o))}</button>`;
    return `<button type="button" class="cell ${rs.some(r => !r.o) ? '' : 'old'}" ${d}>${cellText(rs, view, o.z, o.e, by)}</button>`;
  };
  const agentsOf = rs => view === 'speed' ? '' : [...new Set(rs.map(r => r.a))].filter(a => a !== 'pi').map(a => `, ${rs.filter(r => r.a === a).length} with ${a}`).join('');
  const draw = () => {
    const speed = view === 'speed', chosen = $('[name=by]:checked', box), by = speed ? 'z' : chosen.value, any = K.some(k => S[k]), cols = { f: D.f, a: D.a, w: D.w, z: D.z }[by].filter(c => !S[by] || c === S[by]);
    $$('[name=f]', box).forEach(x => x.checked = x.value === S.f); Object.keys(S).forEach(k => { if (k === 'f') return; const e = $('#f-' + k); e.value = S[k]; e.sync?.(); e.closest('.pill').hidden = !K.includes(k) }); sort.sync?.(); $('#clear').hidden = !any; $('#short').hidden = any;
    const q = speed ? ['view=speed'] : []; K.filter(k => S[k]).forEach(k => q.push(URLKEY[k] + '=' + slug(S[k]))); if (!speed && by !== 'f') q.push('columns=' + slug(chosen.dataset.n)); if (sort.value !== 'new') q.push('sort=' + sort.value); saveView(q.length ? '?' + q.join('&') : '');
    let rows = [...D.main, ...(speed ? [] : D.soon.m.map(m => [m, D.soon.e]))]; if (S.m || S.e) rows.push(...new Map(D.r.filter(r => r.id === 'older-models').map(r => [r.m + r.e, [r.m, r.e]])).values());
    rows = rows.filter(([m, e]) => (!S.m || m === S.m) && (!S.e || e === S.e)); if (!rows.length) rows = [[S.m || 'Any model', S.e || 'any engine']];
    const grid = $('.grid', box); grid.style.minWidth = cols.length > 6 && innerWidth > 760 ? cols.length * 150 + 200 + 'px' : '';
    grid.innerHTML = `<div class="gr hd" style="--n:${cols.length}"><span></span>${cols.map(c => `<span class="h">${esc(c)}${D.soon.a.includes(c) ? ' (to come)' : ''}</span>`).join('')}</div>` + rows.map(([m, e]) => {
      const miss = {}; cols.forEach(c => { const o = { m, e, [by]: c }; if (c !== 'not noted' && !find(o).length) (miss[hole(o)] ??= []).push(c) });
      return `<div class="gr" style="--n:${cols.length}"><div class="nm"><b>${esc(m)}</b> <span>${esc(e)}</span></div>${cols.map(c => cell({ m, e, [by]: c }, c, by)).join('')}${Object.entries(miss).map(([k, v]) => `<div class="miss">${esc(k[0].toUpperCase() + k.slice(1))}${v.length < cols.length ? ': ' + v.map(esc).join(', ') : ''}</div>`).join('')}</div>`
    }).join('');
    const rs = find({}), a = $('.ans', box), what = speed ? 'speed test' : 'session'; let head, line; a.classList.toggle('no', !rs.length);
    if (!any) { head = `${plural(R.length, 'session')} with ${speed ? 'a speed test' : 'coding tasks'}, ${settings(R)} settings`; line = (speed ? '' : D.f.map(f => `${f === 'not noted' ? 'effort not noted' : f}: ${R.filter(r => r.f === f).length}`).join(' · ') + '. ') + `Last one: ${last(R)}.` }
    else if (!rs.length) {
      const near = K.filter(k => S[k]).map(k => [k, find({ [k]: '' }).length]).filter(x => x[1]).sort((x, y) => y[1] - x[1])[0], other = { f: 'another effort', m: 'another model', e: 'another engine', a: 'another agent', w: 'another window', k: 'another draft', z: 'another size' }, h = hole({});
      head = h[0].toUpperCase() + h.slice(1) + ': ' + words(S); line = K.filter(k => S[k]).length < 2 && soon({}) ? 'I plan it, there is no figure yet.' : near ? `The closest I have: the same with ${other[near[0]]}, ${plural(near[1], what)}.` : 'I have nothing close to it.'
    } else { const old = rs.filter(r => r.o).length; head = 'Tested: ' + words(S); line = `${plural(rs.length, what)}, ${plural(settings(rs), 'setting')}${old === rs.length ? ', all older tests' : old ? `, ${plural(old, 'older test')} among them` : ''}${agentsOf(rs)}. Last one: ${last(rs)}.` }
    $('b', a).textContent = head; $('div>span', a).textContent = line;
    const key = { fast: r => -(r.s['60K']?.[0] ?? -1), time: r => r.j.openjarvis?.[2] ?? 1e9 }[sort.value], li = [...rs]; if (key) li.sort((x, y) => key(x) - key(y)); else li.sort((x, y) => (x.t < y.t ? 1 : x.t > y.t ? -1 : 0) * (sort.value === 'old' ? -1 : 1));
    const N = 12; $('.tb', box).hidden = !li.length; $('#sn').textContent = li.length; const sl = $('.sl', box); sl.dataset.view = view; sl.innerHTML = (full ? li : li.slice(0, N)).map(r => sessionRow(r, view)).join('');
    const more = $('#more'); more.hidden = li.length <= N; more.textContent = full ? 'Show fewer' : `Show all ${li.length} sessions`; again($('.again', box), rs.map(r => ({ ...r, s: speed ? S.z ? { [S.z]: r.s[S.z] } : r.s : {}, j: speed ? {} : r.j })), ag);
  };
  box.addEventListener('change', e => { const t = e.target; if (t.name === 'tv') setView(t.value); else if (t.name === 'f') S.f = t.value; else if (t.dataset.k) S[t.dataset.k] = t.value; full = false; draw() });
  box.addEventListener('click', e => {
    const c = e.target.closest('button.cell');
    if (c) { Object.assign(S, JSON.parse(c.dataset.o)); full = false; draw(); scrollTo(0, 0) } else if (e.target.id === 'more') { full = !full; draw() } else if (e.target.id === 'clear') { K.forEach(k => S[k] = ''); draw() }
  });
  $$('select', box).forEach(pick); draw();
}

function boot(search = location.search, anchor = location.hash.slice(1)) {
  $$('#page .chart').forEach(chart);
  const nav = $('.top'), cur = $('.top a[aria-current]'); if (nav && cur && cur.offsetLeft + cur.offsetWidth > nav.clientWidth) nav.scrollLeft = cur.offsetLeft - 16;
  const t = $('#tested'); if (t) tested(t, search);
  $$('#page .again').forEach(b => { const d = $('script', b); if (d) again(b, JSON.parse(d.textContent), { one: true }) });
  const v = $('#v-bars'); if (v) { if (/view=bars/.test(search)) v.checked = true; v.closest('section').addEventListener('change', e => e.target.name === 'view' && saveView(v.checked ? '?view=bars' : '')) }
  const wide = matchMedia('(min-width:1001px)'), fold = () => { $$('.side details').forEach(d => d.open = wide.matches); ['#claude', '#agents'].forEach(id => $$(id + ' .task').forEach((d, i) => d.open = !i || wide.matches)) }; fold(); wide.addEventListener('change', fold);
  const goTo = id => { const el = id && document.getElementById(id); if (!el || !el.closest('#page')) return; const f = el.closest('details'); if (f) f.open = true; $$('.hit').forEach(x => x.classList.remove('hit')); if (el.classList.contains('entry')) el.classList.add('hit'); el.scrollIntoView(); chosen = id; spy() };
  chosen = ''; spy(); goTo(anchor); if (anchor) document.fonts?.ready.then(() => requestAnimationFrame(() => goTo(anchor))); return goTo;
}
