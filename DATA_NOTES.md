# Data notes

Counts below come from `data/places_report.txt`, built on 5 Dec 2026.

## World Heritage properties (Wikidata)

- Source: Wikidata items with a World Heritage Site ID (P757), fetched with `scripts/fetch_wikidata.py`.
- 1,273 properties, the same total as UNESCO's list (https://whc.unesco.org/en/list/, checked 5 Dec 2026). 1,254 have coordinates; the 19 without are left off the map and kept in `data/whs_all.json` for statistics.
- Six Wikidata items still carry a World Heritage id but are no longer a property of their own, and are left out (`NOT_ON_LIST` in `scripts/build_data.py`): Arabian Oryx Sanctuary (delisted 2007), Dresden Elbe Valley (2009), Liverpool Maritime Mercantile City (2021), and Chambord, Burgess Shale and the Altamira cave item, now parts of larger properties.
- Inscription year (P1435 = World Heritage Site, qualifier P580): 1,228 of 1,254.
- Criteria (P2614): 1,254 of 1,254. Category is derived from the criteria: (i)–(vi) cultural, (vii)–(x) natural, both mixed.
- Country today: states with no dissolution date. Dissolved states that Wikidata also lists (Russian Empire and Soviet Union on Bukhara) are kept separately as `former_states`; 7 properties have one. The full history of who ruled a site comes from the border maps below, not from this field.
- Extension ids (`314bis`, `314ter`) and revised-nomination ids (`208rev`) are merged into their base id, which is how UNESCO lists them. About 70 properties exist in Wikidata only under a `rev` id (Bamiyan Valley, Timbuktu, Sydney Opera House). The Wikipedia link is taken from any item of the property, because it often sits on the original item.

## Start years

- Wikidata inception (P571) is present on 340 properties, but it does not always mean the same thing. On Historic Sanctuary of Machu Picchu it is 1981, the date the sanctuary was created.
- P571 is therefore dropped on natural and mixed properties (134 values). 206 cultural properties keep a start year.
- Start-year checks allow 25 years either way and return *uncertain*, not *contradicted*, up to 100 years off, because sources date origins loosely.
- Sites with no start year get no column in the viewer. Absence is shown, not estimated.

## Historical borders (historical-basemaps)

- Source: [historical-basemaps](https://github.com/aourednik/historical-basemaps), GPL-3.0. 48 world maps from 3000 BCE to 2000. The 2010 map is listed in the source index but the file was not available.
- Each site is tested against every map (full-detail polygons, shapely). A site just outside a coarse coastline (Istanbul, Carthage, Leptis Magna) takes the nearest polity within 0.3° (about 30 km); before this rule those three had no rulers at all. The timeline keeps a row only where the polity changes. 1,054 sites fall inside a mapped polity in at least one map; 1,041 lie under more than one polity across the maps.
- The source rates each border: 1 approximate, 2 moderately precise, 3 set by international law. Most borders before 1650 are rated 1. A polity claim that disagrees with an approximate border returns *uncertain*, not *contradicted*.
- Maps are decades to centuries apart. A polity claim for a year more than 150 years from any map returns *uncertain*.
- The source's author describes the maps as work in progress. Errors found and handled:
  - **Corrected:** in the 1930 map the whole USSR polygon is labelled "White Russia" (Belarus); the 1920 and 1938 maps label it USSR. The build relabels it and reports the correction (`CORRECTIONS` in `scripts/build_data.py`).
  - **Left as is:** the 400 CE map gives the ruling power of "Persia" as "Persi".
  - **Left as is, but labelled:** the 1920 map draws a large "Italy" area across southwestern and central Anatolia (Antalya to Konya). It matches the Italian zone set out in the 1920 agreements around the Treaty of Sèvres, an occupation and zone of influence rather than Italian territory. The viewer shows the label as the source gives it.
  - **Istanbul in 1914:** the 1914 map draws Bulgaria up to the city, so the nearest polity is Bulgaria. Istanbul stayed Ottoman. Left as is.
  - **Egypt flips** between "Egypt" and "Ottoman Empire" in the 1715, 1783 and 1815 maps, although Egypt stayed an Ottoman province until 1914.
- In the ancient maps Egypt covers the Nile valley only; the deserts on either side belong to nomadic groups or to no mapped polity.
- The viewer draws simplified borders (0.15° tolerance); the place timelines use the full-detail polygons. Some source features carry a third (z) coordinate; the build keeps longitude and latitude only and checks that each simplified ring stays inside its feature.

## Territories followed across the maps

- `data/polities.json` holds one entry per territory: the maps it appears in, its area in each (sinusoidal equal-area approximation, good to a few percent at map scale), and what came before and after it.
- "Came before": the territories covering at least 10% of its area in the map just before its first appearance.
- "Came after": the same, in the map just after the last map where it still held a quarter of its peak area. A remnant does not stand in for its end.
- Territories are matched across maps by name. The source names one continuing state differently from map to map, so 17 groups of names are treated as one territory (`POLITY_GROUPS` in `scripts/build_data.py`). Examples:
  - Rome: Rome, Roman Republic, Roman Empire, the four tetrarchy names (Rome (Diocletianus) and others) and Western Roman Empire.
  - Byzantine Empire: Eastern Roman Empire and Byzantine Empire.
  - Castile: Castilla, Castile and Castille, three spellings on different maps.
  - Ottoman Empire: Ottoman Empire and Ottoman Sultanate.
- Other renamings stay separate, so some long histories break into several territories, such as Russian Empire, USSR and Russia.
- A territory's span is the first and last map it appears in, not its historical founding and end. Maps are decades to centuries apart.

## Intangible heritage (Wikidata)

- Source: Wikidata items with a UNESCO ICH ID (P10221). UNESCO's own site (ich.unesco.org) answers scripted requests with a captcha, so it could not be read directly.
- 854 elements: 722 Representative List, 91 Urgent Safeguarding List, 41 Register of Good Safeguarding Practices. 2 items with malformed ids are skipped; 3 have no English name and are shown by their UNESCO id.
- Countries come from Wikidata country (P17), country of origin (P495) or location (P276). 797 of 854 have at least one. These are not always the states that submitted the nomination. Couscous (RL/01602), for example, is a joint nomination by Algeria, Mauritania, Morocco and Tunisia; Wikidata gives Algeria, Libya, Mauritania and Tunisia.
- Elements have no coordinates. The viewer outlines their countries (Natural Earth 1:110m, matched by ISO 3166 numeric code) and lists them under sites in the same countries.

## Evidence for the judge

- English Wikipedia article text: the opening of each article, up to 6,000 characters. The first runs used only the one-paragraph summary. Most relation claims came back *unsupported*: the summary of Venice, for example, says nothing about trade with Rome.
- 959 of 1,254 properties have an English Wikipedia link. For the rest, the article is found by Wikipedia search on the short name (Historic Centre of Rome, not the full UNESCO title), and the article found is named as the evidence source.
- Text and search results are cached in `.cache/wikipedia-text/` so runs can be repeated against the same text. Requests are paced and retried when Wikipedia rate-limits them.

## Events (Wikidata)

- Source: Wikidata items of type war, world war, battle, naval battle, siege, offensive, treaty, revolution, rebellion or pandemic, plus historical states, each with at least 35 Wikipedia language editions (`scripts/q_events.rq`, `scripts/build_events.py`).
- 1,207 items: 637 historical states with a start and end year (their rise and fall) and 570 events. 18 without a usable year were skipped. 761 have coordinates.
- Importance is the number of Wikipedia language editions. This favors the modern era and Europe: 406 items fall after 1900 and 52 before 500 BCE. The viewer shows events within a window that widens with age (100 years either side before 1 CE, 10 after 1900) to soften that.
- Start and end years for states come from Wikidata inception and dissolution (or start and end time). Some are disputed or symbolic; for example, Wikidata dates the "Persian Empire" from 549 BCE to 1979.

## UNESCO files

- `raw/unesco_whc_list.xlsx`: the World Heritage List from https://whc.unesco.org/en/list/xls/, one row per property (1,273). Used for each site's UNESCO region (evaluation sample and Evaluation tab) and to confirm the site total.
- `raw/unesco_states_parties.xlsx`: the States Parties from https://whc.unesco.org/en/statesparties/?action=xls (196), with ISO codes, region, date and type of instrument, World Heritage Committee mandates and SIDS status.
- Downloaded by `scripts/fetch_unesco.py`; retrieval dates in `raw/unesco_sources.json`. Read with `keep_default_na=False`, because Namibia's code "na" would otherwise be read as missing.
- 40 properties have no coordinates in UNESCO's file. The map uses Wikidata coordinates instead.

## Flows (colonial rule, slave trade, migration)

- Sources, counts, coverage and gaps are in `analysis/FLOWS.md`.
- Country and capital coordinates: Wikidata query "country_coords" in `scripts/fetch_wikidata.py`, saved as `raw/wd_country_coords.csv`.
- Slave-trade region points: `analysis/slave_trade_regions.csv`, with the Wikidata item and how each region was placed.

## Story chapters

- Built by `analysis/story.py` into `data/story.json`, from the border maps, `data/flows.json` and `data/colonial_rule.json`.
- Chapter 1 areas are computed per territory on each map; only territories counted as states take part (`DECISIONS.md` D43). 1,798 territories match neither a state nor a people or culture item and are kept, so some may still be cultural or approximate areas. The largest state on any map is the Great Khanate on the 1279 map, about 10.6 million km².
- Border-map years are decades to centuries apart, so a step in chapters 1, 2 and 5 shows the map in force for that year, not the borders of that exact year. Chapter 2's 1975 step shows the 1960 map. Chapters 3 and 4 use yearly borders (below).
- Chapter 2 counts countries under each power from COLDAT's last-date aggregates; Britain peaks at 54 in 1914.
- Chapter 2's slave-trade flows use documented arrivals only (SlaveVoyages SLAARRIV), a lower bound; the peak decade is the 1790s with 509,931.
- Chapter 3 counts independence by COLDAT end year: 12 in the 1940s, 10 in the 1950s, 44 in the 1960s, 24 in the 1970s, 7 in the 1980s. COLDAT covers eight European powers, so the count covers only states that left one of those eight.
- Chapter 4 shows the 30 largest corridors per UN year; a corridor outside them cannot be checked and gives "uncertain".

## Yearly borders (CShapes 2.0)

- Source: CShapes 2.0 GeoJSON (https://icr.ethz.ch/data/cshapes/), 710 units from 1886 to 2019, each with exact start and end dates; a unit is split wherever its border or political status changes. Kept as `raw/cshapes/`; simplified to 0.08° and rounded to 0.01° in `data/cshapes.json`.
- The public file has no status or ruler field (the codebook lists them). Rule therefore comes from COLDAT, joined on the Gleditsch-Ward code that CShapes keeps for a colony and the state it became. Where COLDAT's dates and CShapes' split dates differ by months, a step can show a unit as ruled in the year it became independent: COLDAT years are whole years.
- 17 COLDAT countries, all small islands (Antigua and Barbuda, Grenada, Kiribati, Samoa and others), have no CShapes unit; the independence chapter still marks each with a dot and label at its capital.
- Steps after 2019 (the migration chapter's 2020 and 2024) show 2019 borders; the legend says so.

## Thinkers and influence (Wikidata)

- Source: Wikidata, people with occupation philosopher (Q4964182) and at least 10 Wikipedia editions, retrieved 6 Dec 2026 by `scripts/fetch_ideas.py`: 5,081 people; 4,793 have a birthplace with coordinates and a birth or death year, and 2,062 "influenced by" (P737) links join two of them.
- "Philosopher" is Wikidata's occupation label and is broad: it includes writers, scientists and religious figures (Goethe, Einstein, Gandhi, a living pope).
- Coverage: by continent of birthplace, Europe 3,405, Asia 644, North America 459, Africa 129, South America 75, Oceania 22, unknown 59.
- Countries are present-day ones: Wikidata countries with no dissolution date (P576). A few ancient polities also lack that date and remain (Classical Athens, Numidia, Syracuse, Roman Asia Minor, Three Kingdoms of Korea); 57 thinkers have no country. Influence links are denser still in European philosophy. Each step's legend gives its own shares.
- Dates follow Wikidata, including its uncertain ones (Murasaki Shikibu's death year, for example). BCE years are converted from Wikidata's astronomical numbering (`DECISIONS.md` D49).

## BCE years

- Wikidata's query service returns BCE years in astronomical numbering (year 0 = 1 BCE). All parsers convert them; checked against the Battle of Thermopylae (480 BCE) and Aristotle (384 to 322 BCE).

## West Bank and Gaza Strip

- The border maps draw both inside Israel on the 1960, 1994 and 2000 maps, and CShapes draws them inside Israel from June 1967. The build cuts them out using the Natural Earth 1:50m outline (public domain), which follows the 1949 armistice line; at that scale the line through Jerusalem is approximate.
- 1960 map: the West Bank goes to Jordan and the Gaza Strip to Egypt. 1994 and 2000 maps, and CShapes from 1967: one territory, "Palestinian territories", about 6,350 km² on the maps (the West Bank and Gaza together cover about 6,020 km²; the difference comes from the simplified outlines).

- Golan Heights and Sinai: CShapes draws both inside Israel from June 1967 (Sinai until its Israel unit ends in April 1979; the return was completed in April 1982). The build cuts them out. The Golan unit covers about 920 km² in the detail layers (the area Israel holds is about 1,200 km²); the simplified outline accounts for the difference.

## Israel and the Palestinian territories, detail layers (`data/palestine.json`)

- Mandate, 1949 lines, West Bank and Gaza under Jordan and Egypt: CShapes 2.0 (CC BY-NC-SA 4.0). West Bank and Gaza from 1967: Natural Earth 1:50m (public domain).
- Oslo II areas: Palestinian Authority Ministry of Planning, 2004, via HDX (OCHA oPt). The file has two records classed "A"; their extent matches areas A and B together, which OCHA maps as one class, so both are drawn as "Areas A and B". The 2004 map is drawn for every year from 1995, so earlier and later changes to the areas are not shown.
- Settlement built-up areas: Peace Now and OCHA oPt, 2018, via HDX (CC BY-IGO), reprojected from UTM zone 36N. Barrier: OCHA oPt, January 2018, via HDX (CC BY); lengths are geodesic on the unsimplified route (711 km in all).
- Settlement dates: Wikidata (CC0), Israeli settlement (Q582706), founding (P571) and end (P576). 227 items; 209 have a founding year and coordinates. An item can hold several founding years; the dot starts at the first year from 1967, or 1967 when every year is earlier (an earlier village on the site). Wikidata covers part of the settlements and none of the outposts, so the counts are those of Wikidata, not totals.
- West Bank area in the detail layers: 5,655 km² (Oslo areas plus East Jerusalem and no man's land); Area C 3,332 km², 58.9%.

## Border changes (`data/changes.json`)

- Before 1886 a change is dated only to the span between two border maps (for example, between the 1715 and 1783 maps), and the maps' coverage is uneven: cultures and approximate regions change as well as states.
- CShapes splits one historical change into its dated steps (Austria-Hungary into Austria and Hungary on 1 November 1918, then Hungary's losses to Czechoslovakia, Romania and Yugoslavia on later dates).
- COLDAT dates the end of colonial rule by present-day country, so a country can carry more than one end (Ghana: German rule over part of its land ends in 1916, British rule in 1957), and some dates follow COLDAT's own coding (Canada and Australia, 1919).
- Events come from the 1,207 Wikidata events; 278 have no point of their own and are placed at their location's or country's coordinates, 11 not at all. An event listed beside a change happened in the same years nearby; the data does not say it caused the change.

## Religion (`data/religion.json`)

- World Religion Project national data, 1945 to 2010 in five-year steps, 198 states. Shares are of the population; WRP's own reliability codes are kept in the raw file. Independent states only.

## Art movements and music genres (`data/arts.json`)

- Wikidata items with at least 20 Wikipedia editions; 261 of 723 have no year or place and are listed in search but not drawn.
- A country's coordinates on Wikidata are one point in the country, so items placed by country of origin share that point; the map spreads them on a small spiral.
- Years and places follow Wikidata, or the movement's artists where Wikidata has none. Links combine Wikidata properties and Wikipedia infobox fields (DBpedia, CC BY-SA); the two can disagree on order (an infobox derivative dated earlier than its source).

## Disputed territories, UN human rights scrutiny (`data/rights.json`)

- Disputed areas are Natural Earth's present-day set; a dispute that has ended, or one Natural Earth does not map, is not shown. Start years are from Wikipedia and mark the start of the dispute or of the present control, whichever the article gives (`analysis/rights.py`, DISPUTES).
- UN scrutiny: the UNOG Library guides were read on 7 December 2026 and the country guide was last updated around 2020; current mandates come from Wikipedia (read 10 December 2026) and later endings and extensions from named sources (`analysis/rights.py`: CURRENT, CORRECTIONS, EXTEND). An investigation spans its first to last listed year; between listed years it is assumed to have run. Where no later source was found, a body ends in the last year the chronolist gives, which can be earlier than its real end.

## Thinkers and ideas (`data/ideas.json`)

- Not drawn on the map. Its place gazetteer (CShapes state names and thinkers' birthplaces) is used to locate the places the religion reader names.

## Political system (`data/regimes.json`)

- V-Dem's Regimes of the World categories via Our World in Data. The four categories are coarse: two states in the same category can differ a lot, and V-Dem's coding of the 1800s rests on fewer sources.
- Drawn from 1886, when the yearly borders start; the series begins in 1789.
- Wikidata's coups, revolutions and civil wars are uneven: the class "revolution" holds 138 items with 3 or more Wikipedia editions, and some well-known uprisings are filed under other classes (protests, uprisings), so a change can show no event although one took place. Some items Wikidata files as coups are coup attempts or attacks (Bombing of Plaza de Mayo, 1955).

## Religion spread (`runs/religions.verified.json`)

- Steps come only from the articles listed in D66, as the agent read them. An article read in up to 8 parts of 8,000 characters can be cut before its last sections.
- A step's year is the year in the quote; a century gives every year in it, so a step "in the 9th and 10th centuries" is drawn at the year the agent gave within that span.
- Places are located by name; a region named in a quote (Southeast Asia, the Levant) gets one point.

## Latest years

- The map opens on the current year. Data that stops earlier shows its latest year, and the legend or key says which: borders 2019 (CShapes 2.0 runs to 31 December 2019, the latest release), political system 2025 (V-Dem rates each year in its release of the following spring), religion 2010 (World Religion Project), migration 2024 (UN DESA). A state still rated in 2025 keeps its 2025 rating in later years; a state whose series ended earlier is not carried forward. UN mandates and investigations marked ongoing run to the current year.

## Imperial or Soviet rule (`data/imperial.json`)

- CShapes status and owner come from the CShapes R package (same 710 units as the GeoJSON), joined by country code and start date.
- ICOW lists states that were members of the interstate system 1816 to 2018; Taiwan and other places that never became member states are covered only where CShapes records them as dependencies.
- ICOW gives the end of rule (independence date) and no start; years before 1886 are not drawn.
- A country inside an empire is placed by one point, so a country only partly inside the ruler's borders is drawn whole or not at all.
- Occupations count only where ICOW names the occupier as ruler.
