# Flows on the map

Code: `analysis/flows.py` (output `data/flows.json`, and `data/colonial_rule.json` for the claim checker). Inputs: `python scripts/fetch_flows.py`. `analysis/check_flows.py` recomputes the drawn values from the raw files; on 5 Dec 2026 it found no differences.

## Colonial rule

- **Source:** COLDAT, Colonial Dates Dataset (Becker 2019), Harvard Dataverse doi:10.7910/DVN/T9SDEW, CC0.
- **Drawn:** one line from the ruling power's capital to the present-day country, for each year from start to end. 161 periods over 127 countries: Britain 68, France 33, Spain 26, Germany 12, Portugal 12, the Netherlands 4, Belgium 3, Italy 3. In 1914, 101 lines are active.
- **Dates:** COLDAT's "last-date" aggregate, the year by which all of its sources agree rule had begun or ended. The mean of its sources is shown on hover.
- **Coordinates:** capitals and country points from Wikidata (`raw/wd_country_coords.csv`). Seven COLDAT names are matched to countries by hand (`COLDAT_NAMES` in `analysis/flows.py`).
- **Coverage:** only Belgium, Britain, France, Germany, Italy, the Netherlands, Portugal and Spain. Ottoman, Russian, Japanese, US, Danish, Swedish and other rule are outside the dataset. COLDAT counts a present-day country when a colony covered at least 10% of its area, so smaller holdings (for example, French and Portuguese enclaves in India) are left out.

## Transatlantic slave trade

- **Source:** Trans-Atlantic Slave Trade Database, SlaveVoyages export `tastdb-exp-2019.csv`; region names from the database codebook (UNC Dataverse doi:10.15139/S3/12193). Reuse asks for citation; the file is fetched, not stored in the repository.
- **Measure:** people recorded as arriving (field SLAARRIV) on documented voyages, summed by decade of arrival (YEARAM), from the database's region of embarkation (MAJBYIMP) to its region of disembarkation (MJSELIMP).
- **Coverage:** 18,360 of 36,108 voyages have a documented arrival count; together they record 5,062,608 arrivals, 1520–1866. 4,116,081 are drawn. The other 946,527 have a region the database leaves unspecified, such as "Other Africa", and get no line. The database's own estimates of the full trade are higher; these counts are a lower bound.
- **Largest pairs drawn:** West Central Africa to Southeast Brazil 670,772; Bight of Benin to Bahia 272,710; West Central Africa to Saint-Domingue 245,025. The largest decade is the 1790s, 468,444.
- **Arrivals in Africa:** 131,963 people are recorded as landing in Africa, among them people freed from intercepted ships and landed in Sierra Leone. 41,996 of these landed in the region they left, which draws no visible line.
- **Coordinates:** one point per region (`analysis/slave_trade_regions.csv`), from the region's Wikidata item. Six regions are placed at their most-used named port in the voyage records instead, because the region is a coast or a broad area, or its item has no coordinates: West Central Africa (Luanda), Southeast Africa (Mozambique), Windward Coast (Cape Mount), Spanish Circum-Caribbean (Cartagena), Amazonia (Maranhão), Dutch Caribbean (Curaçao).

## Migration since 1990

- **Source:** UN DESA Population Division, International Migrant Stock 2024, destination and origin (CC BY 3.0 IGO).
- **Measure:** people living outside their country of birth, both sexes, mid-year, by country of origin and destination; 1990, 1995, 2000, 2005, 2010, 2015, 2020, 2024.
- **Drawn:** the 30 largest corridors between countries in each of those years. The map shows the latest reported year at or before the chosen year.
- **Coverage:** corridors between sovereign states with Wikidata coordinates. Territories, unknown origins and regional totals are left out. Migrant stock counts where people live, not when they moved.
