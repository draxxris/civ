# Unit art inventory (gameplay facts only)

Built from the rules data (`src/Ariel.Rules/Military/data/unit*.json` and `src/Mods/*/data/unit.json`, civilization `unitOverrides`). No art file was opened or described; nothing here records how existing models look. Purpose: plan replacement 3D models with new original designs.

Exception: 22 units the data could not classify were settled from their existing isometric shot (rows noted "from its shot"). Those notes say only what the model is, such as a cargo truck or a two-horse chariot, never how it looks.

## How to read this

- **Art id**: the part of the unit id after the colon. `GameCatalog.ModelPath(id)` loads `<owning mod>/art/models/<art id>.glb`, so the art id always equals the unit id suffix. `NONE` means the mod ships no model for the unit.
- **Era / tech**: the era field and the research requirement(s) from the unit data (`-` = none, e.g. starting or special units).
- **Domain**: land/sea/air from the unit `domain` field. Helicopters are `domain_land` in the data; shown as air (rotor). ICBM is `domain_immobile`.
- **Class**: `combatType` (`unitcombat_*`), `-` when the unit has none (great people, treasure).
- **Archetype and weapon class**: derived from class, tech, name and stats. A trailing `?` marks a guess. Two archetypes beyond the requested list were added: `animal (quadruped)` and `mech/robot-walker`.
- **Strength (Str) and air strength (Air)** are the raw data values, a size/tier hint only.

## 1. Unit table (356 units, grouped by archetype)

### infantry (69)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:american_navy_seal | Navy SEAL | american_navy_seal | modern | modern_warfare | land | gun | infantry | automatic | unique unit; replaces modern_marine for america | 64/0 |
| military:anglo_saxon_huscarl | Huskarl | anglo_saxon_huscarl | classical | smithing | land | melee | infantry | club/axe? | unique unit; replaces swordsman for anglo_saxon | 10/0 |
| military:archer | Archer | archer | ancient | archery | land | archer | infantry | bow |  | 3/0 |
| military:arquebusier | Arquebusier | arquebusier | renaissance | matchlock | land | gun | infantry | firearm-early |  | 13/0 |
| military:assyrian_redu | Redu | assyrian_redu | ancient | bronze_working | land | melee | infantry | spear/pike | unique unit; replaces spearman for assyria | 4/0 |
| military:at_infantry | Anti-Tank | at_infantry | modern | composites | land | gun | infantry | launcher |  | 55/0 |
| military:automatons | Automatons | automatons | transhuman | human_machine_interface | land | gun | infantry | automatic? (futuristic firearm) |  | 70/0 |
| military:axeman | Axeman | axeman | classical | metal_casting | land | melee | infantry | club/axe? |  | 5/0 |
| military:axeman_latvia | Latgalian Axeman | axeman_latvia | classical | metal_casting | land | melee | infantry | club/axe? | unique unit; replaces axeman for latvia | 5/0 |
| military:aztec_jaguar | Jaguar | aztec_jaguar | classical | iron_working | land | melee | infantry | sword | unique unit; replaces light_swordsman for aztec | 7/0 |
| military:babylon_bowman | Bowman | babylon_bowman | ancient | archery | land | archer | infantry | bow | unique unit; replaces archer for babylon | 3/0 |
| military:bazooka | Bazooka | bazooka | industrial | mechanized_warfare | land | gun | infantry | launcher |  | 32/0 |
| military:bleeder | Genetic Soldier | bleeder | transhuman | cloning | land | hitech | infantry | automatic? (futuristic firearm) |  | 140/0 |
| military:celtic_gallic_warrior | Gallic Warrior | celtic_gallic_warrior | classical | iron_working | land | melee | infantry | sword | unique unit; replaces light_swordsman for celt | 8/0 |
| military:china_chokonu | Cho-Ko-Nu | china_chokonu | medieval | engineering | land | archer | infantry | crossbow | unique unit; replaces crossbowman for china | 9/0 |
| military:crossbowman | Crossbowman | crossbowman | medieval | engineering | land | archer | infantry | crossbow |  | 9/0 |
| military:crusader | Crusader | crusader | medieval | fundamentalism | land | melee | infantry | sword |  | 15/0 |
| military:cyborg | Cyborg | cyborg | transhuman | cybernetics | land | hitech | infantry | automatic? (futuristic firearm) |  | 95/0 |
| military:czech_hussite | Hussite Infantry | czech_hussite | renaissance | matchlock | land | gun | infantry | firearm-early | unique unit; replaces arquebusier for czech | 15/0 |
| military:emp_infantry | EMP Infantry | emp_infantry | transhuman | wireless_electricity | land | hitech | infantry | automatic? (futuristic firearm) |  | 90/0 |
| military:english_redcoat | Redcoat | english_redcoat | industrial | rifling | land | gun | infantry | rifle | unique unit; replaces rifleman for england | 26/0 |
| military:ethiopian_oromo_warrior | Oromo Warrior | ethiopian_oromo_warrior | renaissance | flintlock | land | gun | infantry | firearm-early | unique unit; replaces musketman for ethiopia | 20/0 |
| military:feral | Super Soldier | feral | transhuman | artificial_evolution | land | hitech | infantry | automatic? (futuristic firearm) |  | 190/0 |
| military:french_musketeer | Musketeer | french_musketeer | renaissance | flintlock | land | gun | infantry | firearm-early | unique unit; replaces musketman for france | 20/0 |
| military:greek_phalanx | Phalanx | greek_phalanx | classical | metal_casting | land | melee | infantry | spear/pike | unique unit; replaces axeman for greece | 6/0 |
| military:grenadier | Grenadier | grenadier | renaissance | grand_war | land | gun | infantry | firearm-early? (grenades) |  | 22/0 |
| military:heavy_pikeman | Heavy Pikeman | heavy_pikeman | medieval | armor_crafting | land | melee | infantry | spear/pike |  | 9/0 |
| military:heavy_swordsman | Heavy Swordsman | heavy_swordsman | medieval | armor_crafting | land | melee | infantry | sword |  | 12/0 |
| military:highlander | Highlander | highlander | classical | smithing | land | melee | infantry | sword | unique unit; replaces swordsman for scotland | 9/0 |
| military:holy_roman_landsknecht | Landsknecht | holy_roman_landsknecht | medieval | armor_crafting | land | melee | infantry | spear/pike | unique unit; replaces heavy_pikeman for holy_roman | 9/0 |
| military:incan_quechua | Quechua | incan_quechua | - | - | land | melee | infantry | club/axe | unique unit; replaces warrior for inca | 2/0 |
| military:infantry | Infantry | infantry | industrial | automatic_weapons | land | gun | infantry | rifle/automatic? |  | 34/0 |
| military:irish_fianna | Fianna | irish_fianna | classical | iron_working | land | melee | infantry | sword | unique unit; replaces light_swordsman for ireland | 7/0 |
| military:iroquois_mohawkarcher | Mohawk Archer | iroquois_mohawkarcher | medieval | feudalism | land | archer | infantry | bow | unique unit; replaces longbowman for iroquois | 8/0 |
| military:japan_samurai | Samurai | japan_samurai | medieval | armor_crafting | land | melee | infantry | sword | unique unit; replaces heavy_swordsman for japan | 13/0 |
| military:javelineer | Javelineer | javelineer | ancient | woodworking | land | melee | infantry | spear/pike |  | 3/0 |
| military:light_swordsman | Light Swordsman | light_swordsman | classical | iron_working | land | melee | infantry | sword |  | 7/0 |
| military:lombard_gasindii | Gasindii | lombard_gasindii | ancient | bronze_working | land | melee | infantry | spear/pike | unique unit; replaces spearman for lombard | 5/0 |
| military:longbowman | Longbowman | longbowman | medieval | feudalism | land | archer | infantry | bow |  | 8/0 |
| military:maceman | Maceman | maceman | medieval | machinery | land | melee | infantry | club/axe |  | 10/0 |
| military:mali_skirmisher | Skirmisher | mali_skirmisher | ancient | archery | land | archer | infantry | bow | unique unit; replaces archer for mali | 4/0 |
| military:marine | Marine | marine | industrial | amphibious_warfare | land | gun | infantry | rifle |  | 42/0 |
| military:maya_holkan | Holkan | maya_holkan | ancient | bronze_working | land | melee | infantry | spear/pike | unique unit; replaces spearman for maya | 5/0 |
| military:modern_grenadier | Modern Grenadier | modern_grenadier | industrial | automatic_weapons | land | gun | infantry | launcher (grenade) + automatic | soldier with grenade and assault rifle (from its shot) | 34/0 |
| military:modern_infantry | Modern Infantry | modern_infantry | modern | synthetic_fibers | land | gun | infantry | automatic |  | 50/0 |
| military:modern_marine | Modern Marine | modern_marine | modern | modern_warfare | land | gun | infantry | automatic |  | 62/0 |
| military:modern_paratrooper | Modern Paratrooper | modern_paratrooper | modern | synthetic_fibers | land | gun | infantry | automatic |  | 62/0 |
| military:musketman | Musketman | musketman | renaissance | flintlock | land | gun | infantry | firearm-early |  | 20/0 |
| military:native_america_dog_soldier | Dog Soldier | native_america_dog_soldier | classical | metal_casting | land | melee | infantry | club/axe? | unique unit; replaces axeman for native_america | 5/0 |
| military:ottoman_janissary | Janissary | ottoman_janissary | renaissance | flintlock | land | gun | infantry | firearm-early | unique unit; replaces musketman for ottoman | 20/0 |
| military:paratrooper | Paratrooper | paratrooper | industrial | amphibious_warfare | land | gun | infantry | rifle |  | 42/0 |
| military:picts_cruithni | Cruithni | picts_cruithni | classical | iron_working | land | melee | infantry | sword | unique unit; replaces light_swordsman for picts | 7/0 |
| military:pikeman | Pikeman | pikeman | classical | vassalage | land | melee | infantry | spear/pike |  | 6/0 |
| military:rifleman | Rifleman | rifleman | industrial | rifling | land | gun | infantry | rifle |  | 26/0 |
| military:rome_praetorian | Praetorian | rome_praetorian | classical | iron_working | land | melee | infantry | sword | unique unit; replaces light_swordsman for rome | 9/0 |
| military:sam_infantry | SAM Infantry | sam_infantry | modern | jet_propulsion | land | gun | infantry | launcher |  | 45/0 |
| military:shaolin | Shaolin Monk | shaolin | classical | philosophy | land | melee | infantry | staff/religious | monk on foot with a staff (from its shot) | 10/0 |
| military:slinger | Slinger | slinger | ancient | hunting | land | archer | infantry | sling? | shot shows a shield but no weapon (from its shot) | 2/0 |
| military:spearman | Spearman | spearman | ancient | bronze_working | land | melee | infantry | spear/pike |  | 4/0 |
| military:special_forces | Special Forces | special_forces | modern | laser | land | gun | infantry | automatic |  | 60/0 |
| military:special_infantry | Bolter Infantry | special_infantry | transhuman | railgun | land | hitech | infantry | automatic? (futuristic firearm) |  | 110/0 |
| military:sumerian_vulture | Vulture | sumerian_vulture | classical | metal_casting | land | melee | infantry | club/axe? | unique unit; replaces axeman for sumeria | 6/0 |
| military:swiss_hellebardier | Hellebardier | swiss_hellebardier | medieval | armor_crafting | land | melee | infantry | spear/pike | unique unit; replaces heavy_pikeman for switzerland | 10/0 |
| military:swordsman | Swordsman | swordsman | classical | smithing | land | melee | infantry | sword |  | 9/0 |
| military:vandal_raider | Vandal Raider | vandal_raider | classical | smithing | land | melee | infantry | sword | unique unit; replaces swordsman for vandal | 9/0 |
| military:viking_beserker | Berserker | viking_beserker | medieval | machinery | land | melee | infantry | club/axe | unique unit; replaces maceman for viking | 11/0 |
| military:warrior | Warrior | warrior | - | - | land | melee | infantry | club/axe |  | 2/0 |
| military:welsh_longbowman | Welsh Longbowman | welsh_longbowman | medieval | feudalism | land | archer | infantry | bow | unique unit; replaces longbowman for wales | 9/0 |
| military:zulu_impi | Impi | zulu_impi | ancient | bronze_working | land | melee | infantry | spear/pike | unique unit; replaces spearman for zulu | 4/0 |

### cavalry-horse (28)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:adventurer | Adventurer | adventurer | medieval | compass | land | recon | cavalry-horse | staff or lance? | rider with a long pole (from its shot) | 7/0 |
| military:albanian_light_guerilla_cavalry | Kalorse | albanian_light_guerilla_cavalry | medieval | chivalry | land | mounted | cavalry-horse | spear/pike (lance)? | unique unit; replaces knight for albania | 12/0 |
| military:bulgarian_konnik | Konnik | bulgarian_konnik | ancient | horseback_riding | land | mounted | cavalry-horse | spear/pike | unique unit; replaces horseman for bulgaria | 4/0 |
| military:byzantine_cataphract | Cataphract | byzantine_cataphract | medieval | chivalry | land | mounted | cavalry-horse | spear/pike (lance)? | unique unit; replaces knight for byzantium | 13/0 |
| military:carthage_numidian_cavalry | Numidian Cavalry | carthage_numidian_cavalry | classical | horse_breeding | land | mounted | cavalry-horse | bow | unique unit; replaces horse_archer for carthage | 6/0 |
| military:cavalry | Cavalry | cavalry | industrial | rifling | land | mounted | cavalry-horse | sword/rifle? |  | 27/0 |
| military:cavalry_light | Light Cavalry | cavalry_light | industrial | military_science | land | mounted | cavalry-horse | sword? |  | 24/0 |
| military:chivalry | Noble Knight | chivalry | medieval | chivalry | land | mounted | cavalry-horse | spear/pike (lance)? |  | 15/0 |
| military:cuirassier | Cuirassier | cuirassier | renaissance | flintlock | land | mounted | cavalry-horse | sword |  | 22/0 |
| military:dragoon | Dragoon | dragoon | renaissance | matchlock | land | mounted | cavalry-horse | firearm-early |  | 15/0 |
| military:gothic_cavalry | Gothic Cavalry | gothic_cavalry | classical | stirrup | land | mounted | cavalry-horse | sword | unique unit; replaces light_cavalry for goths | 8/0 |
| military:heavy_cavalry | Rider | heavy_cavalry | medieval | heraldry | land | mounted | cavalry-horse | spear/pike (lance)? |  | 10/0 |
| military:horse_archer | Horse Archer | horse_archer | classical | horse_breeding | land | mounted | cavalry-horse | bow |  | 7/0 |
| military:horseman | Horseman | horseman | ancient | horseback_riding | land | mounted | cavalry-horse | spear/pike |  | 4/0 |
| military:hungarian_huszar_cavalry | Huszar Cavalry | hungarian_huszar_cavalry | industrial | rifling | land | mounted | cavalry-horse | sword | unique unit; replaces cavalry for hungary | 27/0 |
| military:huns_tarkan | Tarkan | huns_tarkan | classical | horse_breeding | land | mounted | cavalry-horse | bow | unique unit; replaces horse_archer for huns | 7/0 |
| military:knight | Knight | knight | medieval | chivalry | land | mounted | cavalry-horse | spear/pike (lance)? |  | 12/0 |
| military:lancer | Lancer | lancer | renaissance | flintlock | land | mounted | cavalry-horse | spear/pike (lance)? |  | 18/0 |
| military:light_cavalry | Heavy Horseman | light_cavalry | classical | stirrup | land | mounted | cavalry-horse | sword |  | 8/0 |
| military:lithuanian_vytis | Vytis | lithuanian_vytis | medieval | chivalry | land | mounted | cavalry-horse | spear/pike (lance)? | unique unit; replaces knight for lithuania | 12/0 |
| military:man_at_arms | Man-at-Arms | man_at_arms | medieval | heraldry | land | mounted | cavalry-horse | sword |  | 9/0 |
| military:mongol_keshik | Keshik | mongol_keshik | medieval | heraldry | land | mounted | cavalry-horse | spear/pike (lance)? | unique unit; replaces heavy_cavalry for mongol | 10/0 |
| military:mounted_infantry | Mounted Infantry | mounted_infantry | classical | horse_breeding | land | mounted | cavalry-horse | spear/pike? |  | 6/0 |
| military:mounted_rifleman | Mounted Rifleman | mounted_rifleman | industrial | rifling | land | mounted | cavalry-horse | rifle |  | 24/0 |
| military:persia_immortal | Immortal | persia_immortal | ancient | animal_husbandry | land | mounted | cavalry-horse | spear/pike | unique unit; replaces chariot for persia; mounted spearman, not a chariot (from its shot) | 5/0 |
| military:polish_heavy_hussar | Winged Hussar | polish_heavy_hussar | renaissance | flintlock | land | mounted | cavalry-horse | sword | unique unit; replaces cuirassier for poland | 18/0 |
| military:russia_cossack | Cossack | russia_cossack | industrial | rifling | land | mounted | cavalry-horse | sword | unique unit; replaces cavalry for russia | 27/0 |
| military:spanish_conquistador | Conquistador | spanish_conquistador | renaissance | matchlock | land | mounted | cavalry-horse | firearm-early | unique unit; replaces dragoon for spain | 15/0 |

### cavalry-other (10)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:arabia_camelarcher | Camel Archer | arabia_camelarcher | medieval | chivalry | land | mounted | cavalry-other | bow (camel) | unique unit; replaces knight for arabia | 11/0 |
| military:chariot | Chariot | chariot | ancient | the_wheel | land | mounted | cavalry-other | sword | chariot, one horse, one crew (from its shot) | 5/0 |
| military:egypt_warchariot | War Chariot | egypt_warchariot | ancient | the_wheel | land | mounted | cavalry-other | spear/pike | unique unit; replaces chariot for egypt; chariot, two horses, driver and spearman (from its shot) | 6/0 |
| military:elephant_bombard | Elephant Bombardier | elephant_bombard | renaissance | gunpowder | land | mounted | cavalry-other | launcher? (gun on elephant) |  | 16/0 |
| military:elephant_cavalry | Elephant Cavalry | elephant_cavalry | industrial | rifling | land | mounted | cavalry-other | rifle? (elephant) |  | 32/0 |
| military:elephant_rider | Elephant Rider | elephant_rider | ancient | military_training,horseback_riding | land | mounted | cavalry-other | spear/pike? (elephant) |  | 6/0 |
| military:hittites_hittite_chariot | Hittite Chariot | hittites_hittite_chariot | ancient | the_wheel | land | mounted | cavalry-other | spear/pike | unique unit; replaces chariot for hittites; chariot, two horses, driver and spearman (from its shot) | 5/0 |
| military:khmer_ballista_elephant | Ballista Elephant | khmer_ballista_elephant | classical | stirrup | land | mounted | cavalry-other | bow (large) | unique unit; replaces war_elephant for khmer; elephant with one rider at a large bow (from its shot); the original military:ballista art pointed to this same model | 9/0 |
| military:siam_elephant | Battle Elephant | siam_elephant | classical | stirrup | land | mounted | cavalry-other | spear/pike? (elephant) | unique unit; replaces war_elephant for siam | 10/0 |
| military:war_elephant | War Elephant | war_elephant | classical | stirrup | land | mounted | cavalry-other | spear/pike? (elephant) |  | 9/0 |

### civilian/person (78)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| corporations:executive_1 | Cereal Mills Executive | executive_1 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_2 | Sid's Sushi Executive | executive_2 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_3 | Std Ethanol Executive | executive_3 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_4 | CreateCon Executive | executive_4 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_5 | Mining Inc Executive | executive_5 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_6 | AlumCo Executive | executive_6 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_7 | Civ Jewels Executive | executive_7 | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_adventure | Adventure Executive | executive_adventure | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_apotheguild | Master Apothecarian | executive_apotheguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_artistguild | Master Artist | executive_artistguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_bakerguild | Master Baker | executive_bakerguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_blacksmguild | Master Blacksmith | executive_blacksmguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_burgerworld | Burgerworld Executive | executive_burgerworld | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_butcherguild | Master Butcher | executive_butcherguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_carpenterguild | Master Carpenter | executive_carpenterguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_clerksguild | Master Clerk | executive_clerksguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_drapersguild | Master Draper | executive_drapersguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_empcloth | Emperors Clothing Executive | executive_empcloth | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_equestguild | Master Equestrian | executive_equestguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_ewtrade | East West Traders Executive | executive_ewtrade | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_fashion | Fashion Executive | executive_fashion | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_fishmonguild | Master Fishmonger | executive_fishmonguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_glassguild | Master Glassblower | executive_glassguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_goldsmguild | Master Goldsmith | executive_goldsmguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_grocerguild | Master Grocer | executive_grocerguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_mallwart | MallWart Executive | executive_mallwart | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_mapster | Mapster Executive | executive_mapster | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_masonguild | Master Masoner | executive_masonguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_mercerguild | Master Mercer | executive_mercerguild | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_milehigh | MileHigh Executive | executive_milehigh | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_mobby | Mobby Meats Executive | executive_mobby | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_red | Red Curtains Executive | executive_red | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_safari | Safari Hunters Executive | executive_safari | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_ultsoldier | Ultimate Soldiers Executive | executive_ultsoldier | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:executive_wonka | Wonka Confectioneries Executive | executive_wonka | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| corporations:moonbean_executive | MoonBean Coffee Executive | moonbean_executive | - | - | land | executive | civilian/person | unarmed | corporation executive | 0/0 |
| espionage:007 | Top Secret Agent | 007 | modern | electronics | land | spy | civilian/person | unarmed? | espionage unit | 0/0 |
| espionage:agent | Agent | agent | industrial | photography | land | spy | civilian/person | unarmed? | espionage unit | 0/0 |
| espionage:hacker | Hacker | hacker | modern | cyberwarfare | land | spy | civilian/person | unarmed? | espionage unit | 0/0 |
| espionage:nanite_spy | Nanite Spy | nanite_spy | transhuman | nanobotics | land | spy | civilian/person | unarmed? | espionage unit | 0/0 |
| espionage:special_agent | Special Agent | special_agent | modern | electronics | land | spy | civilian/person | unarmed? | espionage unit | 0/0 |
| espionage:spy | Spy | spy | classical | alphabet | land | spy | civilian/person | unarmed? | espionage unit | 0/0 |
| military:ambassador | Ambassador | ambassador | industrial | telegraph | land | - | civilian/person | unarmed |  | 0/0 |
| military:artist | Great Artist | artist | - | - | land | - | civilian/person | unarmed | great person | 0/0 |
| military:clones | Clones | clones | transhuman | cloning | land | worker | civilian/person | tool? |  | 0/0 |
| military:colonist | Colonist | colonist | renaissance | colonialism | land | settler | civilian/person | unarmed? | founds cities | 0/0 |
| military:engineer | Great Engineer | engineer | - | - | land | - | civilian/person | tool? | great person | 0/0 |
| military:envoy | Envoy | envoy | medieval | paper | land | - | civilian/person | unarmed |  | 0/0 |
| military:explorer | Explorer | explorer | classical | alphabet | land | recon | civilian/person | unarmed | on foot (from its shot) | 3/0 |
| military:great_diplomat | TXT_UNIT_GREAT_DIPLOMAT | great_diplomat | - | - | land | - | civilian/person | unarmed | great person | 0/0 |
| military:great_general | Great General | great_general | - | - | land | commander | civilian/person | unarmed? (commander) | great person | 0/0 |
| military:great_spy | Great Spy | great_spy | - | - | land | - | civilian/person | unarmed | great person | 0/0 |
| military:indian_fast_worker | Fast Worker | indian_fast_worker | - | - | land | worker | civilian/person | tool | unique unit; replaces worker for india | 0/0 |
| military:med_caravan | Caravan | med_caravan | medieval | crop_rotation | land | trade | civilian/person | unarmed? (caravan, possibly cart/animal) |  | 3/0 |
| military:merchant | Great Merchant | merchant | - | - | land | - | civilian/person | unarmed | great person | 0/0 |
| military:pioneer | Pioneer | pioneer | industrial | steam_power | land | settler | civilian/person | unarmed? | founds cities | 0/0 |
| military:prophet | Great Prophet | prophet | - | - | land | - | civilian/person | staff/religious? | great person | 0/0 |
| military:scientist | Great Scientist | scientist | - | - | land | - | civilian/person | unarmed | great person | 0/0 |
| military:scout | Scout | scout | ancient | hunting | land | recon | civilian/person | unarmed | on foot with a pack (from its shot) | 1/0 |
| military:settler | Settler | settler | - | - | land | settler | civilian/person | unarmed? | founds cities | 0/0 |
| military:trade_caravan | Trader | trade_caravan | ancient | trade | land | trade | civilian/person | unarmed? (caravan, possibly cart/animal) |  | 2/0 |
| military:treasure | Treasure | treasure | - | - | land | - | civilian/person | unarmed | immobile? treasure item; hand cart with a chest, one person beside it (from its shot) | 0/0 |
| military:worker | Worker | worker | - | - | land | worker | civilian/person | tool |  | 0/0 |
| military:worker_android | Android | worker_android | transhuman | androids | land | worker | civilian/person | tool? |  | 0/0 |
| religion:asatru_missionary | Gothi | asatru_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:buddhist_missionary | Bodhisattva | buddhist_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:christian_missionary | Priest | christian_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:confucian_missionary | Gentleman | confucian_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:egypt_myth_missionary | Scribe | egypt_myth_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:hellenic_missionary | Oracle | hellenic_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:hindu_missionary | Yogi | hindu_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:inquisitor | Inquisitor | inquisitor | medieval | theology | land | - | civilian/person | staff/religious? |  | 0/0 |
| religion:islamic_missionary | Imam | islamic_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:jewish_missionary | Rabbi | jewish_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:nagualism_missionary | Tlenamacac | nagualism_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:shinto_missionary | Kannushi | shinto_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:taoist_missionary | Alchemist | taoist_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |
| religion:zoroastrian_missionary | Magi | zoroastrian_missionary | - | - | land | missionary | civilian/person | staff/religious? | religion missionary | 0/0 |

### animal (quadruped) (34)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:bear | Bear | bear | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 3/0 |
| military:bengaltiger | Bengal Tiger | bengaltiger | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 2/0 |
| military:boar | Boar | boar | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 2/0 |
| military:bull | Bull | bull | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 2/0 |
| military:captured_bear | Captured Bear | captured_bear | - | - | land | animal | animal (quadruped) | - | captured animal | 3/0 |
| military:captured_bengaltiger | Captured Bengal Tiger | captured_bengaltiger | - | - | land | animal | animal (quadruped) | - | captured animal | 2/0 |
| military:captured_boar | Captured Boar | captured_boar | - | - | land | animal | animal (quadruped) | - | captured animal | 2/0 |
| military:captured_bull | Captured Bull | captured_bull | - | - | land | animal | animal (quadruped) | - | captured animal | 2/0 |
| military:captured_cave_lion | Captured Cave Lion | captured_cave_lion | - | - | land | animal | animal (quadruped) | - | captured animal | 3/0 |
| military:captured_cavebear | Captured Cave Bear | captured_cavebear | - | - | land | animal | animal (quadruped) | - | captured animal | 3/0 |
| military:captured_cheetah | Captured Cheetah | captured_cheetah | - | - | land | animal | animal (quadruped) | - | captured animal | 1/0 |
| military:captured_direwolf | Captured Dire Wolf | captured_direwolf | - | - | land | animal | animal (quadruped) | - | captured animal | 2/0 |
| military:captured_elephant | Captured Elephant | captured_elephant | - | - | land | animal | animal (quadruped) | - | captured animal | 3/0 |
| military:captured_lion | Captured Lion | captured_lion | - | - | land | animal | animal (quadruped) | - | captured animal | 2/0 |
| military:captured_panther | Captured Panther | captured_panther | - | - | land | animal | animal (quadruped) | - | captured animal | 2/0 |
| military:captured_polarbear | Captured Polar Bear | captured_polarbear | - | - | land | animal | animal (quadruped) | - | captured animal | 4/0 |
| military:captured_ram | Captured Ram | captured_ram | - | - | land | animal | animal (quadruped) | - | captured animal | 1/0 |
| military:captured_siberiantiger | Captured Siberian Tiger | captured_siberiantiger | - | - | land | animal | animal (quadruped) | - | captured animal | 3/0 |
| military:captured_stag | Captured Stag | captured_stag | - | - | land | animal | animal (quadruped) | - | captured animal | 1/0 |
| military:captured_stallion | Captured Stallion | captured_stallion | - | - | land | animal | animal (quadruped) | - | captured animal | 1/0 |
| military:captured_wolf | Captured Wolf | captured_wolf | - | - | land | animal | animal (quadruped) | - | captured animal | 1/0 |
| military:cave_lion | Cave Lion | cave_lion | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 3/0 |
| military:cavebear | Cave Bear | cavebear | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 3/0 |
| military:cheetah | Cheetah | cheetah | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 1/0 |
| military:direwolf | Dire Wolf | direwolf | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 2/0 |
| military:elephant | Elephant | elephant | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 3/0 |
| military:lion | Lion | lion | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 2/0 |
| military:panther | Panther | panther | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 2/0 |
| military:polarbear | Polar Bear | polarbear | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 4/0 |
| military:siberiantiger | Siberian Tiger | siberiantiger | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 3/0 |
| military:stag | Stag | stag | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 1/0 |
| military:stallion | Stallion | stallion | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 1/0 |
| military:wild_ram | Ram | wild_ram | - | - | land | animal | animal (quadruped) | - | wild animal | 1/0 |
| military:wolf | Wolf | wolf | - | - | land | animal | animal (quadruped) | - | barbarian/wild animal | 1/0 |

### siege-wheeled (13)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:artillery | Howitzer | artillery | industrial | amphibious_warfare | land | siege | siege-wheeled | launcher |  | 26/0 |
| military:assyria_ram | Battering Ram | assyria_ram | ancient | military_training | land | siege | siege-wheeled | launcher |  | 4/0 |
| military:ballista | Ballista | NONE | classical | mathematics | land | siege | siege-wheeled | launcher |  | 5/0 |
| military:bombard | Bombard | bombard | renaissance | gunpowder | land | siege | siege-wheeled | launcher |  | 11/0 |
| military:cannon | Cannon | cannon | renaissance | physics | land | siege | siege-wheeled | launcher |  | 16/0 |
| military:catapult | Catapult | catapult | classical | siege_warfare | land | siege | siege-wheeled | launcher |  | 6/0 |
| military:gatling_gun | Gatling Gun | gatling_gun | industrial | artillery | land | siege | siege-wheeled | launcher |  | 30/0 |
| military:korean_hwacha | Hwacha | korean_hwacha | classical | siege_warfare | land | siege | siege-wheeled | launcher | unique unit; replaces catapult for korea | 6/0 |
| military:light_artillery | Artillery | light_artillery | industrial | artillery | land | siege | siege-wheeled | launcher |  | 22/0 |
| military:machine_gun | Machine Gun | machine_gun | industrial | automatic_weapons | land | siege | siege-wheeled | launcher |  | 38/0 |
| military:ram | Ram | ram | ancient | woodworking | land | siege | siege-wheeled | launcher |  | 2/0 |
| military:siege_ram | Siege Ram | siege_ram | classical | siege_warfare | land | siege | siege-wheeled | launcher |  | 8/0 |
| military:trebuchet | Trebuchet | trebuchet | medieval | siegecraft | land | siege | siege-wheeled | launcher |  | 8/0 |

### vehicle-tracked/wheeled (28)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:acv | ACV | acv | transhuman | advanced_computers | land | hitech | vehicle-tracked/wheeled | - |  | 100/0 |
| military:acvsam | ACV SAM | acvsam | transhuman | advanced_computers | land | hitech | vehicle-tracked/wheeled | - |  | 85/0 |
| military:armor_m60 | Main Battle Tank | armor_m60 | modern | laser | land | tracked | vehicle-tracked/wheeled | - |  | 72/0 |
| military:armored_car | Armored Car | armored_car | industrial | motorized_transportation | land | tracked | vehicle-tracked/wheeled | - |  | 32/0 |
| military:dreadnought | Dreadnought Armor | dreadnought | transhuman | advanced_warmachines | land | tracked | vehicle-tracked/wheeled | - |  | 240/0 |
| military:early_tank | Early Tank | early_tank | industrial | motorized_transportation | land | tracked | vehicle-tracked/wheeled | - |  | 36/0 |
| military:freight | Freight | freight | industrial | motorized_transportation | land | trade | vehicle-tracked/wheeled | - | trade unit; cargo truck (from its shot) | 5/0 |
| military:future_armor | Hover Tank | future_armor | transhuman | skyroads | land | tracked | vehicle-tracked/wheeled | - |  | 150/0 |
| military:german_panzer | Panzer | german_panzer | industrial | mechanized_warfare | land | tracked | vehicle-tracked/wheeled | - | unique unit; replaces tank for germany | 50/0 |
| military:halftrack | Anti-Air Halftrack | halftrack | modern | advanced_flight | land | siege | vehicle-tracked/wheeled | - |  | 45/0 |
| military:heavy_tank_m26 | Heavy Tank | heavy_tank_m26 | industrial | mechanized_warfare | land | tracked | vehicle-tracked/wheeled | - |  | 60/0 |
| military:jeep | Jeep | jeep | modern | miniaturization | land | recon | vehicle-tracked/wheeled | - |  | 30/0 |
| military:light_aa | Anti-Air Gun | light_aa | industrial | automatic_weapons | land | siege | vehicle-tracked/wheeled | - |  | 29/0 |
| military:light_tank | Light Tank | light_tank | industrial | mechanized_warfare | land | tracked | vehicle-tracked/wheeled | - |  | 41/0 |
| military:mechanized_infantry | Mechanized Infantry | mechanized_infantry | modern | robotics | land | tracked | vehicle-tracked/wheeled | - |  | 70/0 |
| military:minigun | Minigun | minigun | modern | modern_warfare | land | siege | vehicle-tracked/wheeled | - |  | 60/0 |
| military:mobile_artillery | Mobile Artillery | mobile_artillery | modern | microchip | land | siege | vehicle-tracked/wheeled | - |  | 48/0 |
| military:mobile_sam | Mobile SAM | mobile_sam | modern | guided_weapons | land | siege | vehicle-tracked/wheeled | - |  | 65/0 |
| military:modern_armor | Modern Armor | modern_armor | modern | composites | land | tracked | vehicle-tracked/wheeled | - |  | 105/0 |
| military:motorcycle | Motorcycle | motorcycle | industrial | motorized_transportation | land | recon | vehicle-tracked/wheeled | - |  | 20/0 |
| military:motorized_infantry | Motorized Infantry | motorized_infantry | industrial | automatic_weapons | land | gun | vehicle-tracked/wheeled | automatic? |  | 36/0 |
| military:nlos_cannon | NLOS Cannon | nlos_cannon | transhuman | micromechanics | land | siege | vehicle-tracked/wheeled | - |  | 90/0 |
| military:plasma_armor | Plasma Armor | plasma_armor | transhuman | controlled_plasma | land | tracked | vehicle-tracked/wheeled | - |  | 180/0 |
| military:rocket_artillery | Rocket Artillery | rocket_artillery | modern | composites | land | siege | vehicle-tracked/wheeled | - |  | 65/0 |
| military:rover | Rover | rover | transhuman | automated_traffic | land | hitech | vehicle-tracked/wheeled | - |  | 50/0 |
| military:stealth_armor | Stealth Armor | stealth_armor | transhuman | biomimetics | land | tracked | vehicle-tracked/wheeled | - |  | 140/0 |
| military:t95 | Hybrid Tank | t95 | modern | superconductors | land | tracked | vehicle-tracked/wheeled | - |  | 95/0 |
| military:tank | Tank | tank | industrial | mechanized_warfare | land | tracked | vehicle-tracked/wheeled | - |  | 50/0 |

### mech/robot-walker (7)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:assault_droid | Assault Droid | assault_droid | transhuman | advanced_computers | land | assault_mech | mech/robot-walker | - |  | 150/0 |
| military:assault_mech | Assault Mech | assault_mech | transhuman | advanced_warmachines | land | assault_mech | mech/robot-walker | - |  | 220/70 |
| military:hitech_robot | Warbot | hitech_robot | transhuman | sentient_earth | land | assault_mech | mech/robot-walker | - |  | 290/75 |
| military:power_armored_infantry | Power Armored Infantry | power_armored_infantry | transhuman | automated_traffic | land | assault_mech | mech/robot-walker | - |  | 120/35 |
| military:scout_mech | Scout Mech | scout_mech | transhuman | warmachines | land | assault_mech | mech/robot-walker | - |  | 170/50 |
| military:siege_droid | Siege Droid | siege_droid | transhuman | superstrong_alloys | land | assault_mech | mech/robot-walker | - |  | 175/0 |
| military:walker | Walker Droid | walker | transhuman | automated_traffic | land | assault_mech | mech/robot-walker | - |  | 96/0 |

### ship-oared (6)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:drekar | Drekar | drekar | medieval | rudder | sea | wooden_ships | ship-oared | - | unique unit; replaces cog for norway; oared ship with one sail (from its shot) | 6/0 |
| military:galleas | Great Galeass | galleas | medieval | rudder | sea | wooden_ships | ship-oared | - | unique unit; replaces galleass for venezia | 8/0 |
| military:galleass | Galleass | galleass | medieval | rudder | sea | wooden_ships | ship-oared | - |  | 7/0 |
| military:galley | Galley | galley | ancient | ship_building | sea | wooden_ships | ship-oared | - |  | 2/0 |
| military:trireme | Trireme | trireme | classical | naval_warfare | sea | wooden_ships | ship-oared | - |  | 4/0 |
| military:wargalley | War Galley | wargalley | classical | seafaring | sea | wooden_ships | ship-oared | - |  | 3/0 |

### ship-sail (14)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:brigantine | Brigantine | brigantine | renaissance | navigation | sea | wooden_ships | ship-sail | - |  | 10/0 |
| military:caravel | Caravel | caravel | medieval | compass | sea | wooden_ships | ship-sail | - |  | 6/0 |
| military:cog | Cog | cog | medieval | rudder | sea | wooden_ships | ship-sail | - |  | 4/0 |
| military:danish_workboat | Fiskerfartoj | danish_workboat | ancient | sailing | sea | worker | ship-sail | - | unique unit; replaces workboat for denmark | 0/0 |
| military:fluyt | Fluyt | fluyt | renaissance | astronomy | sea | wooden_ships | ship-sail | - |  | 7/0 |
| military:frigate | Frigate | frigate | renaissance | naval_tactics | sea | wooden_ships | ship-sail | - |  | 12/0 |
| military:galleon | Galleon | galleon | renaissance | mercantilism | sea | wooden_ships | ship-sail | - |  | 10/0 |
| military:manowar | Man'O'War | manowar | renaissance | naval_tactics | sea | wooden_ships | ship-sail | - |  | 15/0 |
| military:netherlands_oostindievaarder | East Indiaman | netherlands_oostindievaarder | renaissance | mercantilism | sea | wooden_ships | ship-sail | - | unique unit; replaces galleon for netherlands | 12/0 |
| military:portugal_carrack | Carrack | portugal_carrack | medieval | compass | sea | wooden_ships | ship-sail | - | unique unit; replaces caravel for portugal | 6/0 |
| military:privateer | Privateer | privateer | renaissance | mercantilism | sea | wooden_ships | ship-sail | - |  | 11/0 |
| military:ship_of_the_line | Ship of the Line | ship_of_the_line | renaissance | grand_war | sea | wooden_ships | ship-sail | - |  | 20/0 |
| military:sloop | Sloop | sloop | renaissance | naval_tactics | sea | wooden_ships | ship-sail | - |  | 9/0 |
| military:workboat | Work Boat | workboat | ancient | sailing | sea | worker | ship-sail | - |  | 0/0 |

### ship-steam (8)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:battlecruiser | Battlecruiser | NONE | industrial | industrialism | sea | steam_ships | ship-steam | - |  | 52/0 |
| military:dreadnought_helgoland | Dreadnought | dreadnought_helgoland | industrial | industrialism | sea | steam_ships | ship-steam | - |  | 60/0 |
| military:iron_frigate | Iron Frigate | iron_frigate | industrial | steel | sea | steam_ships | ship-steam | - |  | 24/0 |
| military:ironclad | Ironclad | ironclad | industrial | screw_propeller | sea | steam_ships | ship-steam | - |  | 30/0 |
| military:ironclad_cruiser | Ironclad Cruiser | ironclad_cruiser | industrial | steel | sea | steam_ships | ship-steam | - |  | 32/0 |
| military:pre_dreadnought | Ironclad Battleship | pre_dreadnought | industrial | combustion | sea | steam_ships | ship-steam | - |  | 44/0 |
| military:steamer | Steamer | steamer | industrial | steam_power | sea | steam_ships | ship-steam | - |  | 15/0 |
| military:ww1_destroyer | Destroyer | ww1_destroyer | industrial | radio | sea | steam_ships | ship-steam | - |  | 45/0 |

### ship-modern (18)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:battleship | Fast Battleship | battleship | modern | microchip | sea | nuclear_ships | ship-modern | - |  | 180/0 |
| military:carrier | Carrier | carrier | industrial | amphibious_warfare | sea | diesel_ships | ship-modern | - |  | 60/0 |
| military:construct_ship | Constructor Ship | construct_ship | transhuman | automated_traffic | sea | worker | ship-modern | - |  | 0/0 |
| military:cruiser | Cruiser | cruiser | industrial | mechanized_warfare | sea | diesel_ships | ship-modern | - |  | 80/0 |
| military:destroyer | Missile Destroyer | destroyer | modern | microchip | sea | diesel_ships | ship-modern | - |  | 90/0 |
| military:ff_destroyer_i | Fusion Destroyer | ff_destroyer_i | transhuman | invisibility,fusion | sea | nuclear_ships | ship-modern | - |  | 250/0 |
| military:fusion_battleship | Fusion Battleship | fusion_battleship | transhuman | advanced_warmachines | sea | nuclear_ships | ship-modern | - |  | 350/0 |
| military:fusion_carrier | Fusion Carrier | fusion_carrier | transhuman | megastructure_engineering,fusion | sea | nuclear_ships | ship-modern | - |  | 160/0 |
| military:fusion_cruiser | Fusion Cruiser | fusion_cruiser | transhuman | warmachines | sea | nuclear_ships | ship-modern | - |  | 300/0 |
| military:fusion_transport | Fusion Transport | fusion_transport | transhuman | fusion | sea | nuclear_ships | ship-modern | - |  | 120/0 |
| military:littoral_combat_ship | Littoral Combat Ship | littoral_combat_ship | modern | cognitive_robotics | sea | nuclear_ships | ship-modern | - |  | 200/0 |
| military:missile_cruiser | Missile Cruiser | missile_cruiser | modern | guided_weapons | sea | nuclear_ships | ship-modern | - |  | 150/0 |
| military:modern_workboat | Modern Workboat | modern_workboat | industrial | screw_propeller | sea | worker | ship-modern | - |  | 0/0 |
| military:nuclear_carrier | Supercarrier | nuclear_carrier | modern | supersonic_flight,nuclear_power | sea | nuclear_ships | ship-modern | - |  | 100/0 |
| military:stealth_destroyer | Stealth Destroyer | stealth_destroyer | modern | stealth | sea | nuclear_ships | ship-modern | - |  | 130/0 |
| military:stiletto_boat | Stiletto Boat | stiletto_boat | modern | stealth | sea | diesel_ships | ship-modern | - |  | 96/0 |
| military:transport | Transport | transport | industrial | amphibious_warfare | sea | diesel_ships | ship-modern | - |  | 50/0 |
| military:ww2_battleship | Battleship | ww2_battleship | industrial | mechanized_warfare | sea | diesel_ships | ship-modern | - |  | 96/0 |

### submarine (5)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:attack_submarine | Attack Submarine | attack_submarine | modern | rocketry,nuclear_power | sea | submarine | submarine | - |  | 130/0 |
| military:fusion_submarine | Fusion Submarine | fusion_submarine | transhuman | biomimetics,fusion | sea | submarine | submarine | - |  | 280/0 |
| military:nuclear_submarine | Missile Submarine | nuclear_submarine | modern | nuclear_power,guided_weapons | sea | submarine | submarine | - |  | 100/0 |
| military:stealth_submarine | Stealth Submarine | stealth_submarine | modern | stealth | sea | submarine | submarine | - |  | 170/0 |
| military:submarine | Submarine | submarine | industrial | radio | sea | submarine | submarine | - |  | 60/0 |

### aircraft-fixed (17)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:airship | Airship | airship | industrial | flight | air | bombers | aircraft-fixed | - | rigid airship (from its shot) | 0/10 |
| military:atomic | A-Bomb | atomic | industrial | aviation | air | bombers | aircraft-fixed | - | four-engine propeller bomber (from its shot) | 0/1 |
| military:b52 | Strategic Bomber | b52 | modern | supersonic_flight | air | bombers | aircraft-fixed | - |  | 0/55 |
| military:bomber | Bomber | bomber | modern | advanced_flight | air | bombers | aircraft-fixed | - |  | 0/40 |
| military:f117 | Nighthawk | f117 | modern | stealth | air | bombers | aircraft-fixed | - |  | 0/60 |
| military:f15 | Strike Fighter | f15 | modern | composites | air | fighters | aircraft-fixed | - |  | 0/55 |
| military:fighter | Fighter | fighter | industrial | aviation | air | fighters | aircraft-fixed | - |  | 0/28 |
| military:fokkerdr1 | Biplane | fokkerdr1 | industrial | flight | air | fighters | aircraft-fixed | - |  | 0/15 |
| military:il2 | Early Bomber | il2 | industrial | aviation | air | bombers | aircraft-fixed | - |  | 0/30 |
| military:jet_fighter | Jet Fighter | jet_fighter | modern | jet_propulsion | air | fighters | aircraft-fixed | - |  | 0/45 |
| military:orbital_bomber | Orbital Bomber | orbital_bomber | transhuman | orbital_flight | air | bombers | aircraft-fixed | - |  | 0/150 |
| military:orbital_fighter | Orbital Fighter | orbital_fighter | transhuman | orbital_flight | air | fighters | aircraft-fixed | - |  | 0/120 |
| military:scramjet | Aurora Scramjet | scramjet | transhuman | metamaterials | air | fighters | aircraft-fixed | - |  | 0/80 |
| military:seaplane | Seaplane | seaplane | industrial | amphibious_warfare | air | bombers | aircraft-fixed | - | air unit, sea-based | 0/30 |
| military:sr71 | Blackbird | sr71 | modern | jet_propulsion | air | bombers | aircraft-fixed | - |  | 0/1 |
| military:stealth_bomber | Stealth Bomber | stealth_bomber | modern | stealth | air | bombers | aircraft-fixed | - |  | 0/70 |
| military:uav | Drone Bombers | uav | modern | cognitive_robotics | air | bombers | aircraft-fixed | - |  | 0/110 |

### aircraft-rotor (4)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:ah64_gunship | Gunship | ah64_gunship | modern | modern_warfare | air (rotor; domain=land in data) | helicopter | aircraft-rotor | launcher (rockets and missiles) | attack helicopter (from its shot) | 80/0 |
| military:dropship | Dropship | dropship | transhuman | warmachines,skyroads | air (rotor; domain=land in data) | helicopter | aircraft-rotor | - |  | 150/100 |
| military:gunship | Helicopter | gunship | modern | advanced_flight | air (rotor; domain=land in data) | helicopter | aircraft-rotor | automatic (gun and rockets) | attack helicopter (from its shot) | 55/0 |
| military:hybrid_gunship | Hybrid Gunship | hybrid_gunship | transhuman | skyroads | air (rotor; domain=land in data) | helicopter | aircraft-rotor | launcher | tiltrotor gunship (from its shot) | 115/0 |

### missile/other (17)

| id | name | art id | era | tech | domain | class | archetype | weapon | notes | Str/Air |
|---|---|---|---|---|---|---|---|---|---|---|
| military:biological_warfare_missile | Biological Warfare Missile | biological_warfare_missile | modern | guided_weapons | air | missile | missile/other | - |  | 0/60 |
| military:experimental | Peace Maker | experimental | transhuman | superstrong_alloys,invisibility | air | missile | missile/other | - |  | 0/0 |
| military:fusion_nova | Fusion Nova | fusion_nova | transhuman | shielding | air | missile | missile/other | - |  | 0/0 |
| military:fusion_nuke | Tactical Fusi | fusion_nuke | transhuman | fusion | air | missile | missile/other | - |  | 0/0 |
| military:guided_missile | Cruise Missile | guided_missile | modern | guided_weapons | air | missile | missile/other | - |  | 0/200 |
| military:hydrogen | Hydrogen Bomb | hydrogen | modern | rocketry,nuclear_power | air | missile | missile/other | - |  | 0/0 |
| military:icbm | ICBM | icbm | modern | satellites | air (immobile; ICBM) | missile | missile/other | - | upright ballistic missile (from its shot) | 0/0 |
| military:irbm | Nuclear Missile | irbm | modern | rocketry | air | missile | missile/other | - |  | 0/0 |
| military:mrbm | MRBM | mrbm | modern | jet_propulsion | air | missile | missile/other | - |  | 0/0 |
| military:nanite_cloud | Nanite Cloud | nanite_cloud | transhuman | terra_computer | land | nanite | missile/other | - | shapeless particle swarm, maybe an effect rather than a model (from its shot) | 400/100 |
| military:nanite_swarm | Nanite Swarm | nanite_swarm | transhuman | nanobotics | land | nanite | missile/other | - | shapeless particle swarm, maybe an effect rather than a model (from its shot) | 200/100 |
| military:poison_nova | Plague Bringer | poison_nova | transhuman | artificial_life | air | missile | missile/other | - |  | 0/0 |
| military:poison_nuke | BBM | poison_nuke | modern | genemanipulation | air | missile | missile/other | - |  | 0/0 |
| military:precision_attack_missile | Smart Missile | precision_attack_missile | transhuman | cybernetics | air | missile | missile/other | - |  | 0/350 |
| military:tactical_nuke | Tactical Nuke | tactical_nuke | modern | jet_propulsion | air | missile | missile/other | - |  | 0/0 |
| military:turn | Y.A.M. | turn | transhuman | mind_uploading,invisibility | air | missile | missile/other | - |  | 0/0 |
| military:v1 | Missile | v1 | industrial | aviation | air | missile | missile/other | - |  | 0/75 |

## 2. Summary

### Count per archetype

| archetype | units |
|---|---|
| infantry | 69 |
| cavalry-horse | 28 |
| cavalry-other | 10 |
| civilian/person | 78 |
| animal (quadruped) | 34 |
| siege-wheeled | 13 |
| vehicle-tracked/wheeled | 28 |
| mech/robot-walker | 7 |
| ship-oared | 6 |
| ship-sail | 14 |
| ship-steam | 8 |
| ship-modern | 18 |
| submarine | 5 |
| aircraft-fixed | 17 |
| aircraft-rotor | 4 |
| missile/other | 17 |
| **total** | **356** |

### Count per (archetype, weapon class)

Weapon "-" means not applicable (vehicles, ships, aircraft, animals, missiles). A `?` in the weapon keeps guesses separate from firm entries.

| archetype | weapon class | units |
|---|---|---|
| infantry | sword | 12 |
| infantry | spear/pike | 11 |
| infantry | bow | 6 |
| infantry | firearm-early | 6 |
| infantry | automatic? (futuristic firearm) | 6 |
| infantry | automatic | 5 |
| infantry | club/axe? | 5 |
| infantry | rifle | 4 |
| infantry | club/axe | 4 |
| infantry | launcher | 3 |
| infantry | crossbow | 2 |
| infantry | firearm-early? (grenades) | 1 |
| infantry | rifle/automatic? | 1 |
| infantry | launcher (grenade) + automatic | 1 |
| infantry | staff/religious | 1 |
| infantry | sling? | 1 |
| cavalry-horse | spear/pike (lance)? | 8 |
| cavalry-horse | sword | 7 |
| cavalry-horse | spear/pike | 3 |
| cavalry-horse | bow | 3 |
| cavalry-horse | firearm-early | 2 |
| cavalry-horse | sword/rifle? | 1 |
| cavalry-horse | sword? | 1 |
| cavalry-horse | spear/pike? | 1 |
| cavalry-horse | rifle | 1 |
| cavalry-horse | staff or lance? | 1 |
| cavalry-other | spear/pike? (elephant) | 3 |
| cavalry-other | spear/pike | 2 |
| cavalry-other | bow (camel) | 1 |
| cavalry-other | sword | 1 |
| cavalry-other | launcher? (gun on elephant) | 1 |
| cavalry-other | rifle? (elephant) | 1 |
| cavalry-other | bow (large) | 1 |
| civilian/person | unarmed | 46 |
| civilian/person | staff/religious? | 15 |
| civilian/person | unarmed? | 9 |
| civilian/person | tool? | 3 |
| civilian/person | tool | 2 |
| civilian/person | unarmed? (caravan, possibly cart/animal) | 2 |
| civilian/person | unarmed? (commander) | 1 |
| animal (quadruped) | - | 34 |
| siege-wheeled | launcher | 13 |
| vehicle-tracked/wheeled | - | 27 |
| vehicle-tracked/wheeled | automatic? | 1 |
| mech/robot-walker | - | 7 |
| ship-oared | - | 6 |
| ship-sail | - | 14 |
| ship-steam | - | 8 |
| ship-modern | - | 18 |
| submarine | - | 5 |
| aircraft-fixed | - | 17 |
| aircraft-rotor | launcher (rockets and missiles) | 1 |
| aircraft-rotor | - | 1 |
| aircraft-rotor | automatic (gun and rockets) | 1 |
| aircraft-rotor | launcher | 1 |
| missile/other | - | 17 |

### Shared art ids

None. Every art id belongs to exactly one unit id (art id = unit id suffix, and the four mod namespaces share no suffix). Units that look alike in gameplay (unique units) each still have their own art id. Unique-unit replacement pairs are listed in the notes column; they are the strongest candidates for "base model plus variant" reuse (see section 3).

### Art ids without a unit

None. `docs/models/` holds 354 folders and all 354 match a unit id exactly (cross-checked by name only).

### Units without an art id

- `military:ballista` (Ballista): siege-wheeled, classical era, tech mathematics. No model in `src/Ariel.Rules/Military/art/models` nor `docs/models`. The original art definition pointed to the same model as `khmer_ballista_elephant`, so it never had one of its own.
- `military:battlecruiser` (Battlecruiser): ship-steam, industrial era, tech industrialism. No model in `src/Ariel.Rules/Military/art/models` nor `docs/models`. The original has its own mesh but borrows the destroyer's animation file, which the converter likely skipped.

### Unique units (58)

| unit | replaces / civilizations |
|---|---|
| military:albanian_light_guerilla_cavalry (Kalorse) | knight for albania |
| military:american_navy_seal (Navy SEAL) | modern_marine for america |
| military:anglo_saxon_huscarl (Huskarl) | swordsman for anglo_saxon |
| military:arabia_camelarcher (Camel Archer) | knight for arabia |
| military:assyrian_redu (Redu) | spearman for assyria |
| military:axeman_latvia (Latgalian Axeman) | axeman for latvia |
| military:aztec_jaguar (Jaguar) | light_swordsman for aztec |
| military:babylon_bowman (Bowman) | archer for babylon |
| military:bulgarian_konnik (Konnik) | horseman for bulgaria |
| military:byzantine_cataphract (Cataphract) | knight for byzantium |
| military:carthage_numidian_cavalry (Numidian Cavalry) | horse_archer for carthage |
| military:celtic_gallic_warrior (Gallic Warrior) | light_swordsman for celt |
| military:china_chokonu (Cho-Ko-Nu) | crossbowman for china |
| military:czech_hussite (Hussite Infantry) | arquebusier for czech |
| military:danish_workboat (Fiskerfartoj) | workboat for denmark |
| military:drekar (Drekar) | cog for norway |
| military:egypt_warchariot (War Chariot) | chariot for egypt |
| military:english_redcoat (Redcoat) | rifleman for england |
| military:ethiopian_oromo_warrior (Oromo Warrior) | musketman for ethiopia |
| military:french_musketeer (Musketeer) | musketman for france |
| military:galleas (Great Galeass) | galleass for venezia |
| military:german_panzer (Panzer) | tank for germany |
| military:gothic_cavalry (Gothic Cavalry) | light_cavalry for goths |
| military:greek_phalanx (Phalanx) | axeman for greece |
| military:highlander (Highlander) | swordsman for scotland |
| military:hittites_hittite_chariot (Hittite Chariot) | chariot for hittites |
| military:holy_roman_landsknecht (Landsknecht) | heavy_pikeman for holy_roman |
| military:hungarian_huszar_cavalry (Huszar Cavalry) | cavalry for hungary |
| military:huns_tarkan (Tarkan) | horse_archer for huns |
| military:incan_quechua (Quechua) | warrior for inca |
| military:indian_fast_worker (Fast Worker) | worker for india |
| military:irish_fianna (Fianna) | light_swordsman for ireland |
| military:iroquois_mohawkarcher (Mohawk Archer) | longbowman for iroquois |
| military:japan_samurai (Samurai) | heavy_swordsman for japan |
| military:khmer_ballista_elephant (Ballista Elephant) | war_elephant for khmer |
| military:korean_hwacha (Hwacha) | catapult for korea |
| military:lithuanian_vytis (Vytis) | knight for lithuania |
| military:lombard_gasindii (Gasindii) | spearman for lombard |
| military:mali_skirmisher (Skirmisher) | archer for mali |
| military:maya_holkan (Holkan) | spearman for maya |
| military:mongol_keshik (Keshik) | heavy_cavalry for mongol |
| military:native_america_dog_soldier (Dog Soldier) | axeman for native_america |
| military:netherlands_oostindievaarder (East Indiaman) | galleon for netherlands |
| military:ottoman_janissary (Janissary) | musketman for ottoman |
| military:persia_immortal (Immortal) | chariot for persia |
| military:picts_cruithni (Cruithni) | light_swordsman for picts |
| military:polish_heavy_hussar (Winged Hussar) | cuirassier for poland |
| military:portugal_carrack (Carrack) | caravel for portugal |
| military:rome_praetorian (Praetorian) | light_swordsman for rome |
| military:russia_cossack (Cossack) | cavalry for russia |
| military:siam_elephant (Battle Elephant) | war_elephant for siam |
| military:spanish_conquistador (Conquistador) | dragoon for spain |
| military:sumerian_vulture (Vulture) | axeman for sumeria |
| military:swiss_hellebardier (Hellebardier) | heavy_pikeman for switzerland |
| military:vandal_raider (Vandal Raider) | swordsman for vandal |
| military:viking_beserker (Berserker) | maceman for viking |
| military:welsh_longbowman (Welsh Longbowman) | longbowman for wales |
| military:zulu_impi (Impi) | spearman for zulu |

## 3. Proposed base-model groups

Goal: one base body, skeleton and animation set per group, with units differing only by equipment, clothing and colors. Counts are units per group. Data cannot say how finely a group splits; estimates use gameplay data only.

### Humanoids (one shared humanoid skeleton family)

| group | members | animation set | variation |
|---|---|---|---|
| H1 Standard human, hand-to-hand and polearm | infantry with weapon club/axe, spear/pike, sword, plus shaolin, javelineer (about 30 units, all unique melee units included) | idle, walk, melee swing, thrust, shield block, death | weapon, shield, armor tier, tunic color; unique units differ by headgear and accent colors only |
| H2 Standard human, ranged | bow, crossbow, sling (about 10) | idle, walk, draw/loose or load/fire, death | bow vs crossbow vs sling prop |
| H3 Standard human, firearm | firearm-early, rifle, automatic, launcher (about 28, Renaissance to Modern) | idle, walk, aim/fire, reload or launcher fire | musket to rifle to modern rifle to launcher prop; uniform and kit by era |
| H4 Civilian and specialist | civilian/person (about 78): workers, settlers, great people, spies, 13 missionaries, 36 corporation executives, caravans, scouts | idle, walk, work (tool), gesture/carry | clothing, hat, held prop; executives and guild masters are palette and prop swaps only |
| H5 Future soldier | hitech infantry (bleeder, cyborg, emp_infantry, feral, special_infantry, automatons, worker_android, clones) about 8 | same as H3 plus an augmented-body rig | can reuse the H3 skeleton if proportions stay human; otherwise a separate rig |

H1 to H3 can share one skeleton with different animation clips (about 3 clip sets), so they cost 1 skeleton and 2 to 3 body meshes (light, armored, modern). Counting body meshes: about 3 for soldiers, 2 to 3 for civilians (adult male, adult female, robed or religious), 1 for future soldier = 6 to 7.

### Mounted

| group | members | notes |
|---|---|---|
| M1 Horse + rider | cavalry-horse (28, including persia_immortal and adventurer) and `captured_stallion`, `stallion` | one horse body and gallop/rear clips; rider reuses H1 or H3 rig; armor and barding variants |
| M2 Elephant + rider | war_elephant, siam_elephant, elephant_rider, khmer_ballista_elephant, elephant_bombard, elephant_cavalry, `elephant`, `captured_elephant` | one elephant body; howdah or weapon mount varies |
| M3 Camel + rider | arabia_camelarcher | a single unit; could be cut or folded into M1 if a camel body is too costly |
| M4 Chariot | chariot (one horse, one crew), egypt_warchariot and hittites_hittite_chariot (two horses, driver and spearman) | one cart, one- or two-horse team; reuses the M1 horse and H1 rider |

### Animals (quadruped skeletons, 34 units including 17 `captured_*`)

Captured versions are the wild animal with a rope or halter prop (no new body).

| group | members |
|---|---|
| A1 Canine | wolf, direwolf, captured variants |
| A2 Big cat | lion, cave_lion, panther, cheetah, bengaltiger, siberiantiger, captured variants |
| A3 Bear | bear, cavebear, polarbear, captured variants |
| A4 Bovine | bull, captured_bull |
| A5 Boar | boar, captured_boar |
| A6 Deer | stag, captured_stag |
| A7 Ram/sheep | wild_ram, captured_ram |

(Stallion and elephant come from M1 and M2.) Animals could share one generic quadruped skeleton with per-species meshes (about 1 skeleton, 6 meshes).

### Siege and wheeled weapons

| group | members | variation |
|---|---|---|
| S1 Ram | ram, assyria_ram, siege_ram | frame and roof |
| S2 Throwing-arm engine | ballista, catapult, korean_hwacha, trebuchet | arm, frame; hwacha is a rocket-rack variant |
| S3 Gunpowder gun on carriage | bombard, cannon, light_artillery, artillery, gatling_gun, machine_gun | barrel and carriage by era; crew can reuse H3 |
| S4 Anti-air or rapid-fire on mount | light_aa, minigun | mount type |

### Vehicles and mechs

| group | members | variation |
|---|---|---|
| V1 Small wheeled | freight (cargo truck), jeep, motorcycle, armored_car, motorized_infantry, halftrack | chassis; motorcycle could be its own base |
| V2 Tracked tank hull | early_tank, light_tank, tank, german_panzer, heavy_tank_m26, armor_m60, modern_armor, t95, mechanized_infantry, acv, acvsam, dreadnought (land), stealth_armor | turret and hull size by tier; about 3 hull sizes |
| V3 Self-propelled artillery or missile | mobile_artillery, rocket_artillery, mobile_sam, nlos_cannon | launcher module on a V2 chassis |
| V4 Hover or future | future_armor, plasma_armor, rover | needs a separate hover or rail concept |
| X1 Walker mech | assault_mech, assault_droid, scout_mech, siege_droid, power_armored_infantry, walker, hitech_robot | one biped or walker rig, plus 1 to 2 extra (walker droid, power armor) |

### Ships (one hull per size class per era)

| group | members | variation |
|---|---|---|
| W1 Oared galley | galley, wargalley, trireme, galleass, galleas, drekar | length, ram, banks of oars |
| W2 Small sail | workboat, danish_workboat, caravel, portugal_carrack, cog, brigantine, sloop, privateer | rig |
| W3 Large sail | galleon, netherlands_oostindievaarder, fluyt, frigate, manowar, ship_of_the_line | gun decks |
| W4 Steam | steamer, ironclad, ironclad_cruiser, iron_frigate, pre_dreadnought, battlecruiser, dreadnought_helgoland, ww1_destroyer | hull and funnels |
| W5 Modern small or medium | destroyer, cruiser, missile_cruiser, stealth_destroyer, stiletto_boat, littoral_combat_ship, modern_workboat, construct_ship | superstructure |
| W6 Large modern | battleship, ww2_battleship, carrier, nuclear_carrier, transport, fusion_* ships | deck and turret |
| W7 Submarine | submarine, attack_submarine, nuclear_submarine, stealth_submarine, fusion_submarine | one hull, sail and shape variants |

### Air and missiles

| group | members |
|---|---|
| F1 Early prop plane | fokkerdr1, fighter, il2, seaplane |
| F2 Jet fighter | jet_fighter, f15, scramjet, orbital_fighter |
| F3 Bomber | atomic (four-engine propeller bomber), bomber, b52, stealth_bomber, f117, sr71, orbital_bomber, uav |
| F4 Rotor | gunship, ah64_gunship, hybrid_gunship, dropship |
| F5 Airship | airship |
| P1 Missile or rocket | v1, guided_missile, irbm, mrbm, icbm, tactical_nuke, biological_warfare_missile, poison_nuke, precision_attack_missile, fusion_nuke, fusion_nova, poison_nova, hydrogen, experimental, turn |
| P2 Nanite swarm | nanite_cloud, nanite_swarm (possible particle effect instead of a model) |
| O1 Other | treasure (hand cart with a chest and one person: H4 person plus a rigid cart) |

### Estimate of distinct base models

| family | base bodies (rig+mesh) |
|---|---|
| Humanoid skeletons | 1 shared skeleton, 6 to 7 body meshes |
| Horse and rider | 1 horse |
| Elephant, camel, chariot | 3 |
| Animal species | 6 |
| Siege | 4 |
| Vehicles and mechs | 4 to 6, plus 2 to 3 mech |
| Ships | 7 (plus about 3 size variants of W3, W5, W6) |
| Aircraft | 5 |
| Missiles and others | 3 to 4 |
| **Total distinct meshes/bodies** | **about 50 (range 42 to 60)** versus 354 units |

Skeletons and animation sets needed: humanoid (1 skeleton, about 8 clip sets: melee, polearm, bow, crossbow/musket, rifle, launcher, work, civilian gesture), horse, elephant, camel, quadruped (shared by animals), mech walker = about 6 rigs. Ships, vehicles, aircraft and missiles need only simple rigid animation (turrets, rotors, propellers).

### Notes for planners

- 58 unique units replace a standard unit (table above); they are variants of the base unit, differing by hat, weapon or clothing (the user's recollection of the original models), which is why the humanoid and mounted groups carry most of the savings.
- The 36 corporation executives, 13 missionaries and 6 spies/agents (55 units) are all one civilian skeleton with a different prop and palette.
- Two units, `ballista` (classical siege) and `battlecruiser` (industrial steam ship), have no model today.
