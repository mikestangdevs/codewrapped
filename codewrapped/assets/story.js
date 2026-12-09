/* codewrapped story player, shared by the wrap page the CLI writes and the codewrapped.ai landing page.
   Both pages inline this file: the CLI at write time (view.write), the site at build time
   (site/build_cards.py), so each page stays one self-contained file. Everything lives on window.CW:

     CW.facts(S)                       numbers the pages talk about, derived once from the stats
     CW.buildStory(S, F, {share})      the ordered list of pages for these stats (skips what's missing)
     CW.mountPlayer(screen, pages, o)  turns a .screen into a tap-through story (o.playable, o.teaser)
     CW.desk(canvas, phone, o)         the halftone desk scene the phone stands on
     CW.mountFrame(box, src, ...)      a card iframe scaled to fit its box
     CW.cards(F)                       {list, title(name), caption(name)} from FILES.cards / FILES.meta
   Test hooks (URL): ?slide=N | last | teaser freezes on a page, ?speed=K plays K times faster
   (even under reduced motion); .screen[data-state] says playing / paused / offscreen. */
(() => {
"use strict";
const PAPER = [244, 240, 230], RED = [217, 54, 43];
const params = new URLSearchParams(location.search);
// ?speed= is a test hook, and also overrides reduced motion (headless browsers report it)
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches && !params.has("speed");

/* ------------------------------------------------------------------ player styles */
const CSS = `
.phone{--pw:min(380px,calc((100svh - 210px) * 9 / 16));width:var(--pw);aspect-ratio:9/16;position:relative;border-radius:calc(var(--pw) * .1);padding:calc(var(--pw) * .028);
  background:linear-gradient(160deg,#2a2724,#0d0c0b 60%);box-shadow:0 0 0 1px rgba(244,240,230,.14),0 50px 100px -30px rgba(0,0,0,.9),0 0 120px -20px rgba(217,54,43,.18)}
.screen{position:relative;width:100%;height:100%;border-radius:calc(var(--pw) * .075);overflow:hidden;background:var(--desk);container-type:inline-size;touch-action:manipulation;user-select:none;-webkit-user-select:none;cursor:pointer;outline:none}
.screen:focus-visible{box-shadow:0 0 0 2px var(--stamp)}
.bars{position:absolute;top:3.4cqw;left:3.4cqw;right:3.4cqw;display:flex;gap:.8cqw;z-index:6;pointer-events:none}
.bars span{flex:1;height:.9cqw;min-height:2.5px;border-radius:2px;background:rgba(244,240,230,.26);overflow:hidden}
.bars i{display:block;height:100%;width:0;background:var(--paper)}
.shead{position:absolute;top:7.6cqw;left:4.2cqw;right:4.2cqw;display:flex;justify-content:space-between;align-items:center;z-index:6;font-size:3.1cqw;color:var(--dim);pointer-events:none}
.shead b{font-family:var(--sans);font-weight:800;color:var(--paper);letter-spacing:-.02em;font-size:3.8cqw}
.shead .paused{opacity:0;transition:opacity .2s;letter-spacing:.12em}
.screen.is-paused .shead .paused{opacity:1}
.slide{position:absolute;inset:0;opacity:0;visibility:hidden;transform:scale(.965);transition:opacity .4s ease,transform .5s cubic-bezier(.2,.8,.2,1),visibility 0s .45s}
.slide.on{opacity:1;visibility:visible;transform:none;transition:opacity .4s ease,transform .5s cubic-bezier(.2,.8,.2,1)}
.mark{display:inline-grid;place-items:center;flex:none;width:1.3em;height:1.3em;vertical-align:-.25em;margin-right:.45em} /* logos are complete square tiles */
.mark svg{width:100%;height:100%;display:block}
.mark.fb{border-radius:50%;font-family:var(--sans);font-weight:800;font-size:.72em;color:#161514;background:var(--paper)}
.slide .lb{list-style:none;position:absolute;left:6cqw;right:6cqw;top:41%;z-index:2;pointer-events:none}
.slide .lb li{display:grid;grid-template-columns:7cqw 8.5cqw 1fr auto;align-items:center;gap:2.2cqw;padding:2.3cqw 2.4cqw;margin-bottom:1.6cqw;border-radius:2.6cqw;
  background:rgba(244,240,230,.05);border:1px solid var(--line);opacity:0;transform:translateY(10cqw);transition:opacity .5s ease,transform .7s cubic-bezier(.2,.9,.25,1.15)}
.slide.on .lb li{opacity:1;transform:none;transition-delay:calc(var(--d) * 110ms + 250ms)}
.slide .lb .rk{font-family:var(--sans);font-weight:800;font-size:5.2cqw;color:var(--faint);text-align:center}
.slide .lb .mark{width:8.5cqw;height:8.5cqw;margin:0;font-size:5cqw}
.slide .lb .nm{font-size:4cqw;color:var(--paper);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.slide .lb .nm small{display:block;font-size:2.9cqw;color:var(--faint);margin-top:.4cqw}
.slide .lb .hr{font-family:var(--sans);font-weight:800;font-size:5.4cqw;letter-spacing:-.03em}
.slide .lb .hr small{font-family:var(--mono);font-weight:400;font-size:2.8cqw;color:var(--faint);margin-left:.6cqw}
.slide .lb li.first{background:rgba(217,54,43,.14);border-color:rgba(217,54,43,.55)}
.slide .lb li.first .rk{color:var(--stamp)}
.slide .lb li.first .crown{position:absolute;margin:-9cqw 0 0 -1cqw;font-size:4.6cqw;color:var(--stamp);transform:rotate(-14deg)}
.slide canvas{position:absolute;inset:0;width:100%;height:100%;display:block}
.slide .copy{position:absolute;left:7cqw;right:7cqw;z-index:2;pointer-events:none}
.slide .kick{font-size:3.4cqw;letter-spacing:.2em;text-transform:uppercase;color:var(--stamp);font-weight:700}
.slide .big{font-family:var(--sans);font-weight:800;letter-spacing:-.045em;line-height:.92;font-size:13cqw;margin-top:2.5cqw;overflow-wrap:anywhere}
.slide .mid{font-family:var(--sans);font-weight:800;letter-spacing:-.035em;line-height:1;font-size:8.4cqw;margin-top:2cqw;overflow-wrap:anywhere}
.slide .note{font-size:3.7cqw;line-height:1.45;color:var(--dim);margin-top:4cqw}
.slide .note b{color:var(--paper);font-weight:600}
.slide .card{position:absolute;inset:0;overflow:hidden;background:var(--desk)}
.slide .card:after{content:"";position:absolute;left:0;right:0;top:0;height:17cqw;background:linear-gradient(rgba(22,21,20,.92),rgba(22,21,20,0));z-index:1}
.slide .card iframe{position:absolute;top:max(0px,calc((100% - 177.78cqw) / 2));left:0;border:0;transform-origin:0 0;pointer-events:none}
.slide .tag{position:absolute;left:4.2cqw;bottom:4.2cqw;z-index:3;font-size:3cqw;color:var(--paper);background:rgba(22,21,20,.78);border:1px solid var(--line);padding:1cqw 2.4cqw;border-radius:99px;pointer-events:none}
.slide .rows{position:absolute;left:7cqw;right:7cqw;top:43%;z-index:2;pointer-events:none}
.slide .rows div{display:flex;justify-content:space-between;gap:3cqw;font-size:4.2cqw;height:10.6cqw;align-items:flex-start;color:var(--dim)}
.slide .rows div:first-child{color:var(--paper)}
.slide .rows div span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.slide .rows div b{font-weight:600;flex:none}
.slide .finds{position:absolute;left:7cqw;right:7cqw;top:52%;z-index:2;pointer-events:none}
.slide .finds div{display:grid;grid-template-columns:25cqw 1fr;gap:3cqw;align-items:baseline;padding:2.4cqw 0;border-top:1px solid var(--line);font-size:3.4cqw;color:var(--dim);line-height:1.35}
.slide .finds b{font-family:var(--sans);font-weight:800;font-size:6.4cqw;letter-spacing:-.03em;color:var(--paper);line-height:1;overflow-wrap:anywhere}
.slide .finds div:first-child b{color:var(--stamp)}
.slide .finds b.long{font-size:4.6cqw;letter-spacing:-.02em}
.slide .drumroll{transition:opacity .3s}
.slide.revealed .drumroll{opacity:0}
.slide .reveal{opacity:0;transform:translateY(3cqw) scale(.96);transition:opacity .6s,transform .6s cubic-bezier(.2,.8,.2,1)}
.slide.revealed .reveal{opacity:1;transform:none}
.slide .why{list-style:none;margin-top:3cqw;font-size:3.3cqw;color:var(--dim)}
.slide .why li:before{content:"— ";color:var(--stamp)}
.slide .acts{display:flex;flex-wrap:wrap;gap:2.2cqw;margin-top:4cqw;pointer-events:auto}
.slide .acts .pill{height:9.6cqw;font-size:3.4cqw;padding:0 4cqw}
@media (prefers-reduced-motion:reduce){.slide,.slide.on,.slide .lb li,.slide.on .lb li{transition:none;transform:none}}`;
{ // first in <head>, so each page's own CSS can override it
  const st = document.createElement("style"); st.textContent = CSS; document.head.prepend(st);
}

/* ------------------------------------------------------------------ formatting */
const num = v => (typeof v === "number" && isFinite(v)) ? v : 0;
const big = n => { n = num(n); for (const [d, u] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]]) if (n >= d) { const v = n / d; return (v < 10 ? v.toFixed(2) : v < 100 ? v.toFixed(1) : v.toFixed(0)) + u; } return Math.round(n).toLocaleString("en-US"); };
const commas = n => Math.round(num(n)).toLocaleString("en-US");
const hrs = h => { h = num(h); return h >= 100 ? commas(h) : h >= 10 ? h.toFixed(0) : h.toFixed(1); };
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const WORDS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen", "Twenty"];
const word = n => WORDS[n] || String(n);
function prettyModel(m) { // claude-opus-5-5 -> Opus 5.5, gpt-6.1-sol -> GPT-6.1 Sol (mirrors card.pretty_model)
  m = String(m || "").split("/").pop().replace(/^claude-/, "").replace(/^models\//, "");
  const out = [];
  for (const part of m.replace(/_/g, "-").split("-")) {
    if (/^\d+$/.test(part) && out.length && /\d$/.test(out[out.length - 1])) out[out.length - 1] += "." + part;
    else if (/^\d{8}$/.test(part)) continue;
    else out.push(["gpt", "glm"].includes(part) ? part.toUpperCase() : part.charAt(0).toUpperCase() + part.slice(1));
  }
  return out.join(" ").replace("GPT ", "GPT-");
}

/* ------------------------------------------------------------------ the numbers every page talks about */
function facts(S) {
  S = S || {};
  const label = S.label || (S.year ? String(S.year) : "all time");
  return {
    label, yearWord: S.year ? String(S.year) : (label === "all time" ? "" : label),
    hours: num(S.active_hours), sessions: num(S.sessions), tokens: num((S.tokens || {}).total),
    agents: (S.agents || []).filter(a => num(a.hours) > 0 || num(a.sessions) > 0).sort((a, b) => num(b.hours) - num(a.hours)),
    models: (S.models || []).filter(m => m && m[0]),
    roasts: (S.roasts || []).filter(r => r && r.length >= 4),
    notes: (S.notes || []).filter(r => r && r.length >= 4), // findings kept off the review card, for the notes page
    noCount: num((S.meme || {}).total), rightCount: num((S.agent_tics || {}).absolutely_right),
    streak: num(S.longest_streak_days),
    arch: S.archetype && S.archetype.name ? S.archetype : null,
    titles: (S.titles || []).filter(t => t && t[0]).map(t => String(t[0]).toLowerCase()),
  };
}

/* ------------------------------------------------------------------ card list + human titles (FILES.cards, FILES.meta from the CLI) */
function cards(F) {
  F = F || {};
  const list = (Array.isArray(F.cards) && F.cards.length ? F.cards : ["receipt", "timecard", "models", "review"]).map(String);
  const meta = F.meta || {};
  return {
    list, has: new Set(list),
    title: n => (meta[n] && meta[n][0]) || n.charAt(0).toUpperCase() + n.slice(1),
    caption: n => (meta[n] && meta[n][1]) || "another form, about you",
  };
}

/* ------------------------------------------------------------------ agent marks: FILES.logos[id] is an SVG string the CLI
   generated (trusted); anything missing gets a lettered circle */
function agentMark(a, F) {
  const logos = (F && F.logos) || {}, id = a && a.id, svg = id && typeof logos[id] === "string" ? logos[id] : "";
  if (/^\s*<svg[\s>]/i.test(svg)) return `<i class="mark" aria-hidden="true">${svg}</i>`;
  return `<i class="mark fb" aria-hidden="true">${esc(String((a && a.name) || "?").trim().charAt(0).toUpperCase())}</i>`;
}

/* ------------------------------------------------------------------ scaled card iframes */
function fitFrame(box) {
  const f = box.querySelector("iframe");
  if (f) f.style.transform = `scale(${box.clientWidth / (+f.dataset.w || 1080)})`;
}
const ro = "ResizeObserver" in window ? new ResizeObserver(es => es.forEach(e => fitFrame(e.target))) : null;
function mountFrame(box, src, title, w, h) {
  let f = box.querySelector("iframe");
  if (!f) {
    f = document.createElement("iframe");
    f.loading = "lazy"; f.tabIndex = -1; f.setAttribute("scrolling", "no");
    box.appendChild(f);
    ro ? ro.observe(box) : addEventListener("resize", () => fitFrame(box));
  }
  f.title = title; f.dataset.w = w;
  f.width = w; f.height = h; f.style.width = w + "px"; f.style.height = h + "px";
  if (f.getAttribute("src") !== src) f.src = src;
  fitFrame(box);
}

/* ------------------------------------------------------------------ halftone: paint a mask at one pixel per dot
   (white = paper, pure red = stamp red), get a field of dots back */
function halftone(canvas, draw, cellFrac = 1 / 46) {
  const ctx = canvas.getContext("2d"), off = document.createElement("canvas"), o = off.getContext("2d", { willReadFrequently: true });
  let W = 0, H = 0, dpr = 1, cell = 8, cols = 0, rows = 0;
  function size() {
    const r = canvas.getBoundingClientRect();
    if (!r.width) return false;
    W = r.width; H = r.height; dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    cell = Math.max(4.5, W * cellFrac); cols = Math.ceil(W / cell); rows = Math.ceil(H / cell);
    off.width = cols; off.height = rows;
    return true;
  }
  function render(t, p = 1) {
    if (!cols && !size()) return;
    o.setTransform(1, 0, 0, 1, 0, 0); o.globalCompositeOperation = "source-over";
    o.fillStyle = "#000"; o.fillRect(0, 0, cols, rows);
    draw(o, cols, rows, t, p);
    const d = o.getImageData(0, 0, cols, rows).data;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    const paper = new Path2D(), stamp = new Path2D(), half = cell / 2, maxR = cell * .45;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const k = (y * cols + x) * 4, r = d[k], gg = d[k + 1], v = Math.max(r, gg) / 255;
      if (v < .06) continue;
      const grow = Math.min(1, Math.max(0, p * 2.2 - (x / cols) * .7 - (y / rows) * .5));
      const rad = Math.pow(v, .7) * maxR * grow * (.9 + .1 * Math.sin(t * 2.4 + x * .55 + y * .35));
      if (rad < .35) continue;
      const P = r - gg > 90 ? stamp : paper, cx = x * cell + half, cy = y * cell + half;
      P.moveTo(cx + rad, cy); P.arc(cx, cy, rad, 0, 6.2832);
    }
    ctx.fillStyle = `rgb(${PAPER})`; ctx.fill(paper);
    ctx.fillStyle = `rgb(${RED})`; ctx.fill(stamp);
  }
  return { render, size };
}
const G = (v, a = 1) => `rgba(${v * 255 | 0},${v * 255 | 0},${v * 255 | 0},${a})`;
const R = v => `rgba(${255 * v | 0},0,0,1)`;
function softDot(o, x, y, r, v) {
  const gr = o.createRadialGradient(x, y, 0, x, y, r);
  gr.addColorStop(0, G(v)); gr.addColorStop(1, G(v, 0));
  o.fillStyle = gr; o.fillRect(x - r, y - r, r * 2, r * 2);
}
function bigText(o, txt, cx, cy, maxW, maxH, color, weight = 800) {
  let fs = maxH;
  o.font = `${weight} ${fs}px "Helvetica Neue",Arial,sans-serif`;
  const w = o.measureText(txt).width;
  if (w > maxW) { fs *= maxW / w; o.font = `${weight} ${fs}px "Helvetica Neue",Arial,sans-serif`; }
  o.textAlign = "center"; o.textBaseline = "middle"; o.fillStyle = color; o.fillText(txt, cx, cy);
}

/* ------------------------------------------------------------------ dot art for the in-between pages (c = columns, r = rows) */
function masks(f) {
  return {
    intro(o, c, r, t) { // drifting halftone clouds over a tiny office
      o.globalCompositeOperation = "lighter";
      [[.25, .18, .2, .75], [.75, .3, .16, .6], [.4, .42, .12, .45], [.85, .1, .1, .4]].forEach(([x, y, s, v], i) => {
        const dx = ((x + t * .02 * (1 + i * .3)) % 1.4) - .2;
        for (const [ox, oy, rr] of [[0, 0, 1], [.7, -.25, .8], [1.3, .1, .65], [-.6, .2, .6]]) softDot(o, (dx + ox * s * .6) * c, (y + oy * s * .5) * r, rr * s * c, v);
      });
      o.globalCompositeOperation = "source-over";
      const n = Math.min(3, Math.max(1, f.agents.length));
      for (let k = 0; k < n; k++) {
        const x = c * (n === 1 ? .5 : n === 2 ? .33 + k * .34 : .2 + k * .3), y = r * .47, b = Math.sin(t * 7 + k) * .25;
        o.fillStyle = G(.75); o.fillRect(x - c * .12, y, c * .24, Math.max(1, r * .008));
        o.fillStyle = G(.5); o.fillRect(x - c * .07, y - r * .07, c * .14, r * .055);
        o.fillStyle = "#000"; o.fillRect(x - c * .06, y - r * .065, c * .12, r * .045);
        o.fillStyle = G(.95); o.beginPath(); o.arc(x, y + r * .012 + b, c * .03, 0, 7); o.fill();
        o.fillStyle = G(.45); o.fillRect(x - c * .045, y + r * .03 + b, c * .09, r * .05);
      }
    },
    hours(o, c, r, t, p) { // the number of hours, counting up in dots
      o.globalCompositeOperation = "lighter"; softDot(o, c * .5, r * .42, c * .6, .14); o.globalCompositeOperation = "source-over";
      bigText(o, Math.round(f.hours * Math.min(1, p * 1.25)).toLocaleString("en-US"), c * .5, r * .43, c * .92, r * .25, G(1));
    },
    drum(o, c, r, t) { // a snare drum, sticks going
      const x = c * .5, y = r * .34, w = c * .5, hh = r * .1, hit = Math.sin(t * 22);
      o.globalCompositeOperation = "lighter"; softDot(o, x, y, c * .55, .1 + .06 * Math.max(0, hit)); o.globalCompositeOperation = "source-over";
      o.fillStyle = G(.42); o.fillRect(x - w / 2, y, w, hh);
      for (let k = 0; k < 7; k++) { o.fillStyle = G(.75); o.fillRect(x - w / 2 + k * w / 6 - .5, y, 1, hh); }
      o.fillStyle = G(.9); o.beginPath(); o.ellipse(x, y, w / 2, hh * .32, 0, 0, 7); o.fill();
      o.fillStyle = R(1); o.fillRect(x - w / 2, y + hh * .82, w, hh * .18);
      [[-1, hit], [1, -hit]].forEach(([side, h]) => {
        o.save(); o.translate(x + side * w * .55, y - hh * 1.4); o.rotate(side * (.9 - .35 * h));
        o.fillStyle = G(.85); o.fillRect(-.6, 0, 1.2, w * .55); o.restore();
      });
    },
    board(o, c, r, t) { // a break-room cork board with pinned notes
      o.globalCompositeOperation = "lighter"; softDot(o, c * .5, r * .2, c * .6, .1); o.globalCompositeOperation = "source-over";
      o.fillStyle = G(.22); o.fillRect(c * .14, r * .09, c * .72, r * .2);
      for (let k = 0; k < 5; k++) {
        const x = c * (.2 + k * .13), y = r * (.13 + (k % 2) * .05), sway = Math.sin(t * 1.4 + k) * .04;
        o.save(); o.translate(x, y); o.rotate(sway + (k % 2 ? .06 : -.05));
        o.fillStyle = G(.85); o.fillRect(0, 0, c * .09, c * .11);
        o.fillStyle = k === 0 ? R(1) : G(.5); o.beginPath(); o.arc(c * .045, c * .012, Math.max(.8, c * .012), 0, 7); o.fill();
        o.restore();
      }
    },
    clock(o, c, r, t, p) { // one bar per agent, filling up row by row
      const list = f.agents.slice(0, 5), mx = num(list[0] && list[0].hours) || 1, top0 = r * .43 + c * .062, rowH = c * .106;
      list.forEach((a, i) => {
        const fill = Math.min(1, Math.max(0, p * 2.4 - i * .25));
        o.fillStyle = i === 0 ? R(1) : G(.85 - i * .12);
        o.fillRect(c * .07, top0 + i * rowH, (c * .86) * Math.max(.035, num(a.hours) / mx) * fill, c * .035);
      });
    },
    model(o, c, r, t) { // a trophy
      const x = c * .5, y = r * .33, s = c * .3, bob = Math.sin(t * 1.6) * r * .006;
      o.globalCompositeOperation = "lighter"; softDot(o, x, y, c * .5, .12); o.globalCompositeOperation = "source-over";
      o.fillStyle = G(.95);
      o.beginPath(); o.moveTo(x - s * .55, y - s * .6 + bob); o.lineTo(x + s * .55, y - s * .6 + bob);
      o.quadraticCurveTo(x + s * .5, y + s * .2 + bob, x, y + s * .3 + bob); o.quadraticCurveTo(x - s * .5, y + s * .2 + bob, x - s * .55, y - s * .6 + bob); o.fill();
      o.strokeStyle = G(.7); o.lineWidth = s * .07;
      o.beginPath(); o.arc(x - s * .55, y - s * .3 + bob, s * .2, Math.PI * .5, Math.PI * 1.5); o.stroke();
      o.beginPath(); o.arc(x + s * .55, y - s * .3 + bob, s * .2, -Math.PI * .5, Math.PI * .5); o.stroke();
      o.fillStyle = G(.6); o.fillRect(x - s * .07, y + s * .28 + bob, s * .14, s * .3);
      o.fillStyle = G(.8); o.fillRect(x - s * .35, y + s * .58 + bob, s * .7, s * .14);
      o.fillStyle = R(1); o.font = `800 ${s * .42}px "Helvetica Neue",Arial,sans-serif`; o.textAlign = "center"; o.textBaseline = "middle"; o.fillText("1", x, y - s * .2 + bob);
    },
    notes(o, c, r, t, p) { // a memo, then the stamp lands on it
      const x = c * .5, y = r * .19, w = c * .46, h = r * .16;
      o.save(); o.translate(x, y); o.rotate(-.08 + Math.sin(t * .8) * .01);
      o.fillStyle = G(.82); o.fillRect(-w / 2, -h / 2, w, h);
      o.fillStyle = "#000";
      for (let k = 0; k < 5; k++) o.fillRect(-w * .38, -h * .32 + k * h * .14, w * (k % 3 === 2 ? .5 : .76), Math.max(1, h * .035));
      if (p > .35) {
        o.translate(w * .2, h * .3); o.rotate(-.32);
        o.fillStyle = "#000"; o.fillRect(-w * .27, -h * .16, w * .54, h * .32);
        o.strokeStyle = R(1); o.lineWidth = Math.max(1.4, w * .05); o.strokeRect(-w * .24, -h * .13, w * .48, h * .26);
        o.fillStyle = R(1); o.fillRect(-w * .15, -h * .025, w * .3, h * .05);
      }
      o.restore();
    },
    share(o, c, r, t) { // receipts raining down
      for (let k = 0; k < 9; k++) {
        const sp = .05 + (k % 4) * .018, x = c * ((k * .137 + .07) % 1), y = r * (((t * sp + k * .23) % .58) - .14);
        o.save(); o.translate(x, y); o.rotate(Math.sin(t * .9 + k) * .4);
        o.fillStyle = G(.55 + (k % 3) * .15); o.fillRect(-c * .045, -c * .07, c * .09, c * .14);
        if (k % 3 === 0) { o.fillStyle = R(1); o.fillRect(-c * .03, -c * .02, c * .06, c * .03); }
        o.restore();
      }
    },
  };
}

/* ------------------------------------------------------------------ the story: every page, in order; pages whose data is missing drop out */
function buildStory(S, F, opts = {}) {
  const f = facts(S), C = cards(F);
  const top = f.agents[0];
  const hoursNote = f.hours >= 48 ? `That's <b>${Math.floor(f.hours / 24)} full days</b>. Your agents didn't bill you for overtime. Yet.`
    : f.hours >= 1 ? `That's <b>${commas(f.hours * 60)} minutes</b>. A light year. Suspiciously light.` : `Under an hour. Are you even here?`;
  const m0 = f.models[0], m1 = f.models[1];
  const runnerUp = m1 ? ` Runner-up ${esc(prettyModel(m1[0]))} had ${big(m1[1])}.${num(m1[1]) < num(m0[1]) / 3 ? " It was never close." : ""}` : " It had no competition. Literally.";
  const whoHead = !top ? "Nobody clocked in." : f.agents.length === 1 ? `${esc(top.name)} works alone.` : `${esc(top.name)} basically lives here.`;
  const finds = (f.notes.length ? f.notes : f.roasts).slice(0, 3).map(r => `<div><b${String(r[2]).length > 6 ? ' class="long"' : ""}>${esc(r[2])}</b><span>${esc(r[3])}</span></div>`).join("")
    || `<div><b>0</b><span>findings. Your logs are suspiciously clean.</span></div>`;
  const notesSub = f.noCount && !f.roasts.length ? `You told them <b>“no” ${commas(f.noCount)} times</b>.${f.rightCount ? ` They said <b>“You're absolutely right”</b> ${commas(f.rightCount)} times.` : ""}` : "";
  const ranked = f.agents.slice(0, 6), n = ranked.length;
  const board = ranked.map((a, i) => `<li class="${i ? "" : "first"}" style="--d:${n - 1 - i}"><span class="rk">${i ? i + 1 : `<span class="crown" aria-hidden="true">♛</span>1`}</span>${agentMark(a, F)}<span class="nm">${esc(a.name)}<small>${num(a.tokens) ? `${big(a.tokens)} tokens` : `${commas(a.sessions)} sessions`}</small></span><span class="hr">${hrs(a.hours)}<small>h</small></span></li>`).join("");
  const why = f.arch ? (f.arch.reasons || []).slice(0, 2).map(r => `<li>${esc(r)}</li>`).join("") : "";
  const card = (name, tag, dur = 6, ok = true) => ({ id: name, dur, card: name, title: C.title(name), tag, skip: !ok || !C.has.has(name) });
  const pages = [
    { id: "intro", dur: 4.5, dots: "intro", title: "Intro", html: `<div class="copy" style="bottom:12cqw"><div class="kick">codewrapped · ${esc(f.label)}</div><div class="big">Your ${f.yearWord ? esc(f.yearWord) : "time"} with your coding agents.</div><div class="note">${f.agents.length} agent${f.agents.length === 1 ? "" : "s"}, ${commas(f.sessions)} sessions, one of you. We kept the receipts.</div></div>` },
    { id: "hours", dur: 5, dots: "hours", title: "Hours", html: `<div class="copy" style="top:19cqw"><div class="kick">You spent</div></div><div class="copy" style="bottom:12cqw"><div class="mid">hours with your agents.</div><div class="note">${hoursNote}</div></div>` },
    card("receipt", "the receipt", 6.5),
    { id: "personality", dur: 6.5, dots: "drum", title: "Your personality", skip: !f.arch, html: f.arch ? `<div class="copy drumroll" style="bottom:30cqw"><div class="mid">Your developer personality is…</div></div><div class="copy" style="bottom:10cqw"><div class="kick reveal">Your developer personality is</div><div class="big reveal" style="font-size:11cqw">${esc(f.arch.name)}</div><div class="note reveal">${esc(f.arch.tagline || "")}</div>${why ? `<ul class="why reveal">${why}</ul>` : ""}${f.titles.length ? `<div class="kick reveal" style="margin-top:4cqw">Certified ${f.titles.slice(0, 3).map(esc).join(" · ")}</div>` : ""}</div>` : "" },
    card("badge", "hello, my name is"),
    { id: "who", dur: 5.5, dots: "clock", title: "Who clocked in", skip: !f.agents.length, html: `<div class="copy" style="top:19cqw"><div class="kick">Who clocked in</div><div class="mid">${whoHead}</div></div><div class="rows">${f.agents.slice(0, 5).map(a => `<div><span>${agentMark(a, F)}${esc(a.name)}</span><b>${hrs(a.hours)} h</b></div>`).join("")}</div>` },
    { id: "leaderboard", dur: 6.5, title: "The leaderboard", skip: f.agents.length < 2, html: `<div class="copy" style="top:19cqw"><div class="kick">The leaderboard</div><div class="mid">Employee of the month: ${top ? esc(top.name) : ""}.</div></div><ol class="lb">${board}</ol>` },
    card("leaderboard", "employee rankings"),
    card("timecard", "the time card"),
    card("schedule", "the shift schedule", 6, Array.isArray((S || {}).week_hours)),
    { id: "model", dur: 5, dots: "model", title: "Model of the year", skip: !m0, html: m0 ? `<div class="copy" style="bottom:12cqw"><div class="kick">Model of the year</div><div class="big">${esc(prettyModel(m0[0]))}</div><div class="note"><b>${big(m0[1])} responses.</b>${runnerUp}</div></div>` : "" },
    card("certificate", "employee of the year"),
    card("models", "models, on the clock", 6, !!m0),
    { id: "notes", dur: 7, dots: "notes", title: "They have notes", html: `<div class="copy" style="top:35%"><div class="kick">One more thing</div><div class="mid">Your agents have notes.</div></div><div class="finds">${finds}</div>${notesSub ? `<div class="copy" style="bottom:6cqw"><div class="note">${notesSub}</div></div>` : ""}` },
    card("bingo", "buzzword bingo"),
    card("citation", "you've been cited"),
    card("invoice", "the bill"),
    card("incident", "the incident report"),
    card("casefiles", "the case files"),
    card("complaint", "the agents filed a complaint"),
    card("review", "the performance review", 7),
  ];
  if (opts.share) pages.push({ id: "share", dur: 0, title: "Share", html: opts.share });
  return pages.filter(p => !p.skip);
}

/* ------------------------------------------------------------------ the player
   screen: a .screen holding .bars, any size (type scales with the screen's width); pages from buildStory().
   o.playable plays only the first N pages, then o.teaser (a ready-made .slide element) closes the story
   and the rest show as locked bars. o.onChange(index, slide) fires on every page; o.active() can veto
   the arrow keys (say, while an overlay is open). Returns {go, slides, current, pause(on)}. */
function mountPlayer(screen, pages, o = {}) {
  const f = o.facts || facts(o.stats), M = masks(f);
  const bars = screen.querySelector(".bars");
  const play = pages.slice(0, o.playable || pages.length);
  const slides = play.map((d, i) => {
    const s = document.createElement("div");
    s.className = "slide"; s.dataset.dur = d.dur; s.dataset.id = d.id;
    if (d.card) s.dataset.card = d.card;
    s.setAttribute("role", "group"); s.setAttribute("aria-label", `Page ${i + 1} of ${pages.length}: ${d.title}`);
    if (d.dots) s.appendChild(document.createElement("canvas"));
    if (d.card) {
      const box = s.appendChild(document.createElement("div")); box.className = "card";
      mountFrame(box, `cards/${d.card}-story.html`, `${d.title}, story size`, 1080, 1920);
      s.insertAdjacentHTML("beforeend", `<div class="tag">${String(i + 1).padStart(2, "0")} · ${esc(d.tag)}</div>`);
    }
    if (d.html) s.insertAdjacentHTML("beforeend", d.html);
    if (d.dots) s._dots = halftone(s.querySelector("canvas"), M[d.dots]);
    screen.appendChild(s);
    bars.appendChild(document.createElement("span")).appendChild(document.createElement("i"));
    return s;
  });
  if (o.teaser) {
    screen.appendChild(o.teaser); slides.push(o.teaser);
    o.teaser.querySelectorAll(".card[data-src]").forEach(b => mountFrame(b, b.dataset.src, b.dataset.title, 1080, 1920));
    for (let k = play.length; k < pages.length; k++) bars.appendChild(document.createElement("span")).className = "locked";
  }
  const fills = [...bars.querySelectorAll("i")], last = slides.length - 1, REVEAL_AT = 1800;
  const want = params.get("slide"), frozen = params.has("slide"), speed = Math.max(.1, +params.get("speed") || 1);
  let cur = 0, elapsed = 0, held = false, hovered = false, inView = false, paused = false, lastTs = 0, downAt = 0, holdTimer = 0, ext = false;

  const dur = i => (+slides[i].dataset.dur || 0) * 1000;
  function go(i, t0 = 0) {
    cur = Math.max(0, Math.min(last, i)); elapsed = t0; // no wrap-around: the last page stays put
    slides.forEach((s, k) => { s.classList.toggle("on", k === cur); s.setAttribute("aria-hidden", k === cur ? "false" : "true"); s.classList.remove("revealed"); });
    fills.forEach((x, k) => x.style.width = k < cur ? "100%" : "0%");
    const s = slides[cur];
    if (reduce || t0 > REVEAL_AT) s.classList.add("revealed");
    screen.classList.toggle("at-teaser", s === o.teaser);
    if (s._dots) { s._dots.size(); s._dots.render(t0 / 1000, (reduce || frozen) ? 1 : 0); }
    if (o.onChange) o.onChange(cur, s);
  }
  function setPaused() {
    paused = held || hovered || ext || frozen || !inView;
    screen.classList.toggle("is-paused", (held || hovered || ext) && !frozen);
    screen.dataset.state = paused ? (inView ? "paused" : "offscreen") : "playing"; // test hook
  }
  function step(ts) {
    const dt = lastTs ? Math.min(100, ts - lastTs) : 16; lastTs = ts;
    const s = slides[cur], D = dur(cur);
    if (inView) {
      if (!paused && !reduce) elapsed += dt * speed;
      if (fills[cur]) fills[cur].style.width = (D ? Math.min(1, elapsed / D) * 100 : 100) + "%";
      if (elapsed > REVEAL_AT) s.classList.add("revealed");
      if (s._dots && !reduce) s._dots.render(ts / 1000, frozen ? 1 : Math.min(1, elapsed / 900));
      if (D && elapsed >= D && !reduce) go(cur + 1);
    }
  }
  const tick = ts => { step(ts); requestAnimationFrame(tick); };
  // under ?speed= also step on a timer: headless browsers hardly paint frames
  if (params.has("speed")) setInterval(() => step(performance.now()), 40);
  screen.addEventListener("click", ev => {
    if (ev.target.closest("button,a,code")) return;
    if (held && performance.now() - downAt > 250) return; // that was a hold, not a tap
    const r = screen.getBoundingClientRect();
    (ev.clientX - r.left) < r.width * .33 ? go(cur - 1) : go(cur + 1);
  });
  screen.addEventListener("pointerdown", ev => {
    if (ev.target.closest("button,a,code")) return;
    if (ext) { ext = false; setPaused(); } // any touch picks the story back up
    downAt = performance.now(); holdTimer = setTimeout(() => { held = true; setPaused(); }, 220);
  });
  const release = () => { clearTimeout(holdTimer); setTimeout(() => { held = false; setPaused(); }, 0); };
  ["pointerup", "pointercancel", "pointerleave"].forEach(e => screen.addEventListener(e, release));
  if (matchMedia("(hover: hover)").matches) {
    screen.addEventListener("mouseenter", () => { hovered = true; setPaused(); });
    screen.addEventListener("mouseleave", () => { hovered = false; setPaused(); });
  }
  addEventListener("keydown", ev => {
    if (!inView || ev.metaKey || ev.ctrlKey || ev.altKey || (o.active && !o.active())) return;
    if (ev.key === "ArrowRight") { go(cur + 1); ev.preventDefault(); }
    else if (ev.key === "ArrowLeft") { go(cur - 1); ev.preventDefault(); }
    else if (ev.key === " " && document.activeElement === screen) { held = !held; setPaused(); ev.preventDefault(); }
  });
  screen.querySelectorAll("[data-replay]").forEach(b => b.addEventListener("click", ev => { ev.stopPropagation(); go(0); }));
  if ("IntersectionObserver" in window) new IntersectionObserver(e => { inView = e[0].isIntersecting; setPaused(); }, { threshold: .35 }).observe(screen);
  else inView = true;
  addEventListener("resize", () => { const s = slides[cur]; if (s._dots) { s._dots.size(); s._dots.render(performance.now() / 1000, 1); } });
  const start = want === "last" || want === "teaser" ? last : Math.min(last, Math.max(0, (+want || 1) - 1));
  go(start, frozen ? 2600 : 0); setPaused();
  requestAnimationFrame(tick);
  return {
    go, slides, get current() { return cur; },
    pause(on = true) { ext = on; setPaused(); }, // e.g. while a share window or the gallery is open
  };
}

/* ------------------------------------------------------------------ the desk scene: built around the phone, which stands on a
   halftone desk edge under a lamp glow, with a mug on the left and a receipt printer on the right.
   o.avoid: selector for text blocks on the right that the printer's paper must stay under. */
function desk(C, phoneEl, o = {}) {
  const host = C.parentElement, ctx = C.getContext("2d");
  const off = document.createElement("canvas"), x2 = off.getContext("2d", { willReadFrequently: true });
  let W = 0, H = 0, dpr = 1, cell = 8, cols = 0, rows = 0, P = null, visible = true;
  function resize() {
    const r = C.getBoundingClientRect();
    W = r.width; H = r.height; dpr = Math.min(window.devicePixelRatio || 1, 2);
    C.width = Math.round(W * dpr); C.height = Math.round(H * dpr);
    cell = W < 700 ? 7 : 8;
    cols = Math.ceil(W / cell); rows = Math.ceil(H / cell);
    off.width = cols; off.height = rows;
    const p = phoneEl.getBoundingClientRect();
    P = { x: (p.left - r.left) / cell, y: (p.top - r.top) / cell, w: p.width / cell, h: p.height / cell };
    P.cx = P.x + P.w / 2; P.bottom = P.y + P.h;
    P.ceilR = 0; // the lowest text block above the right-hand desk
    if (o.avoid) document.querySelectorAll(o.avoid).forEach(el => {
      const b = el.getBoundingClientRect();
      if (getComputedStyle(el).position === "absolute" && b.height && b.left - r.left > p.right - r.left) P.ceilR = Math.max(P.ceilR, (b.bottom - r.top) / cell);
    });
  }
  const g = (v, a = 1) => `rgba(${v * 255 | 0},${v * 255 | 0},${v * 255 | 0},${a})`;
  const red = (v = 1) => `rgba(${255 * v | 0},0,0,1)`;
  const rect = (x, y, w, h, c) => { x2.fillStyle = c; x2.fillRect(x, y, w, h); };
  const circ = (x, y, r, c) => { x2.fillStyle = c; x2.beginPath(); x2.arc(x, y, r, 0, 7); x2.fill(); };
  const rrect = (x, y, w, h, r, c) => { x2.fillStyle = c; x2.beginPath(); x2.roundRect ? x2.roundRect(x, y, w, h, r) : x2.rect(x, y, w, h); x2.fill(); };
  const vgrad = (x, y, w, h, a, b) => { const gr = x2.createLinearGradient(0, y, 0, y + h); gr.addColorStop(0, g(a)); gr.addColorStop(1, g(b)); x2.fillStyle = gr; x2.fillRect(x, y, w, h); };
  const oval = (cx, cy, rx, ry, stops) => { // elliptical radial gradient
    x2.save(); x2.translate(cx, cy); x2.scale(rx, ry);
    const gr = x2.createRadialGradient(0, 0, 0, 0, 0, 1);
    stops.forEach(([k, c]) => gr.addColorStop(k, c));
    x2.fillStyle = gr; x2.fillRect(-1, -1, 2, 2); x2.restore();
  };
  const shadow = [[0, "rgba(0,0,0,1)"], [1, "rgba(0,0,0,0)"]];

  function scene(t) {
    x2.setTransform(1, 0, 0, 1, 0, 0); x2.globalCompositeOperation = "source-over";
    x2.fillStyle = "#000"; x2.fillRect(0, 0, cols, rows);
    if (!P) return;
    const dy = P.bottom + 3.2, depth = Math.max(5, P.h * .075);
    const flick = .97 + .03 * Math.sin(t * 1.3) - (Math.sin(t * 5.3) > .993 ? .1 : 0);
    // lamp glow behind the phone, the desk top, its bright front edge and the face falling away
    x2.globalCompositeOperation = "lighter";
    oval(P.cx, P.y + P.h * .5, P.w * .98, P.h * .62, [[0, g(.2 * flick)], [.6, g(.07 * flick)], [1, g(0)]]);
    x2.globalCompositeOperation = "source-over";
    vgrad(0, dy - depth, cols, depth, .03, .2);
    x2.globalCompositeOperation = "lighter";
    oval(P.cx, dy - depth * .4, P.w * 1.7, depth * 1.6, [[0, g(.32 * flick)], [1, g(0)]]);
    x2.globalCompositeOperation = "source-over";
    rect(0, dy, cols, .9, g(.78));
    vgrad(0, dy + .9, cols, 7, .16, 0);
    // contact shadow, then the stand
    oval(P.cx, dy - .6, P.w * .62, depth * .42, [[0, "rgba(0,0,0,1)"], [.7, "rgba(0,0,0,.85)"], [1, "rgba(0,0,0,0)"]]);
    rect(P.cx - P.w * .2, P.bottom - .5, P.w * .4, dy - P.bottom - .4, g(.3));
    rrect(P.cx - P.w * .34, dy - 1.5, P.w * .68, 1.5, .6, g(.62));
    rect(P.cx - P.w * .3, P.bottom - .2, P.w * .6, .8, g(.8));

    if (W >= 700 && P.x > P.w * .9) { // mug, left
      const w = P.w * .24, h = w * 1.02, mx = P.x - Math.max(7, P.w * .26) - w / 2;
      oval(mx, dy - .4, w * .9, 1.3, shadow);
      rrect(mx - w / 2, dy - h, w, h, 1.4, g(.5));
      rect(mx - w / 2, dy - h, w, .9, g(.95));
      rect(mx - w / 2 + 1.2, dy - h * .58, w - 2.4, .9, red());
      x2.strokeStyle = g(.62); x2.lineWidth = 1.7; x2.beginPath(); x2.arc(mx + w / 2, dy - h * .52, w * .24, -1.35, 1.35); x2.stroke();
      for (let k = 0; k < 3; k++) for (let s = 0; s < 6; s++) { // three wisps of steam
        const ph = (t * .28 + k / 3 + s * .03) % 1;
        const x = mx + (k - 1) * w * .24 + Math.sin(t * 1.5 + k * 2.1 + ph * 6) * w * .2;
        circ(x, dy - h - 1.2 - ph * h * 2.2, .5 + ph * 1.1, g(.55 * (1 - ph) * (ph < .1 ? ph / .1 : 1)));
      }
    }
    if (W >= 700 && cols - (P.x + P.w) > P.w * .9) { // receipt printer, right
      const bw = P.w * .52, bh = bw * .34, px = P.x + P.w + Math.max(8, P.w * .26) + bw / 2, top = dy - bh;
      oval(px, dy - .4, bw * .62, 1.4, shadow);
      rrect(px - bw / 2, top, bw, bh, 1.6, g(.34));
      rect(px - bw / 2, top, bw, 1, g(.8));
      rect(px - bw * .42, top + bh * .62, bw * .22, .7, g(.6));
      circ(px + bw * .34, top + bh * .62, .7, red());
      // paper: feeds out slowly, curls back at the top, gets torn off
      const cyc = (t / 12) % 1, feed = Math.min(1, cyc / .88);
      const room = P.ceilR ? Math.max(0, top - P.ceilR - 4) : 1e9;
      const sw = bw * .42, x0 = px - sw / 2, len = Math.min(room, 1.5 + feed * bh * 2.2), y1 = top - len;
      rect(x0, y1, sw, len + .3, g(.88));
      const cr = Math.min(3.2, .6 + len * .35);
      x2.fillStyle = g(.95); x2.beginPath(); x2.ellipse(px, y1, sw / 2, cr, 0, Math.PI, 0); x2.fill();
      x2.fillStyle = g(.55); x2.beginPath(); x2.ellipse(px, y1, sw / 2, Math.max(.3, cr * .45), 0, 0, Math.PI); x2.fill();
      for (let k = 0; k < 7; k++) { // printed lines scrolling up with the feed
        const ly = Math.round(top - 2 - k * 2 - (feed * bh * 2.2) % 2);
        if (ly > y1 + 2) rect(Math.round(x0 + 1), ly, Math.round((sw - 2) * (k % 3 === 1 ? .55 : .85)), 1, "#000");
      }
      if (len > 7) { x2.strokeStyle = red(); x2.lineWidth = .8; x2.strokeRect(x0 + sw * .46, y1 + 2.4, sw * .4, 2); }
    }
    // vignette: everything fades to near-black away from the phone
    x2.globalCompositeOperation = "multiply";
    oval(P.cx, dy - P.h * .35, Math.max(P.w * 2.9, cols * .42), P.h * 1.05, [[0, "#fff"], [.55, "#fff"], [1, "#000"]]);
    x2.globalCompositeOperation = "source-over";
  }
  function frame(t) {
    scene(t);
    const px = x2.getImageData(0, 0, cols, rows).data;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    const paper = new Path2D(), stamp = new Path2D(), half = cell / 2, maxR = cell * .43;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const k = (y * cols + x) * 4, r = px[k], gg = px[k + 1], v = Math.max(r, gg) / 255;
      if (v < .05) continue;
      const rad = Math.pow(v, .72) * maxR, cx = x * cell + half, cy = y * cell + half;
      const Pth = r - gg > 60 ? stamp : paper;
      Pth.moveTo(cx + rad, cy); Pth.arc(cx, cy, rad, 0, 6.2832);
    }
    ctx.fillStyle = `rgb(${PAPER})`; ctx.fill(paper);
    ctx.fillStyle = `rgb(${RED})`; ctx.fill(stamp);
  }
  let last = 0; const t0 = performance.now();
  const now = () => (performance.now() - t0) / 1000 + 4;
  resize();
  "ResizeObserver" in window ? new ResizeObserver(() => { resize(); frame(now()); }).observe(host) : addEventListener("resize", resize);
  if ("IntersectionObserver" in window) new IntersectionObserver(e => visible = e[0].isIntersecting).observe(C);
  if (reduce) frame(6);
  else requestAnimationFrame(function loop(ts) { if (visible && ts - last > 33) { last = ts; frame(now()); } requestAnimationFrame(loop); });
}

window.CW = { facts, cards, buildStory, mountPlayer, desk, mountFrame, halftone, prettyModel, agentMark, fmt: { num, big, commas, hrs, esc, word }, reduce, params };
})();
