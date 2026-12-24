"""Power-armoured infantry: a trooper in white armour with a domed helmet, great blue shoulder plates and a cannon
for each forearm."""
import math
import sys
from pathlib import Path

from numpy import cross as np_cross

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, flat, joint, lathe, place, rod, skin,  # noqa: E402
                       slab, shipkit, small_faces, squad_at, torus, unit, v3, write)

TAU = math.tau
shipkit.CELLS["paint"] = (*shipkit.CELLS["paint"][:2], (230, 227, 214), "metal")
shipkit.CELLS["light"] = (*shipkit.CELLS["light"][:2], (188, 190, 184), "metal")
small_faces(edge=.34)
PLATE = dict(width=.008, lift=.0025, seam=.0028, edge=.20)


def octa(z, hw, y0, y1, cx=.030, cy=.030, x=0.0):
    return [V(x - hw + cx, y0, z), V(x + hw - cx, y0, z), V(x + hw, y0 + cy, z), V(x + hw, y1 - cy, z),
            V(x + hw - cx, y1, z), V(x - hw + cx, y1, z), V(x - hw, y1 - cy, z), V(x - hw, y0 + cy, z)]


def figure(index):
    ship = Ship()
    ship.part("torso", pivot=(0, .235, -.005))
    # pelvis, waist and chest
    slab(ship, "light", (0, .232, -.004), (.115, .052, .082), width=.006)
    slab(ship, "paint", (0, .214, .040), (.046, .066, .024), pitch=.15, width=.005, ch=0)
    lathe(ship, "gun", (0, .248, -.008), Y, [(0, .046), (.012, .052), (.022, .040), (.040, .040)], 10,
          shades=[.5, 1, .4, .8])
    skin(ship, "paint", [octa(-.082, .070, .295, .405), octa(-.050, .106, .278, .428), octa(.030, .108, .276, .428),
                         octa(.082, .070, .296, .405)], **PLATE)
    # the breast plate
    skin(ship, "paint", [octa(.074, .062, .292, .388, .022, .022), octa(.102, .044, .306, .374, .016, .016)],
         ends=(False, True), **PLATE)
    decal(ship, "yellow", (.040, .312, .100), Z, Y, .024, .022, .006)
    decal(ship, "iron", (0, .336, .103), Z, Y, .032, .010, .004)
    for s in (1, -1):
        disc(ship, "steel", (s * .060, .378, .092), (s * .35, .2, 1), .010, 6)
    # the pack
    slab(ship, "light", (0, .360, -.108), (.125, .100, .050), width=.007)
    # the yellow collar, the dome and its visor
    lathe(ship, "yellow", (0, .416, .010), Y, [(0, .068), (.010, .072), (.024, .064), (.026, .050)], 14,
          shades=[.4, 1, 1, .4])
    head = V(0, .450, .014)
    lathe(ship, "gun", head, Y, [(-.022, .046), (.004, .050)], 12, caps=(False, False), shades=[.6, .8])
    lathe(ship, "dark", head, Y, [(-.004, .053), (.018, .053)], 14, caps=(False, False), shades=[.7, .7])
    lathe(ship, "paint", head, Y, [(.016, .058), (.036, .052), (.052, .038), (.061, .020), (.064, .001)], 14,
          shades=[.4, 1, 1, 1, 1])
    disc(ship, "yellow", head + V(0, .044, .031), (0, .75, .66), .017, 8)
    disc(ship, "amber", head + V(0, .049, .035), (0, .75, .66), .008, 5)
    # the aerial can behind the left shoulder
    can = V(.052, .418, -.090)
    lathe(ship, "light", can, Y, [(0, .020), (.072, .020), (.076, .015)], 8, shades=[.4, 1, .6])
    lathe(ship, "yellow", can, Y, [(.074, .021), (.088, .019), (.092, .006)], 8, shades=[.4, 1, .9])

    # ---- the shoulder plates, part of the torso so that the arms swing under them
    for s in (1, -1):
        roll = s * -.30
        c = V(s * .158, .425, -.004)

        def pod(x, hw_z, y0, y1):
            # across the shoulder: x out from the neck
            pts = []
            for z, y in ((-hw_z + .020, y0), (hw_z - .022, y0), (hw_z, y0 + .024), (hw_z, y1 - .036),
                         (hw_z - .036, y1), (-hw_z + .030, y1), (-hw_z, y1 - .030), (-hw_z, y0 + .020)):
                dx, dy = s * x, y
                pts.append(V(c[0] + dx * math.cos(roll) - dy * math.sin(roll),
                             c[1] + dx * math.sin(roll) + dy * math.cos(roll), c[2] + z))
            return pts

        skin(ship, "blue", [pod(-.052, .080, -.042, .056), pod(.066, .070, -.044, .038)],
             width=.009, lift=.003, seam=.0034, edge=.16)
        skin(ship, "yellow", [pod(-.064, .082, -.044, .055), pod(-.050, .084, -.046, .058)], width=.004)
        skin(ship, "yellow", [pod(-.050, .082, -.052, -.036), pod(.050, .084, -.058, -.040)], width=.003)
        decal(ship, "orange", c + V(s * .078, -.034, .046), (s, .3, .15), Y, .040, .030, .014)
        decal(ship, "iron", c + V(s * .075, .002, .004), (s, .35, 0), Y, .050, .008, .006)
        # the seam and two screws, seated on the plate's sloping crown
        def crown(x, z):
            dx, dy = s * x, .056 - (x + .052) / .118 * .018
            return V(c[0] + dx * math.cos(roll) - dy * math.sin(roll),
                     c[1] + dx * math.sin(roll) + dy * math.cos(roll), c[2] + z)

        up = unit(np_cross(crown(.03, 0) - crown(0, 0), V(0, 0, 1)))
        up = up if up[1] > 0 else -up
        decal(ship, "dark", crown(.012, 0), up, Z, .006, .100, .0025)
        for z in (-.034, .034):
            decal(ship, "steel", crown(.040, z), up, Z, .012, .012, .004)
        disc(ship, "steel", c + V(s * .028, -.042, .086), Z, .012, 6)

    # ---- the arm cannons
    for k, (s, side) in enumerate(((-1, "r"), (1, "l"))):
        shoulder = V(s * .128, .385, .000)
        elbow = V(s * .178, .292, .004)
        ship.part(f"arm_{side}", pivot=shoulder)
        joint(ship, shoulder, X, .032, .030, body="gun", rim="light", faces=(s,), sides=8)
        chunk(ship, "light", shoulder + V(s * .014, -.012, 0), elbow, (.022, .024), width=.005)
        ship.part(f"forearm_{side}", pivot=elbow)
        aim = unit(V(0, -.16, 1))
        root = elbow + V(s * .012, -.006, -.030)
        tip = barrel(ship, root, aim, [("paint", .000, .086, .052), ("yellow", .084, .102, .058),
                                       ("light", .100, .150, .049), ("yellow", .148, .162, .047),
                                       ("gun", .160, .205, .031), ("gun", .203, .236, .037)], sides=9, bore=.024)
        ship.marker(f"muzzle_{index * 2 - 1 + k}", tip)
        slab(ship, "light", root + aim * .060 + V(s * .046, .006, 0), (.030, .052, .072), pitch=-.16, width=.005, ch=0)
        decal(ship, "yellow", root + aim * .066 + V(s * .062, .012, 0), (s, 0, 0), Y, .024, .020, .005)
        joint(ship, elbow + V(s * .038, .024, -.046), X, .026, .012, body="gun", rim="gun", faces=(s,), sides=8)

    # ---- the legs
    for s, side in ((-1, "r"), (1, "l")):
        hip = V(s * .062, .230, -.006)
        knee = V(s * .088, .140, .014)
        ankle = V(s * .094, .052, -.004)
        ship.part(f"leg_{side}", pivot=hip)
        joint(ship, hip, X, .030, .026, body="gun", rim="gun", faces=(s,), sides=8)
        chunk(ship, "paint", hip + V(s * .008, -.008, 0), knee + V(0, .022, -.004), (.031, .036), (.026, .032),
              width=.006)
        ship.part(f"shin_{side}", pivot=knee)
        joint(ship, knee, X, .027, .036, body="light", rim="gun", faces=(s,), sides=8)
        slab(ship, "paint", knee + V(0, .002, .032), (.046, .040, .020), pitch=-.1, width=.005, ch=0)
        chunk(ship, "gun", knee + V(0, -.016, -.006), ankle + V(0, .012, -.008), (.020, .020), width=.005, ch=0)
        chunk(ship, "paint", knee + V(0, -.028, .012), ankle + V(0, .020, .006), (.031, .030), (.040, .038),
              width=.007)
        chunk(ship, "yellow", ankle + V(0, .020, .006), ankle + V(0, .006, .008), (.043, .041), width=.003, ch=0)
        ship.part(f"foot_{side}", pivot=ankle)
        joint(ship, ankle, X, .022, .040, body="gun", rim="light", faces=(s,), sides=8)
        x = ankle[0]
        slab(ship, "gun", (x, .011, .014), (.082, .022, .128), width=.004, ch=0)
        slab(ship, "paint", (x, .036, .030), (.070, .034, .078), pitch=.22, width=.006)
        slab(ship, "yellow", (x, .020, .080), (.046, .018, .016), width=.003, ch=0)
        slab(ship, "light", (x, .034, -.034), (.058, .032, .040), width=.005, ch=0)
    ship.part("torso")
    return ship


YAW = 242
trooper = figure(1)
parents = {}
for side in "rl":
    parents.update({f"arm_{side}": "torso", f"forearm_{side}": f"arm_{side}", f"shin_{side}": f"leg_{side}",
                    f"foot_{side}": f"shin_{side}"})
write(trooper, "power_armored_infantry", parents)
