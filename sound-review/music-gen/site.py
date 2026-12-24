import json, re, runpy
src = open("/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music-gen/jobs.py").read()
ages = eval(re.search(r"ages = (\{.*?\n\})", src, re.S).group(1))
data = []
for age,(pal,moods) in ages.items():
    tracks = [{"title":m[0].upper()+m[1:], "src":f"{age}/{i:02d}.mp3"} for i,m in enumerate(moods,1)]
    tracks.insert(0, {"title":"Sample theme", "src":f"{age}.mp3"})
    data.append({"age":age, "palette":pal.split(": ",1)[1], "tracks":tracks})
ren=[("Anchor song (the conditioning reference)","renaissance/anchor.mp3"),("Court ball, stately and graceful","renaissance/01.mp3"),("Explorers set sail, rising wonder","renaissance/02.mp3"),("Scholar's study, contemplative","renaissance/03.mp3"),("Siege and cannon fire, dramatic","renaissance/04.mp3"),("Spring garden, pastoral","renaissance/05.mp3"),("TEST: Lyria 3 Pro (Venice, $0.10)","renaissance/lyria-test.mp3")]
data.append({"age":"renaissance","palette":"Late-18th-century Viennese classical-period chamber orchestra; tracks 1-5 conditioned on the anchor song (low strength)","tracks":[{"title":t,"src":p} for t,p in ren]})
man=json.load(open("/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music/industrial/manifest.json"))
data.append({"age":"industrial","palette":"Orchestra, piano, strings, horns; three anchor groups plus one combat track","tracks":[{"title":n+("  (anchor)" if m["role"]=="anchor" else "  (combat)" if m["role"]=="combat" else ""),"src":"industrial/"+re.sub(r"[^a-z0-9]+","-",n.lower()).strip("-")+".mp3"} for n,m in man.items()]})
page = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ariel music audition</title>
<style>
:root{--bg:#15110d;--panel:#211a13;--ink:#eadfc8;--dim:#9c8f78;--accent:#d9a441}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.4 Georgia,serif;padding-bottom:110px}
header{padding:24px 20px 8px}h1{margin:0;font-size:1.5rem;letter-spacing:.04em}header p{margin:4px 0 0;color:var(--dim)}
nav{display:flex;gap:8px;padding:12px 20px;flex-wrap:wrap}
nav button{background:var(--panel);color:var(--ink);border:1px solid #3a2f22;padding:8px 16px;border-radius:6px;font:inherit;text-transform:capitalize;cursor:pointer}
nav button.on{border-color:var(--accent);color:var(--accent)}
.pal{padding:0 20px 8px;color:var(--dim);font-style:italic;font-size:.9rem}
ol{list-style:none;margin:0;padding:0 12px}
li{display:flex;gap:12px;align-items:center;padding:12px 10px;border-bottom:1px solid #2c2318;cursor:pointer;border-radius:6px}
li:hover{background:var(--panel)}li.on{background:var(--panel);color:var(--accent)}
li .n{width:2em;text-align:right;color:var(--dim);font-variant-numeric:tabular-nums}
footer{position:fixed;left:0;right:0;bottom:0;background:#0e0b08;border-top:1px solid #3a2f22;padding:10px 16px}
footer .t{margin-bottom:6px;color:var(--accent)}audio{width:100%}
</style></head><body>
<header><h1>Ariel music audition</h1><p>Space = play/pause · N / P = next / previous · tracks play on in order</p></header>
<nav id="tabs"></nav><div class="pal" id="pal"></div><ol id="list"></ol>
<footer><div class="t" id="now">Pick a track</div><audio id="au" controls preload="none"></audio></footer>
<script>
const DATA=__DATA__;let a=0,t=-1;const au=document.getElementById('au');
const $=id=>document.getElementById(id);
function tabs(){$('tabs').innerHTML='';DATA.forEach((d,i)=>{const b=document.createElement('button');b.textContent=d.age;b.className=i===a?'on':'';b.onclick=()=>{a=i;t=-1;render()};$('tabs').append(b)})}
function render(){tabs();$('pal').textContent=DATA[a].palette;const ol=$('list');ol.innerHTML='';
DATA[a].tracks.forEach((k,i)=>{const li=document.createElement('li');li.className=i===t?'on':'';li.innerHTML='<span class="n">'+(i)+'</span><span></span>';li.lastChild.textContent=k.title;li.onclick=()=>play(i);ol.append(li)})}
function play(i){const L=DATA[a].tracks;if(i<0||i>=L.length)return;t=i;au.src=L[i].src;au.play();$('now').textContent=DATA[a].age+' — '+L[i].title;render()}
au.onended=()=>play(t+1);
addEventListener('keydown',e=>{if(e.code==='Space'){e.preventDefault();au.paused?au.play():au.pause()}else if(e.key==='n')play(t+1);else if(e.key==='p')play(t-1)});
render();
</script></body></html>"""
open("/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music/index.html","w").write(page.replace("__DATA__", json.dumps(data)))
