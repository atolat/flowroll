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
    labels = {}
    if not os.path.exists(LABELS):
        return labels
    with open(LABELS) as f:
        for line in f:
            line = line.strip()
            if line:
                row = json.loads(line)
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
@media (max-width:560px){
 .row{flex-wrap:wrap}
 .rank{min-width:0;font-size:14px;padding:0;order:-1}
 .thumb{width:100%;aspect-ratio:16/9}
 .row{gap:10px}
 h1{font-size:22px}
 .wrap{padding:16px 12px 60px}
 .chip{font-size:11px;padding:2px 8px}
 input,select{font-size:14px;padding:9px 10px}
}
</style>
</head>
<body>
<div class="wrap">
<h1>Flow<span>Roll</span></h1>
<p class="sub">What the BJJ community actually recommends — videos ranked by how many <em>separate people</em> point to them, across months. Not views. Not upvotes.</p>
<div class="bar">
<input id="q" type="search" placeholder="Search title, channel, technique…">
<select id="sort">
<option value="score">Rank: weighted</option>
<option value="n_recommender_posts">Rank: most recommenders</option>
<option value="n_months">Rank: longest-running</option>
</select>
<select id="pos"><option value="">Position: all</option></select>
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
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
