# Audio

The client plays background music, game event sounds, unit sounds and interface clicks.
Only era music ships so far, generated with ElevenLabs Music: a folder of tracks for each
era in `src/Ariel.Rules/Foundation/art/music/`, with the Transhuman and Future eras
holding the same tracks. Every other sound below is silent until its file exists, and
adding a file needs no code change.
`tools/music/README.md` covers auditioning the tracks and how they were made.

## How it works

- **The modules decide what is heard.** Each module registers an `ISoundSource`
  (`src/Ariel.Rules/Presentation/ScreenContracts.cs`). The source turns the module's own
  domain events into cue ids for the local player, as `INotificationSource` does for
  notices. The base modules' sources are `CitySounds`, `MilitarySounds`, `RelationSounds`,
  `ResearchSounds` and `VictorySounds`. The client never spells a module's cue id.
- **The session queues them.** `GameSession` (`src/Ariel.Client.Core/GameSession.Sounds.cs`)
  reads the same events as the notifications and queues the first cue a source names. Each
  cue plays at most once per batch of events. The session also keeps `MusicTheme`, the id of
  the era the local player has reached in full. It follows the `EraEntered` event, which
  era progression publishes.
- **The Godot side plays them.** `AudioDirector` (`src/Ariel.Godot/Audio/`) lives on `Main`
  for the whole run. Each frame it does four things:
  - follows the music theme (the menu theme outside a game, the era's tracks in one);
  - plays the queued cues;
  - voices a newly selected unit;
  - clicks for every button pressed, wherever the button was built.
- **The map plays unit sounds as it replays them.** `MapRenderer` plays one move sound per
  walk, and an attack and a hurt sound per blow in a battle. It plays a death sound when the
  loser dies. Walks and battles the player cannot see stay silent.
- **Audio never touches the game.** Shuffles and variations use their own random number
  generator, never the simulation's. Nothing about audio enters a save, the state hash or a
  lobby.
- **Audio is off where nobody listens:** in unattended runs (captures, probes, smoke tests)
  and headless runs.
- **The volume preferences** (master, music, game sounds, interface) live in
  `ClientPreferences` and the Settings dialog (from the setup screen or the in-game menu).
  Each sets a Godot audio bus.

## Where files go

### File rules

- **Formats:** `.ogg`, `.wav` and `.mp3` all load. If one name has several, the first in
  that order wins. Use Ogg Vorbis for music, and Ogg or WAV for short effects.
- **Variations:** instead of one file, make a folder with the sound's name, such as
  `.../war_declared/`. Every audio file in it is a variation, and one is picked at random
  each time.
- **Music:** a theme is a folder of tracks. The deck shuffles them, waits 4 seconds between
  tracks and crossfades over 2.5 seconds when the theme changes.

### The client's own sounds

Paths are under `src/Ariel.Godot/Sound/`. The `.gdignore` file keeps the engine from
importing them, and they load as plain files before any mod loads.

| Sound | When |
|---|---|
| `ui/click` | Any button is pressed. |
| `music/menu/` | Music outside a game: mod manager, setup, lobby. |
| `music/game/` | Music in a game whose era has no tracks of its own. |
| `units/select`, `units/move`, `units/attack`, `units/hurt`, `units/die` | The last-resort unit sounds. |

A button can play another of the client's sounds, or none, through its `ariel_click`
metadata: `button.SetMeta("ariel_click", "ui/other")`, or `""` for silence.

### Modules' sounds and music

A cue id is `module:path`, and its file is `<module folder>/art/sounds/<path>`. For example,
`relations:war_declared` is `src/Ariel.Rules/Relations/art/sounds/war_declared.ogg`.

An era's music is `<era's module>/art/music/<era name>/`. For example,
`foundation:era_ancient` is `src/Ariel.Rules/Foundation/art/music/era_ancient/`. The eras
are `era_ancient`, `era_classical`, `era_medieval`, `era_renaissance`, `era_industrial`,
`era_modern`, `era_transhuman` and `era_future`.

Art folders are linked into the client build as they are. The LFS patterns in
`.gitattributes` cover audio under `art/sounds`, `art/music` and `src/Ariel.Godot/Sound`.

## Cues the base game plays

These are heard only by the local player, and only for events that concern them. Files are
under `src/Ariel.Rules/`.

| Cue | When | File |
|---|---|---|
| `cities:era_entered` | The local player reaches a new era in full. | `Cities/art/sounds/era_entered` |
| `cities:city_founded` | We found a city. | `Cities/art/sounds/city_founded` |
| `cities:city_grew` | One of our cities grows. | `Cities/art/sounds/city_grew` |
| `cities:building_completed` | One of our cities completes a building. | `Cities/art/sounds/building_completed` |
| `cities:wonder_completed` | One of our cities completes a wonder. | `Cities/art/sounds/wonder_completed` |
| `cities:city_seceded` | One of our cities breaks away. | `Cities/art/sounds/city_seceded` |
| `research:tech_discovered` | Our team learns a technology. | `Research/art/sounds/tech_discovered` |
| `military:city_captured` | We capture a city. | `Military/art/sounds/city_captured` |
| `military:city_lost` | A city of ours is captured. | `Military/art/sounds/city_lost` |
| `military:city_razed` | We raze a city, or a city taken from us is razed. | `Military/art/sounds/city_razed` |
| `military:goody` | One of our units finds a goody. | `Military/art/sounds/goody` |
| `relations:first_contact` | Our team meets another. | `Relations/art/sounds/first_contact` |
| `relations:war_declared` | Our team declares war. | `Relations/art/sounds/war_declared` |
| `relations:war_declared_on_us` | War is declared on our team. | `Relations/art/sounds/war_declared_on_us` |
| `relations:peace_signed` | Our team makes peace. | `Relations/art/sounds/peace_signed` |
| `victory:victory` | Our team wins. | `Victory/art/sounds/victory` |
| `victory:defeat` | Another team wins. | `Victory/art/sounds/defeat` |

## Unit sounds

A unit sound is one of `select`, `move`, `attack`, `hurt` and `die`. The lookup tries three
places in order:

1. The unit type's own folder in its module, such as `military:warrior` →
   `Military/art/sounds/warrior/attack.ogg`.
2. Its combat type's folder, such as `military:unitcombat_melee` →
   `Military/art/sounds/unitcombat_melee/attack.ogg`.
3. The client's `src/Ariel.Godot/Sound/units/attack.ogg`.

A unit type in a mod looks in that mod's `art/sounds/<unit>/`.

## Sounds for a mod's own events

A mod registers an `ISoundSource` that returns cue ids in its own namespace, such as
`religion:religion_founded` → `src/Mods/Religion/art/sounds/religion_founded.ogg`.

These mod events have no source yet:

- Great People: `GreatPersonBorn`, `GreatGeneralBorn`, `GoldenAgeStarted`
- Religion: `ReligionFounded`, `ReligionSpread`, `StateReligionChanged`
- Corporations: `CorporationFounded`
- Events: `EventTriggered`
- Votes: `CouncilFounded`, `ResolutionDecided`
- Projects Victory: `ProjectCompleted`
- Revolution: `CityRebellionSuppressed`
- Espionage: `EspionageMissionResult`
