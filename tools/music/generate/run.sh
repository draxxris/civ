#!/bin/bash
# one job: $1 = JSON [out, body]; retries on rate limits
out=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1])[0])' "$1")
body=$(python3 -I -c 'import json,sys;print(json.loads(sys.argv[1])[1])' "$1")
for try in 1 2 3 4 5; do
  elevenlabs music compose --json "$body" --output "$out" > "$out.log" 2>&1 && grep -q success "$out.log" && { rm -f "$out.log"; exit 0; }
  sleep $((try*20))
done
echo "FAILED $out" >> "${ARIEL_MUSIC_OUT:-/var/tmp/ariel/music}/failed.txt"
