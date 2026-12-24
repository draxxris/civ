"""usage: era.py spec.json  -- anchors (stored for inpainting), conditioned variants, one combat track"""
import json, os, re, sys, urllib.request, urllib.error
spec = json.load(open(sys.argv[1]))
KEY = os.environ["ELEVENLABS_API_KEY"]
OUT = f"/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music/{spec['era']}"; os.makedirs(OUT, exist_ok=True)
MAN = f"{OUT}/manifest.json"
man = json.load(open(MAN)) if os.path.exists(MAN) else {}
def slug(n): return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
def post(path, body):
    r = urllib.request.Request("https://api.elevenlabs.io"+path, json.dumps(body).encode(),
        {"xi-api-key": KEY, "Content-Type": "application/json"})
    try: return urllib.request.urlopen(r, timeout=900)
    except urllib.error.HTTPError as e:
        sys.exit(f"ERR {path} {e.code} {e.read()[:500].decode(errors='replace')}")
def audio_of(multipart):
    b = re.search(rb"^--(\S+)", multipart).group(1)
    for p in multipart.split(b"--"+b):
        head, _, body = p.partition(b"\r\n\r\n")
        if b"audio/" in head: return body.rstrip(b"\r\n-")
    sys.exit("no audio part")
def save(name, data, **meta):
    open(f"{OUT}/{slug(name)}.mp3", "wb").write(data); man[name] = meta
    json.dump(man, open(MAN, "w"), indent=1); print("ok", name, len(data), flush=True)
PAL = spec["palette"]
for g in spec["groups"]:
    a = g["anchor"]
    if a["name"] not in man:
        resp = post("/v1/music/detailed", {"prompt": f"{PAL}. {a['prompt']}", "music_length_ms": 120000,
            "model_id": "music_v2_5", "force_instrumental": True, "store_for_inpainting": True})
        sid = resp.headers["song-id"]; save(a["name"], audio_of(resp.read()), song_id=sid, role="anchor")
    sid = man[a["name"]]["song_id"]
    for v in g["variants"]:
        if v["name"] in man: continue
        ref = {"song_id": sid, "range": {"start_ms": 0, "end_ms": 30000}}
        chunks = []
        for i, sec in enumerate(["Opening", "Development", "Return", "Coda"]):
            c = {"text": f"[{sec}] {v['mood']}", "duration_ms": 30000,
                 "positive_styles": PAL.split(", ")[:6] + v.get("styles", []),
                 "negative_styles": spec.get("avoid", []), "context_adherence": "high"}
            if i == 0: c["conditioning_ref"] = ref; c["condition_strength"] = "low"
            chunks.append(c)
        resp = post("/v1/music", {"composition_plan": {"chunks": chunks}, "model_id": "music_v2_5"})
        save(v["name"], resp.read(), role="variant", anchor=a["name"])
c = spec["combat"]
if c["name"] not in man:
    resp = post("/v1/music", {"prompt": f"{PAL}. {c['prompt']}", "music_length_ms": 120000,
        "model_id": "music_v2_5", "force_instrumental": True})
    save(c["name"], resp.read(), role="combat")
