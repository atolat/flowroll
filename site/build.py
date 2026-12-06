#!/usr/bin/env python3
"""Build the static site: ranked list from ranked.json + labels + YouTube metadata.

Inputs (all local, no network):
  ranked.json       — community-scored videos from r/bjj
  videos_meta.json  — title/channel/dead, resolved by pipeline/oembed_all.py
  labels.jsonl      — taxonomy labels (kind, positions, techniques), pipeline/label_taxonomy.py

The site separates content by "kind": the main list is technique/position/drill
content only (this is what keeps influencer vlogs and match compilations out of
the ranked list); matches, news and community content live in their own
sections below. Output: dist/index.html (single file, data embedded, no backend).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from pipeline import graph as graph_mod
DATA = os.environ.get("FLOWROLL_DATA", os.path.join(ROOT, "data"))
DIST = os.path.join(ROOT, "dist")
IN = os.path.join(DATA, "ranked.json")
META = os.path.join(DATA, "videos_meta.json")
LABELS = os.path.join(DATA, "labels.jsonl")
TOP_N = int(os.environ.get("FLOWROLL_TOP_N", "9999"))  # all labeled videos; build is offline

MAIN_KINDS = {"technique", "position", "drill"}
SECTIONS = [
    ("mat", "Techniques & positions", MAIN_KINDS),
    ("match", "Matches & highlights", {"match"}),
    ("news", "News & interviews", {"news"}),
    ("community", "Community, gear & other", {"community", "gear", "other"}),
]


def load_labels():
    """Read labels.jsonl, one JSON object per line.

    The labeler rewrites/appends this file while the build may run, so a
    possibly truncated or partial last line is skipped rather than fatal:
    every complete line is valid input.
    """
    labels = {}
    if not os.path.exists(LABELS):
        return labels
    with open(LABELS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # partial line from an in-flight rewrite
            labels[row["video_id"]] = row
    return labels


def main():
    data = json.load(open(IN))
    meta = json.load(open(META)) if os.path.exists(META) else {}
    labels = load_labels()

    videos = []
    ok = dead = 0
    for row in data["videos"][:TOP_N]:
        vid = row["video_id"]
        m = meta.get(vid, {})
        label = labels.get(vid, {})
        dead_flag = bool(m.get("dead"))
        if m.get("title"):
            ok += 1
        else:
            dead += 1
        videos.append({
            **row,
            "title": m.get("title") or f"(unlisted/removed video {vid})",
            "channel": m.get("channel", ""),
            "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg" if not dead_flag else "",
            "dead": dead_flag or not m.get("title"),
            "kind": label.get("kind", "unknown"),
            "positions": label.get("positions", []),
            "techniques": label.get("techniques", []),
            "needs_manual": bool(label.get("needs_manual")),
        })
    # Co-occurrence graph (docs/taxonomy.md section 4, v1): computed over the
    # same TOP_N scope as the list, from ranked order (score desc) so each
    # node's video list is its "top videos". Dead videos are excluded.
    data["graph"] = graph_mod.build_graph(
        labels, data["videos"][:TOP_N], meta)

    videos.sort(key=lambda v: (v["dead"], -v["score"]))
    data["videos"] = videos
    data["top_n"] = TOP_N
    data["resolved"] = ok
    data["unresolved"] = dead

    os.makedirs(DIST, exist_ok=True)
    html = PAGE.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    out = os.path.join(DIST, "index.html")
    with open(out, "w") as f:
        f.write(html)
    print(f"site built: {out} (resolved {ok}/{ok + dead}, "
          f"labeled {sum(1 for v in videos if v['kind'] != 'unknown')}/{len(videos)})",
          file=sys.stderr)


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FlowRoll — what r/bjj actually recommends</title>
<style>
:root{--bg:#0f1115;--card:#171a21;--tx:#e8eaf0;--mut:#8b93a7;--acc:#4da3ff;--grn:#57d38c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.5 -apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:880px;margin:0 auto;padding:24px 16px 80px}
h1{font-size:26px;margin:0 0 4px}
h1 span{color:var(--acc)}
.sub{color:var(--mut);margin:0 0 18px}
.bar{display:flex;gap:10px;margin-bottom:18px;flex-wrap:wrap}
input,select{background:var(--card);border:1px solid #262b38;color:var(--tx);border-radius:10px;padding:10px 12px;font-size:15px}
input{flex:1;min-width:180px}
input:focus,select:focus{outline:none;border-color:var(--acc)}
section{margin-top:26px}
h2{font-size:17px;margin:0 0 10px;color:var(--mut);font-weight:600;display:flex;gap:8px;align-items:baseline}
h2 b{color:var(--tx)}
h2 small{color:var(--mut);font-weight:400}
.row{display:flex;gap:14px;background:var(--card);border:1px solid #232836;border-radius:14px;padding:14px;margin-bottom:12px;align-items:flex-start}
.rank{font-size:18px;font-weight:700;color:var(--mut);min-width:34px;text-align:center;padding-top:8px}
.thumb{width:168px;aspect-ratio:16/9;border-radius:10px;object-fit:cover;background:#000;flex:none;display:block}
.thumb.dead{display:flex;align-items:center;justify-content:center;color:var(--mut);font-size:12px;background:#11141b}
.info{flex:1;min-width:0}
a.t{color:var(--tx);text-decoration:none;font-weight:600;font-size:15.5px;display:block}
a.t:hover{color:var(--acc)}
.meta{color:var(--mut);font-size:13px;margin-top:2px}
.stats{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}
.chip{background:#10141d;border:1px solid #262b38;color:var(--mut);border-radius:999px;padding:2px 10px;font-size:12px}
.chip b{color:var(--grn);font-weight:600}
.chip.lab{border-color:#2b3a52;color:#9fc2ef}
.chip.pos{border-color:#274036;color:var(--grn)}
.tips{color:var(--mut);font-size:12.5px;margin-top:6px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.foot{color:var(--mut);font-size:12.5px;margin-top:28px;border-top:1px solid #232836;padding-top:14px}
.more{background:none;border:none;color:var(--acc);font-size:13.5px;padding:6px 0;cursor:pointer}
.vbtn{background:var(--card);border:1px solid #262b38;color:var(--mut);border-radius:10px;padding:10px 14px;font-size:14px;font-weight:600;cursor:pointer}
.vbtn.active{color:var(--tx);border-color:var(--acc)}
#gbox{margin-top:2px}
.gbar{display:flex;gap:10px;margin-bottom:10px;align-items:center}
#gq{flex:1;min-width:150px}
.ghint{color:var(--mut);font-size:12px;white-space:nowrap}
.gstage{position:relative;background:radial-gradient(1100px 640px at 50% 38%,#141826,#0a0c11);border:1px solid #232836;border-radius:14px;overflow:hidden}
#gcv{display:block;width:100%;height:600px;touch-action:none;cursor:grab}
#gcv:active{cursor:grabbing}
#gpanel{position:absolute;top:12px;right:12px;width:302px;max-height:calc(100% - 24px);overflow:auto;background:rgba(23,26,33,.97);border:1px solid #2b3141;border-radius:12px;padding:14px 14px 10px}
#gpanel h3{margin:0 18px 2px 0;font-size:16px}
.gkind{color:var(--mut);font-size:12px;margin-bottom:10px}
.gclose{position:absolute;top:8px;right:10px;background:none;border:none;color:var(--mut);font-size:18px;line-height:1;cursor:pointer}
.gclose:hover{color:var(--tx)}
.gpv{padding:8px 0;border-bottom:1px solid #232836}
.gpv:last-child{border-bottom:none}
.gpv a.t{color:var(--tx);text-decoration:none;font-size:13.5px;font-weight:600;display:block;line-height:1.35}
.gpv a.t:hover{color:var(--acc)}
.gpv .m{color:var(--mut);font-size:12px;margin-top:2px}
@media (max-width:560px){
 .row{flex-wrap:wrap}
 .rank{min-width:0;font-size:14px;padding:0;order:-1}
 .thumb{width:100%;aspect-ratio:16/9}
 .row{gap:10px}
 h1{font-size:22px}
 .wrap{padding:16px 12px 60px}
 .chip{font-size:11px;padding:2px 8px}
 input,select{font-size:14px;padding:9px 10px}
 #gcv{height:430px}
 #gpanel{top:auto;right:0;left:0;bottom:0;width:100%;max-height:46%;border-radius:14px 14px 0 0}
 .ghint{display:none}
}
</style>
</head>
<body>
<div class="wrap">
<h1>Flow<span>Roll</span></h1>
<p class="sub">What the BJJ community actually recommends — videos ranked by how many <em>separate people</em> point to them, across months. Not views. Not upvotes.</p>
<div class="bar">
<button id="btn-list" class="vbtn active">List</button>
<button id="btn-graph" class="vbtn">Graph</button>
<span id="listtools" style="display:contents">
<input id="q" type="search" placeholder="Search title, channel, technique…">
<select id="sort">
<option value="score">Rank: weighted</option>
<option value="n_recommender_posts">Rank: most recommenders</option>
<option value="n_months">Rank: longest-running</option>
</select>
<select id="pos"><option value="">Position: all</option></select>
</span>
</div>
<div id="gbox" hidden>
<div class="gbar">
<input id="gq" type="search" placeholder="Search nodes… (dims non-matches)">
<span class="ghint" id="ghint">drag to pan · scroll or pinch to zoom · click a node for its top videos</span>
</div>
<div class="gstage">
<canvas id="gcv"></canvas>
<div id="gpanel" hidden></div>
</div>
</div>
<div id="list"></div>
<p class="foot" id="foot"></p>
</div>
<script>
const DATA = __DATA__;
const SECTIONS = [
  {id:'mat', label:'Techniques & positions', kinds:['technique','position','drill']},
  {id:'match', label:'Matches & highlights', kinds:['match']},
  {id:'news', label:'News & interviews', kinds:['news']},
  {id:'community', label:'Community, gear & other', kinds:['community','gear','other']}
];
const list = document.getElementById('list');
const q = document.getElementById('q');
const sortSel = document.getElementById('sort');
const posSel = document.getElementById('pos');

// populate position filter from the data
const posCounts = {};
DATA.videos.forEach(v => (v.positions||[]).forEach(p => posCounts[p] = (posCounts[p]||0)+1));
Object.keys(posCounts).sort((a,b)=>posCounts[b]-posCounts[a]).forEach(p => {
  const o = document.createElement('option');
  o.value = p; o.textContent = p.replace(/-/g,' ');
  posSel.appendChild(o);
});

function matches(x){
  const needle = q.value.trim().toLowerCase();
  if (needle) {
    const hay = [x.title, x.channel, ...(x.techniques||[]), ...(x.positions||[])].join(' ').toLowerCase();
    if (!hay.includes(needle)) return false;
  }
  const p = posSel.value;
  if (p && !(x.positions||[]).includes(p)) return false;
  return true;
}
function sortV(v){
  const key = sortSel.value;
  return v.slice().sort((a,b) => b[key]-a[key] || b.n_recommender_posts-a.n_recommender_posts);
}
function rowHtml(x, i, ranked){
  const techs = (x.techniques||[]).slice(0,3).map(t=>`<span class="chip lab">${t.replace(/-/g,' ')}</span>`).join('');
  const poss = (x.positions||[]).slice(0,2).map(p=>`<span class="chip pos">${p.replace(/-/g,' ')}</span>`).join('');
  return `
    <div class="row">
      <div class="rank">${ranked ? i+1 : ''}</div>
      <a class="thumb${x.dead?' dead':''}" href="https://www.youtube.com/watch?v=${x.video_id}" target="_blank" rel="noopener">${x.thumb?`<img loading="lazy" src="${x.thumb}" alt="">`:'unavailable'}</a>
      <div class="info">
        <a class="t" href="https://www.youtube.com/watch?v=${x.video_id}" target="_blank" rel="noopener">${esc(x.title)}</a>
        <div class="meta">${esc(x.channel)}</div>
        <div class="stats">
          <span class="chip"><b>${x.n_recommender_posts}</b> separate posts recommend it</span>
          <span class="chip">across ${x.n_months} months</span>
          ${poss}${techs}
        </div>
        ${x.sample_titles && x.sample_titles.length ? `<div class="tips">“${esc(x.sample_titles[0])}”</div>` : ''}
      </div>
    </div>`;
}
function render(){
  let html = '';
  let totalShown = 0;
  for (const s of SECTIONS){
    let v = DATA.videos.filter(x => !x.dead && s.kinds.includes(x.kind) && matches(x));
    v = sortV(v);
    if (!v.length) continue;
    const ranked = s.id === 'mat';
    if (ranked) totalShown = v.length;
    html += `<section><h2><b>${s.label}</b><small>${v.length} videos</small></h2>`;
    html += v.map((x,i)=>rowHtml(x,i,ranked)).join('');
    html += '</section>';
  }
  if (!html) html = '<p class="sub">No matches.</p>';
  list.innerHTML = html || '<p class="sub">No matches.</p>';
  document.getElementById('foot').textContent =
    `Main list: top ${totalShown} technique/position/drill videos of ${DATA.n_videos} found in r/bjj (last ${DATA.top_n} enriched with YouTube metadata + labels). ` +
    `Data cutoff: ${new Date(DATA.generated_utc).toUTCString()}. Community score = weighted recommenders across months; labels are model-generated (controlled vocabulary, human-reviewed top rows).`;
}
function esc(s){return String(s).replace(/[&<>\"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
q.addEventListener('input', render);
sortSel.addEventListener('change', render);
posSel.addEventListener('change', render);
render();

/* ---------- Graph view (v1 co-occurrence, docs/taxonomy.md section 4) ----------
   Custom force-directed canvas: no runtime deps. Positions are green,
   techniques blue; node area ∝ video count, edge width ∝ shared-video count.
   Pan (drag) · zoom (wheel / pinch) · node search dims non-matches ·
   click a node → panel with its top videos. List is the default view. */
const graphData = DATA.graph || {nodes: [], edges: []};
const gbox = document.getElementById('gbox');
const gcv = document.getElementById('gcv');
const gpanel = document.getElementById('gpanel');
const gq = document.getElementById('gq');
const ghint = document.getElementById('ghint');
const VMAP = new Map(DATA.videos.map(v => [v.video_id, v]));
let G = null;

function setView(v){
  const showList = v === 'list';
  document.getElementById('listtools').style.display = showList ? 'contents' : 'none';
  gbox.hidden = showList;
  document.getElementById('list').hidden = !showList;
  document.getElementById('foot').hidden = !showList;
  document.getElementById('btn-list').classList.toggle('active', showList);
  document.getElementById('btn-graph').classList.toggle('active', !showList);
  if (!showList) initGraph();
}
document.getElementById('btn-list').addEventListener('click', () => setView('list'));
document.getElementById('btn-graph').addEventListener('click', () => setView('graph'));

function initGraph(){
  if (G) return;
  const byId = new Map();
  const nodes = graphData.nodes.map((n, i) => {
    const a = i * 2.399963229728653;        // golden angle — deterministic spread
    const rad = 26 * Math.sqrt(i + 1);
    const o = {
      id: n.id, label: n.label, type: n.type, count: n.count, videos: n.videos,
      x: Math.cos(a) * rad, y: Math.sin(a) * rad, vx: 0, vy: 0,
      r: 5 + 2.4 * Math.sqrt(n.count),      // area ∝ video count
    };
    byId.set(n.id, o);
    return o;
  });
  const edges = [];
  for (const e of graphData.edges){
    const a = byId.get(e.source), b = byId.get(e.target);
    if (a && b) edges.push({a, b, w: e.weight});
  }
  G = {nodes, edges, view: {x: 0, y: 0, k: 1}, alpha: 1, sel: null, hover: null, autoFit: nodes.length > 0,
      tick, fit: fitView};  // tick/fit exposed for tests
  ghint.textContent = nodes.length
    ? nodes.length + ' nodes · ' + edges.length + ' edges · drag pan · scroll/pinch zoom · click a node'
    : 'No labeled videos yet — the graph appears once labels land.';
  const ctx = gcv.getContext('2d');

  function sizeCanvas(){
    const dpr = window.devicePixelRatio || 1;
    gcv.width = Math.max(1, Math.round(gcv.clientWidth * dpr));
    gcv.height = Math.max(1, Math.round(gcv.clientHeight * dpr));
  }
  sizeCanvas();
  window.addEventListener('resize', () => {sizeCanvas(); G.alpha = Math.max(G.alpha, 0.2);});

  function tick(){
    if (G.alpha <= 0) return;
    G.alpha *= 0.988;
    if (G.alpha < 0.004) G.alpha = 0;
    const ns = G.nodes, n = ns.length;
    for (let i = 0; i < n; i++){
      const a = ns[i];
      for (let j = i + 1; j < n; j++){
        const b = ns[j];
        let dx = a.x - b.x, dy = a.y - b.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < 0.01){ dx = (i - j) * 0.03 || 0.05; dy = 0.05; d2 = dx * dx + dy * dy; }
        const d = Math.sqrt(d2);
        const f = 1400 * G.alpha / d2;      // pairwise repulsion
        const fx = dx / d * f, fy = dy / d * f;
        a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
      }
    }
    for (const e of G.edges){
      const a = e.a, b = e.b;
      const dx = b.x - a.x, dy = b.y - a.y;
      const d = Math.sqrt(dx * dx + dy * dy) || 1;
      const rest = 40 + 110 / Math.sqrt(e.w);   // more shared videos → shorter edge
      const f = (d - rest) * 0.03 * G.alpha;    // spring
      const fx = dx / d * f, fy = dy / d * f;
      a.vx += fx; a.vy += fy; b.vx -= fx; b.vy -= fy;
    }
    for (const nd of ns){
      nd.vx += -nd.x * 0.012 * G.alpha;        // gentle centering
      nd.vy += -nd.y * 0.012 * G.alpha;
      nd.vx *= 0.85; nd.vy *= 0.85;
      nd.x += nd.vx; nd.y += nd.vy;
    }
  }

  function fitView(){
    const W = gcv.clientWidth, H = gcv.clientHeight;
    let minx = Infinity, miny = Infinity, maxx = -Infinity, maxy = -Infinity;
    for (const nd of G.nodes){
      minx = Math.min(minx, nd.x - nd.r); maxx = Math.max(maxx, nd.x + nd.r);
      miny = Math.min(miny, nd.y - nd.r); maxy = Math.max(maxy, nd.y + nd.r);
    }
    const k = Math.min(1.6, Math.max(0.15, Math.min((W - 90) / (maxx - minx), (H - 90) / (maxy - miny))));
    G.view.k = k;
    G.view.x = -k * (minx + maxx) / 2;
    G.view.y = -k * (miny + maxy) / 2;
  }

  function draw(){
    const dpr = window.devicePixelRatio || 1;
    const W = gcv.clientWidth, H = gcv.clientHeight;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const {x: tx, y: ty, k} = G.view;
    const needle = gq.value.trim().toLowerCase();
    const hit = needle
      ? new Set(G.nodes.filter(n => n.label.toLowerCase().includes(needle) || n.id.includes(needle)))
      : null;
    for (const e of G.edges){
      let al = Math.min(0.32, 0.09 + 0.035 * e.w);
      if (hit && !(hit.has(e.a) && hit.has(e.b))) al *= 0.12;
      ctx.strokeStyle = 'rgba(148,163,199,' + al + ')';
      ctx.lineWidth = Math.min(6, 0.5 + 0.6 * e.w) * k;
      ctx.beginPath();
      ctx.moveTo(e.a.x * k + tx + W / 2, e.a.y * k + ty + H / 2);
      ctx.lineTo(e.b.x * k + tx + W / 2, e.b.y * k + ty + H / 2);
      ctx.stroke();
    }
    for (const n of G.nodes){
      const sx = n.x * k + tx + W / 2, sy = n.y * k + ty + H / 2;
      if (sx < -60 || sx > W + 60 || sy < -60 || sy > H + 60) continue;
      const dimmed = hit && !hit.has(n);
      ctx.globalAlpha = dimmed ? 0.13 : 1;
      ctx.fillStyle = n.type === 'position' ? '#57d38c' : '#4da3ff';
      ctx.beginPath(); ctx.arc(sx, sy, n.r * k, 0, 6.2832); ctx.fill();
      if (n === G.sel || n === G.hover){
        ctx.globalAlpha = 1;
        ctx.strokeStyle = '#e8eaf0'; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(sx, sy, n.r * k + 2, 0, 6.2832); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      const show = !dimmed && (k >= 0.6 || n.count >= 8 || n === G.sel || n === G.hover);
      if (show){
        ctx.fillStyle = dimmed ? 'rgba(232,234,240,0.25)' : 'rgba(232,234,240,0.92)';
        ctx.font = '11px -apple-system,"Segoe UI",Roboto,sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(n.label, sx, sy - n.r * k - 5);
      }
    }
  }

  function frame(){
    tick();
    if (G.alpha < 0.1 && G.autoFit){ G.autoFit = false; fitView(); }
    draw();
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  /* pan / zoom / pinch / pick / select */
  const pointers = new Map();
  let pinchD = 0, moved = 0, picked = null;
  const local = e => {
    const r = gcv.getBoundingClientRect();
    return {x: e.clientX - r.left, y: e.clientY - r.top};
  };
  const dist = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);

  function pick(e){
    const p = local(e);
    const W = gcv.clientWidth, H = gcv.clientHeight;
    const {x: tx, y: ty, k} = G.view;
    const wx = (p.x - W / 2 - tx) / k, wy = (p.y - H / 2 - ty) / k;
    let best = null, bestD = Infinity;
    for (const n of G.nodes){
      const d = Math.hypot(wx - n.x, wy - n.y);
      if (d <= n.r + 4 / k && d < bestD){ best = n; bestD = d; }
    }
    return best;
  }

  function zoomAt(f, cx, cy){
    const k2 = Math.min(4, Math.max(0.12, G.view.k * f));
    f = k2 / G.view.k;
    const W = gcv.clientWidth, H = gcv.clientHeight;
    const wx = (cx - W / 2 - G.view.x) / G.view.k;
    const wy = (cy - H / 2 - G.view.y) / G.view.k;
    G.view.k = k2;
    G.view.x = cx - W / 2 - wx * k2;
    G.view.y = cy - H / 2 - wy * k2;
  }

  gcv.addEventListener('wheel', e => {
    e.preventDefault();
    const p = local(e);
    zoomAt(Math.pow(1.0016, -e.deltaY), p.x, p.y);
  }, {passive: false});

  gcv.addEventListener('pointerdown', e => {
    gcv.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, local(e));
    moved = 0; picked = null;
    if (pointers.size === 1){ picked = pick(e); }
    else if (pointers.size === 2){
      const pts = [...pointers.values()];
      pinchD = dist(pts[0], pts[1]);
    }
  });

  gcv.addEventListener('pointermove', e => {
    if (!pointers.has(e.pointerId)){
      G.hover = pick(e);
      gcv.style.cursor = G.hover ? 'pointer' : 'grab';
      return;
    }
    const prev = pointers.get(e.pointerId);
    const cur = local(e);
    pointers.set(e.pointerId, cur);
    if (pointers.size === 1){
      moved += Math.abs(cur.x - prev.x) + Math.abs(cur.y - prev.y);
      G.view.x += cur.x - prev.x;
      G.view.y += cur.y - prev.y;
    } else if (pointers.size === 2 && pinchD){
      const pts = [...pointers.values()];
      const d = dist(pts[0], pts[1]);
      if (d > 0) zoomAt(d / pinchD, (pts[0].x + pts[1].x) / 2, (pts[0].y + pts[1].y) / 2);
      pinchD = d;
      moved += 12;
    }
  });

  function endPointer(e, wasUp){
    if (!pointers.has(e.pointerId)) return;
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinchD = 0;
    if (wasUp && moved < 6) selectNode(picked);  // tap: node → panel, empty → close
  }
  gcv.addEventListener('pointerup', e => endPointer(e, true));
  gcv.addEventListener('pointercancel', e => endPointer(e, false));

  function selectNode(n){
    G.sel = n;
    if (!n){ gpanel.hidden = true; return; }
    const rows = n.videos.map(id => VMAP.get(id)).filter(Boolean).slice(0, 15);
    gpanel.innerHTML =
      '<button class="gclose" id="gclose" aria-label="Close">×</button>' +
      '<h3>' + esc(n.label) + '</h3>' +
      '<div class="gkind">' + n.type + ' · ' + n.count + ' video' + (n.count === 1 ? '' : 's') + ' in graph</div>' +
      rows.map(v =>
        '<div class="gpv">' +
        '<a class="t" href="https://www.youtube.com/watch?v=' + v.video_id + '" target="_blank" rel="noopener">' + esc(v.title) + '</a>' +
        '<div class="m">' + esc(v.channel) + ' · <b style="color:var(--grn)">' + v.n_recommender_posts + '</b> posts · ' + v.n_months + ' mo</div>' +
        '</div>').join('');
    gpanel.hidden = false;
  }
  gpanel.addEventListener('click', e => { if (e.target.id === 'gclose') selectNode(null); });
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
