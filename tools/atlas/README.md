# World atlases

The Earth and Europe map generators (`world:earth`, `world:europe`) draw real geography from the atlases in
`src/Ariel.Rules/World/data/atlas/`. `mise run world:atlas` bakes them from Natural Earth
(public domain, [naturalearthdata.com](https://www.naturalearthdata.com/)); the layers are downloaded once to
`/var/tmp/ariel/natural-earth` (`-- --cache DIR` to change). Floating point stays in the bake: the game reads only
the integers it writes, so every machine draws the same world.

- `regions.json`: each region's window (degrees), raster detail (`cellsPerDegree`), the lakes kept as water
  (`minLakeArea`, square degrees), the named straits kept open (Natural Earth marine names; every cell a strait
  touches is water, so the Black Sea stays joined at the Bosporus, Sea of Marmara and Dardanelles), the famous rivers
  (with the names Natural Earth gives their parts) and the named mountain ranges. Earth moves the Americas
  (`shift`) ten degrees north, toward Africa, and slides South America eight degrees west under North America
  (`slide`: cut at the Panama border, so Panama stays in line with Central America and joins whatever part of South
  America lies beneath it), leaving Antarctica (south of `latMin`) where it is, and stops at 53°S, past
  the last land (the Auckland Islands, 50.6°S): the Southern Ocean below held no land, and the ice cap within four
  degrees of the edge leaves Stewart Island and Tierra del Fuego (moved north with the Americas) clear.
- `regions.json` `warp`: Earth draws its oceans narrower and its land wider, so less of the map is open sea (about 35%
  of its tiles are land, up from 28%). Each degree of longitude gets columns in proportion to `floor` plus the share of
  its cells that are land, smoothed over `smooth` degrees; the `hold` ranges (New Zealand, alone in the Pacific) keep at
  least their true width. The warp runs by longitude alone, so every latitude, and with it the climate, stays true and
  coasts keep their shape from row to row. The bake writes where each whole degree lies (`columns`); rivers, homelands
  and straits go through it, and the game reads it back for the climate of the land it moved north.
- `regions.json` `map`: how the game draws the map, baked into the atlas: its `name` in setup, whether it `wrap`s
  east to west, its `poles` (`globe`, `open`, or `capped` with ice within `capDegrees` of latitude of the edge), its
  width in percent of its height (`aspectPercent`), and the fewest tiles it is offered at (`minimumTiles`). Earth
  needs a standard world (4000 tiles; smaller, New Zealand's North Island sinks, and smaller still Britain joins France
  and Iceland sinks), Europe a tiny one (1500; smaller, Sicily, Sardinia and the toe of Italy sink). Earth's aspect,
  200%, draws its continents at about nine tenths of their true width to their height (the bake prints the aspect that
  would keep them true, 222%); unwarped, they were at eight tenths.
- `regions.json` `biomes`: named Natural Earth regions (the Gobi, the Great Plains, the Amazon Basin) that lean the
  climate: plains and grassland pull the moisture into their terrain's band, rainforest into the grassland's and grows
  jungle, tundra chills the land, a desert dries it even outside the usual desert latitudes, a wetland soaks it toward
  marsh. The seed's noise still draws every tile (`BiomeLeans`). Land the atlas moves north keeps the climate of its
  real latitude, so the Great Plains stay plains on Earth.
- `homelands.json`: where each people comes from, in real degrees, for the historical starts. A homeland lands in
  every atlas whose window holds it, shifted with its continent.

The game keeps a recognizable world however coarse the map: thin land and narrow seas hold their tiles, split
landmasses and seas are joined back, real islands keep most of their size, and each generator refuses world sizes
too small for its smaller lands (`WorldAtlasTests` checks the landmarks per size). Famous rivers become fixed
channels the drainage follows; ranges lean the relief. The seed still moves every coast, rise and other river.

A mod ships a world of its own the same way: bake an atlas into its data folder (`-- --config`, `--out`), list
`new AtlasMap("data/atlas/<id>.json").File` among its preparation files and call `Register(context)` on it; the
generator is `<mod id>:<atlas id>`. A world not drawn from an atlas implements `IWorldShape` (its land, frame, poles,
relief, rivers and biomes) and registers `new WorldGenerator(id, name, shape)`; the pipeline around it is shared.
