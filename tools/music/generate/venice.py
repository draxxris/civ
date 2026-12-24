import json, os, sys, time, urllib.request, urllib.error
B = "https://api.venice.ai/api/v1"; K = os.environ["VENICE_API_KEY"]
def call(path, body):
    r = urllib.request.Request(B+path, json.dumps(body).encode(), {"Authorization": f"Bearer {K}", "Content-Type": "application/json"})
    try: return urllib.request.urlopen(r, timeout=300)
    except urllib.error.HTTPError as e: sys.exit(f"ERR {path} {e.code} {e.read()[:500].decode(errors='replace')}")
model, out, prompt = sys.argv[1], sys.argv[2], sys.argv[3]
assert len(prompt) <= 300, len(prompt)
print("quote", json.load(call("/audio/quote", {"model": model})))
q = json.load(call("/audio/queue", {"model": model, "prompt": prompt, "force_instrumental": True}))
print("queued", q["queue_id"], flush=True)
while True:
    r = call("/audio/retrieve", {"model": q["model"], "queue_id": q["queue_id"], "delete_media_on_completion": True})
    data = r.read()
    if not r.headers.get("content-type", "").startswith("application/json"):
        open(out, "wb").write(data); print("saved", out, len(data)); break
    time.sleep(4)
