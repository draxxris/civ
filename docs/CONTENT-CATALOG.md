# Content catalog: techs, buildings and units by age

Generated from the data in `src/Ariel.Rules` and `src/Mods` with every mod loaded.
Civ-unique replacements are listed apart and not counted. Wonders that need a religion
are marked and counted apart. Costs are base costs. This is a snapshot for planning
cuts; it is not kept in step with the data.

## Counts

| Age         | Techs | Buildings | National wonders | World wonders    | Units     |
| ----------- | ----- | --------- | ---------------- | ---------------- | --------- |
| Ancient     | 31    | 37        | 4 (+3 religion)  | 9 (+2 religion)  | 13 combat |
| Classical   | 30    | 36        | 6                | 14 (+5 religion) | 14 combat |
| Medieval    | 30    | 24        | 4                | 11 (+8 religion) | 16 combat |
| Renaissance | 31    | 33        | 10               | 13 (+2 religion) | 13 combat |
| Industrial  | 31    | 35        | 19               | 14               | 34 combat |
| Modern      | 31    | 34        | 9                | 14               | 37 combat |
| Transhuman  | 31    | 37        | 10               | 9                | 36 combat |
| Future      | 2     | 0         | 0                | 0                | 0 combat  |

## Part 1: Techs

### Ancient (31)

| Tech             | Cost | Unlocks                                                                                                                                                                        |
| ---------------- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Ritualism        | 30   | buildings: Elder Council, Storyteller Circle; wonders: Lascaux Caves                                                                                                           |
| Agriculture      | 30   | buildings: Quern; 1 worker actions; reveals: corn, potato, rice, wheat; 4 trades                                                                                               |
| Hunting          | 30   | units: Scout, Slinger; buildings: Furrier; wonders: Lascaux Caves; 1 worker actions; reveals: cow, deer, fur, ivory, pig; 3 trades                                             |
| Stone Tools      | 30   | buildings: Quern, Stoneworker's Hut; 2 worker actions; reveals: obsidian, stone                                                                                                |
| Fishing          | 30   | buildings: Fish Traps, Myth of the Sea; reveals: clam, crab, fish, shrimp; waterWork                                                                                           |
| Herbalism        | 50   | units: Shaman; buildings: Healer's Hut; reveals: apple, banana, lemon, olives, spices, sugar; 1 promotions                                                                     |
| Stargazing       | 50   | buildings: Myth of the Sky, Standing Stone; wonders: Stonehenge                                                                                                                |
| Weaving          | 50   | buildings: Tailor, Weaver; reveals: cotton, dye, sheep, silk                                                                                                                   |
| Pottery          | 50   | buildings: Granary; wonders: Potter, Terracotta Army; 1 worker actions; 1 trades                                                                                               |
| Community        | 50   | buildings: Menagerie, Palisade, Village Hall                                                                                                                                   |
| Tradition        | 50   | buildings: Shrine; wonders: Hill of Tara; civics: prophets; reveals: cannabis, incense, tobacco                                                                                |
| Crafting         | 50   | units: Javelineer; buildings: Funeral Pyre; 1 worker actions                                                                                                                   |
| Animal Husbandry | 50   | buildings: Butchery, Tannery; wonders: Labyrinth of Knossos; 1 worker actions; reveals: horse; 4 trades                                                                        |
| Mining           | 50   | 1 worker actions; reveals: gems, gold, lead, silver; 10 trades; 1 improvements                                                                                                 |
| The Wheel        | 70   | units: Chariot; buildings: Wheelwright; 1 worker actions                                                                                                                       |
| Horseback Riding | 70   | units: Elephant Rider, Horseman; buildings: Stable; wonders: Courier System                                                                                                    |
| Archery          | 70   | units: Archer; 1 promotions; unitClassStrengthChanges={scout: 1}                                                                                                               |
| Sailing          | 70   | units: Work Boat; buildings: Docks; wonders: Moai Statues; 1 worker actions; reveals: pearls; riverTrade                                                                       |
| Fermentation     | 70   | buildings: Mercenary Camp; wonders: Brewery; 2 worker actions; reveals: coffee, tea, wine; 5 trades                                                                            |
| Mythology        | 90   | buildings: Graveyard; wonders: Parthenon, Pyramids, Temple of Artemis; founds religion: egypt mythology                                                                        |
| Priesthood       | 90   | buildings: Candlemaker, Elder Council; wonders: Abu Simbel, Petra, Temple of Isis                                                                                              |
| Code of Laws     | 90   | civics: caste system, conscription1, despotism                                                                                                                                 |
| Bronze Working   | 90   | units: Spearman; buildings: Town Hall; civics: warlords; 20 worker actions; reveals: copper                                                                                    |
| Masonry          | 90   | buildings: Monument of the Dictator, Walls; wonders: Chichen Itza, Great Lighthouse, Labyrinth of Knossos, Pyramids, Sphinx; 1 worker actions; reveals: marble, salt; 4 trades |
| Trade            | 90   | units: Trader; buildings: Bazaar, Candlemaker, Furrier, Wheelwright; 1 trades                                                                                                  |
| Ethics           | 110  | buildings: Plague Hospital; wonders: Apadana Palace, Hanging Gardens; civics: charity; founds religion: zoroastrianism                                                         |
| Writing          | 110  | buildings: School of Scribes; wonders: Courier System, Temple of Osiris; openBordersTrading                                                                                    |
| Slavery          | 110  | buildings: Fighting Pit, Slave Market; civics: slavery, tribute                                                                                                                |
| Warfare          | 110  | units: Battering Ram, Elephant Rider; buildings: Barracks, Press Gang; wonders: Temple of Set; civics: warrior caste; 1 promotions; unitClassStrengthChanges={archer: 1}       |
| Sculpture        | 110  | buildings: Sculptor's Workshop; wonders: Abu Simbel, Apadana Palace, Moai Statues, Statue of Champion                                                                          |
| Ship Building    | 110  | units: Galley; buildings: Fisherman's Hut, Harbor, Lighthouse; tradeTerrains={world:coast: True}                                                                               |

### Classical (30)

| Tech             | Cost | Unlocks                                                                                                                                                |
| ---------------- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Scriptures       | 200  | buildings: Scriptorium; civics: divine rule, theocracy; founds religion: judaism                                                                       |
| Alphabet         | 200  | units: Explorer, Spy; process: process research; techTrading                                                                                           |
| Mathematics      | 200  | units: Ballista; wonders: Great Wall; 1 worker actions; featureProductionModifier=50                                                                   |
| Monarchy         | 200  | buildings: Tavern, Villa, Watchtower; wonders: Treasury; civics: hereditary rule                                                                       |
| Horse Breeding   | 200  | units: Horse Archer, Mounted Infantry; buildings: Caravanserai; civics: raiders                                                                        |
| Athletics        | 200  | buildings: Archery Range, Arena; wonders: Colosseum, Olympic Games, Statue of Champion; founds religion: hellenism                                     |
| Metal Casting    | 200  | units: Axeman; buildings: Forge; wonders: Colossus; civics: mercenaries                                                                                |
| Seafaring        | 200  | units: War Galley; buildings: Port, Shipyard; wonders: Great Lighthouse; reveals: whale; 1 promotions                                                  |
| Aesthetics       | 300  | buildings: Jewellery, Sculptor's Workshop, Tailor; wonders: Kotoku-in, Parthenon                                                                       |
| City Planning    | 300  | buildings: City Council, Port, Shanty Town; wonders: Summer Palace; civics: public works; 1 improvements                                               |
| Glass Blowing    | 300  | wonders: Glassmith, Ishtar Gate; 1 trades                                                                                                              |
| Naval Warfare    | 300  | units: Trireme; 4 promotions                                                                                                                           |
| Calendar         | 300  | buildings: Bakery; wonders: Mausoleum of Maussollos, Pyramid of the Magician, Silk Road; 1 worker actions; 11 trades; founds religion: mesoamericanism |
| Meditation       | 400  | buildings: Grove; wonders: The Oracle; civics: church; founds religion: buddhism                                                                       |
| Philosophy       | 400  | wonders: Plato's Academy; civics: pacifism; founds religion: taoism                                                                                    |
| Construction     | 400  | buildings: Ice Storehouse, Igloo; wonders: Colosseum; 1 worker actions; bridgeBuilding                                                                 |
| Currency         | 400  | buildings: Brothel, Hoard, Market; civics: appeasement, coinage; 1 promotions; process: process wealth; better improvement yields; goldTrading         |
| Rhetoric         | 400  | buildings: Courthouse, Polis Council; wonders: Chichen Itza, Terracotta Army; civics: senate; founds religion: confucianism                            |
| Iron Working     | 400  | units: Light Swordsman; wonders: Art of War; 22 worker actions; reveals: iron; 1 promotions; better improvement yields                                 |
| Ancient Medicine | 500  | buildings: Apothecary                                                                                                                                  |
| Literature       | 500  | buildings: Library; wonders: Great Library, Heroic Epic, National Epic; founds religion: hinduism                                                      |
| Canals           | 500  | buildings: Aqueduct, Irrigation Canals; 22 worker actions; irrigation                                                                                  |
| Drama            | 500  | buildings: Theatre                                                                                                                                     |
| Politics         | 500  | buildings: Agora, Festival; civics: imperium, proletariat, republic; firstFreeUnit=great_diplomat                                                      |
| Stirrup          | 500  | units: Heavy Horseman, War Elephant; buildings: Knight's Stable; firstFreeUnit=great_general                                                           |
| Mechanics        | 500  | units: Catapult; buildings: Siege Weapons Workshop; wonders: Masada; 1 promotions; unitClassStrengthChanges={archer: 1}                                |
| Sanitation       | 600  | buildings: Bath House, Sewer System                                                                                                                    |
| Music            | 600  | wonders: The Sagas; process: process culture; firstFreeUnit=artist                                                                                     |
| Vassalage        | 600  | units: Pikeman; buildings: City Gatehouse, High Walls                                                                                                  |
| Smithing         | 600  | units: Swordsman; buildings: Armourer; 1 worker actions                                                                                                |

### Medieval (30)

| Tech           | Cost | Unlocks                                                                                                                            |
| -------------- | ---- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Theology       | 700  | units: Inquisitor; buildings: Seminary; wonders: Angkor Wat, Hagia Sophia; founds religion: christianity                           |
| Civil Service  | 700  | buildings: Prefecture; wonders: Clerks Master Guild; civics: bureaucracy                                                           |
| Feudalism      | 700  | units: Longbowman; buildings: Estate, Manor; civics: aristocracy, feudal                                                           |
| Machinery      | 700  | units: Maceman; buildings: Mill; 3 worker actions; 1 improvements                                                                  |
| Alchemy        | 800  | buildings: Alchemist's Lab; wonders: Apothecaries Master Guild; reveals: rubber                                                    |
| Holy War       | 800  | units: Crusader; wonders: King Richard's Crusade; civics: intolerant; 2 promotions; firstFreeUnit=prophet                          |
| Charters       | 800  | wonders: Hanseatic League; 1 worker actions; 1 improvements                                                                        |
| Crop Rotation  | 800  | units: Caravan; buildings: Grocer; wonders: Bakers Master Guild, Butchers Master Guild; better improvement yields                  |
| Heraldry       | 800  | units: Man-at-Arms, Rider; wonders: Drapers Master Guild; civics: fuedalism; 1 promotions                                          |
| Rudder         | 800  | units: Cog, Galleass; wonders: Fishmongers Master Guild, Hanseatic League; founds religion: asatru                                 |
| Usury          | 900  | buildings: Foundation, Gambling Hall, Toll House; wonders: Grocers Master Guild; civics: private                                   |
| Papacy         | 900  | wonders: Apostolic Palace; civics: state church                                                                                    |
| Guilds         | 900  | buildings: Guild Hall; wonders: Piazza San Marco; civics: guilds                                                                   |
| Engineering    | 900  | units: Crossbowman; buildings: Ballista Turret, Castle, Herbalist, Moat; wonders: Carpenters Master Guild                          |
| Optics         | 1000 | wonders: Glassblowers Master Guild, Marco Polo's Embassy; 1 worker actions; 1 promotions; extraWaterSeeFrom                        |
| Paper          | 1000 | units: Envoy; wonders: Paper Mill, University of Sankore; 1 trades; process: process espionage                                     |
| Patronage      | 1000 | buildings: Artist Guild; wonders: Artists Master Guild, Itsukushima Shrine, Leaning Tower                                          |
| Invention      | 1000 | buildings: Artesian Well; wonders: Venetian Arsenal; better improvement yields                                                     |
| Architecture   | 1000 | buildings: Castle Garden, Stonemason; wonders: Alhambra, Leaning Tower, Masons Master Guild, Notre Dame; better improvement yields |
| Siegecraft     | 1000 | units: Trebuchet; buildings: Castle Gatehouse, Castle Keep; unitClassStrengthChanges={war_elephant: 3}                             |
| Armor Crafting | 1000 | units: Heavy Pikeman, Heavy Swordsman; wonders: Blacksmiths Master Guild                                                           |
| Cartography    | 1100 | firstFreeUnit=great_spy                                                                                                            |
| Banking        | 1100 | buildings: Bank; wonders: Mercers Master Guild, National Mint; civics: bourgeois                                                   |
| Education      | 1100 | buildings: University; wonders: Brihadeeswarar Temple, Dosan Seowon, Oxford University; founds religion: islam                     |
| Mountaineering | 1100 | canPassPeaks                                                                                                                       |
| Clockworks     | 1100 | buildings: Townclock; wonders: Goldsmiths Master Guild; firstFreeUnit=engineer                                                     |
| Chivalry       | 1100 | units: Knight, Noble Knight; buildings: Holy Order; wonders: Equestrians Master Guild, Himeji Castle, Royal Tournament             |
| Algebra        | 1200 | wonders: Great Mosque of Djenné                                                                                                    |
| Compass        | 1200 | units: Adventurer, Caravel; buildings: Seaport; better improvement yields                                                          |
| Divine Right   | 1200 | buildings: Watchtower; wonders: Spiral Minaret, Temple of Heaven; founds religion: shinto                                          |

### Renaissance (31)

| Tech                 | Cost | Unlocks                                                                                                                                                                                                                                                            |
| -------------------- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Printing Press       | 1400 | buildings: Printer; wonders: Gutenberg Bible; better improvement yields                                                                                                                                                                                            |
| Humanism             | 1400 | buildings: Buddhist Monastery, Calmacec, Christian Monastery, Confucian Monastery, Hellenic Gymnasia, Hindu Monastery, Islamic Monastery, Jewish Monastery, Monument, Shinto Monastery, Taoist Monastery, Temple of Chons, Zoroastrian Shrine; civics: free church |
| Gunpowder            | 1400 | units: Bombard, Elephant Bombardier; buildings: Cannon Forge, Cannon Turret                                                                                                                                                                                        |
| Astronomy            | 1400 | units: Cog, Galleass, Galley, Trireme, War Galley, Work Boat; buildings: Observatory; wonders: Copernicus' Observatory; reveals: ancienttemple                                                                                                                     |
| Free Artistry        | 1600 | buildings: Art Gallery, Painter's Studio, Sculptor's Workshop; wonders: Globe Theatre, Leonardo's Workshop, Sistine Chapel                                                                                                                                         |
| Anatomy              | 1600 | units: Medicus; buildings: Doctor's Office; wonders: School of Medicine; 1 promotions                                                                                                                                                                              |
| Political Philosophy | 1600 | defensivePactTrading; firstFreeUnit=great_diplomat                                                                                                                                                                                                                 |
| Leadership           | 1600 | buildings: Garrison, Parade Grounds; civics: standing army; firstFreeUnit=great_general                                                                                                                                                                            |
| Metallurgy           | 1600 | buildings: Foundry, Star Fort; 1 worker actions; 1 improvements                                                                                                                                                                                                    |
| Matchlock            | 1600 | units: Arquebusier, Dragoon; 1 promotions; better improvement yields                                                                                                                                                                                               |
| Navigation           | 1600 | wonders: Magellan's Voyage; 1 promotions; better improvement yields; tradeTerrains={world:ocean: True}                                                                                                                                                             |
| Scientific Method    | 1800 | buildings: Laboratory; 1 worker actions; reveals: oil; 1 improvements                                                                                                                                                                                              |
| Jurisprudence        | 1800 | buildings: District Courthouse; wonders: Palace of Potala, School of Law                                                                                                                                                                                           |
| Colonialism          | 1800 | units: Colonist; wonders: East India Company; civics: interventionism                                                                                                                                                                                              |
| Chemistry            | 2000 | buildings: Greenhouse; 1 trades; better improvement yields; firstFreeUnit=scientist                                                                                                                                                                                |
| Physics              | 2000 | units: Cannon; wonders: Isaac Newton's College                                                                                                                                                                                                                     |
| Social Contract      | 2000 | buildings: Metropolitan Administration, Tax Office, Workhouse; 1 worker actions; 1 improvements                                                                                                                                                                    |
| Mercantilism         | 2000 | units: Galleon, Privateer; buildings: Trading Company; wonders: Central Bank; civics: mercantilism, protectionism                                                                                                                                                  |
| Flintlock            | 2250 | units: Cuirassier, Lancer, Musketman; 2 promotions                                                                                                                                                                                                                 |
| Acoustics            | 2250 | buildings: Exhibition, Opera House                                                                                                                                                                                                                                 |
| Liberalism           | 2250 | wonders: House of Parliament; civics: liberal, parliament; firstFreeTechs=1                                                                                                                                                                                        |
| Absolutism           | 2250 | buildings: Throne Room; wonders: Taj Mahal, Versailles; civics: autocracy                                                                                                                                                                                          |
| Naval Tactics        | 2500 | units: Frigate; buildings: Naval Academy; wonders: Admiralty; civics: naval supremacy; 2 promotions                                                                                                                                                                |
| Constitution         | 2500 | buildings: Jail; wonders: Independence Hall, Supreme Court; civics: secular                                                                                                                                                                                        |
| Economics            | 2500 | buildings: Customs Office, Hotel; wonders: Adam Smith's Trading Company; civics: laissez faire; firstFreeUnit=merchant                                                                                                                                             |
| Nationalism          | 2750 | buildings: Flagpole, National Anthem; wonders: Hermitage, Louvre; civics: nationalist                                                                                                                                                                              |
| Replaceable Parts    | 2750 | buildings: Cotton Gin, Textile Mill; better improvement yields                                                                                                                                                                                                     |
| Democracy            | 3000 | buildings: Cabinet, District Office; wonders: Capital Administration, Statue of Liberty; civics: democracy, president                                                                                                                                              |
| Military Tradition   | 3000 | buildings: Military Academy; wonders: Brandenburg Gate, West Point; civics: junta                                                                                                                                                                                  |
| Archeology           | 3000 | buildings: Museum; 1 worker actions; reveals: fossils; 1 trades                                                                                                                                                                                                    |
| Grand War            | 3000 | units: Grenadier, Ship of the Line; buildings: Draft Office; wonders: Trafalgar Square; civics: mobilization                                                                                                                                                       |

### Industrial (31)

| Tech               | Cost | Unlocks                                                                                                                                                                                                                   |
| ------------------ | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Military Science   | 3200 | units: Light Cavalry; buildings: Recruitment Center; civics: volunteer army; 2 promotions                                                                                                                                 |
| Steam Power        | 3200 | units: Ironclad, Modern Workboat, Pioneer; buildings: Cannery, Drydock, Levee; wonders: Sid's Sushi Co; reveals: coal; better improvement yields; workerSpeedModifier=50                                                  |
| Rifling            | 3400 | units: Cavalry, Elephant Cavalry, Mounted Rifleman, Rifleman; civics: federal                                                                                                                                             |
| Assembly Line      | 3400 | buildings: Factory; wonders: Cement Mill; 1 worker actions; 1 improvements                                                                                                                                                |
| Corporation        | 3400 | buildings: Stock Exchange; wonders: Wall Street                                                                                                                                                                           |
| Railroad           | 3400 | buildings: Railway Station; 1 worker actions                                                                                                                                                                              |
| Biology            | 3600 | buildings: City Park, Grain Silo, Water Treatment Plant, Zoo; wonders: Cereal Mills, Fertilizer Plant, National Park; 3 trades; better improvement yields; ignoreIrrigation                                               |
| Steel              | 3600 | wonders: Ironworks, Statue of Liberty; 1 trades                                                                                                                                                                           |
| Explosives         | 3600 | buildings: Arsenal; wonders: Mining Inc; 1 worker actions; 1 trades; 1 promotions; better improvement yields                                                                                                              |
| Telegraph          | 3600 | units: Agent, Ambassador; buildings: Telegraph Office; wonders: Bolshoi; firstFreeUnit=artist                                                                                                                             |
| Medicine           | 3800 | units: Field Surgeon; buildings: Hospital; wonders: Red Cross, Sid's Sushi Co; civics: subsidized                                                                                                                         |
| Electricity        | 3800 | buildings: Coal Plant, Oil Power Plant, Supermarket; wonders: Broadway, Edison's Workshop, Mobby Meats Headquarters; better improvement yields; domainExtraMoves={domain_sea: 1}                                          |
| Socialism          | 3600 | buildings: Police Station; wonders: Labor Union; civics: marxist, socialized                                                                                                                                              |
| Combustion         | 3800 | buildings: Oil Power Plant; wonders: East West Traders Headquarters, Oil Refinery, Rubber Factory; 1 worker actions; 2 trades                                                                                             |
| Artillery          | 3800 | units: Artillery, Gatling Gun; buildings: Bunker; 1 worker actions                                                                                                                                                        |
| Psychology         | 4000 | buildings: Casino, Community Center, School; civics: atheist                                                                                                                                                              |
| Radio              | 4000 | units: Destroyer, Submarine; buildings: Broadcast Tower, Cinema, Stadium; wonders: Eiffel Tower, Flak Tower, Hollywood, Red Curtains Headquarters; 1 promotions                                                           |
| Automobile         | 4000 | units: Early Tank, Freight, Motorcycle; buildings: Public Transportation                                                                                                                                                  |
| Fascism            | 4200 | buildings: Revivalist Church; wonders: Crystal Palace, Mt. Rushmore, National Redoubt, Reichstag, Safari Hunters Headquarters; civics: redevelopment, single party; 1 promotions; firstFreeUnit=great_general             |
| Industrialism      | 4200 | buildings: Bomb Shelters, Skyscraper; wonders: Aluminum Factory, Creative Constructions, Neuschwanstein, Universal Suffrage; civics: corporatist; 1 worker actions; reveals: bauxite; 1 trades; better improvement yields |
| Flight             | 4200 | units: Airship, Biplane; buildings: Airfield; wonders: Flak Tower; 1 promotions                                                                                                                                           |
| Plastics           | 4400 | buildings: Hydro Plant; wonders: Chemical Plant, Standard Ethanol; 1 worker actions                                                                                                                                       |
| Automatic Weapons  | 4400 | units: Anti-Air Gun, Infantry, Machine Gun, Modern Grenadier, Motorized Infantry; wonders: Flak Tower; 2 promotions; better improvement yields                                                                            |
| Communism          | 4400 | buildings: Intelligence Agency; wonders: Kremlin; civics: planned                                                                                                                                                         |
| Applied Economics  | 4600 | buildings: Advertising Agency, Propaganda Office; wonders: Cristo Redentor, Federal Reserve, Propaganda Net; civics: keynesian, personality cult; firstFreeUnit=merchant                                                  |
| Fission            | 4600 | wonders: Einstein's Laboratory, First Nuclear Test; reveals: uranium; projects: manhattan project                                                                                                                         |
| Mechanized Warfare | 4600 | units: Battleship, Bazooka, Cruiser, Tank; 1 promotions                                                                                                                                                                   |
| Aviation           | 4600 | units: A-Bomb, Early Bomber, Fighter, Missile; buildings: Military Airbase                                                                                                                                                |
| Logistics          | 4800 | buildings: International Port, Military Base; wonders: Pentagon, Ultimate Soldiers Headquarters; 1 worker actions; better improvement yields                                                                              |
| Combined Arms      | 4800 | units: Carrier, Howitzer, Marine, Paratrooper, Seaplane, Transport                                                                                                                                                        |
| Radar              | 4800 | buildings: Radar Station; wonders: National Weather Service, Radio Telescope; 2 promotions                                                                                                                                |

### Modern (31)

| Tech                 | Cost | Unlocks                                                                                                                                                                                                                                                                           |
| -------------------- | ---- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Globalization        | 5500 | buildings: Social Justice Organization, Universal Church; wonders: Burgerworld Headquarters, United Nations, World Bank; civics: cosmopolitan; better improvement yields                                                                                                          |
| Antibiotics          | 5500 | units: Ambulance; buildings: Biological Warfare Lab; wonders: Centers for Disease Control; 3 promotions                                                                                                                                                                           |
| Electronics          | 5500 | units: Special Agent, Top Secret Agent; wonders: Rock N Roll; 1 worker actions                                                                                                                                                                                                    |
| Aerodynamics         | 5500 | units: Anti-Air Halftrack, Bomber, Helicopter; buildings: Airport; 1 promotions                                                                                                                                                                                                   |
| Mass Media           | 5750 | buildings: Safehouse, TV Station; wonders: Broadcast Network, National Sports League, UN Mission, World News Network; civics: shadow war; better improvement yields                                                                                                               |
| Manufacturing        | 5750 | units: Jeep; buildings: Food Processing Plant, Manufacturing Plant, Recycled Goods Factory; 1 worker actions; 1 improvements                                                                                                                                                      |
| Computers            | 5750 | buildings: Research Laboratory, Security Bureau; wonders: Centers for Disease Control, SETI Program; projects: the internet                                                                                                                                                       |
| Consumerism          | 6000 | buildings: Industrial Park, Shopping District; wonders: Civilized Jewelers Inc, Fashion House Headquarters, Madison Avenue, MallWart Headquarters, Wonka Confectioneries Headquarters, World Trade Center                                                                         |
| Jet Propulsion       | 6000 | units: Blackbird, Jet Fighter, SAM Infantry, Strategic Bomber, Supercarrier, Tactical Nuke; buildings: Vacation Resort; wonders: MileHigh Travels Headquarters                                                                                                                    |
| Laser                | 6000 | units: Main Battle Tank, Special Forces; buildings: Accelerator; wonders: Las Vegas Strip; projects: sdi                                                                                                                                                                          |
| Semiconductors       | 6000 | units: Fast Battleship, Missile Destroyer, Mobile Artillery; wonders: Silicon Valley; 1 trades                                                                                                                                                                                    |
| Nuclear Power        | 6000 | units: Nuclear Submarine, Supercarrier; buildings: Nuclear Plant                                                                                                                                                                                                                  |
| Rocketry             | 6250 | units: Nuclear Submarine; buildings: Missile Lab, Warhead Factory; wonders: Aluminum Co; civics: mutually assured destruction; projects: apollo program; unitClassStrengthChanges={submarine: 15}                                                                                 |
| Fiber Optics         | 6250 | buildings: Communication Tower, Computer Network; wonders: The Agency; projects: ss cockpit                                                                                                                                                                                       |
| Robotics             | 6250 | units: Mechanized Infantry; buildings: Industrial Robots; firstFreeUnit=engineer                                                                                                                                                                                                  |
| Ecology              | 6250 | buildings: Hydroponic Farm, Recycled Goods Factory, Recycling Center; wonders: Adventure Tours Headquarters, Gardens by the Bay; civics: environmentalism; 7 worker actions; reveals: methane, thermal vent; projects: ss life support; 2 improvements; better improvement yields |
| Satellites           | 6500 | units: ICBM; 1 promotions; projects: ss docking bay                                                                                                                                                                                                                               |
| Microprocessor       | 6500 | buildings: Design Studio, Solar Plant; wonders: Secret Army Base                                                                                                                                                                                                                  |
| Composites           | 6750 | units: Anti-Tank, Modern Armor, Modern Infantry, Modern Paratrooper, Rocket Artillery, Strike Fighter; wonders: Emperors Clothing Headquarters, Three Gorges Dam; 1 promotions; projects: ss casing                                                                               |
| Guided Weapons       | 6750 | units: Cruise Missile, Gunship, Minigun, Missile Cruiser, Mobile SAM, Modern Marine; 1 promotions                                                                                                                                                                                 |
| Networking           | 6750 | buildings: Convention Centre, Surveillance Network; wonders: Burning Man, Mapster Headquarters; 1 promotions                                                                                                                                                                      |
| Superconductors      | 7000 | 1 worker actions; projects: ss thrusters; firstFreeUnit=scientist                                                                                                                                                                                                                 |
| Space Stations       | 7000 | wonders: Deep Space Research Institute, Space Elevator                                                                                                                                                                                                                            |
| Stealth              | 7000 | units: Nighthawk, Stealth Bomber, Stealth Destroyer, Stiletto Boat                                                                                                                                                                                                                |
| Virtual Reality      | 7000 | buildings: Combat Simulator, E-Bank, Flight Simulator; wonders: Burning Man, MoonBean Coffee Headquarters, Woodstock; firstFreeUnit=prophet                                                                                                                                       |
| Knowledge Management | 7000 | buildings: Data Center, Think Tank; civics: digital, technocracy; 1 promotions                                                                                                                                                                                                    |
| Genetics             | 7000 | buildings: Genetics Laboratory; projects: ss stasis chamber; better improvement yields; health=1                                                                                                                                                                                  |
| Particle Physics     | 7250 | wonders: Supercollider                                                                                                                                                                                                                                                            |
| Machine Learning     | 7250 | units: Drone Bombers, Littoral Combat Ship; buildings: Anti-Missile Batteries; civics: unmanned warfare; 1 promotions                                                                                                                                                             |
| Cyberwarfare         | 7250 | units: Hacker; wonders: Great Firewall; firstFreeUnit=great_spy                                                                                                                                                                                                                   |
| Genetic Engineering  | 7250 | buildings: Organ Bank; wonders: Biofuel Refinery; 1 worker actions                                                                                                                                                                                                                |

### Transhuman (31)

| Tech                   | Cost | Unlocks                                                                                                                                                                  |
| ---------------------- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Micromechanics         | 7400 | units: NLOS Cannon; wonders: Nano Research Department, Replicator Plant; 2 trades; 1 promotions                                                                          |
| Metamaterials          | 7400 | units: Aurora Scramjet, Fusion Destroyer; buildings: Arthub, Naval Yard; 1 worker actions; 3 promotions; firstFreeUnit=great_spy                                         |
| Automated Vehicles     | 7400 | units: Constructor Ship, Power Armored Infantry, Rover, Walker Droid; buildings: Mech Assembly Plant                                                                     |
| Advanced Computers     | 7500 | units: ACV, ACV SAM, Assault Droid; buildings: Automated Defenses, Infomatrix, Network Node, Voting Link; civics: virtual; 2 promotions; firstFreeTechs=1                |
| Cloning                | 7500 | units: Clones, Genetic Soldier; buildings: Cloning Tanks; wonders: Pleistocene Park; civics: superhuman                                                                  |
| Skyroads               | 7500 | units: Dropship, Hover Tank, Hybrid Gunship                                                                                                                              |
| Ecological Engineering | 7400 | buildings: Farmscraper, Fish Farm, Tidal Power Plant; wonders: Pleistocene Park; civics: paradise; 3 worker actions; 1 trades; 3 improvements; better improvement yields |
| Thought Scanning       | 7500 | units: Automatons; buildings: Hab Complex, Mind-Control Center; civics: hive; firstFreeUnit=great_diplomat                                                               |
| Biomimetics            | 7500 | units: Fusion Submarine, Stealth Armor; 1 worker actions; 1 promotions                                                                                                   |
| Wireless Electricity   | 7500 | units: EMP Infantry; buildings: Holographic Combat Simulator, Holotheatre, Power Receiver; better improvement yields; firstFreeUnit=artist                               |
| Orbital Flight         | 7600 | units: Orbital Bomber, Orbital Fighter; buildings: Aerospace Complex, Spaceport; wonders: Orbital Hotel; 1 worker actions                                                |
| Megacorporations       | 7600 | buildings: Corporate Enclave, Hypermarket; wonders: Global Stock Exchange; civics: corporations; firstFreeUnit=merchant                                                  |
| Railgun                | 7500 | units: Bolter Infantry, Plasma Armor; buildings: Railgun Turret; 2 promotions; firstFreeUnit=scientist                                                                   |
| Androids               | 7600 | units: Android, Cyborg, Smart Missile; buildings: Android Factory, Augmentation Center; civics: post scarcity; 1 promotions; better improvement yields                   |
| Quantum Computing      | 7600 | buildings: Quantum Lab, Security Center; wonders: Computer Center; 1 promotions                                                                                          |
| Superstrong Alloys     | 7600 | units: Fusion Carrier, Siege Droid; buildings: Arcology; wonders: Durasteel Plant, Space Elevator; 1 worker actions; 2 trades; 1 improvements; firstFreeUnit=engineer    |
| Nanotechnology         | 7600 | units: Nanite Spy, Nanite Swarm; buildings: Nanofactory; wonders: Deep Core Mine, Nanite Defuser, Nanite Lab; 1 trades; 1 promotions; better improvement yields          |
| Fusion                 | 7800 | units: Fusion Carrier, Fusion Destroyer, Fusion Submarine, Fusion Transport; buildings: Power Receiver; wonders: Fusion Power Plant; 1 promotions; projects: ss engine   |
| Mind Uploading         | 7800 | wonders: Meeting of Minds, Mind Storage; firstFreeUnit=prophet                                                                                                           |
| Artificial Evolution   | 7800 | units: Super Soldier; buildings: Gengineer, Incubation Center; better improvement yields                                                                                 |
| Nanomedicine           | 7800 | buildings: Regenerator; wonders: Research Hospital; 1 trades; 1 promotions                                                                                               |
| Shielding              | 8000 | units: Fusion Nova; buildings: Arcology Shield; wonders: National Shield; 1 worker actions; 2 promotions                                                                 |
| Organic Cities         | 8000 | buildings: Waste Digester; better improvement yields                                                                                                                     |
| Planetary Economics    | 8000 | buildings: Omnifactory; 1 worker actions; better improvement yields                                                                                                      |
| Artificial Life        | 8000 | wonders: Dinosaur Park; 1 worker actions                                                                                                                                 |
| Terra Computer         | 8000 | units: Nanite Cloud; wonders: Technological Capital; 1 promotions                                                                                                        |
| Space Colonies         | 8000 | buildings: Orbital Factory, Zero G Sports Arena                                                                                                                          |
| Advanced Warmachines   | 8500 | units: Assault Mech, Dreadnought Armor, Dropship, Fusion Battleship, Fusion Cruiser, Scout Mech                                                                          |
| Sentient Earth         | 8500 | units: Warbot; buildings: Paradise Garden; wonders: Ascension Gate; 3 worker actions; better improvement yields                                                          |
| Teleportation          | 8500 | buildings: Transporter; wonders: Ascension Gate; 1 worker actions; better improvement yields                                                                             |
| Interstellar Travel    | 8500 | **nothing but further techs**                                                                                                                                            |

### Future (2)

| Tech              | Cost  | Unlocks               |
| ----------------- | ----- | --------------------- |
| Special Promotion | -1    | 8 promotions          |
| Future Tech       | 30000 | happiness=1; health=1 |

## Part 2: Buildings by age and theme

### Ancient (37 buildings)

**Production (1)**

- Stoneworker's Hut (30): +2 production, resource yields

**Food & growth (5)**

- Quern (15): +1 food
- Fish Traps (35): +1 food, resource yields
- Fisherman's Hut (45): +1 food, +1 health, resource yields
- Butchery (50): +1 food, resource yields
- Granary (60): +1 health, +30% food kept

**Gold & commerce (7)**

- Furrier (15): +1 gold, resource yields
- Weaver (20): +1 commerce, resource yields
- Wheelwright (30): +1 capital commerce, +50% chariot/trade_caravan
- Candlemaker (35): +2 commerce, +1 production
- Slave Market (40): +3 gold, -1 happy, free slaves
- Mercenary Camp (50): +3 gold, -1 happy, -1 health
- Bazaar (80): +15% gold, resource happy/health, slots: 1 merchant

**Science (4)**

- Elder Council (8): +1 research
- Myth of the Sea (10): +1 food, +1 research
- Myth of the Sky (10): +1 commerce, +1 research
- School of Scribes (50): +1 culture, +3 research, slots: 1 scientist

**Culture (3)**

- Storyteller Circle (8): +1 culture, +1 happy, slots: 1 artist
- Standing Stone (30): +1 culture
- Sculptor's Workshop (35): +1 culture, +1 gold, resource happy/health, slots: 1 artist

**Happiness (2)**

- Funeral Pyre (45): +1 culture, +2 happy, +1 health, resource happy/health
- Graveyard (45): +1 culture, +1 happy, +1 health, resource happy/health

**Health (2)**

- Healer's Hut (40): +1 health, +10% heal
- Plague Hospital (65): +1 health, resource happy/health

**Defense (2)**

- Palisade (20): +20% defence, +10% vs bombard
- Walls (50): +30% defence, +20% vs bombard

**Military training & unit building (5)**

- Fighting Pit (30): +1 happy, -1 health, +5% military build
- Barracks (50): +2 XP melee/recon
- Tannery (50): -1 health, +15% land, resource yields
- Press Gang (60): -1 happy, +15% military build
- Stable (60): -1 health, +2 XP mounted

**Coast, river & sea (3)**

- Lighthouse (60): +1 sea-tile commerce
- Docks (70): special rule only
- Harbor (80): special rule only

**Government & maintenance (3)**

- Monument of the Dictator (25): +1 culture, -1 happy, -10% maintenance
- Village Hall (60): +15% maintenance, +1 free specialist, slots: 1 lawyer
- Town Hall (120): +25% maintenance, +2 free specialist, slots: 1 lawyer

**National wonders (7)**: Brewery, Courier System, Moai Statues, Potter, Temple of Isis
(religion), Temple of Osiris (religion), Temple of Set (religion)

**World wonders (11)**: Abu Simbel (religion), Apadana Palace (religion), Hanging
Gardens, Hill of Tara, Labyrinth of Knossos, Lascaux Caves, Petra, Pyramids, Sphinx,
Stonehenge, Temple of Artemis

**Civ uniques**: Boulevard Circle (replaces Walls), Cattle Herd (replaces Butchery),
Crannog (replaces Harbor), Dun (replaces Walls), Ekal Masharti (replaces Barracks),
Folwark (replaces Granary), Ger (replaces Stable), Ikhanda (replaces Barracks),
Mausoleum (replaces Graveyard), Moot Hill (replaces Courthouse), Obelisk (replaces
Standing Stone), Stele (replaces Standing Stone), Terrace (replaces Granary), Totem Pole
(replaces Standing Stone), Trading Post (replaces Lighthouse)

### Classical (36 buildings)

**Production (1)**

- Forge (60): +15% production, -1 health, resource yields, slots: 1 engineer

**Food & growth (2)**

- Bakery (80): +1 food, resource yields
- Irrigation Canals (120): +3 food, resource yields

**Gold & commerce (6)**

- Tavern (50): +1 capital commerce, resource happy/health
- Tailor (75): +2 commerce, resource yields, resource happy/health
- Jewellery (80): +10% gold, +2 commerce, resource yields
- Caravanserai (125): +1 capital commerce, slots: 1 merchant
- Villa (140): +2 commerce, +3 capital commerce, slots: 2 noble
- Market (150): +25% gold, resource happy/health, slots: 1 merchant

**Science (1)**

- Library (90): +15% research, +2 culture, slots: 1 scientist

**Culture (1)**

- Theatre (50): +3 culture, +1 happy, slots: 2 artist

**Happiness (2)**

- Festival (75): -5% production, +2 culture, +2 gold, +1 happy, slots: 1 artist, 1
  merchant
- Arena (80): +2 happy

**Health (5)**

- Grove (40): +1 culture, +1 health
- Bath House (60): +1 health, +10% great people
- Apothecary (80): +1 health
- Aqueduct (100): +1 health
- Sewer System (165): +2 health, +10% maintenance

**Defense (3)**

- Watchtower (30): +5% maintenance, +5% defence
- High Walls (100): +50% defence, +40% vs bombard
- City Gatehouse (150): +25% defence, +10% vs bombard

**Military training & unit building (4)**

- Archery Range (55): +2 XP archer/siege
- Knight's Stable (100): -1 health, +3 XP mounted
- Siege Weapons Workshop (100): +100% catapult/siege_ram/trebuchet
- Armourer (120): -1 health, +20% land

**Coast, river & sea (2)**

- Shipyard (60): -1 health, +50% sea
- Port (100): -1 health

**Government & maintenance (6)**

- Igloo (50): +1 production, +10% maintenance, -10% growth
- Polis Council (50): +1 happy, -10% maintenance
- Agora (120): +5 culture, +3 research, +20% military build, +10% great people, slots: 1
  artist, 1 merchant, 1 scientist
- Courthouse (120): -25% maintenance, slots: 1 lawyer
- Hoard (120): +25% gold, free looter
- City Council (220): +35% maintenance, +3 free specialist, slots: 1 lawyer

**Espionage (1)**

- Brothel (75): +1 happy, -1 health

**Other (2)**

- Ice Storehouse (60): +5 commerce, +1 food
- Shanty Town (75): +3 commerce, +3 production, -2 health, -25% defence, -25% growth

**National wonders (6)**: Glassmith, Heroic Epic, National Epic, Statue of Champion,
Summer Palace, Treasury

**World wonders (19)**: Art of War, Chichen Itza, Colosseum, Colossus, Great Library,
Great Lighthouse, Great Wall, Ishtar Gate, Kotoku-in (religion), Masada (religion),
Mausoleum of Maussollos, Olympic Games, Parthenon (religion), Plato's Academy, Pyramid
of the Magician (religion), Silk Road, Terracotta Army, The Oracle, The Sagas (religion)

**Civ uniques**: Ball Court (replaces Arena), Baray (replaces Aqueduct), Chitalishte
(replaces Library), Cortegiane Oneste (replaces Brothel), Cothon (replaces Port), Forum
(replaces Market), Garden (replaces Arena), Hammam (replaces Bath House), Hippodrome
(replaces Arena), Ho Trai (replaces Library), Iron Forge (replaces Forge), Longhouse
(replaces Courthouse), Madrassa (replaces Library), Mint (replaces Forge), Odeon
(replaces Theatre), Pavilion (replaces Theatre), Rathaus (replaces Courthouse), Satrap
(replaces Courthouse), Vandal Shipyard (replaces Shipyard)

### Medieval (24 buildings)

**Production (4)**

- Stonemason (50): +30% production, -30% military build, slots: 1 engineer
- Manor (100): +15% production, +1 food, +10% maintenance
- Townclock (125): +3 production, slots: 1 engineer
- Guild Hall (155): +15% production, +1 culture, +1 research, +10% maintenance

**Food & growth (3)**

- Artesian Well (80): +1 health
- Mill (150): resource yields
- Grocer (165): +10% food, resource happy/health, slots: 1 merchant

**Gold & commerce (4)**

- Gambling Hall (25): +3 gold, -1 happy
- Toll House (110): special rule only
- Estate (125): +2 commerce, +2 production, +1 culture, free noble
- Bank (220): +30% gold

**Science (2)**

- Alchemist's Lab (110): +3 research, slots: 1 scientist
- University (240): +25% research, +3 culture, slots: 1 scientist

**Culture (1)**

- Artist Guild (180): +3 culture, slots: 1 artist

**Happiness (1)**

- Castle Garden (60): +2 culture, +1 health, slots: 1 noble

**Health (1)**

- Foundation (110): +1 culture, +1 research, +1 health

**Defense (6)**

- Herbalist (50): castle add-on
- Castle Gatehouse (75): castle add-on
- Moat (75): -2 health, castle add-on
- Ballista Turret (100): castle add-on
- Castle (125): +50% defence, +20% vs bombard, +3 capital commerce, slots: 1 lawyer
- Castle Keep (270): +4 culture, +50% defence, castle add-on

**Coast, river & sea (1)**

- Seaport (240): +1 sea-tile commerce, -2 health

**Government & maintenance (1)**

- Prefecture (65): free lawyer

**National wonders (4)**: National Mint, Oxford University, Paper Mill, Royal Tournament

**World wonders (19)**: Alhambra (religion), Angkor Wat, Apostolic Palace (religion),
Brihadeeswarar Temple (religion), Dosan Seowon (religion), Great Mosque of Djenné
(religion), Hagia Sophia, Hanseatic League, Himeji Castle, Itsukushima Shrine
(religion), King Richard's Crusade (religion), Leaning Tower, Marco Polo's Embassy,
Notre Dame, Piazza San Marco, Spiral Minaret, Temple of Heaven (religion), University of
Sankore, Venetian Arsenal

**Civ uniques**: Broch (replaces Castle), Caer (replaces Castle), Citadel (replaces
Castle), Piliakalnis (replaces Castle), Ringfort (replaces Castle), Royal Exchange
(replaces Bank), Seowon (replaces University), Stockfish (replaces Grocer), Vegvar
(replaces Castle), Zoll (replaces Bank)

### Renaissance (33 buildings)

**Production (3)**

- Foundry (150): +30% production, -2 health, resource yields, slots: 1 engineer
- Workhouse (155): +15% production, -1 health
- Cotton Gin (250): special rule only

**Food & growth (1)**

- Greenhouse (200): +1 commerce, +2 food, resource yields

**Gold & commerce (3)**

- Textile Mill (175): +5 commerce, -1 health, resource yields, resource happy/health
- Hotel (180): +2 gold, slots: 1 merchant
- Trading Company (200): free merchant

**Science (3)**

- Printer (100): +3 culture, +5 research
- Laboratory (200): +6 research, slots: 1 scientist
- Observatory (360): +8 research, slots: 1 scientist

**Culture (6)**

- Painter's Studio (100): +2 culture, +1 gold, slots: 1 artist
- Art Gallery (150): +10% culture, +2 happy
- Opera House (180): +5 culture, +1 happy, slots: 2 artist
- Monument (200): +2 culture, +1 great-people points
- Throne Room (200): +5 culture
- Museum (235): +3 culture, resource yields, resource happy/health

**Happiness (2)**

- Flagpole (100): +1 culture, +1 happy
- Exhibition (235): +1 happy, +1 free specialist

**Health (1)**

- Doctor's Office (165): +2 health, +20% heal

**Defense (2)**

- Cannon Turret (200): special rule only
- Star Fort (225): +75% defence, +50% vs bombard

**Military training & unit building (4)**

- Cannon Forge (140): -1 health, +20% land, +100% bombard/cannon, slots: 1 engineer
- Parade Grounds (150): +1 happy, +1 XP
- Draft Office (180): +25% military build, +25% growth
- Garrison (180): +20% heal, +2 XP gun/recon/siege

**Coast, river & sea (2)**

- Naval Academy (150): +2 XP sea, free navigation1
- Customs Office (216): special rule only

**Government & maintenance (5)**

- Tax Office (50): -25% maintenance
- District Office (155): +1 happy, -20% maintenance
- District Courthouse (360): -25% maintenance, slots: 1 lawyer
- Cabinet (420): +2 free specialist
- Metropolitan Administration (820): +75% maintenance, +4 free specialist, slots: 2
  lawyer

**Espionage (1)**

- Jail (132): slots: 1 lawyer

**National wonders (10)**: Admiralty, Capital Administration, Central Bank, Globe
Theatre, Hermitage, House of Parliament, School of Law, School of Medicine, Supreme
Court, West Point

**World wonders (15)**: Adam Smith's Trading Company, Brandenburg Gate, Copernicus'
Observatory, East India Company, Gutenberg Bible (religion), Independence Hall, Isaac
Newton's College, Leonardo's Workshop, Louvre, Magellan's Voyage, Palace of Potala
(religion), Sistine Chapel, Taj Mahal, Trafalgar Square, Versailles

**Civ uniques**: Feitoria (replaces Customs Office), Llogor (replaces Garrison), Plunder
(replaces Jail), Salon (replaces Art Gallery)

### Industrial (35 buildings)

**Production (2)**

- Railway Station (250): +10% production, +1 capital commerce, slots: 1 merchant
- Factory (275): +50% production, +35% production if powered, -4 health, resource
  happy/health, slots: 2 engineer

**Food & growth (2)**

- Grain Silo (180): +50% food kept, resource yields, resource happy/health
- Cannery (400): +1 food, resource yields

**Gold & commerce (4)**

- Supermarket (195): +10% food, +10% food if powered, resource happy/health, slots: 2
  merchant
- Stock Exchange (225): +20% gold, slots: 2 merchant
- Casino (400): +20% gold, +15% commerce if powered, +1 happy
- Advertising Agency (500): +10% culture, +10% gold, slots: 1 artist, 1 merchant

**Science (1)**

- School (180): +2 culture, +8 research, slots: 1 scientist

**Culture (1)**

- Broadcast Tower (230): +15% culture, resource happy/health, slots: 2 artist

**Happiness (2)**

- Cinema (300): +4 culture, +2 happy, resource happy/health
- Stadium (300): +4 happy

**Health (4)**

- Water Treatment Plant (195): +4 health, +10% maintenance
- City Park (200): +3 culture, +1 happy, +3 health
- Hospital (260): +5 health, +25% heal
- Public Transportation (275): +2 health, +10% maintenance, resource happy/health

**Defense (3)**

- Bomb Shelters (130): -50% nuke damage
- Bunker (250): +75% defence, +50% vs bombard, -20% air damage
- Radar Station (360): -25% air damage

**Military training & unit building (4)**

- Recruitment Center (165): +25% military build, +5% growth
- Arsenal (300): -3 health, +25% military build, +100% 6 unit types, slots: 1 engineer
- Military Base (500): +25% heal, +3 XP 4 unit types
- Military Airbase (520): -1 health, -10% air damage, +5 air slots, +2 XP helicopter, +2
  XP air, +50% air

**Coast, river & sea (3)**

- Drydock (156): -1 health, +2 XP sea, +50% sea
- Levee (235): +1 river-tile production, -2 health
- International Port (520): +1 sea-tile commerce, -3 health

**Government & maintenance (2)**

- Telegraph Office (150): +5% culture, -15% maintenance
- Skyscraper (650): +5 commerce, +5 production, +1 free specialist, +100% hurry cost,
  slots: 1 engineer, 1 lawyer

**Espionage (2)**

- Intelligence Agency (235): +2 XP spy
- Police Station (260): +10% maintenance, slots: 1 lawyer

**Power (3)**

- Coal Plant (195): -2 health, gives power
- Hydro Plant (260): gives power
- Oil Power Plant (325): gives power

**Air & space (1)**

- Airfield (325): +4 commerce, -1 health, +4 air slots

**Other (1)**

- Zoo (260): +2 culture, +1 happy, resource yields, slots: 1 scientist

**National wonders (19)**: Aluminum Factory, Cement Mill, Chemical Plant, Federal
Reserve, Fertilizer Plant, First Nuclear Test, Flak Tower, Ironworks, Labor Union, Mt.
Rushmore, National Park, National Redoubt, National Weather Service, Oil Refinery,
Propaganda Net, Radio Telescope, Red Cross, Rubber Factory, Wall Street

**World wonders (14)**: Bolshoi, Broadway, Cristo Redentor, Crystal Palace, Edison's
Workshop, Eiffel Tower, Einstein's Laboratory, Hollywood, Kremlin, Neuschwanstein,
Pentagon, Reichstag, Statue of Liberty, Universal Suffrage

**Civ uniques**: Assembly Plant (replaces Factory), Dike (replaces Levee), Shale Plant
(replaces Coal Plant), Vysilac (replaces Broadcast Tower)

### Modern (34 buildings)

**Production (4)**

- Recycled Goods Factory (270): resource yields, resource happy/health
- Industrial Park (400): +50% production, -2 health, -50% military build, slots: 3
  engineer
- Manufacturing Plant (650): +50% production, +10% commerce if powered, +75% production
  if powered, -2 health, slots: 2 engineer
- Industrial Robots (1000): +25% production, -2 happy, +1 health, slots: 1 engineer

**Food & growth (2)**

- Hydroponic Farm (600): +9 food, +1 health
- Food Processing Plant (700): +3 food, resource yields

**Gold & commerce (3)**

- Design Studio (490): +25% commerce, slots: 2 artist
- E-Bank (560): +60% gold, slots: 1 merchant
- Shopping District (700): +50% gold, resource happy/health, slots: 2 merchant

**Science (5)**

- Research Laboratory (325): +12 research, -1 health, slots: 1 scientist
- Data Center (490): +25% commerce, slots: 1 scientist
- Accelerator (700): +5% commerce, +20% research, slots: 1 scientist
- Computer Network (700): +10% gold, +30% research, -1 health
- Genetics Laboratory (900): +8 research, -2 happy, slots: 1 scientist

**Culture (3)**

- Communication Tower (300): +30% culture, -33% maintenance, resource happy/health,
  slots: 2 artist
- TV Station (300): +25% culture, slots: 1 artist
- Convention Centre (490): +25% culture, +25% great people

**Happiness (2)**

- Social Justice Organization (265): -10% gold, +2 happy, +2 health, +10% great people
- Vacation Resort (350): +10% culture, +2 happy, slots: 1 merchant

**Health (2)**

- Recycling Center (420): +1 happy, +3 health, +15% maintenance
- Organ Bank (600): +2 health, +10% heal

**Defense (1)**

- Anti-Missile Batteries (800): +25% defence, +25% vs bombard, -25% air damage, -25%
  nuke damage

**Military training & unit building (6)**

- Think Tank (280): +10% military build
- Missile Lab (350): +50% 5 unit types
- Biological Warfare Lab (490): -1 happy, -1 health
- Combat Simulator (500): +2 XP land
- Flight Simulator (500): +2 XP air
- Warhead Factory (600): -2 happy, -1 health

**Espionage (3)**

- Security Bureau (265): +10% maintenance, +1 XP spy, slots: 2 lawyer
- Safehouse (300): free logistics1
- Surveillance Network (450): -2 happy

**Power (2)**

- Nuclear Plant (350): gives power
- Solar Plant (400): gives power

**Air & space (1)**

- Airport (420): +8 commerce, -3 health, +6 air slots

**National wonders (9)**: Biofuel Refinery, Broadcast Network, Centers for Disease
Control, Deep Space Research Institute, National Sports League, Secret Army Base,
Silicon Valley, Supercollider, World Bank

**World wonders (14)**: Burning Man, Gardens by the Bay, Great Firewall, Las Vegas
Strip, Madison Avenue, Rock N Roll, SETI Program, The Agency, Three Gorges Dam, UN
Mission, United Nations, Woodstock, World News Network, World Trade Center

**Civ uniques**: Mall (replaces Shopping District), Research Institute (replaces
Research Laboratory)

### Transhuman (37 buildings)

**Production (3)**

- Android Factory (1500): slots: 1 engineer, 1 scientist, free android
- Nanofactory (1500): +50% production, +10% commerce if powered, +135% production if
  powered, slots: 3 engineer
- Omnifactory (1500): +50% commerce, +350% production, +15% military build

**Food & growth (3)**

- Fish Farm (700): +1 sea-tile food, +1 river-tile food, +1 health
- Orbital Factory (900): +9 food, +5 production, +100% hurry cost
- Farmscraper (1200): +10 food, +4 health, +50% food kept, +100% hurry cost, resource
  yields

**Gold & commerce (1)**

- Hypermarket (850): +10% food, +100% gold, +15% food if powered, resource happy/health,
  slots: 6 merchant

**Science (4)**

- Cloning Tanks (300): -1 happy, -1 health, slots: 1 scientist
- Quantum Lab (750): +20 research, +2 great-people points, free scientist
- Gengineer (900): +12 research, slots: 1 scientist
- Infomatrix (960): +75% research, slots: 3 scientist

**Culture (4)**

- Arthub (235): +25% culture, +5 culture, +3 happy, resource happy/health
- Network Node (500): +50% culture, +10% gold, +30% research, -40% maintenance, resource
  happy/health, slots: 2 artist
- Holotheatre (800): +8 culture, +3 happy, +100% hurry cost, resource happy/health,
  slots: 1 artist
- Paradise Garden (1200): +4 commerce, +5 culture, +4 happy, +3 health, +2 free
  specialist, slots: 1 artist, 1 scientist

**Happiness (3)**

- Hab Complex (600): special rule only
- Mind-Control Center (600): -10% food, -10% production, -25% research
- Zero G Sports Arena (1200): +6 happy

**Health (5)**

- Waste Digester (400): +8 health
- Regenerator (500): +12 health, +40% heal
- Augmentation Center (1500): free combat_ai1, free android
- Incubation Center (1500): +2 health, +30% heal, +1 free specialist, free heal
- Transporter (1600): +20% production, +2 happy, +5 health, +3 capital commerce, slots:
  1 merchant

**Defense (3)**

- Railgun Turret (500): special rule only
- Automated Defenses (575): +50% defence, -25% air damage
- Arcology Shield (600): +5 commerce, +5 production, +4 health, +100% defence, +50% vs
  bombard, -50% air damage, -50% nuke damage, +1 free specialist, slots: 1 engineer, 1
  lawyer

**Military training & unit building (3)**

- Aerospace Complex (1000): -20% air damage, +8 air slots, +4 XP helicopter, +4 XP air,
  +50% air
- Holographic Combat Simulator (1000): +4 XP land
- Mech Assembly Plant (1500): +30% military build, slots: 1 engineer

**Coast, river & sea (1)**

- Naval Yard (700): -1 health, +4 XP sea, +50% sea

**Government & maintenance (3)**

- Corporate Enclave (600): -2 happy, -2 health, -20% maintenance, +2 free specialist
- Arcology (750): +5 commerce, +5 production, +3 health, +1 free specialist, slots: 1
  engineer, 1 lawyer
- Voting Link (1500): special rule only

**Espionage (1)**

- Security Center (750): +10% maintenance, -35% air damage, +1 XP spy, slots: 3 lawyer

**Power (2)**

- Power Receiver (300): gives power
- Tidal Power Plant (780): gives power

**Air & space (1)**

- Spaceport (800): +12 commerce, -3 health, +8 air slots

**National wonders (10)**: Computer Center, Deep Core Mine, Durasteel Plant, Fusion
Power Plant, Mind Storage, Nanite Lab, Nano Research Department, Orbital Hotel,
Replicator Plant, Research Hospital

**World wonders (9)**: Ascension Gate, Dinosaur Park, Global Stock Exchange, Meeting of
Minds, Nanite Defuser, National Shield, Pleistocene Park, Space Elevator, Technological
Capital

### Outside the ages

- No tech: Fire Pit, Myth of the Hero, Ceremonial Altar
- Religion mod: 48 regular buildings, mostly a temple, monastery and cathedral repeated
  for each religion.
- Corporations mod: 56 corporation buildings, of which 20 are per-city branches.

## Part 3: Units by age and role

Shown as name (strength / moves / cost) → what it upgrades to. Air units show air
strength.

### Ancient

- **Melee (3)**: Warrior (2/1/15) → Archer or Axeman or Spearman; Javelineer (3/1/25) →
  Spearman; Spearman (4/1/35) → Pikeman
- **Archers (2)**: Slinger (2/1/20) → Archer; Archer (3/1/40) → Crossbowman or
  Longbowman
- **Mounted (3)**: Horseman (4/2/30) → Horse Archer; Chariot (5/2/40) → Heavy Horseman;
  Elephant Rider (6/1/65) → War Elephant
- **Siege & guns (1)**: Battering Ram (4/1/50) → Catapult or Trebuchet
- **Recon (1)**: Scout (1/2/15) → Explorer
- **Ships (sail) (1)**: Galley (2/2/25) → Cog
- **Trade (1)**: Trader (2/2/60) → Caravan
- **Civilian (3)**: Settler (0/2/0) → Colonist; Work Boat (0/2/30) → Modern Workboat;
  Worker (0/2/60) → Clones
- **Civilian & support (1)**: Shaman (0/1/40) → Medicus
- *Civ uniques*: Bowman (for Archer, Babylonian Empire), Fiskerfartoj (for Work Boat,
  Danish Empire), Gasindii (for Spearman, Langobard Empire), Hittite Chariot (for
  Chariot, Hittite Empire), Holkan (for Spearman, Maya Empire), Immortal (for Chariot,
  Persian Empire), Impi (for Spearman, Zulu Empire), Konnik (for Horseman, Bulgarian
  Empire), Redu (for Spearman, Assyrian Empire), Skirmisher (for Archer, Malinese
  Empire), War Chariot (for Chariot, Egyptian Empire)

### Classical

- **Melee (4)**: Axeman (5/1/40) → Maceman; Pikeman (6/1/50) → Heavy Pikeman; Light
  Swordsman (7/1/60) → Swordsman; Swordsman (9/1/85) → Heavy Swordsman
- **Mounted (4)**: Mounted Infantry (6/2/50) → Man-at-Arms; Horse Archer (7/2/60) →
  Rider; Heavy Horseman (8/2/65) → Knight; War Elephant (9/1/90) → Elephant Bombardier
- **Siege & guns (2)**: Ballista (5/1/75) → Catapult; Catapult (6/1/100) → Trebuchet
- **Recon (1)**: Explorer (3/2/45) → Adventurer
- **Ships (sail) (2)**: War Galley (3/2/34) → Cog or Trireme; Trireme (4/2/50) → Caravel
  or Galleass
- **Spies (1)**: Spy (0/1/40) → Agent
- *Civ uniques*: Ballista Elephant (for War Elephant, Khmer Empire), Battle Elephant
  (for War Elephant, Siamese Empire), Cruithni (for Light Swordsman, Pictish Empire),
  Dog Soldier (for Axeman, Native American Empire), Fianna (for Light Swordsman, Irish
  Empire), Gallic Warrior (for Light Swordsman, Celtic Empire), Gothic Cavalry (for
  Heavy Horseman, Gothic Empire), Highlander (for Swordsman, Scottish Empire), Huskarl
  (for Swordsman, Anglo-Saxon Empire), Hwacha (for Catapult, Korean Empire), Jaguar (for
  Light Swordsman, Aztec Empire), Latgalian Axeman (for Axeman, Latvian Empire),
  Numidian Cavalry (for Horse Archer, Carthaginian Empire), Phalanx (for Axeman, Greek
  Empire), Praetorian (for Light Swordsman, Roman Empire), Tarkan (for Horse Archer,
  Hunnic Empire), Vandal Raider (for Swordsman, Vandal Empire), Vulture (for Axeman,
  Sumerian Empire)

### Medieval

- **Melee (4)**: Heavy Pikeman (9/1/75) → Musketman; Maceman (10/1/85) → Musketman;
  Heavy Swordsman (12/1/110) → Musketman; Crusader (15/2/not built) → Musketman
- **Archers (2)**: Longbowman (8/1/65) → Arquebusier; Crossbowman (9/1/75) → Arquebusier
- **Mounted (4)**: Man-at-Arms (9/2/80) → Dragoon; Rider (10/2/100) → Lancer; Knight
  (12/2/90) → Cuirassier; Noble Knight (15/2/130) → Cuirassier
- **Siege & guns (1)**: Trebuchet (8/1/150) → Bombard
- **Recon (1)**: Adventurer (7/2/140) → Motorcycle
- **Ships (sail) (3)**: Cog (4/2/55) → Galleon; Caravel (6/3/75) → Privateer; Galleass
  (7/2/65) → Frigate
- **Trade (1)**: Caravan (3/2/200) → Freight
- **Civilian & support (2)**: Envoy (0/2/50) → Ambassador; Inquisitor (0/2/100)
- *Civ uniques*: Berserker (for Maceman, Viking Empire), Camel Archer (for Knight,
  Arabian Empire), Carrack (for Caravel, Portuguese Empire), Cataphract (for Knight,
  Byzantine Empire), Cho-Ko-Nu (for Crossbowman, Chinese Empire), Drekar (for Cog,
  Norwegian Empire), Great Galeass (for Galleass, Venetian Empire), Hellebardier (for
  Heavy Pikeman, Swiss Empire), Kalorse (for Knight, Albanian Empire), Keshik (for
  Rider, Mongolian Empire), Landsknecht (for Heavy Pikeman, Frankish Empire), Mohawk
  Archer (for Longbowman, Iroquois Empire), Samurai (for Heavy Swordsman, Japanese
  Empire), Vytis (for Knight, Lithuanian Empire), Welsh Longbowman (for Longbowman,
  Welsh Empire)

### Renaissance

- **Gunpowder & infantry (3)**: Arquebusier (13/1/100) → Dragoon or Musketman; Musketman
  (20/1/180) → Grenadier or Mounted Rifleman or Rifleman; Grenadier (22/1/200) → Modern
  Grenadier
- **Mounted (4)**: Dragoon (15/2/150) → Mounted Rifleman; Elephant Bombardier (16/1/270)
  → Elephant Cavalry; Lancer (18/2/160) → Light Cavalry; Cuirassier (22/2/180) → Cavalry
- **Siege & guns (2)**: Bombard (11/1/280) → Cannon; Cannon (16/1/380) → Artillery
- **Ships (sail) (4)**: Galleon (10/4/130) → Transport; Privateer (11/5/140) → Ironclad;
  Frigate (12/5/150) → Ironclad; Ship of the Line (20/4/270) → Ironclad
- **Civilian (1)**: Colonist (0/2/200) → Pioneer
- **Civilian & support (1)**: Medicus (0/1/120) → Field Surgeon
- *Civ uniques*: Conquistador (for Dragoon, Spanish Empire), East Indiaman (for Galleon,
  Dutch Empire), Hussite Infantry (for Arquebusier, Czech Empire), Janissary (for
  Musketman, Ottoman Empire), Musketeer (for Musketman, French Empire), Oromo Warrior
  (for Musketman, Ethiopian Empire), Winged Hussar (for Cuirassier, Polish Empire)

### Industrial

- **Gunpowder & infantry (7)**: Rifleman (26/1/230) → Infantry; Bazooka (32/1/375) →
  Anti-Tank; Infantry (34/1/280) → Modern Infantry or Motorized Infantry; Modern
  Grenadier (34/1/280) → Mechanized Infantry; Motorized Infantry (36/2/400) → Mechanized
  Infantry; Marine (42/1/320) → Modern Marine; Paratrooper (42/1/340) → Modern
  Paratrooper
- **Mounted (4)**: Light Cavalry (24/2/240) → Early Tank; Mounted Rifleman (24/2/300) →
  Motorized Infantry; Cavalry (27/2/270) → Early Tank; Elephant Cavalry (32/1/360) →
  Early Tank
- **Armour (2)**: Early Tank (36/1/300) → Tank; Tank (50/2/420) → Main Battle Tank
- **Siege & guns (5)**: Artillery (22/1/240) → Howitzer; Howitzer (26/1/300) → Mobile
  Artillery; Anti-Air Gun (29/1/240) → Anti-Air Halftrack; Gatling Gun (30/1/250) →
  Machine Gun; Machine Gun (38/1/310) → Minigun
- **Recon (1)**: Motorcycle (20/3/220) → Jeep
- **Ships (steam) (2)**: Ironclad (30/3/200) → Destroyer; Destroyer (45/7/380) → Missile
  Destroyer
- **Ships (diesel) (4)**: Transport (50/6/540) → Fusion Transport; Carrier (60/6/650) →
  Supercarrier; Cruiser (80/8/440) → Missile Cruiser; Battleship (96/7/500) → Fast
  Battleship
- **Submarines (1)**: Submarine (60/6/290) → Nuclear Submarine
- **Fighters (2)**: Biplane (15/1/170) → Fighter; Fighter (28/1/240) → Jet Fighter
- **Bombers (4)**: A-Bomb (1/1/1200) → Tactical Nuke; Airship (10/1/90) → Early Bomber;
  Seaplane (30/1/170) → Strategic Bomber; Early Bomber (30/1/330) → Bomber
- **Missiles & bombs (1)**: Missile (75/1/120) → Cruise Missile
- **Trade (1)**: Freight (5/2/400)
- **Civilian (2)**: Modern Workboat (0/4/200) → Constructor Ship; Pioneer (0/2/250)
- **Spies (1)**: Agent (0/2/80) → Hacker
- **Civilian & support (2)**: Ambassador (0/3/100); Field Surgeon (0/2/180) → Ambulance
- *Civ uniques*: Cossack (for Cavalry, Russian Empire), Huszar Cavalry (for Cavalry,
  Hungarian Empire), Panzer (for Tank, German Empire), Redcoat (for Rifleman, English
  Empire)

### Modern

- **Gunpowder & infantry (6)**: SAM Infantry (45/1/450) → Mobile SAM; Modern Infantry
  (50/1/420) → Mechanized Infantry or Bolter Infantry; Anti-Tank (55/1/540) → EMP
  Infantry or Mechanized Infantry; Special Forces (60/2/500) → Bolter Infantry; Modern
  Marine (62/1/460) → Dropship; Modern Paratrooper (62/1/490) → Dropship
- **Armour (3)**: Mechanized Infantry (70/2/590) → ACV or ACV SAM; Main Battle Tank
  (72/2/600) → Modern Armor; Modern Armor (105/2/875) → Hover Tank, Plasma Armor or
  Stealth Armor
- **Helicopters (2)**: Helicopter (55/4/480) → Gunship; Gunship (80/5/710) → Hybrid
  Gunship
- **Siege & guns (5)**: Anti-Air Halftrack (45/2/350) → Mobile SAM; Mobile Artillery
  (48/2/400) → Rocket Artillery; Minigun (60/1/440) → Bolter Infantry; Rocket Artillery
  (65/2/550) → NLOS Cannon; Mobile SAM (65/2/580) → ACV SAM
- **Recon (1)**: Jeep (30/3/320) → Rover
- **Ships (diesel) (2)**: Missile Destroyer (90/9/470) → Littoral Combat Ship or Stealth
  Destroyer; Stiletto Boat (96/10/460) → Fusion Transport
- **Ships (nuclear) (5)**: Supercarrier (100/9/800) → Fusion Carrier; Stealth Destroyer
  (130/11/670) → Fusion Destroyer; Missile Cruiser (150/10/780) → Littoral Combat Ship;
  Fast Battleship (180/9/650) → Fusion Battleship; Littoral Combat Ship (200/11/1000) →
  Fusion Cruiser
- **Submarines (1)**: Nuclear Submarine (130/8/650) → Fusion Submarine
- **Fighters (2)**: Jet Fighter (45/1/450) → Strike Fighter; Strike Fighter (55/1/580) →
  Aurora Scramjet
- **Bombers (6)**: Blackbird (1/1/900); Bomber (40/1/430) → Strategic Bomber; Strategic
  Bomber (55/1/625) → Stealth Bomber; Nighthawk (60/1/750) → Orbital Bomber; Stealth
  Bomber (70/1/920) → Orbital Bomber; Drone Bombers (110/1/1250) → Orbital Bomber
- **Missiles & bombs (3)**: Tactical Nuke (0/1/750); ICBM (0/1/1500); Cruise Missile
  (200/1/300) → Smart Missile
- **Spies (3)**: Hacker (0/2/160); Special Agent (0/2/200); Top Secret Agent (0/3/500)
- **Civilian & support (1)**: Ambulance (0/3/300)
- *Civ uniques*: Navy SEAL (for Modern Marine, American Empire)

### Transhuman

- **Gunpowder & infantry (1)**: Automatons (70/1/350) → Cyborg
- **Hi-tech infantry (8)**: Rover (50/5/500); ACV SAM (85/3/840); EMP Infantry
  (90/2/920); Cyborg (95/2/540); ACV (100/3/720); Bolter Infantry (110/2/920); Genetic
  Soldier (140/4/600) → Super Soldier; Super Soldier (190/4/800)
- **Mechs & droids (7)**: Walker Droid (96/3/600) → Scout Mech; Power Armored Infantry
  (120/2/900) → Assault Droid; Assault Droid (150/3/1300) → Assault Mech; Scout Mech
  (170/4/1400); Siege Droid (175/2/1600); Assault Mech (220/3/1800); Warbot (290/4/2400)
- **Nanite (2)**: Nanite Swarm (200/5/1350) → Nanite Cloud; Nanite Cloud (400/5/3000)
- **Armour (4)**: Stealth Armor (140/3/1200) → Dreadnought Armor; Hover Tank
  (150/3/1250) → Dreadnought Armor; Plasma Armor (180/3/1500) → Dreadnought Armor;
  Dreadnought Armor (240/3/2000)
- **Helicopters (2)**: Hybrid Gunship (115/6/1000) → Dropship; Dropship (150/7/1350)
- **Siege & guns (1)**: NLOS Cannon (90/3/820) → Siege Droid
- **Ships (nuclear) (5)**: Fusion Transport (120/10/500); Fusion Carrier (160/11/1500);
  Fusion Destroyer (250/13/920); Fusion Cruiser (300/12/1100); Fusion Battleship
  (350/11/1330)
- **Submarines (1)**: Fusion Submarine (280/12/1200)
- **Fighters (2)**: Aurora Scramjet (80/1/1080) → Orbital Fighter; Orbital Fighter
  (120/1/1500)
- **Bombers (1)**: Orbital Bomber (150/1/1670)
- **Missiles & bombs (2)**: Fusion Nova (0/1/9000); Smart Missile (350/1/450)
- **Civilian (3)**: Clones (0/3/320) → Android; Constructor Ship (0/6/400); Android
  (0/3/600)
- **Spies (1)**: Nanite Spy (0/4/1000)

### Outside the ages

- 34 animals (wild and captured), 13 missionaries (one per religion), 36 corporation
  executives and guild masters, and the great people.
