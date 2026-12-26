// The sizer's arithmetic, with no DOM or three.js in it, so node can check it.
export const clamp = (v) => Math.min(4, Math.max(0.2, v));

export const factor = (state, slider) => (state.global ?? 1) * (slider ? state.sliders?.[slider] ?? 1 : 1);

// Where a part stands and how big it is. Its own slider grows it about its pivot, on the ground;
// the global one then grows the whole tile about the tile's middle.
export function place(part, origin, state) {
  const own = part.slider ? state.sliders?.[part.slider] ?? 1 : 1;
  const all = state.global ?? 1;
  const [px, pz] = part.pivot;
  return {
    position: [all * (px + (origin[0] - px) * own), all * own * origin[1], all * (pz + (origin[2] - pz) * own)],
    scale: all * own,
  };
}

// A group's shift over the ground (x, z) and its turn in degrees, anticlockwise seen from above.
export const move = (state, group) => ({ x: 0, z: 0, turn: 0, ...state.moves?.[group] });

export const turned = (x, z, degrees) => {
  const a = (degrees * Math.PI) / 180;
  return [x * Math.cos(a) + z * Math.sin(a), -x * Math.sin(a) + z * Math.cos(a)];
};

// Where a part's group has its middle once sized, before it is moved.
export function middle(part, state) {
  const [x, , z] = place(part, [part.centre[0], 0, part.centre[1]], state).position;
  return [x, z];
}

// The sized part, turned about its group's middle and shifted. Height is never touched.
export function moved(part, origin, state) {
  const at = place(part, origin, state);
  const { x, z, turn } = move(state, part.group);
  const [cx, cz] = middle(part, state);
  const [rx, rz] = turned(at.position[0] - cx, at.position[2] - cz, turn);
  return { position: [cx + rx + x, at.position[1], cz + rz + z], scale: at.scale, turn };
}

// Every group of a model that has been dragged or turned: what the builder has to move, and from where to where.
export function layout(model, state) {
  const moves = {};
  for (const part of model.parts) {
    const { x, z, turn } = move(state, part.group);
    if (moves[part.group]) { moves[part.group].parts.push(part.name); continue; }
    if (Math.abs(x) < 0.001 && Math.abs(z) < 0.001 && Math.abs(turn) < 0.1) continue;
    const from = middle(part, state);
    moves[part.group] = {
      parts: [part.name], x: +x.toFixed(3), z: +z.toFixed(3), turn: +turn.toFixed(1),
      from: from.map((v) => +v.toFixed(3)), to: [+(from[0] + x).toFixed(3), +(from[1] + z).toFixed(3)],
    };
  }
  return moves;
}

// The tallest shown part of a slider, as modelled: what the height box multiplies.
export const baseHeight = (model, slider) =>
  Math.max(...model.parts.filter((p) => p.slider === slider && !p.hidden).map((p) => p.top));

// Every changed model, each part with the one number Blender has to apply to it.
export function exported(catalog, saved) {
  const models = {};
  for (const model of catalog.models) {
    const state = saved[model.key];
    if (!state) continue;
    const parts = {};
    for (const part of model.parts) {
      if (!part.slider) continue;
      const multiplier = factor(state, part.slider);
      if (Math.abs(multiplier - 1) < 0.001) continue;
      parts[part.name] = {
        multiplier: +multiplier.toFixed(3), baseHeight: part.top, height: +(part.top * multiplier).toFixed(3),
      };
    }
    const note = (state.note ?? '').trim();
    const layoutNote = (state.layoutNote ?? '').trim();
    const moves = layout(model, state);
    if (Object.keys(parts).length || Object.keys(moves).length || state.done || note || layoutNote) {
      models[model.key] = {
        global: state.global ?? 1, sliders: state.sliders ?? {}, done: !!state.done, note, parts, layoutNote, moves,
      };
    }
  }
  return { commit: catalog.commit, models };
}
