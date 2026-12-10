# Unit style guide

Rules for the new unit models and the concept art they start from. The first use is the
five-unit pilot: warrior, horse archer, catapult, galley and tank. Gameplay facts per unit
come from `docs/unit-art-inventory.md`. The old converted models and their renders are never
a reference for these designs.

## Direction

Stylized, bright and high-contrast. The figures look hand-painted: simple sculpted forms,
soft painted gradients, saturated color and clean, readable shapes. The world is sunny and
clear, not gritty.

The look is described in words only. The two store listings the user pointed to
(a stylized nature pack and a stylized modular human, both on Fab) set the mood: bright
painterly greens and blues, chunky clumped foliage and simple faceted rock for terrain;
smooth hand-painted skin, hair sculpted in big clumps and large expressive eyes for people.
Their images are never given to an image or 3D generator: the listings forbid use with AI,
and copying them would defeat the point of original art.

## Readability comes first

At the default play camera a unit is about 20 to 30 pixels tall, so the design must work
at that size before any detail matters.

- **Silhouette:** each unit is recognizable from its outline alone. The weapon or tool, a
  hat or helmet, and the mount or vehicle shape carry the identity.
- **Proportions:** heroic and slightly exaggerated, about 5 heads tall. Head, hands, feet
  and weapon are about 1.3 times realistic size. No thin parts: spears, bows, oars and
  barrels are thick enough to survive at 20 pixels.
- **Pose:** a confident, readable stance; weapons held away from the body.
- **Detail:** large shapes and color blocks first. No fine detail smaller than about a
  twentieth of the figure's height: it will not show and it confuses the 3D generator.

## Color

- **Palette:** bright and saturated, with strong value contrast between neighbouring parts
  (light tunic against dark belt, bright metal against a dark shaft). Avoid mid-grey and
  muddy browns as large areas; wood is warm orange-brown, metal is cool blue-grey with a
  bright highlight.
- **Shading:** soft hand-painted gradients and a light top-down highlight in the texture.
  No baked hard shadows, no ambient-occlusion grime, no photo textures.
- **Owner color:** the banner above every military unit shows its player, and the unit's
  main garment or surface shows it too, large enough to read at play distance: a tunic,
  coat or cloak for people, a saddle blanket for mounts, a sail for ships, a hull or turret
  panel for vehicles. Concept art paints that area one strong, saturated color (the
  warrior's tunic is red, the horse archer's coat and saddle blanket are blue), and nothing
  else on the unit uses that color. The 3D model gives the area its own material named
  `owner`, so the game can recolor it for each player.
- **Against the terrain:** units stay brighter and more saturated than the ground around
  them, so they pop off grass, sand and snow.

## Concept images for the 3D generator

Each concept is made to be turned into a mesh by image-to-3D (Hunyuan3D, TRELLIS or Tripo),
so it follows these rules:

- One subject, whole, centered, on a plain light-grey background.
- A three-quarter front view at eye level. People stand in a relaxed A-pose with arms
  slightly away from the body and legs apart, the weapon held clear of the body.
- Even, soft studio light. No ground shadow, motion blur, depth of field, text or frame.
- Where the generator can, also a front, side and back turnaround sheet of the same design.
- Square image, at least 1024 pixels.

## Prompt template

Every concept prompt uses the same frame, filled in per unit:

```text
Stylized hand-painted 3D game character concept, bright saturated colors, high contrast,
clean simple shapes, soft painted gradients, heroic proportions about 5 heads tall with
slightly oversized head, hands and weapon. Subject: {subject}. Era: {era}.
Holding: {equipment}. Wearing: {clothing}. The {owner area} is plain bright {owner color};
nothing else is {owner color}.
{design notes}
Single full-body figure, three-quarter front view, relaxed A-pose, weapon held clear of the
body, plain light grey background, soft even studio lighting, no ground shadow, no text.
```

After the first concept is approved, it is passed to the image generator as the style
reference for every later unit, so the set stays consistent.

## 3D budgets and rig

| Unit kind | Triangles | Texture | Rig |
|---|---|---|---|
| Person | 3,000 to 6,000 | one 1024 atlas | shared human skeleton |
| Rider and mount | 8,000 to 12,000 | one 1024 atlas | human plus horse skeleton |
| Siege engine, vehicle | 4,000 to 8,000 | one 1024 atlas | none: rigid moving parts |
| Ship | 5,000 to 10,000 | one 1024 atlas | none: rigid moving parts |

Every unit has the six clips the game plays: `idle`, `run`, `fortify`, `attack`, `hurt`
and `die`. Weapons are separate meshes attached to hand bones, so variants can swap them.

## The five pilot units

Briefs hold gameplay facts and original design intent only.

| Unit | Inventory facts | Brief | Owner area |
|---|---|---|---|
| Warrior | starting unit, melee, club or axe | Barefoot early fighter with a big wooden club, red hide tunic, short messy hair, tooth necklace; no shield. | hide tunic |
| Horse Archer | classical, mounted, bow | Light rider in a blue quilted coat on a sturdy horse with a blue saddle blanket, short curved bow held up, quiver at the hip; padded cap. | coat and saddle blanket |
| Catapult | classical, siege, wheeled | Onager-style torsion engine on a four-wheeled timber frame: the throwing arm pivots in a twisted rope skein, a padded crossbar at the front stops it, a stone sits in a sling at its tip, and a rope runs from a rear geared winch drum to the arm's tip. Iron bands at the joints. | a large pennant on top of the frame |
| Galley | ancient, sea, oared | Short broad open boat, one square sail, a row of thick oars a side, raised curved stern. | the sail |
| Tank | industrial, tracked | Boxy early tank with a single turret whose long barrel reaches well past the front of the hull, and chunky tracks; rivets drawn as a few big bolts, worn edges. | the turret and hull side panels |

Design notes stay open for change: these are starting points for the first concepts, to
adjust once you see them.
