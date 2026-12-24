"""The nose and cab floor shared by the two wartime trucks (halftrack and motorised infantry): long hood, upright grille,
arched front wings, bell headlamps, running boards and a curved bumper."""
from __future__ import annotations

from kit_vehicles import V

FRONT_Z, WHEEL_R, WHEEL_X = 1.21, 0.31, 0.46


def nose(v, hood, flank, wing, trim, bumper, step, grille="cream"):
    """Everything ahead of the windscreen (z = 1.20), with the front axle at FRONT_Z. `flank` paints the hood's sides."""
    def ring(low, waist, shoulder, top, half):
        return [(0, low), (half - .03, low), (half, low + .05), (half, waist), (half * .80, shoulder), (0, top)]

    v.loft([(1.18, ring(.66, 1.04, 1.18, 1.24, .35)), (1.82, ring(.60, .92, 1.04, 1.09, .25))],
           ["iron", "iron", flank, hood, hood], caps=(hood, grille))
    v.beam(hood, V(0, 1.245, 1.19), V(0, 1.095, 1.81), .025, .018)
    for s in (1, -1):
        for k in range(8):
            z = 1.29 + k * .045
            v.block(flank, s * (.335 - k * .007), s * (.362 - k * .010), .84, .96, z, z + .018)

    # grille shell and bars
    v.block(grille, -.245, .245, .60, 1.06, 1.80, 1.86)
    v.block(grille, -.19, .19, 1.06, 1.105, 1.80, 1.855)
    v.block("iron", -.20, .20, .64, 1.02, 1.855, 1.866)
    for k in range(9):
        x = -.18 + k * .045
        v.block("grey", x - .009, x + .009, .64, 1.02, 1.862, 1.875)

    arch = [(1.82, .57), (1.70, .72), (1.48, .80), (1.16, .80), (.94, .70), (.82, .52)]
    for s in (1, -1):
        for (z0, y0), (z1, y1) in zip(arch[:-1], arch[1:]):
            v.hexa(wing, [V(s * .27, y0, z0), V(s * .60, y0 - .02, z0), V(s * .60, y1 - .02, z1), V(s * .27, y1, z1)],
                   [V(s * .27, y0 + .10, z0), V(s * .56, y0 + .065, z0), V(s * .56, y1 + .065, z1), V(s * .27, y1 + .10, z1)])
            v.rod(trim, V(s * .60, y0 - .01, z0), V(s * .60, y1 - .01, z1), .022, 5)
        # bell headlamp on the wing, small lamp beside it, orange marker
        v.lathe(V(s * .35, .93, 1.66), (0, 0, 1), [(0, 0, None), (.04, .06, grille), (.11, .095, grille), (.17, .092, grille),
                                                    (.175, .07, "grey"), (.19, 0, "lens")], 12)
        v.rod("grey", V(s * .35, .80, 1.73), V(s * .35, .87, 1.74), .025, 6)
        v.lathe(V(s * .50, .86, 1.64), (0, 0, 1), [(0, .035, None), (.04, .045, grille), (.045, 0, "lens")], 8)
        v.lathe(V(s * .53, .80, 1.55), (0, 1, 0), [(0, .03, None), (.03, .028, "orange"), (.045, 0, "orange")], 8)
        # bumper, curving back at the ends
        v.beam(bumper, V(0, .53, 1.99), V(s * .48, .53, 1.98), .07, .11)
        v.beam(bumper, V(s * .48, .53, 1.98), V(s * .66, .53, 1.86), .07, .11)
        v.block("iron", s * .17, s * .23, .48, .56, 1.55, 1.97)
        v.path("iron", [V(s * .17, .55, 1.99), V(s * .17, .55, 2.06), V(s * .17, .47, 2.05), V(s * .17, .47, 2.0)], .016, 5)
        # running board and its riser
        v.block(step, s * .42, s * .62, .44, .50, .66, .96)
        v.block(step, s * .40, s * .50, .50, .66, .68, .92)
        for x in (.49, .56):
            v.block("iron", s * (x - .01), s * (x + .01), .50, .508, .68, .94)


def chassis(v, rear, axles):
    for s in (1, -1):
        v.block("iron", s * .17, s * .25, .40, .56, rear, 1.60)
    for z in (rear + .08, -.20, .45, .95):
        v.block("iron", -.22, .22, .42, .52, z - .04, z + .04)
    for z in axles:
        v.rod("iron", V(-.40, WHEEL_R, z), V(.40, WHEEL_R, z), .05, 8)
        v.block("iron", -.12, .12, WHEEL_R - .09, WHEEL_R + .09, z - .09, z + .09)
