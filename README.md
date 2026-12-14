# Connected Histories

A map of world history on one map with filters and four guided tours, with captions written by an AI agent and checked sentence by sentence against the datasets and Wikipedia before they are shown.

- **Tours:** four threads on one timeline, played through in one run; each step also lists what was happening elsewhere at the same time. The threads: empires rising and falling (500 BCE to 1500); colonial rule and the transatlantic slave trade, drawn together (1500 to 1975); independence and new states; and migration since 1990. Each chapter steps through time on a world map whose borders change (historical border maps to 2000; yearly CShapes borders from 1886 to 2019 for independence and migration), with its figures written on the map.
- **Agent:** for each chapter, an LLM writes 3 to 5 sentences from the chapter's figures and Wikipedia articles. Each sentence is tagged with a claim kind.
- **Verifier:** figures are checked against the dataset they come from (historical border maps, COLDAT, SlaveVoyages, UN DESA) by deterministic rules. Context sentences go to an LLM judge that sees only the chapter's Wikipedia text and must quote the passage it relied on. A verdict whose quote is not found in the source is downgraded to *uncertain*.
- **Evaluation:** test cases with known answers measure the verifier. The same verifier also checked an earlier task, in which the agent proposed connections between World Heritage sites; those runs and cases are on the Evaluation tab.
- **Viewer:** Explore (one map with filters: borders, border changes, conflicts and treaties, disputed territories, UN human rights scrutiny, colonial rule, slave trade, migration, religion and how it spread, political system, art and music), Tours, and Evaluation.

## Layout

```
data/places.json        1,254 World Heritage properties + 854 intangible heritage elements (Wikidata), with border timelines
data/borders.json       48 simplified border snapshots for the viewer (historical-basemaps, GPL-3.0)
data/polities.json      every territory across the maps: area per map, what came before and after
data/whs_all.json       all 1,273 World Heritage properties, including those without coordinates (for statistics)
data/eval_context.json  output of analysis/eval_context.py: UNESCO region of each site and the evaluation sample
data/flows.json         output of analysis/flows.py: colonial rule, transatlantic slave trade, migration since 1990
data/colonial_rule.json COLDAT colonial rule by present-day country, for the ruled_from claim check
data/cshapes.json       output of scripts/build_cshapes.py: yearly state and colony borders 1886-2019 (CShapes 2.0), with COLDAT rule per unit
data/ideas.json         output of analysis/ideas.py: philosophers (Wikidata) and ideas, not drawn; its place gazetteer locates the places the religion reader names
data/imperial.json      output of analysis/imperial.py: rule by the Ottoman Empire, Russia and the Soviet Union, Japan, the United States and other powers outside COLDAT (ICOW, CShapes status and owner)
data/regimes.json       output of analysis/regimes.py: political system by country and year (V-Dem via Our World in Data), changes, and coups, revolutions and civil wars in the same years (Wikidata)
data/palestine.json     output of analysis/palestine.py: detail areas by year, drawn when zoomed in (Mandate, 1949 lines, 1967, Oslo II, East Jerusalem), settlements by founding year, the barrier (2018)
data/changes.json       output of analysis/changes.py: 533 border changes (border maps before 1886, CShapes from 1886, end of colonial rule from COLDAT) with the wars and treaties recorded nearby in the same years
data/religion.json      output of analysis/religion.py: religion shares by state, 1945-2010 (World Religion Project)
data/arts.json          output of analysis/arts.py: art movements and music genres with year, place and what each grew out of (Wikidata, Wikipedia infoboxes via DBpedia)
data/rights.json        output of analysis/rights.py: disputed areas with start years, UN human rights mandates and investigations (UNOG Library, Wikipedia, named sources), genocides (Wikidata, not drawn)
data/story.json         output of analysis/story.py: the four chapters, their steps, figures, articles and sources, and which map territories count as states
analysis/               story.py (chapters), ideas.py (thinkers), palestine.py (Israel and Palestinian territories detail), changes.py (border changes), religion.py, regimes.py, rights.py, arts.py, flows.py and check_flows.py (map flows), FLOWS.md, eval_context.py (Evaluation tab context), *.rq (Wikidata queries)
data/events.json        1,207 wars, battles, treaties, revolutions, pandemics and historical states (Wikidata)
scripts/                fetch_wikidata.py, fetch_unesco.py, fetch_flows.py, fetch_map_states.py, fetch_ideas.py, fetch_palestine.py, fetch_event_places.py, fetch_religion.py, fetch_regimes.py, fetch_rights.py, fetch_arts.py, fetch_arts_dbpedia.py, extract_palestine.mjs, build_cshapes.py, sample_sites.py, fetch_borders.sh, build_data.py, q_events.rq, build_events.py
src/connected_histories/
  domain/               models.py (Place, Claim, Connection, Verdict), checks.py (record rules), story_checks.py (story figures). No I/O.
  ports.py              interfaces the core needs: PlaceRepository, EvidenceSource, ConnectionProposer, ClaimJudge
  services/             narrate.py (story captions + checks), religions.py (religion spread readings + checks), ideas.py (idea readings + checks, not used by the map), propose.py (site shortlist + proposal), verify.py (checks + quote grounding), evaluate.py
  adapters/             json_repo.py, story_data.py, geocode.py, colonial.py, map_names.py, wikipedia.py, llm.py (Hugging Face, local or Anthropic models), serialize.py
  cli.py                the only module that wires adapters to services
tests/                  unit (domain), service (fakes), contract (adapters), eval regression
evals/                  story_cases.jsonl (36), structured_cases.jsonl (76), relation_cases.jsonl (15, reviewed), run_sample.json (30 sites, 6 per UNESCO region)
viewer/                 TypeScript + d3 (canvas borders, SVG labels and lines), builds to one self-contained HTML file
```

## Run

Python 3.11+, no runtime dependencies. Node 20+ for the viewer.

```
# 1. tests (no network, no API key)
pip install pytest
python -m pytest

# 2. story and structured eval (offline)
PYTHONPATH=src python -m connected_histories eval

# 3. pick a model provider
#    Hugging Face (default): free account, token from huggingface.co/settings/tokens with "Make calls to Inference Providers"
export HF_TOKEN=hf_...
export CH_MODEL=openai/gpt-oss-20b          # any chat model listed under Inference Providers
#    or a model on your own machine (LM Studio server on port 1234, or Ollama on 11434), free and unlimited
# export CH_PROVIDER=local CH_BASE_URL=http://localhost:1234/v1 CH_MODEL=<model id shown in LM Studio>

# 4. the agent writes the story; every sentence is checked -> runs/story.verified.json
PYTHONPATH=src python -m connected_histories narrate
#    after a change to the checks: check the same sentences again, no model needed unless a sentence goes to the judge
PYTHONPATH=src python -m connected_histories narrate --recheck
#    one chapter only (the others in the file are kept)
PYTHONPATH=src python -m connected_histories narrate --chapters colonial

# 4b. the agent reads Wikipedia articles on how each religion spread: place, year, how, quote
#     -> runs/religions.verified.json (every step checked; --religions Islam Buddhism for some only)
PYTHONPATH=src python -m connected_histories religions

# 5. relation eval with the live judge
PYTHONPATH=src python -m connected_histories eval --live --out runs/eval_live.json

# 6. site connections (the earlier task, shown on the Evaluation tab)
PYTHONPATH=src python -m connected_histories run whs-602 whs-114 whs-356 whs-91 whs-252

# 7. viewer (embeds runs/story.verified.json, runs/*.verified.json and the evaluation files)
cd viewer && npm install && npm test && npm run typecheck && npm run build   # -> viewer/dist/index.html
```

## Rebuild the data

```
pip install pandas shapely openpyxl requests
python scripts/fetch_wikidata.py          # Wikidata SPARQL -> raw/wd_*.csv
python scripts/fetch_unesco.py            # UNESCO World Heritage List and States Parties -> raw/unesco_*.xlsx
sh scripts/fetch_borders.sh               # historical-basemaps -> raw/hb/
python scripts/build_data.py              # -> data/places.json, data/borders.json, data/places_report.txt
python analysis/eval_context.py           # -> data/eval_context.json
python scripts/fetch_flows.py             # COLDAT, SlaveVoyages, UN DESA -> raw/coldat, raw/slavevoyages, raw/undesa
python analysis/flows.py                  # -> data/flows.json, data/colonial_rule.json
python scripts/fetch_map_states.py        # Wikidata state and people classes for map names -> raw/wd_map_states.csv, raw/wd_map_peoples.csv
curl -o raw/cshapes/CShapes-2.0.geojson https://icr.ethz.ch/data/cshapes/CShapes-2.0.geojson   # after mkdir -p raw/cshapes
(cd viewer && node ../scripts/extract_palestine.mjs)   # Natural Earth outlines -> raw/ne_palestine_50m.geojson, raw/ne_syria_egypt_50m.geojson
python scripts/build_cshapes.py           # -> data/cshapes.json
python scripts/fetch_ideas.py             # Wikidata philosophers, influence links, ideas and thinker tags -> raw/wd_*.csv
python analysis/ideas.py                  # -> data/ideas.json
pip install pyshp pyproj
python scripts/fetch_palestine.py         # HDX (Oslo areas, barrier, settlement areas) and Wikidata settlements -> raw/opt/
python analysis/palestine.py              # -> data/palestine.json
python scripts/fetch_event_places.py      # Wikidata locations and countries for events without coordinates -> raw/wd_event_places.csv
python analysis/changes.py                # -> data/changes.json
python scripts/fetch_religion.py          # World Religion Project national data -> raw/wrp/
python analysis/religion.py               # -> data/religion.json
python scripts/fetch_arts.py              # Wikidata art movements and music genres -> raw/wd_arts.json
python scripts/fetch_arts_dbpedia.py      # their Wikipedia infobox origins via DBpedia -> raw/dbp_arts.json
python analysis/arts.py                   # -> data/arts.json
python scripts/fetch_rights.py            # Natural Earth disputed areas and Wikidata genocides -> raw/
python analysis/rights.py                 # -> data/rights.json
python scripts/fetch_imperial.py          # ICOW Colonial History + CShapes status and owner -> raw/icow/, raw/cshapes/cshapes_2_gw_status.json
python analysis/imperial.py               # -> data/imperial.json
python scripts/fetch_regimes.py           # Wikidata coups, revolutions, civil wars -> raw/wd_regime_events.json (--owid also refetches the OWID regime CSV)
python analysis/regimes.py                # -> data/regimes.json
python analysis/story.py                  # -> data/story.json
```

## License and data credits

The code and the data in this repository are licensed under the [GNU General Public License v3.0](LICENSE). Everything here is free to use, share and change. The GPL is chosen because the historical border maps it builds on are GPL-3.0, and a repository that ships data derived from them must use the same license.

One file carries an extra condition: `data/cshapes.json` comes from CShapes 2.0 (CC BY-NC-SA 4.0), so it may be shared with credit and under the same terms, **for non-commercial use only**. Fetched raw files (`raw/`) are not in the repository; the scripts under "Rebuild the data" download them from their publishers.

| Source | Used for | License or terms |
| --- | --- | --- |
| [historical-basemaps](https://github.com/aourednik/historical-basemaps) (André Ourednik) | Borders before 1886, territories followed across maps | GPL-3.0 |
| [CShapes 2.0](https://icr.ethz.ch/data/cshapes/) (Schvitz et al. 2022, ETH Zurich) | Yearly borders 1886-2019 | CC BY-NC-SA 4.0, non-commercial |
| [COLDAT](https://doi.org/10.7910/DVN/T9SDEW) (Becker 2019) | Colonial rule | CC0 |
| [ICOW Colonial History](https://www.paulhensel.org/icowcol.html) (Hensel) | Ottoman, Russian, Japanese, US and other rule | Free to use with citation |
| [SlaveVoyages](https://www.slavevoyages.org/) | Transatlantic slave trade | Citation requested; fetched, not stored |
| [UN DESA International Migrant Stock](https://www.un.org/development/desa/pd/content/international-migrant-stock) | Migration since 1990 | CC BY 3.0 IGO |
| [V-Dem Regimes of the World via Our World in Data](https://ourworldindata.org/grapher/political-regime) | Political system | CC BY 4.0 |
| [World Religion Project](https://correlatesofwar.org/data-sets/world-religion-data/) (Maoz and Henderson) | Religion by state | Free to use with citation |
| [Wikidata](https://www.wikidata.org/) | Heritage places, events, thinkers, art movements, settlements | CC0 |
| Wikipedia, via the MediaWiki API and [DBpedia](https://www.dbpedia.org/) | Evidence for the judge, art influences | CC BY-SA |
| [Natural Earth](https://www.naturalearthdata.com/) | Country outlines, disputed areas | Public domain |
| [OCHA oPt via HDX](https://data.humdata.org/) | Oslo areas, settlements, barrier | CC BY and CC BY-IGO |
| [UNESCO World Heritage Centre](https://whc.unesco.org/) | World Heritage list and States Parties | UNESCO terms of use; raw files not stored |

See `DECISIONS.md` for what was decided and why, and `DATA_NOTES.md` for known limits of the data.
