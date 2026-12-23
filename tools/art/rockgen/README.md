# rockgen: stylised rocks from a few planes

Rocks for the map: stumps, pillars, clusters, quarry faces and loose cut blocks, in many unique variants and several materials. No
asset is reused, and nothing here derives from a third-party model or texture.

```sh
mise run art:rocks -- milestone7 /var/tmp/ariel/rocks/m7        # build a named set (sets.py): mesh, normal map, colour per material, masks
mise run art:rocks-preview -- /var/tmp/ariel/rocks/m7 out.png   # contact sheet in Blender
```

## Method

1. **Shape** (`shapes.py`, `solid.py`). Every rock is built from one piece: an irregular prism of 5 to 7 sides that tapers upward,
   whose sides usually bend at a knee partway up, with a tilted top ringed by a wide, uneven chamfer. A stump is one such piece with
   upright foot stones leaning into it; a pillar is a tall one; a cluster is 3 or 4 thick columns of nearly equal height, each with
   foot stones that step down outward; a quarry face is three benches of squared four-sided blocks in rows with straight fronts, each bench higher than the last, a few cut down to half height; every block stands apart by an open joint of a few per cent of its width, over a low base that closes the joint's bottom, with a back wall behind the last bench, its own wide bevels, chips and faint vertical tool marks, and its own value. A draw that does not hold together (`sound.py`: every foot overlaps what stands before it by a fifth of its volume, columns touch all the way up) is passed over for the next, deterministically. The **low mesh** is the faces left
   outside the other pieces, found by clipping convex polygons: no hidden faces, nothing under the ground.
2. **Surface** (`field.py`). The finished surface is an implicit field: a smooth maximum of the planes with hardly any softening, so faces stay flat
   up to their edges; each bevel is a real narrow flat plane of its own; a smooth minimum over the pieces of a cluster; on quarry blocks, faint vertical tool marks; and a faint swell and dip of the faces.
3. **Bake** (`bake.py`). Each face of the low mesh is one island, upright in the atlas, padded by the same surface continued. For every
   texel the baker moves the face's point onto the field's surface and writes the surface normal in the face's frame, plus masks
   (bevel, occlusion, face tone, piece, position). Nothing is ray cast and nothing is sampled by noise
   textures, so a texel is exact at any atlas size, and the same on every run on one machine.
4. **Paint** (`materials.py`). A material turns masks into colour: faces of slightly different tone, brushed patches of value, a finer layer of flecks and strokes, a thin broken pale line on the bevels (cut blocks: each piece its own value and its own marble cut, joints shaded deeper), an olive tint rising from the foot; salt is banded with white (`bands`); marble is the approved picture, a different cut for every piece, sandstone has strata, and obsidian breaks in shells: hollows of differing tone with ripples sweeping out from the blow, which bend its normal map too, on a glossier surface (`roughness`). No cracks: they did not convince, and the code was removed.
   **Glass is scooped** (`knapped.py`, sets with `scooped`): in place of steps 1 to 3 every piece gets shell-shaped scars as real hollows
   in a simplified mesh, whose page is baked from the exact shape. The raw obsidian resource is made of the same chunks.
   The salt resource (`tools/art/resources/salt.py`) cuts its own crystals and has them baked and painted here, in the quarry's salt.
5. **Export** (`export.py`). `set.obj` with one object per rock and UVs, `colour_MATERIAL.png` and `normal_MATERIAL.png` (OpenGL, tangent),
   `set.json`, and `masks.npz` for further paint.

Units: a rock is about one unit across; scale it in the engine. Floors lie 0.03 under the ground.
