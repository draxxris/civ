# Music review and generation

`mise run music:review` serves a player for every track on this branch, on this machine's
Tailscale IP (port 8765; `--host` and `--port` override). `catalog.json` lists each track
with its files, prompt and, for anchors, its ElevenLabs stored song id.

## Decisions so far

- Transhuman and Future share music.
- Each era gets three anchor songs with two variants each, plus one combat track, and
  every track has a name of one to three words. Only Industrial follows this yet.
- The ancient and classical split was made by mood without listening.
- The ElevenLabs tracks are too piano-heavy. The next Renaissance attempt uses period
  instruments and no keyboards (below).

## Generation scripts

`generate/` holds the scripts as they were run. They write to `ARIEL_MUSIC_OUT`
(default `/var/tmp/ariel/music`), skip files that exist, spend credits, and need
`ELEVENLABS_API_KEY` (`venice.py`: `VENICE_API_KEY`).

| Script | Made |
| --- | --- |
| `jobs.py`, `run.sh` | Ancient, medieval, modern, future. `jobs.py` prints one job per line for `run.sh`; run at most two at a time. |
| `renaissance.py` | The Renaissance variants of the stored anchor song. |
| `era.py industrial.json` | Industrial: anchors, variants, combat track. |
| `venice.py` | A Venice test; no track from it was kept. |

The ElevenLabs CLI's `--prompt` flag failed (version 1.16.1), so the scripts pass
`--json`. Only ElevenLabs' own API offered reference-song conditioning.

## Untried Renaissance prompts

Each starts "Instrumental, 2 minutes, no vocals." and ends "No piano or keyboard
instruments."

- **Court:** A stately Renaissance court pavane and galliard for a consort of sackbuts,
  cornetts and shawms with field drum. Ceremonial and bright, slow processional opening
  turning into a lively triple-time dance. Live period instruments in a stone great hall.
- **Voyage:** Music of the age of exploration: two lutes and Spanish vihuela in quick
  interlocking patterns, recorder melody, viola da gamba bass, tambourine and frame drum.
  Restless, sunlit and curious, gathering momentum like a ship leaving harbor.
- **Scholar:** A consort of five viols playing slow imitative polyphony, joined later by a
  single soft wooden flute. Contemplative and candlelit, long overlapping lines, gentle
  suspensions, no percussion.
- **Combat:** Renaissance battle music: military field drums and fife, blaring sackbuts
  and shawms, driving low strings, sharp call-and-response fanfares, relentless and tense,
  building to a charge.

Variant moods: royal wedding feast, tense court intrigue (Court); bustling harbor market,
first sight of a new coast (Voyage); rainy monastery garden, mourning a great thinker
(Scholar).
