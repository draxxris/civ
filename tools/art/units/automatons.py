"""Automatons: a spindly clockwork rifleman with a lantern-like head in a brass cage ring, one great lens, a blue
breastplate and a rifle held across the body."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit_mechs import (Ship, V, X, Y, Z, barrel, chunk, decal, disc, flat, joint, lathe, place, rod, skin,  # noqa: E402
                       shift, slab, shipkit, small_faces, squad_at, torus, unit, v3, write)

TAU = math.tau
shipkit.CELLS["paint"] = (*shipkit.CELLS["paint"][:2], (236, 230, 204), "metal")
shipkit.CELLS["light"] = (*shipkit.CELLS["light"][:2], (192, 190, 180), "metal")
shipkit.CELLS["brown"] = (*shipkit.CELLS["brown"][:2], (176, 112, 60), "grain")
shipkit.CELLS["glass"] = (*shipkit.CELLS["glass"][:2], (60, 116, 156), "glow")
small_faces(edge=.40)


def limb(ship, cell, a, b, r, sides=8):
    """A thin pole with a darkened collar at each end."""
    a, b = v3(a), v3(b)
    d = b - a
    n = float((d @ d) ** .5)
    lathe(ship, cell, a, d, [(0, r * .8), (n * .06, r), (n * .94, r), (n, r * .8)], sides, shades=[.35, 1, 1, .35],
          caps=(False, False))


def knuckle(ship, at, r, band="yellow"):
    """A bead joint: a dark ball with a ring round it, on the x axis."""
    at = v3(at)
    lathe(ship, "gun", at, X, [(-r * 1.1, r * .55), (-r * .7, r), (r * .7, r), (r * 1.1, r * .55)], 10,
          shades=[.45, 1, 1, .45])
    lathe(ship, band, at, X, [(-r * .28, r * 1.08), (r * .28, r * 1.08)], 10, caps=(False, False))


def figure(index):
    ship = Ship()
    ship.part("torso", pivot=(0, .255, 0))
    # the hip disc and the waist
    lathe(ship, "gun", (0, .232, 0), Y, [(0, .028), (.012, .040), (.020, .036)], 14, shades=[.5, 1, .5])
    lathe(ship, "yellow", (0, .250, 0), Y, [(0, .046), (.006, .056), (.024, .054), (.030, .040)], 16,
          shades=[.4, 1, 1, .5])
    lathe(ship, "dark", (0, .280, 0), Y, [(0, .026), (.010, .020), (.020, .028), (.032, .022)], 10,
          shades=[.5, 1, .6, 1])

    # the blue breastplate: narrow at the belly, broad at the shoulders
    def sec(y, hw, zb, zf, c=.018):
        return [V(-hw + c, y, zf), V(hw - c, y, zf), V(hw, y, zf - c), V(hw, y, zb + c), V(hw - c, y, zb),
                V(-hw + c, y, zb), V(-hw, y, zb + c), V(-hw, y, zf - c)]

    skin(ship, "blue", [sec(.308, .036, -.032, .040, .012), sec(.352, .066, -.044, .062), sec(.412, .058, -.040, .042)],
         width=.006, lift=.002, seam=.0026, edge=.14)
    for s in (1, -1):
        disc(ship, "steel", (s * .032, .390, .0535), (0, .32, 1), .0065, 6)
    decal(ship, "yellow", (.034, .337, .0565), (.25, -.35, 1), Y, .018, .022, .004)
    # the collar and neck
    lathe(ship, "yellow", (0, .410, .004), Y, [(0, .036), (.006, .042), (.020, .040), (.024, .030)], 14,
          shades=[.4, 1, 1, .5])
    lathe(ship, "gun", (0, .430, .004), Y, [(0, .020), (.022, .018)], 10, caps=(False, False), shades=[.5, .9])

    # ---- the head: a round lantern in a cage ring under a yellow cap
    ship.part("head", pivot=(0, .448, .004))
    head = V(0, .502, .006)
    lathe(ship, "paint", head, Y, [(-.058, .022), (-.050, .040), (-.032, .058), (-.006, .067), (.000, .062),
                                   (.006, .067), (.030, .058), (.046, .040), (.055, .016)], 18,
          shades=[.5, .85, 1, .9, .45, .9, 1, 1, .9])
    torus(ship, "paint", head + V(0, .032, 0), Y, .075, .0080, 24, 6)
    for k in range(4):
        a = TAU * k / 4 + TAU / 8
        d = V(math.sin(a), 0, math.cos(a))
        rod(ship, "light", head + d * .050 + V(0, .038, 0), head + d * .074 + V(0, .032, 0), .005, 6)
        rod(ship, "light", head + d * .064 + V(0, -.020, 0), head + d * .075 + V(0, .028, 0), .0042, 5)
    lathe(ship, "gun", head, Y, [(.052, .022), (.064, .022)], 12, caps=(False, False), shades=[.5, .9])
    lathe(ship, "yellow", head, Y, [(.062, .040), (.070, .042), (.082, .032), (.090, .016), (.092, .001)], 16,
          shades=[.45, 1, 1, 1, 1])
    lens = head + V(0, -.006, .054)
    lathe(ship, "gun", lens, Z, [(0, .040), (.016, .038), (.022, .030), (.017, .025)], 18, shades=[.4, 1, .8, .3],
          caps=(False, False))
    lathe(ship, "dark", lens, Z, [(.012, .026), (.019, .019)], 16, shades=[.6, 1], caps=(False, False))
    lathe(ship, "glass", lens, Z, [(.019, .019), (.025, .012), (.027, .001)], 16, shades=[.8, 1, 1], caps=(False, False))
    disc(ship, "white", lens + V(.007, .008, .028), Z, .0045, 6)
    for s in (1, -1):
        disc(ship, "light", head + V(s * .065, -.008, 0), (s, 0, 0), .016, 8)

    # ---- arms, and the rifle they hold across the body
    butt, muzzle_end = V(-.078, .372, .040), V(.128, .250, .265)
    aim = unit(muzzle_end - butt)
    grips = {"r": butt + aim * .085 + V(-.008, -.016, -.004), "l": butt + aim * .185 + V(.012, -.022, -.004)}
    for s, side in ((-1, "r"), (1, "l")):
        shoulder = V(s * .082, .386, .000)
        elbow = V(s * .108, .298, .008 if s < 0 else .040)
        hand = grips[side]
        ship.part(f"arm_{side}", pivot=shoulder)
        joint(ship, shoulder, X, .026, .018, body="light", rim="gun", faces=(s,), sides=10)
        limb(ship, "light", shoulder + V(s * .012, -.010, 0), elbow, .0105)
        ship.part(f"forearm_{side}", pivot=elbow)
        knuckle(ship, elbow, .016, "paint")
        limb(ship, "paint", elbow, hand, .0095)
        slab(ship, "gun", hand, (.026, .030, .030), width=.003, ch=0)
        for k in (-1, 0, 1):
            slab(ship, "iron", hand + V(0, -.012, k * .010), (.030, .012, .007), width=.002, ch=0)

    ship.part("rifle", pivot=grips["r"])
    up = unit(Y - aim * aim[1])

    def along(t, h=0.0):
        return butt + aim * t + up * h

    chunk(ship, "brown", along(0, -.010), along(.075, -.002), (.009, .030), (.008, .018), width=.003, ch=0)
    chunk(ship, "brown", along(.070, -.004), along(.185, -.004), (.011, .016), width=.003, ch=0)
    chunk(ship, "light", along(.078, .012), along(.215, .012), (.012, .014), width=.004)
    slab(ship, "orange", along(.150, -.020), (.016, .016, .040), pitch=.45, yaw=.5, width=.002, ch=0)
    decal(ship, "iron", along(.120, .026), up, aim, .012, .050, .005)
    tip = barrel(ship, along(.205, .008), aim, [("gun", 0, .070, .0125), ("iron", .068, .130, .0085)], sides=8,
                 bore=.0045)
    ship.marker(f"muzzle_{index}", tip)
    decal(ship, "iron", along(.325, .022), up, aim, .006, .012, .014)

    upper = ["torso", "head", "rifle"] + [f"{n}_{side}" for n in ("arm", "forearm") for side in "rl"]
    shift(ship, upper, (0, .052, 0))

    # ---- the legs
    for s, side in ((-1, "r"), (1, "l")):
        hip = V(s * .040, .292, 0)
        knee = V(s * .054, .170, .004)
        ankle = V(s * .060, .050, -.002)
        ship.part(f"leg_{side}", pivot=hip)
        knuckle(ship, hip, .016)
        limb(ship, "paint", hip, knee, .0115)
        ship.part(f"shin_{side}", pivot=knee)
        knuckle(ship, knee, .017)
        limb(ship, "light", knee, ankle, .0105)
        lathe(ship, "gun", knee + (ankle - knee) * .28, ankle - knee, [(0, .0135), (.014, .0135)], 8,
              caps=(False, False))
        ship.part(f"foot_{side}", pivot=ankle)
        joint(ship, ankle, X, .020, .022, body="light", rim="yellow", faces=(s,), sides=10)
        x = ankle[0]
        slab(ship, "gun", (x, .008, .014), (.050, .016, .088), width=.003, ch=0)
        slab(ship, "paint", (x, .029, .022), (.044, .028, .062), pitch=.20, width=.004)
        slab(ship, "yellow", (x, .016, .057), (.030, .012, .010), width=.002, ch=0)
    ship.part("torso")
    return ship


YAW = 276
trooper = figure(1)
parents = {"head": "torso", "rifle": "forearm_r"}
for side in "rl":
    parents.update({f"arm_{side}": "torso", f"forearm_{side}": f"arm_{side}", f"shin_{side}": f"leg_{side}",
                    f"foot_{side}": f"shin_{side}"})
write(trooper, "automatons", parents)
