import json, os
base = "/home/gordon/workspace/civ/.claude/worktrees/bridge-cse_01F1dYHkKLANLxGHKjuqYzru/sound-review/music"
ages = {
 "ancient": ("Ancient world strategy-game theme: frame drums, lyre, double flute (aulos), kithara, low drone, modal melody, hypnotic, dawn of civilization", [
  "slow sunrise over a river valley","caravan crossing the desert","temple procession, solemn","harvest festival, joyful dance","tense marching drums before battle","night sky, astronomers, quiet","founding a city, hopeful","storm at sea, trireme voyage","lament for a fallen king","triumphant return with horns of ram and drum"]),
 "medieval": ("Medieval and Renaissance strategy-game theme: lute, recorder, viol consort, hurdy-gurdy, tabor drum, harpsichord, stately modal dance, Renaissance counterpoint", [
  "castle courtyard, stately pavane","pilgrimage road, gentle","village fair, lively jig","cathedral, reverent polyphony","knights riding out, driving drums","winter feast, warm and cozy","plague and uncertainty, somber","merchant ships and trade winds, bright","court intrigue, tense and sly","age of discovery, rising wonder"]),
 "modern": ("Modern era strategy-game theme: full orchestra with piano, warm strings, french horns, steady building pulse, optimistic and industrious, cinematic", [
  "factories and railways, relentless pulse","quiet city dawn, solo piano","great exposition, grand and proud","war room, tense and low strings","homefront, bittersweet and tender","skyscrapers and jazz-tinged nightlife, subtle","space race, soaring brass","peace and prosperity, warm and open","crisis and resolve, building drama","reflection, slow strings and horn"]),
 "future": ("Far-future strategy-game theme: evolving synthesizer pads, glassy arpeggios, deep sub bass, ambient electronic with soft beats, awe and wonder, transhuman", [
  "orbital city waking, serene","machine minds awakening, curious","fleet in transit, steady pulse","terraforming a barren world, slow and vast","cold war of the stars, tense and dark","digital garden, playful and bright","fusion ignition, powerful build","lonely probe among the stars","uploaded consciousness, ethereal","new dawn for humanity, triumphant"]),
}
for age,(pal,moods) in ages.items():
    os.makedirs(f"{base}/{age}", exist_ok=True)
    for i,m in enumerate(moods,1):
        out=f"{base}/{age}/{i:02d}.mp3"
        if os.path.exists(out): continue
        body=json.dumps({"prompt":f"{pal}. Mood: {m}.","music_length_ms":120000,"model_id":"music_v2_5","force_instrumental":True})
        print(json.dumps([out,body]))
