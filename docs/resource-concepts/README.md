# Resource concepts

Redesigns of the map resource models, drawn by an image model from a grey-background render of the model as it stood.
They are paid for and cannot be drawn again the same way, so every one is kept, chosen or not.

Each folder is one resource, or one improvement (`improvement_*`):

- `before.png`: the model the concepts started from (`mise run art:resource-sheet -- NAME OUT.png`).
- `option*.jpg`: the concepts, untouched.
- `grid*.jpg`: four concepts in one image, a 2x2 grid (`--grid`), read left to right, top to bottom.
- `manifest.jsonl`: the model, prompt and cost of each.

`mise run art:resource-concepts -- NAME --subject TEXT --direction TEXT [--direction TEXT ...]` draws one concept per
direction and saves it here. Models are then built by hand in `tools/art/resources` from the chosen concept.
