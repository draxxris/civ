# Quaternius Ultimate Stylized Nature conversion report

The pack's trees are no longer shipped: tools/art/tree_models.py grows the trees of these sets (mise run art:trees).
Their entries were removed from this report; the totals at its end are from the original conversion.

Source archive: `Ultimate Stylized Nature - May 2022-20261014T154712Z-1-001.zip`.
Source FBX and texture files are read from the extracted pack directory; the archive is not shipped.
Licence: Quaternius pack `License.txt` states CC0 1.0 Universal (public domain dedication).
The previous 138,824,120-byte export repeated high-entropy 512 × 512 bark albedo and normal PNGs in each tree GLB; inspected GLBs had no unused FBX images.

Only referenced albedo textures are embedded; bark and rock textures are at most 256 × 256, while alpha-cutout PNGs are at most 512 × 512.
Bark normal maps are omitted because sub-pixel props do not benefit from their extra data and decode cost.

GLB JSON is checked for embedded albedo-only images; cutout materials are written as `MASK` with cutoff 0.5.

## swamp

3 models; 1,044 total triangles.

- `Grass_Large` — `FBX/Grass_Large.fbx`; 108 → 108 triangles; Y-up bounds 0.150 × 0.103 × 0.105; textures: Grass.png 512×512; output `src/Ariel.Rules/World/art/scatter/swamp/Grass_Large.glb` (203,040 bytes).
- `Grass_Large_Extruded` — `FBX/Grass_Large_Extruded.fbx`; 516 → 516 triangles; Y-up bounds 0.150 × 0.102 × 0.100; textures: Grass.png 512×512; output `src/Ariel.Rules/World/art/scatter/swamp/Grass_Large_Extruded.glb` (237,308 bytes).
- `Plant_1` — `FBX/Plant_1.fbx`; 420 → 420 triangles; Y-up bounds 0.150 × 0.083 × 0.145; textures: Flowers.png 512×512; output `src/Ariel.Rules/World/art/scatter/swamp/Plant_1.glb` (158,248 bytes).

## oasis

1 models; 276 total triangles.

- `Bush_Large` — `FBX/Bush_Large.fbx`; 276 → 276 triangles; Y-up bounds 0.170 × 0.109 × 0.065; textures: Bush_Leaves.png 512×512, Flowers.png 512×512; output `src/Ariel.Rules/World/art/scatter/oasis/Bush_Large.glb` (65,808 bytes).

## rocks

5 models; 1,330 total triangles.

- `Rock_1` — `FBX/Rock_1.fbx`; 228 → 228 triangles; Y-up bounds 0.105 × 0.160 × 0.131; textures: Rocks.png 256×256; output `src/Ariel.Rules/World/art/scatter/rocks/Rock_1.glb` (106,308 bytes).
- `Rock_2` — `FBX/Rock_2.fbx`; 202 → 202 triangles; Y-up bounds 0.150 × 0.160 × 0.153; textures: Rocks.png 256×256; output `src/Ariel.Rules/World/art/scatter/rocks/Rock_2.glb` (105,288 bytes).
- `Rock_3` — `FBX/Rock_3.fbx`; 712 → 300 triangles; Y-up bounds 0.103 × 0.160 × 0.107; textures: Rocks.png 256×256; output `src/Ariel.Rules/World/art/scatter/rocks/Rock_3.glb` (108,560 bytes).
- `Rock_4` — `FBX/Rock_4.fbx`; 456 → 300 triangles; Y-up bounds 0.064 × 0.160 × 0.060; textures: Rocks.png 256×256; output `src/Ariel.Rules/World/art/scatter/rocks/Rock_4.glb` (109,400 bytes).
- `Rock_5` — `FBX/Rock_5.fbx`; 632 → 300 triangles; Y-up bounds 0.123 × 0.160 × 0.126; textures: Rocks.png 256×256; output `src/Ariel.Rules/World/art/scatter/rocks/Rock_5.glb` (114,948 bytes).

## Triangle-budget misses

- `swamp/Grass_Large_Extruded`: 516 triangles exceeds 300; Plant and grass geometry was kept intact.
- `swamp/Plant_1`: 420 triangles exceeds 300; Plant and grass geometry was kept intact.

Total GLB output: 67 files, 27,440,824 bytes.
Pack root used for this conversion: `/tmp/civ-nature-src/Ultimate Stylized Nature - May 2022` (ignored work directory only).
