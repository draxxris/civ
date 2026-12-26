# Mesh Workflows

How the models on the map are made: what draws the idea, who chooses, how the mesh and
its texture are built, and what must be true before a model is committed.

| Workflow                                       | Use it for                                           | Shape comes from                                          | Texture comes from                                           |
| ---------------------------------------------- | ---------------------------------------------------- | --------------------------------------------------------- | ------------------------------------------------------------ |
| [A. Concept to Blender](#a-concept-to-blender) | One-off models: resources, improvements, animals     | An agent's Blender or Python code, after a chosen concept | Code: shared surface kinds, or a texture baked for the model |
| [B. Generated rocks](#b-generated-rocks)       | Boulders, stumps, clusters, quarry faces, cut blocks | `tools/art/rockgen`, from a seed                          | `tools/art/rockgen`, baked and painted by code               |

Unit models that move follow [C. Animating a unit](#c-animating-a-unit).

They combine: the quarry was chosen as a concept (A) and is built from generated rocks
(B). Both end with the same [checks in the game](#checks-in-the-game).

**No picture from an image model is used as a texture in either workflow.** Concepts
show what to build; code builds it.
[Repainting a texture](#tried-repainting-the-unwrapped-texture) was tried for rocks and
not used.

______________________________________________________________________

## A. Concept to Blender

```mermaid
flowchart LR
    Sheet["1. Grey sheet of the present model"] --> Grid["2. Nano Banana 3 or Muse Image 2 draws a 2x2 grid"]
    Grid --> Pick["3. The developer picks a cell"]
    Pick --> Build["4. An agent builds it in code"]
    Build --> Game["5. Shots in the game"]
    Game -->|changes asked for| Build
    Game -->|approved| Commit["6. Commit"]
```

### 1. Render the present model

`art:resource-sheet` draws the model on plain grey, close up on the left and at gameplay
size on the right. The image model gets this sheet as its reference, so every concept is
drawn from the game's camera angle and must also read when small.
`art:resource-concepts` renders the sheet by itself when there is none yet.

```sh
mise run art:resource-sheet -- coffee /var/tmp/ariel/coffee.png
```

Skip it for things the image model already knows, such as animals (`--no-reference`):
the old model would only hold the new one back.

### 2. Draw four concepts in one image

Either of two image models may draw the concepts. **Ask the operator which one to use
before starting a session**, and use that one throughout.

| Model         | OpenRouter name               | A 4K grid of four | Notes                              |
| ------------- | ----------------------------- | ----------------- | ---------------------------------- |
| Nano Banana 3 | `google/gemini-nano-banana-3` | about $0.13       | What `art:resource-concepts` calls |
| Muse Image 2  | `meta/muse-image-2`           | about $0.01       | Acceptable, not better             |

The task always calls Nano Banana 3. For Muse Image 2, take the prompt from
`--print-prompt` and run the image script that the task uses (its path is in
`tools/art/resources/concepts.py`) with `--model meta/muse-image-2`, the same
references, and the prefix `muse1`.

```sh
mise run art:resource-concepts -- improvement_improvement_quarry --grid --works ground \
  --subject "a stone quarry" --weak "It reads as a building, not as cut stone." \
  --style marble --style iron \
  --direction "a deep cut in a rocky hillside with a few big benches" \
  --direction "a round pit with a ramp" \
  --direction "a trench with a tall derrick" \
  --direction "a broken rock face with boulders, a lean-to and a stack of slabs"
```

- Give four clearly different directions, one per cell. Say what is wrong now
  (`--weak`).
- `--style NAME` sends finished resources to match in finish, but not in shape.
- `--works crops|ground|water|buildings` picks the rules for an improvement.
- Run it with `--print-prompt` first. It shows the prompt and costs nothing.
- Single 2K concepts from Nano Banana 3 cost about $0.06 each.
- `--revise FILE` changes an existing concept.

It needs `OPENROUTER_API_KEY`. Prompts leave this machine, so keep names and private
details out of them, and send only our own renders: no third-party art.

**Keep every picture, chosen or not.** They cost money and cannot be drawn again the
same way. The task saves them with their prompts in
[`docs/resource-concepts`](resource-concepts/README.md).

### 3. The developer picks

Show the grid and wait. Name cells by place ("bottom right"). Nothing is built before a
cell is chosen. The answer often adds changes ("three plants, not four"), which override
the picture.

### 4. Build it in Blender

An agent reads the chosen cell and writes the model as code. The code is the source; the
GLB is its output, and a rebuild must write the same bytes.

| Models                | Code                             | Build                                              |
| --------------------- | -------------------------------- | -------------------------------------------------- |
| Improvements          | `tools/art/improvements_blender` | `mise run art:improvements-blender -- --only NAME` |
| Resources and animals | `tools/art/resources`            | `mise run art:resources -- --only NAME`            |

Follow the concept's shapes and proportions, not its pixels. What has held for every
model:

- **Few, big shapes.** Three plants, one animal, large fruit. It must read at gameplay
  zoom.
- **Middle detail.** Not bare flat-coloured facets, and not photo-like texture. Soft
  changes of tone, and wear where edges would wear.
- **A texture for each material.** One noise over everything looks lazy.
- **A raw resource shows only the resource:** no crates, tools or harvest.
- **Animals are smooth and painted.** They are sculpted, reduced to a light mesh, and
  their colour and normal maps are baked from the sculpt.
- **Improvements leave room** for the resource on their tile, and use its colours.

### 5. Show it in the game

See [checks in the game](#checks-in-the-game). Put the shots on a page beside the
concept, name the flaws you can see, and repeat until it is approved.

### 6. Commit

Commit the code, the GLB and the concept folder together, only after approval.

Update the model's row in [MAP-MODELS.md](MAP-MODELS.md) in the same commit: its status,
and its size with `mise run art:model-sizes -- --write`. `mise run art:models-remaining`
lists the improvements and resources still to do.

______________________________________________________________________

## B. Generated rocks

Rocks are not drawn one by one. `tools/art/rockgen` makes as many as needed from seeds,
each different and all in one style. Its [README](../tools/art/rockgen/README.md) has
the details.

```sh
mise run art:rocks -- quarry_granite /var/tmp/ariel/rocks/granite --size 1024
mise run art:rocks-preview -- /var/tmp/ariel/rocks/granite /var/tmp/ariel/rocks/granite.png
```

```mermaid
flowchart LR
    Set["Set of rocks and seeds"] --> Shape["Planes with narrow bevels"]
    Shape --> Mesh["Low mesh, UV unwrapped"]
    Mesh --> Bake["Normal map and masks"]
    Bake --> Paint["Colour for each material"]
    Paint --> Model["Placed in a model"]
```

1. **Choose a set** in `sets.py`: kinds (`stump`, `pillar`, `cluster`, `quarry`,
   `block`), seeds and materials.
2. **Shape.** Rocks are cut from flat planes. A code test (`sound.py`) rejects any whose
   pieces do not hold together.
3. **Unwrap and bake.** Each face gets its own place in the texture. Code computes the
   normal map and the masks: bevels, crevices, height, and which block a point belongs
   to.
4. **Paint.** A material in `materials.py` turns the masks into colour: brushed light
   and dark patches, flecks, edge tone, a muted olive tint near the ground, and a
   different shade for each cut block. Marble uses a pattern that our own code also
   draws.
5. **Use it in a model.** `GeneratedRocks`
   (`tools/art/improvements_blender/generated.py`) runs the generator, keeps the result
   until the generator changes, and gives all rocks of a set one shared texture.
   `quarry.py` is the example.

Simple meshes are the point: the texture does the heavy lifting.

### Rocks in a model

- Name textured rock parts `bank*`. The baked texture only works on parts that follow
  the ground.
- Carry each rock by one place on the ground (`stand`), or a slope will bend it.
- Rock dug into a hill must sink into it. Never add the mound's height to the hill's.
- Match the stone to its resource. The scene extra `beside` picks the parts for the
  tile's resource, so one model can hold granite, marble, salt and obsidian.
- The generator can also paint a resource model, so the raw resource and its quarry are
  one stone. Obsidian (`tools/art/rockgen/knapped.py`) scoops shell-shaped scars out of
  a block and paints each from where its blow fell. Look at a photograph of the real
  stone first: a spray of blades was well textured and still did not read as obsidian.

### What we learned

| Tried                                        | Result                     | Do instead                              |
| -------------------------------------------- | -------------------------- | --------------------------------------- |
| Rounded or smoothed edges                    | Looks like clay            | Flat planes with real, narrow bevels    |
| Cracks drawn as lines or grooves             | Squiggles or lightning     | No cracks                               |
| Pale lines or whole rings where glass breaks | A web of cracks, bullseyes | A shade for each break, and only arcs   |
| Patches that vary in hue                     | Brown and blue stains      | Vary brightness only                    |
| Strong green at the foot                     | Looks dipped in paint      | Muted olive, never fully covering       |
| Dense scratches, dots and pits               | Noise                      | A few flecks, in clusters               |
| Cut slabs laid close together                | One lump                   | Open joints, and a shade for each block |
| Third-party rock pack                        | Too few rocks for variety  | Use it only to judge our own by         |

Try two single rocks and one cluster first, and look at them closely, before making a
full set.

### Tried: repainting the unwrapped texture

The idea was to send the UV-unwrapped texture to Nano Banana, have it painted by hand,
and use the result as the texture. Six pictures were made for about $0.38, and are kept
in `docs/resource-concepts/rocks`:

- **Texture layout:** the unwrapped texture of three rocks, with lit views of them and a
  style picture. The layout came back intact, every face in its place.
- **Six views of one rock** in a grid, to be painted over and projected back.

Neither is used:

- Faces that meet on the rock did not match in colour, so seams showed.
- Any change to a shape changes its layout, and the painting must be paid for again.

The test does not settle the question. What was sent had already been painted by code,
so the image model changed little. To try again, send a plain, unpainted layout of a
model whose shape is final, and plan how to blend the seams first.

______________________________________________________________________

## C. Animating a unit

The builders in `tools/art/units/` write no animation clips. A model supplies **named
parts** with their pivots in the right place, and the client moves them in code. One rig
then serves every unit that names its parts the same way.

| What moves a unit   | Used for                                                                                                                                                                                                                                                                                             | Code                                                                                       |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Ship rig            | Units with `shipAnimation` in their data: bob, turning, wake, rowing, attacks (`"attack": "model"` leaves them to the model and `modelWeapon`), sinking                                                                                                                                              | `Ships/ShipRig.cs`, `ShipAttackStyle.cs`, `SeaEffects.cs`                                  |
| Walk rig            | Any unit with at least two `leg_*` → `shin_*` (→ `foot_*`) chains: distance-tied walk cycle, slope-adapted feet, body bob/sway, smooth turning and settling                                                                                                                                          | `WalkRig.cs`                                                                               |
| Walk rig: death     | Any walk-rig unit without a `die` clip: more than two legs splay, figures with `arm_*` fall forward, other bipeds crash onto one side; flash, sparks and smoke, then the wreck fades                                                                                                                 | `WalkRig.Collapse.cs`                                                                      |
| Part spinner        | Any unit with `propeller_*` or `rotor_*` nodes                                                                                                                                                                                                                                                       | `PartSpinner.cs`                                                                           |
| Turret rig          | Units with `turretAnimation` in their data: standing, the top `turret*` now and then turns and the `barrel*` nodes lift (an idle gesture); under way the barrels bob                                                                                                                                 | `TurretRig.cs`                                                                             |
| Siege rig           | The attack of a unit with a `throwing_arm` (with its `projectile`, and on a trebuchet a `sling` and `counterweight`), a `ram` (on `hanger_N` ropes) or a rack of `arrows` (beside `muzzle_N` markers)                                                                                                | `Siege/SiegeRig.cs`                                                                        |
| Wheel & track rig   | Any unit without a `run` clip that has `wheel*` or `track*` meshes: calm distance-driven wheel spin, tread scroll, and slight ground sink                                                                                                                                                            | `WheelRig.cs`, `shaders/track_tread.gdshader`                                              |
| Ship guns, idle     | Ships with `turret_N` nodes, and `barrel_N` children for the barrels (`ship.elevating(pivot)`): now and then the turrets train and the barrels rise                                                                                                                                                  | `Idle/ShipGunGesture.cs`, `Ships/ShipTurretArcs.cs`                                        |
| Funnel smoke        | Ships with `funnel_N` markers (`ship.funnel_mouth(at)`, automatic in `kit_modern.funnel`) at the smokestack tops: a light plume lying still, thick and dark under way, none once sinking                                                                                                             | `Ships/FunnelSmoke.cs`                                                                     |
| Ship fittings, idle | Ships with `hatch_N`, `periscope_N`, `elevator_N`, `ciws_N`, `lamp_N`, `ballista_N` or `oar_*` nodes (`ship.hatch_lid`, `ship.moving`, `ship.cut_deck`, `ship.ciws`, `ship.searchlight`): one gesture each, now and then                                                                             | `Idle/ShipGestures.cs`                                                                     |
| Stern lantern       | Ships with `lantern_N` markers (`ship.stern_lantern(hull.stern)`): a flickering flame                                                                                                                                                                                                                | `Ships/ShipLanterns.cs`                                                                    |
| Standing foam       | Every ship lying still: the coast's surf round its waterline                                                                                                                                                                                                                                         | `Ships/ShipLapping.cs`                                                                     |
| Truck idle          | Wheeled trucks with a `puff_1` marker (`ship.marker`) at the exhaust pipe's mouth: while standing, a few soft puffs now and then, and (an idle gesture) the front wheels (the foremost `wheel*`) steered to one side, held and straightened                                                          | `Idle/TruckExhaust.cs`, `Idle/SteerGesture.cs`                                             |
| Idle gestures       | What a standing unit now and then does: one scheduler per unit picks among the gestures its model has parts for ([README](../src/Ariel.Godot/README.md#idle-gestures))                                                                                                                               | `Idle/IdleScheduler.cs`                                                                    |
| Ride rig            | Units with `rideSway` in `unit.json` (trucks, tanks, carts, siege engines): while travelling the body rolls (everything beside `wheel*`/`track*` meshes; the whole model for a two-wheeler or one without wheels; the `rideSwayBone` of a skinned cart), dust rises behind and `whip_*` aerials lash | `Ride/`                                                                                    |
| Part spinner        | `propeller_*` and `rotor_*` turn; `radar_*` sweeps slowly about the upright                                                                                                                                                                                                                          | `PartSpinner.cs`                                                                           |
| Exhaust rig         | Units with `exhaust_<style>_N` markers (`ship.exhaust(style, at, radius, length, toward)`): flame, plume, heat shimmer, underwater glow and smoke or bubble trails, shown only while the unit travels. Styles: `early`, `jet`, `plume`, `fusion`, `wake`, `rocket`, `shimmer`                        | `Exhaust/ExhaustRig.cs`, `shaders/exhaust_flame.gdshader`, `shaders/exhaust_haze.gdshader` |
| Clips in the GLB    | Older models only: `idle`, `run`, `fortify`, `attack`, `hurt`, `die` (aliases in `UnitActor.Aliases`)                                                                                                                                                                                                | `UnitActor.Play`                                                                           |
| Fallback pose       | Any clip a model lacks: lunge, shake and fall                                                                                                                                                                                                                                                        | `UnitActor.cs`, driven by the battle playback                                              |

Paths are under `src/Ariel.Godot/`. The ship node names and attack styles are listed in
its [README](../src/Ariel.Godot/README.md#ship-animations).

### Armour panels

Metal units share one panel system, `tools/art/units/panel_plates.py`, whose look is the
assault mech's: geometry plates with dark, bevelled edges and domed rivets, never a
painted texture. A unit of another size takes `panel_plates.matched(name, extents)`,
which keeps seams, rivets and panel lengths the same on the screen. A builder that keeps
its own panel sizes calls `panel_plates.hold(name, extents)` for the mech's rivets
(`seams=True` also holds its seams to the weight of abutting plates).

The ACV (`Vehicle.plated`), the cruiser and the fighter (`kit_air.plate_up`) show the
three kinds of surface. What is painted or set onto a plated face goes out by the look's
`lift`. A steel ship takes the plates with one line,
`ship_plates.plate_ship(ship, unit, extents)`, which plates its hull, decks, deckhouses
and turrets; planking stays painted. Turrets have rivets on their top panel only, and
smoke stacks none.

Aircraft, rotorcraft and missiles only call `plate_up`: the builder's bands and arcs
then say which colour goes where, each stretch of one paint is cut into panels of the
mech's length, and the builder's small rivets give way to the plates'. Where the model
was drawn with a particular number of panels, `own_panels=True` keeps the builder's
layout instead, and `spine=True` puts a seam along the top of a body. Rotor blades and
propellers are never plated. Glass laid over a plated skin goes out by `lift_of(ship)`
and needs enough steps not to cut into the curve.

Compare units with `mise run art:unit-render -- MODEL.glb OUT.png --ppu 700`, which
draws them at one scale.

### Parts in the builder

- `ship.part(name, pivot=(x, y, z))` starts a node. Put the pivot where the part really
  turns: the hub, the axle, the hip, the knee, the oarlock. A part without a good pivot
  cannot be animated.
- A part that rides another is its child: give the parents when writing the model, so a
  shin follows its thigh.
- Name numbered parts `name_1`, `name_2`; sides `_l` and `_r`. Names already in use
  include `turret_N`, `oar_left_N`, `propeller_N`, `rotor_N`, `leg_l`, `shin_l`,
  `foot_l`, `arm_l`, `forearm_l`, `wheel_N`. Read the builder for a unit's actual names.
- `ship.marker("muzzle_1", at)` adds an empty node where shots leave from. It moves with
  the part it was added under.
- Keep everything that must not spin out of a `rotor_*` or `propeller_*` node. Start the
  next part explicitly after the blades.
- Check the pivots by turning each part before writing code: no gap may open and nothing
  may pass through the body over the motion's range.

### Code rigs

- Drive motion from node names and unit data, never from a unit's id.
- Keep the rest transform and pose relative to it.
- No allocations per frame; a unit that is not moving should not process.
- A model without the named parts keeps the fallback pose.

Sails billow without moving a node: `ship.sail` and `kit_oared.sail` store in
`TEXCOORD_1` how far each vertex moves when full (0 where it is made fast, chosen by
`pin`; give ropes and trim along an edge the same `sway`), and `Ships/SailCloth.cs` with
`shaders/sail_cloth.gdshaderinc` fills the `sail_N` meshes while the ship is under way.

`PartSpinner` is the smallest example: it finds nodes by prefix, takes the thinnest side
of each mesh as its axis and turns it about the node's origin. `ShipRig` is the full
one.

### Review

`mise run shot:anim -- NAME` records a scripted scene from `tools/shots/anim/NAME.json`
as two MP4s, close up and at gameplay zoom
([SCREENSHOTS.md](SCREENSHOTS.md#animation-clips-mise-run-shotanim)). A scene is a
scenario plus an `anim` script of moves and battles (`Debug/DebugAnimation.cs`). Add one
for each new kind of motion. Then look at the frames:

- [ ] Each part turns about its joint, with no gaps or clipping.
- [ ] Feet, wheels and hulls stay on the ground or water: no sliding, floating or
  sinking.
- [ ] The motion reads at gameplay zoom.
- [ ] Idle, move, attack and death still work, including for units without the new
  parts.
- [ ] The developer approves the clips before it is applied to more units.

______________________________________________________________________

## Checks in the game

A Blender preview does not show how a model meets the ground. Before showing one,
capture it with `mise run shot` ([SCREENSHOTS.md](SCREENSHOTS.md)):

- on flat grass and on a hill;
- close up, from the side, and at gameplay zoom;
- with each resource it can stand beside, and with the layout flipped, if it has these.

Then look at each picture:

- [ ] The ground changes softly at the base, with no slab or plinth.
- [ ] The foot is shaded and the model casts a shadow.
- [ ] Nothing floats, and no gap shows on the slope.
- [ ] It does not overlap the tile's resource.
- [ ] It reads at gameplay zoom.
- [ ] A second build writes the same GLB, byte for byte.
- [ ] `mise run test` passes.

The rules for the ground, and the code that draws it, are in [AGENTS.md](../AGENTS.md)
under "Grounding 3D Models in Terrain".
