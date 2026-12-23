# Resource concepts

Redesigns of the map resource models, drawn by an image model from a grey-background render of the model as it stood.
They are paid for and cannot be drawn again the same way, so every one is kept, chosen or not.

Each folder is one resource, or one improvement (`improvement_*`):

- `before.png`: the model the concepts started from (`mise run art:resource-sheet -- NAME OUT.png`).
- `option*.jpg`: the concepts, untouched.
- `grid*.jpg`: four concepts in one image, a 2x2 grid (`--grid`), read left to right, top to bottom.
- `muse*.webp`: a grid drawn by a second image model: `muse1` repeats the prompt of `grid1` to compare the two; later ones are
  new designs.
- `manifest.jsonl`: the model, prompt and cost of each.

`mise run art:resource-concepts -- NAME --subject TEXT --direction TEXT [--direction TEXT ...]` draws one concept per
direction and saves it here. Models are then built by hand in `tools/art/resources` from the chosen concept.

`--works crops|ground` picks the rules for an improvement. `crops` (the default) asks for rows of plants; `ground` is for
workings or an enclosure that grow nothing (mines, quarry, pasture, camp): bold simple shapes built straight onto the
ground, no slab, a clear open spot for the tile's own resource, no people or animals.

`--works water` is for boats and platforms at sea (offshore platform, extraction facility, fishing and whaling boats): the
vessel or platform floats or stands in open sea, with no earth, shore, dock or solid block of water under it (at most a
small wake or ripple), each boat large and complete on its own with none overlapping another, a clear spot for the
tile's sea resource, no people and no animals.

`--works buildings` is for settlements, workshops and mills: a close group of a few bold buildings with strong roofs, each
on its own small footing, with no shared slab.

`--grid --no-reference` is for the animal resources (cow, deer, horse, ivory, pig, sheep, fur). The image model knows the
animals, so nothing is rendered or sent: no `before.png`, no reference images, and the prompt describes the 2x2 layout
itself. The animal rules ask for a small free-standing group (about three, elephants two or three) in varied poses, each
animal clear of the others with legs readable, correct anatomy, no busy fur or fine hair, and nothing else: no fences,
troughs, barns, saddles, people, bones, hides or tusk piles, no base or slab under them. `--print-prompt` shows the prompt
and draws nothing.

`minerals/` is the shared design for the common minerals (uranium, iron, copper, lead, gold, bauxite, coal): `source.png` is a
grey outcrop built from generated rocks (`cluster_1`, `stump_6`, `stump_5`, `stump_3` of the `milestone7` set, granite, 50
degrees down), the reference for Muse Image 2. `muse1` is four arrangements with gold, `muse2` the same four with coal, read
left to right, top to bottom. The top left design was chosen, and
`muse3` (iron, lead, silver, copper) and `muse4` (gold, coal, bauxite, uranium) draw it with each mineral.

`salt/` has no `before.png`: the present model would have held the new one back. Muse Image 2 was sent an empty patch of desert
(`ground-ref.jpg`) and a mineral outcrop for its finish (`finish-ref.jpg`).
The bottom left design, the ridges, was chosen (`ridges-ref.jpg`). `muse2` adds pink salt to its crust, which would be hard to see
in pure white on desert and plains (`plains-ref.jpg`): a scatter of grains on the left, swirls on the right. The scatter is the one to build.

`mine-carts/` has concepts for the ore cart that replaced the heap of dirt and ore at each mine. The cart is part of the
mine model; the chunks it carries are separate meshes, one set per mineral, shown by the tile's mineral (plain grey rock when
it has none). Muse Image 2 drew each from an in-game shot of the present mine (`mine-ref.jpg`, `shaft-ref.jpg`,
`modern-ref.jpg`), always loaded with gold so the designs compare:
`muse1` is the mine's wooden hand cart, `muse2` the shaft mine's iron-bound tub on a short rail, `muse3` the modern mine's steel
wagon, each a 2x2 grid of four designs read left to right, top to bottom. `muse4` is nine loads in one wooden cart
(`cart-ref.jpg`, a cell of `muse1`, and `minerals-ref.jpg`, the mineral models): iron, lead, silver, copper, gold, coal, bauxite,
uranium, gems.

Chosen carts: `muse1` top left for the mine, `muse2` bottom right for the shaft mine, without the rail and without the lever, and `muse3`
bottom right for the modern mine. The loads are to be heaped above the rim, the gold as round nuggets like the resource's, and the
uranium and gems as fewer, bigger crystals than in `muse4`.

They are built: `carts.py` in tools/art/improvements_blender has the three carts, and `loads.py` their loads, made from the shapes and
paint of the resource models. The mine has loads for iron, lead, silver, copper, gold, coal and gems, the other two also for bauxite and
uranium; every other resource, or none, gets grey rock. Bauxite is streaked with rust, unlike in `muse4`. The game's shader for
improvements knows no metal, so the metals shine less in a cart than in the ground.
