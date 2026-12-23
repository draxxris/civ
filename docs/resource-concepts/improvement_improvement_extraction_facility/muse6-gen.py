import subprocess,os,sys
D="/home/gordon/workspace/civ/.claude/worktrees/agent-ab68ed6230957ac74/docs/resource-concepts/improvement_improvement_extraction_facility"; T="/var/tmp/ariel/next-concepts/six/"
pre=sys.argv[1]
p="""Draw one image, divided into a 2x2 grid of four equal cells separated by thin straight white lines, all four cells fully visible. It is concept art for a 3D model on a strategy game map: a far-future offshore works that extracts methane and oil from the sea floor. Every cell shows one drawing, large and centred, wholly inside the cell, seen from a high camera angle (50 degrees down), on plain calm blue sea water, with a soft shadow falling to the lower right.
The first reference image is an exact layout sketch: every cell has exactly this arrangement, seen from exactly this angle: ONE big ring of thick pipe lying low on the water, held up by SIX small orange floats spaced round it, enclosing a very wide, completely EMPTY open water disc in the middle. ONE single compact red and white building stands at the left side of the ring, sitting on the ring's line, not inside it. One ring, one building, nothing else: no second building, nothing in the middle. The pipe is a round tube with a rounded section, not a flat band or road. Keep the pipe ring low and keep its wide open middle.
The second reference image shows an older design: take only its red and white checked paint, yellow machines and finish from it. Ignore its design, its round drum shape and its ice rocks.
White foam only where a float meets the water. No water block, no island, no base slab, no ship, no ice, no oil film, no smoke.
Top left cell: the building is a round red and white checked drum with a small white dome on top; the ring is one single thick grey pipe.
Top right cell: the building is a square red and white checked house with yellow machines and a crane arm; the ring is made of two thick parallel grey pipes side by side, with small valve wheels.
Bottom left cell: the building is a pair of white tanks with red checked bands, beside a small control cabin; the ring is one thick grey pipe with valve wheels.
Bottom right cell: the building is a tall red and white checked derrick-like tower on a low block with a short flare pipe; the ring is one thick grey pipe with a larger pump float at each corner.
The pipes and floats are low; only the building is up to twice as high as the pipes.
Style: a stylised, hand-crafted 3D game asset with few big readable shapes, clean silhouettes, calm smooth surfaces without fine detail, simple enough to build as a low-poly mesh; not photorealistic. No people, animals, text, numbers, labels or flags."""
open(f"{D}/{pre}.prompt.txt","w").write(p)
c=["python3",os.path.expanduser("~/.claude/skills/openrouter-image-generator/scripts/openrouter_images.py"),"--model","meta/muse-image-2","--prompt",p,"--count","1","--no-chain","--resolution","4K","--aspect-ratio","4:3","--reference",T+"layout.png","--reference",T+"drum.png","--output-dir",D,"--prefix",pre]
print(subprocess.run(c).returncode)
