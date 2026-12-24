import json, os, sys, urllib.request, urllib.error
SONG = open("/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music/renaissance/song_id.txt").read().strip()
OUT = "/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music/renaissance"
BASE = ["late-18th-century Viennese classical period","chamber orchestra","crisp string quartet writing","fortepiano","oboes and horns","clear balanced phrases"]
MOODS = [
 ("01","Court ball, stately and graceful",["minuet and gavotte feel","elegant dance rhythm"]),
 ("02","Explorers set sail, rising wonder",["building crescendo","bright horns","hopeful"]),
 ("03","Scholar's study, contemplative",["slow andante","intimate fortepiano","gentle strings"]),
 ("04","Siege and cannon fire, dramatic",["stormy minor key","driving staccato strings","timpani","sudden dynamic contrasts"]),
 ("05","Spring garden, pastoral",["light and airy","flowing oboe melody","lilting rhythm"]),
]
def plan(mood, extra):
    ref = {"song_id": SONG, "range": {"start_ms": 0, "end_ms": 30000}}
    chunks = []
    for i,name in enumerate(["Opening","Development","Return","Coda"]):
        c = {"text": f"[{name}] {mood}", "duration_ms": 30000,
             "positive_styles": BASE + extra, "negative_styles": ["electronic","vocals","modern drums"],
             "context_adherence": "high"}
        if i == 0: c["conditioning_ref"] = ref; c["condition_strength"] = "low"
        chunks.append(c)
    return {"chunks": chunks}
only = sys.argv[1:] 
for num,mood,extra in MOODS:
    if only and num not in only: continue
    out = f"{OUT}/{num}.mp3"
    if os.path.exists(out): continue
    body = json.dumps({"composition_plan": plan(mood,extra), "model_id": "music_v2_5"}).encode()
    req = urllib.request.Request("https://api.elevenlabs.io/v1/music", body,
        {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
    try:
        data = urllib.request.urlopen(req, timeout=600).read()
        open(out,"wb").write(data); print("ok", num, len(data))
    except urllib.error.HTTPError as e:
        print("ERR", num, e.code, e.read()[:600].decode(errors="replace")); sys.exit(1)
