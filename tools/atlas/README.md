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
  (`shift`) ten degrees north, toward Africa.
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
