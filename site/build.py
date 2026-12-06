#!/usr/bin/env python3
"""Build the static site: ranked list from ranked.json + YouTube oEmbed metadata.

oEmbed (no API key) for title/channel/thumbnail; videos we can't resolve are
marked "unlisted or removed" and sorted to the bottom. Output: dist/index.html
(single file, data embedded, no backend).
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("FLOWROLL_DATA", os.path.join(ROOT, "data"))
DIST = os.path.join(ROOT, "dist")
IN = os.path.join(DATA, "ranked.json")
TOP_N = int(os.environ.get("FLOWROLL_TOP_N", "150"))

OEMBED = "https://www.youtube.com/oembed?url={}&format=json"
UA = "Mozilla/5.0 (flowroll-build)"


def oembed(vid, tries=2):
    url = OEMBED.format(urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}"))
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as r:
                d = json.loads(r.read())
            return {
                "title": d.get("title", ""),
                "channel": d.get("author_name", ""),
                "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
            }
        except Exception:
            if i + 1 < tries:
                time.sleep(1.5 * (i + 1))
    return None


def main():
    data = json.load(open(IN))
    videos = []
    ok = dead = 0
    for row in data["videos"][:TOP_N]:
        meta = oembed(row["video_id"])
        if meta:
            ok += 1
            videos.append({**row, **meta, "dead": False})
        else:
            dead += 1
            videos.append({
                **row, "title": f"(unlisted/removed video {row['video_id']})",
                "channel": "", "thumb": "", "dead": True,
            })
        time.sleep(0.15)  # be polite; ~25s for 150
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
    print(f"site built: {out} (resolved {ok}/{ok + dead})", file=sys.stderr)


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
.row{display:flex;gap:14px;background:var(--card);border:1px solid #232836;border-radius:14px;padding:14px;margin-bottom:12px;align-items:flex-start}
.rank{font-size:18px;font-weight:700;color:var(--mut);min-width:34px;text-align:center;padding-top:8px}
.thumb{width:168px;aspect-ratio:16/9;border-radius:10px;object-fit:cover;background:#000;flex:none}
.thumb.dead{display:flex;align-items:center;justify-content:center;color:var(--mut);font-size:12px;background:#11141b}
.info{flex:1;min-width:0}
a.t{color:var(--tx);text-decoration:none;font-weight:600;font-size:15.5px;display:block}
a.t:hover{color:var(--acc)}
.meta{color:var(--mut);font-size:13px;margin-top:2px}
.stats{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}
.chip{background:#10141d;border:1px solid #262b38;color:var(--mut);border-radius:999px;padding:2px 10px;font-size:12px}
.chip b{color:var(--grn);font-weight:600}
.tips{color:var(--mut);font-size:12.5px;margin-top:6px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.foot{color:var(--mut);font-size:12.5px;margin-top:28px;border-top:1px solid #232836;padding-top:14px}
@media (max-width:560px){
 .row{flex-wrap:wrap}
 .rank{min-width:0;font-size:14px;padding:0;order:-1}
 .thumb{width:100%;aspect-ratio:16/9}
 .row{gap:10px}
 h1{font-size:22px}
 .wrap{padding:16px 12px 60px}
 .chip{font-size:11px;padding:2px 8px}
}
</style>
</head>
<body>
<div class="wrap">
<h1>Flow<span>Roll</span></h1>
<p class="sub">What the BJJ community actually recommends — videos ranked by how many <em>separate people</em> point to them, across months. Not views. Not upvotes.</p>
<div class="bar">
<input id="q" type="search" placeholder="Search title, channel…">
<select id="sort">
<option value="score">Rank: weighted</option>
<option value="posts">Rank: most recommenders</option>
<option value="months">Rank: longest-running</option>
</select>
</div>
<div id="list"></div>
<p class="foot" id="foot"></p>
</div>
<script>
const DATA = __DATA__;
const list = document.getElementById('list');
const q = document.getElementById('q');
const sortSel = document.getElementById('sort');

function rows(){
  let v = DATA.videos.filter(x => !x.dead);
  const needle = q.value.trim().toLowerCase();
  if (needle) v = v.filter(x => (x.title + ' ' + x.channel).toLowerCase().includes(needle));
  const key = sortSel.value;
  v = v.slice().sort((a,b) => b[key] - a[key] || b.n_recommender_posts - a.n_recommender_posts);
  return v;
}
function render(){
  const v = rows();
  list.innerHTML = v.map((x,i) => `
    <div class="row">
      <div class="rank">${i+1}</div>
      <a class="thumb" href="https://www.youtube.com/watch?v=${x.video_id}" target="_blank" rel="noopener"><img loading="lazy" src="${x.thumb}" alt=""></a>
      <div class="info">
        <a class="t" href="https://www.youtube.com/watch?v=${x.video_id}" target="_blank" rel="noopener">${esc(x.title)}</a>
        <div class="meta">${esc(x.channel)}</div>
        <div class="stats">
          <span class="chip"><b>${x.n_recommender_posts}</b> separate posts recommend it</span>
          <span class="chip">across ${x.n_months} months</span>
        </div>
        ${x.sample_titles && x.sample_titles.length ? `<div class="tips">“${esc(x.sample_titles[0])}”</div>` : ''}
      </div>
    </div>`).join('') || '<p class="sub">No matches.</p>';
  document.getElementById('foot').textContent =
    `Showing top ${Math.min(v.length, 999)} of ${DATA.n_videos} videos found in r/bjj (last ${DATA.top_n} enriched). ` +
    `Data cutoff: ${new Date(DATA.generated_utc).toUTCString()}. Early build — rankings update as more history is ingested.`;
}
function esc(s){return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
q.addEventListener('input', render);
sortSel.addEventListener('change', render);
render();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
