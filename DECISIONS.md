# Decisions

Each entry says what was decided, by whom, and why. "Aya" means a decision made by the author; "agent" means work carried out by the coding agent (Claude) on that decision. Add an entry for every choice that changes behavior.

## 2026-12-05

### D1. Build on the 5D TimeMap idea, rebuilt as a new project (Aya)
The original map is one 318 KB React component with its data written into the code. This project keeps the concept (place, time as height, a time sweep) and rebuilds it with a separate data pipeline, a tested Python core and a TypeScript viewer.
*Agent:* wrote the data scripts, core, tests and viewer.

### D2. Leave out the Immersive ECHO consortium data (Aya)
It comes from an internal project document and does not belong in a public project.
*Agent:* no data from the original map file is used.

### D3. No museum layer (Aya)
The NE-MO museum list is European only and unrelated to the question of how heritage sites connect, so it is left out.

### D4. Global coverage, with UNESCO intangible heritage (Aya)
World Heritage properties worldwide, plus the elements on UNESCO's three intangible heritage lists.
*Agent:* both come from Wikidata (P757, P10221), because UNESCO's sites block scripted downloads.
Both now serve the verifier's site task and its evaluation; neither is drawn on the map (D42).

### D5. The verifier is the center of the project (Aya)
An agent that writes history produces plausible errors. The project's value is in catching them, so everything the agent writes is split into single claims and each claim is checked before it is shown.

### D6. A connection is only as strong as its weakest claim (agent proposal, accepted)
Any contradicted claim marks the connection contradicted; it is supported only when every claim is supported (`domain/models.py: aggregate`).

### D7. Two kinds of checks (agent proposal, accepted)
Recorded facts are checked by deterministic rules against the place records. Free-text statements go to an LLM judge that sees only source text. Rules are cheaper and exact where they apply; the judge covers what rules cannot.

### D8. The judge must quote its source, and the quote is checked in code (agent proposal, accepted)
A *supported* or *contradicted* verdict is kept only if the quoted passage appears in the source the judge names (`services/verify.py: quote_is_grounded`). Otherwise it becomes *uncertain*. This stops the judge from passing claims on its own knowledge.

### D9. The proposer only sees a shortlist, and output outside it is discarded (agent proposal, accepted)
`services/propose.py` picks up to 12 candidates by shared criteria and distance. Connections or claims that mention any other place id are dropped, so the model cannot invent places.

### D10. Hexagonal layout (agent proposal, accepted)
Domain and services depend only on `ports.py`. Adapters (JSON file, Wikipedia, Anthropic API) are swappable, and tests use in-memory fakes. `cli.py` is the only module that knows both sides.

### D11. Data quality rules (agent, from checking the data)
- Merge `bis` extension ids into the base id.
- Drop dissolved states from country lists.
- Drop Wikidata inception on natural and mixed properties, where it dates the park, not the place.

See `DATA_NOTES.md` for the cases that led to each rule.

### D12. Eval design (agent proposal, accepted)
- **Structured cases (76):** generated from the records with planted errors. They test the rules and tolerances, and they run in CI as a regression test. They are drawn from the same records the checker reads, so a perfect score shows the rules work, not that the records are right.
- **Relation cases (15):** claims with expected verdicts, each reviewed by Aya (D36). Only reviewed cases count toward the headline numbers.
- **Story cases (36):** sentences about the story's datasets with known answers (D45).
- **Headline metric:** the false-pass rate, meaning how often a wrong claim comes back *supported*.

### D13. Show who ruled each place over time (Aya)
Borders change, and the same site has lived under many rulers. The map should show how borders changed and how a region's ruler differed from one period to the next.
*Agent:* uses the historical-basemaps world maps (48 snapshots, 3000 BCE to 2000). The viewer redraws borders as the time slider moves, and clicking any point on land shows its ruler over time. Every site carries a timeline of the polities it lay in.

### D14. Shared rulers drive the shortlist and become a checkable claim (agent proposal, accepted)
Sites that lay under the same ruler at the same time are the strongest leads for connected histories (Bukhara and Persepolis: Achaemenid, Alexander, Seleucid, Abbasid, Timurid). The shortlist ranks candidates by shared rulers first. A new claim kind, `polity`, is checked against the timelines.
- An approximate border that disagrees with a claim returns *uncertain*, not *contradicted*.
- A year more than 150 years from any map returns *uncertain*.

### D15. Fix source errors explicitly and list them (agent, from checking the data)
The 1930 map labels the whole USSR as "White Russia". The build relabels it from a small, named correction table and reports each correction. Errors that are not corrected are listed in `DATA_NOTES.md`.

### D17. Flat map instead of a globe (Aya)
On the globe, half the sites were out of view and connections bent out of sight, which made links hard to follow. The viewer uses a flat Equal Earth projection, which keeps relative areas honest, with pan and zoom. An ocean tint, the globe's outline and a 10-degree grid of latitude and longitude give it curvature while the whole world stays in view (Aya: "some type of curvature not a complete globe"); a globe section and a tilted satellite view were mocked up and set aside, since each hides part of the world and distorts areas.
*Agent:* rebuilt the viewer with d3: borders on canvas, labels and lines in SVG.

### D18. Visual design informed by Visual Cinnamon (Aya)
Reference: Nadieh Bremer's portfolio. Principles taken from it, with no visual copied:
- white space, and saturated hues that each stand for one thing (here, one ruler);
- thin curved lines for flows;
- condensed capital-letter labels (Oswald) with a plain sans for text (Inter);
- hover to isolate one item.

### D21. Open models through Hugging Face (Aya)
The agent runs on a free Hugging Face account, through the Inference Providers router (OpenAI-compatible). The same adapter also talks to a model running locally (LM Studio or Ollama) or to Anthropic, chosen with `CH_PROVIDER`.
*Agent:*
- Every model answer is cached on disk by request, so reruns cost nothing and results can be reproduced.
- Malformed answers are handled without guessing: claims of unknown kinds are dropped, and an unreadable judge answer becomes *uncertain*.

### D24. Major events and the rise and fall of states (Aya)
From Wikidata: wars, battles, sieges, treaties, revolutions, pandemics and historical states. In explore mode they appear in four places:
- a lane of ticks above the timeline;
- diamonds on the map near the chosen year (Events layer);
- a card listing what fell, what rose and what happened around the chosen year;
- the list of events inside a selected territory.

### D26. Explore mode starts from territories (Aya)
- **Hovering** any territory names it.
- **Clicking** it shows its life: its outline in every map, darker near the chosen year; its area over time; the territories that came before and after it, each with the map it comes from and the share of the land it covered (hovering one outlines it on that map); and the events inside it. The before and after territories are named in the panel rather than on the map, since they cover the same land and their labels piled up there (Aya: "its unclear what they refer to").
- **Clicking a point** shows who ruled it in a strip under the map.
- **Layers** switch rulers, events, colonial rule, the transatlantic slave trade and migration on and off.

### D28. Group a short list of names for one continuing state (Aya)
17 named groups (Rome, Byzantine Empire, Ottoman Empire, Castile and others) make long histories continuous. The list is in `scripts/build_data.py` and `DATA_NOTES.md`. Anything not listed is matched by exact name.

### D29. Layers and selection follow one rule (Aya, after selections hid layers)
**Layers decide what is drawn.** Each layer stays drawn while it is on, whatever is selected.

**A selection only adds focus:**
- related items stay strong and the rest fade;
- the panel shows the details;
- a close button, or Esc, clears the selection.

Specifics:
- A territory's outline history belongs to the Rulers layer.
- A legend lists only the layers that are on.
- The year card can be collapsed.

### D30. "Came after" measured at the last major extent (agent, from checking Rome)
On the 500 map, a "Western Roman Empire" polygon survives only in Britain, which made Cantia and Dumnonia Rome's successors. "Came after" is now measured from the last map where a territory held at least a quarter of its peak area. For Rome that gives the Ostrogoths, Visigoths, the Frankish realm and the Vandals.

### D31. An Evaluation tab instead of a data tab (Aya: "it needs to be cohesive in its scope")
The second tab evaluates the verifier: its results on test cases with known answers, what it found in the agent's runs, and its verdicts and missing evidence by UNESCO region of the starting site. It replaced a tab of World Heritage List statistics, which could not explain the List's uneven spread without data on nominations, rejections and changing standards. Code in `viewer/src/eval.ts` and `analysis/eval_context.py`; `npm run build` embeds `runs/*.verified.json`, `runs/eval_live.json`, `runs/run_log.jsonl` and the cases in `evals/`. The tab shows counts of recorded results and states its limits; it makes no claim about causes.

### D32. The map's site list matches UNESCO's total (agent, from checking the data)
Afghanistan showed no sites. Its two properties exist in Wikidata only under ids ending in "rev", which the site queries left out; about 70 properties were missing this way. "rev" ids are now merged into the base id like "bis" and "ter". Six items that still carry an id but are delisted or merged into larger properties are left out by name (`NOT_ON_LIST` in `scripts/build_data.py`). The total is 1,273, the figure on UNESCO's list. Two evaluation cases (s045, s046) had used the wrong Wikidata item for Kaeng Krachan; they now test Novodevichy Convent.

### D33. A model's malformed output never crashes the checker (agent, from the first evaluation run)
The first 30-site run stopped on its first site: the 4B model wrote a polity value as text ("1279: France") and invented a claim kind ("list"). Now:
- the polity form "YEAR: NAME", which is how polities are listed for the model, is read as that year and name;
- a value the checker cannot read is "uncertain", with the reason, never passed or failed; a compound criterion such as "(i), (iii) for A; (iv) for B" falls here;
- an unknown claim kind is kept as "other" and is "uncertain"; "list" (intangible heritage list) is now a checked kind;
- a site that fails during a run is logged in `runs/<id>.error.txt` and the run moves on;
- runs and live evaluations record the model, provider and time (`runs/run_log.jsonl`, the "meta" block of the evaluation file).

### D34. A state's name alone cannot contradict a claim (agent, from the Evaluation tab)
The agent claimed Bukhara was in the "Soviet Union" in 1920; the map calls it "USSR", and the check called the claim contradicted. A polity claim is now contradicted only when the named territory is on the map in force for the claimed year and the site lies outside it. A name the map does not use gives "uncertain", with the territory the map shows. The evaluation runs with the same map names and colonial table as the agent runs.

### D35. Missing source text is "uncertain", not "unsupported" (agent, from the case review)
A claim whose source text could not be retrieved now gets "uncertain", naming the places with no text. "Unsupported" is kept for a source that was read and does not back the claim. The Wikipedia adapter retries rate-limit replies ("maxlag", HTTP 429), server errors and timeouts before giving up; a temporary failure had left Persepolis with no text.

### D36. Relation cases reviewed (Aya)
All 15 relation cases are reviewed against the text the verifier reads (up to 6,000 characters of each article). r09 (Petra, Nabataean capital) is "supported", since the fuller text states it. r15 (Chichen Itza, New 7 Wonders) is true in history and absent from that text, so the expected verdict is "unsupported". r13 (a made-up craft link between Persepolis and the Taj Mahal) stays as the two-place test of an invented link.

### D37. Evaluation runs on a balanced sample (Aya)
`scripts/sample_sites.py` draws 6 sites from each UNESCO region at random with a fixed seed (2026), from sites on the map that list one region. The 30 sites are in `evals/run_sample.json`.

### D38. Playback gives every border map the same time (Aya: "way too fast")
Each of the 48 maps stays on screen for 6, 3.5 or 1.5 seconds (Slow, Normal, Fast), and the year moves evenly between maps. A full play at Normal takes about three minutes.

### D39. Flows from three datasets (Aya: "flows of people", "when a foreign place is controlling a far away area", "solid sources only")
Three map layers, each drawn only for the years its source covers, with source and gaps in the legend and in `analysis/FLOWS.md`:
- colonial rule from COLDAT (CC0), capital to colony, 8 European powers;
- the transatlantic slave trade from the SlaveVoyages voyage records, documented arrivals by decade, a lower bound;
- migration from the UN's International Migrant Stock, the 30 largest corridors per reported year, 1990–2024.

The border maps' own control labels stay off these layers: they record 12 controlled territories in 1900 against 55 in 1938, which would understate colonial rule in 1900. ICOW's colonial history data is left out because its terms forbid redistribution. Ancient migrations and trade routes are left out for lack of comparable data. Slave-trade regions are placed at their Wikidata item, or at their most-used named port where the region is a coast or broad area; `analysis/slave_trade_regions.csv` states which for each region.

### D40. The agent can cite colonial rule, checked against COLDAT
A "ruled_from" claim ({"ruler": power, "year": year}) is checked against COLDAT with no AI judge. It is supported inside COLDAT's dates, uncertain within 10 years of an edge, contradicted further out, unsupported when COLDAT records no rule by that power over the country, and uncertain for a power outside COLDAT's eight.

### D41. The story comes first (Aya: "too much appears at once… the purpose of this map is to display the history of the world, and its interconnectedness")
The front page is a story in five chapters, each a run of steps on the map:
1. Empires rise and fall (500 BCE to 1500, the border maps);
2. Colonial rule and the slave trade (1500 to 1975, COLDAT and SlaveVoyages together; D53);
3. Independence and new states (1945 to 2000, COLDAT end dates);
4. Migration today (1990 to 2024, UN DESA);
5. Ideas travel (600 BCE to 1900, Wikidata and the agent's reading of Wikipedia; D56).

Each chapter turns on its own layers, over the borders of its time (D47). The figures for each step (largest states, capitals and how many countries each ruled, flows, new states, corridors) are written as labels on the map, with a short list beside it, so the story can be followed on the map rather than in text. The dots move through the steps and the arrows between chapters; Play gives each step the time set by the speed control and runs on into the next chapter (D53). Explore mode keeps the full map with its layers (D26, D29) as a second tab. Chapters and their figures come from `analysis/story.py` (`data/story.json`); code in `viewer/src/story.ts`.

### D42. Heritage sites leave the map (Aya)
World Heritage sites, shared living heritage and the agent's site connections are no longer drawn, and the territory panel no longer lists sites. A site count says nothing about how connected the world was without data on what was nominated and how standards changed (D31). The site data stays as the test bed for the verifier: the relation and place cases, and the earlier task in which the agent proposed site connections, shown on the Evaluation tab.

### D43. Chapter 1 counts states, not cultural zones (agent, from checking chapter 1)
The largest areas on the early border maps are cultural zones ("Hunter-gatherers", "Andronovo culture"). A territory counts as a state when one of its names matches a Wikidata item of a state class (historical country, empire, state, country, ancient civilization; `scripts/fetch_map_states.py`, `raw/wd_map_states.csv`). It is set aside as a people or culture when it matches a Wikidata people or culture item, or when its name contains a descriptor (hunter, gatherer, nomad, peoples, culture, tribes, farmers, pastoral, herders, fishers, foragers). Anything matching neither is kept. Of the 2,954 territories, 498 match a state, 658 are set aside and 1,798 are kept. The chapter starts at 500 BCE, where the maps first show several large states.

### D44. The agent writes the captions, and every sentence is checked (Aya)
`python -m connected_histories narrate` gives the agent each chapter's title, intro, figures and Wikipedia articles, and asks for 3 to 5 sentences, each tagged with a claim kind (`adapters/llm.py: STORY_SYSTEM`). The verifier checks each sentence (`services/narrate.py`, `domain/story_checks.py`):
- a figure is checked against the dataset it names, with no AI: the largest state on the map in force, countries ruled in a year (COLDAT), countries independent within a period, documented slave-trade arrivals by region and decade, migrant stock in a corridor or worldwide;
- numbers within 5% of the data pass, since a sentence may round them; counts of countries must match exactly;
- a region or corridor the data does not hold gives "uncertain";
- a context sentence goes to the judge with the chapter's Wikipedia articles, under the quote rule (D8), and carries no numbers;
- before any of this, the tagged value must restate the sentence (D46).

Every sentence is shown on the Story tab with its verdict and reason, including those that did not pass. Results are written to `runs/story.verified.json`.

### D45. The Evaluation tab covers the story (agent)
The tab shows the story's sentences by chapter and verdict, lists every sentence not passed as supported, and adds 36 story cases with known answers (`evals/story_cases.jsonl`), checked by the same code as the captions. The site task stays as a second, earlier test of the same verifier.

### D46. A sentence's value must say what the sentence says (agent, from the first narrate run)
The checks read the value the agent tags a sentence with, not the sentence. In the first run, the 4B model often tagged a sentence with a value about something else: "From 1971 to 1975, 14 colonies ended colonial rule, with Portugal managing 6 of them" carried {Portugal, 1973, 6 countries ruled}, which COLDAT confirms, so the sentence passed although the check tested a different claim. Five sentences in the independence chapter had this fault (one passed, four were contradicted), and one in each of two other chapters. Now every year, count and name in the value must appear in the sentence, or the verdict is "uncertain" with the missing items named (`domain/story_checks.py: mismatch`). Years and counts must match exactly; numbers of people may be rounded within 1% ("11.3 million"); "the 1960s" covers 1960 to 1969; a power may be written as its adjective ("British"). The prompt now states the rule too. `narrate --recheck` applies the current checks to sentences already written, without asking the model again. Cases t19 and t20 are taken from that run.

### D47. Yearly borders for independence and migration (Aya: "i never see sudan divided into sudan and south sudan")
The border maps end in 2000 and jump from 1960 to 1994, so the independence and migration chapters showed the same borders for decades, and the map kept Sudan whole. These two chapters now draw CShapes 2.0 (ETH Zurich), which records every state's and colony's borders from 1886 to 2019 with exact dates; each step shows the borders on 1 July of its year, and steps after 2019 show 2019. In the independence chapter, a unit is colored by the European power COLDAT records over it that year, joined on the country code CShapes keeps for a colony and the state it became (`scripts/build_cshapes.py`); 17 small island countries in COLDAT have no CShapes unit. The colonial and slave-trade chapter shows the border maps of its years, drawn paler under the flows. CShapes is licensed CC BY-NC-SA 4.0 (non-commercial, share-alike). The empires, colonial and ideas chapters and explore mode keep the border maps, which name rulers before 1886.

### D48. Ideas first among the new layers: thinkers and who influenced whom (Aya)
Of the next layers discussed (Wikipedia articles per place; technologies; art, philosophy and religion), ideas come first because the links are already data: in Wikidata, 982 philosophers carry "influenced by" (P737) links, while 166 dated inventions carry a "based on" or "influenced by" link and 69 religions have a founding date (counts queried 6 Dec 2026). The checker can therefore test influence claims with no AI.
- **Set:** people whose occupation is philosopher and who have at least 10 Wikipedia editions: 4,793 placed and dated, with 2,062 influence links between them (`scripts/fetch_ideas.py`, `analysis/ideas.py`, `data/ideas.json`).
- **Place:** birthplace. Work locations are recorded for under a third of the set, often several per person and some of them odd (Göttingen for Voltaire); they are listed in the panel, not mapped.
- **Time:** active from age 20 to death (no death date: to age 70; no birth date: the 50 years before death).
- **Explore:** a Thinkers layer; selecting a thinker draws only their links, solid in, dashed out; search finds thinkers. The ideas chapter is built on ideas, with thinkers as their carriers (D56).
- **Checks:** `influenced_by` is supported when Wikidata records the link, contradicted only when the influencer was born after the thinker died, and otherwise uncertain, since the record is incomplete. `thinker_life` compares birth and death years exactly. `thinkers_active` (thinkers on the map in a century) and `named_as_influence` (how often that century's thinkers name someone as an influence) are counted from the same data and rules as the map. Cases t21 to t26 and t30 to t32.
- **First run:** the agent's five sentences for the ideas chapter all came back uncertain or unsupported. It wrote counts no claim kind covered and read "most cited by them" backwards ("10 cited by René Descartes"); the value-restates-sentence rule (D46) caught each one. The two count kinds were added and the fact renamed `named_as_influence_most_often`.
- **Coverage is shown, not hidden:** 71% of the set was born in Europe. The legend gives the share by continent for each step, and the panel says a missing link is not evidence that none existed.

### D49. BCE years from Wikidata were one year late (agent, from checking Aristotle)
Wikidata's query service writes BCE years in astronomical numbering, where year 0 is 1 BCE: the Battle of Thermopylae (480 BCE) arrives as -0479. Every BCE date taken from Wikidata was one year late: 139 events, 29 heritage-site start years, and the thinkers. The three parsers now subtract one for years at or below zero (`scripts/build_data.py`, `scripts/build_events.py`, `scripts/fetch_ideas.py`), and the data was rebuilt. The border-map years and COLDAT were not affected.

### D50. Writing some chapters keeps the others (agent)
`narrate --chapters ideas` adds or replaces that chapter in `runs/story.verified.json` and keeps the chapters already written.

### D51. One timeline: chapters are threads in a shared world (Aya: "it makes it seem that is the only thing happening at that time")
Each chapter had switched everything else off, so the 1790s read as nothing but the slave trade. The chapters now sit on one timeline:
- **Switching chapter keeps the year** when the new chapter covers it: from the slave trade in the 1810s to ideas opens at 1800.
- **Meanwhile elsewhere:** every step lists what the other datasets show in the same years, at least 3,000 km from the centre of the step's labels: up to 2 of the largest states on the map in force, the 2 events with the most Wikipedia editions that began in those years, and the 2 best-known thinkers active then, leaving out the chapter's own thread. They are marked on the map (square, diamond, circle), and clicking one opens it in Explore. Where a kind has nothing in those years outside the area, the panel says so. Computed in `analysis/story.py`; the rules are its comments and the panel's help line.
- **Faint context:** thinkers active in the same years stay on the map as faint dots in the other chapters.
- **The agent writes one "Meanwhile" sentence** per chapter from those items. A new claim kind, `event_year`, checks an event's year against the Wikidata events (cases t27 to t29). The agent sees the meanwhile items of at most 6 steps per chapter, so a chapter's facts stay within a small local model's context.

### D52. Influences drawn between countries; figures never go to the judge (Aya: "very hard to follow what those lines are")
- **Lines:** with no thinker selected, influences are counted between the present-day countries of the two birthplaces, and the 12 largest pairs are drawn, one line each, thicker for more (1900s: Germany to France, 77). The story panel lists the top 5 for each century. Each thinker's own links still appear when the thinker is selected. A country's point is the average position of the thinkers born there; countries come from Wikidata, keeping only countries without a dissolution date, so a birthplace in "Nazi Germany" counts as Germany. A new claim kind, `influence_between`, checks these counts (cases t33, t34).
- **Figures in context sentences:** the agent tagged "the number of thinkers on the map increased from 219 to 320" as context, so the AI judge looked for it in Wikipedia and called a true figure unsupported. A context sentence that states a figure (a number with a unit such as thinkers, people or countries; a change "from N to M"; a number with thousands separators) is now uncertain without reaching the judge, with the reason that it needs a figure's claim kind (`services/narrate.py: FIGURE_RE`). Years and centuries still go to the judge.

### D53. Colonial rule and the slave trade form one chapter; the story plays through (Aya: "those things very much overlap in time")
Colonial rule (1500 to 1975) and the transatlantic slave trade (1520s to 1860s) were two chapters, which made them look like separate stories. They are now one chapter with both layers drawn together: a step every decade while the slave trade records arrivals, then 1880, 1900, 1914, 1938, 1960 and 1975. Each step labels the four powers ruling the most countries and, while it lasted, the decade's two largest slave-trade flows. Play no longer stops at a chapter's end: it runs into the next chapter, which picks up at the same year when it covers it (1975 into Independence), else at its start. The agent sees both datasets for this chapter; the Wikipedia articles are Colonialism, Atlantic slave trade and Scramble for Africa.

### D54. The West Bank and Gaza Strip are drawn as their own territory (Aya: "the palestinian territories are not on the map properly")
Both border sources drew them inside Israel: CShapes from the 1967 war on (it codes territory by who controls it), and the border maps on their 1960, 1994 and 2000 maps. Now:
- **From 1967 (CShapes) and on the 1994 and 2000 maps:** they are cut out of Israel and drawn as one territory, "Palestinian territories", from the Natural Earth 1:50m outline (`scripts/extract_palestine.mjs`, `raw/ne_palestine_50m.geojson`). Hover and the territory panel say: West Bank and Gaza Strip, held by Israel since the 1967 war; the UN refers to them as the Occupied Palestinian Territory; Palestine has been a UN non-member observer state since 2012.
- **On the 1960 map:** the West Bank is moved to Jordan and the Gaza Strip to Egypt, which held them from 1949 to 1967. CShapes already draws both as separate units for those years.
- The changes are listed with the other source corrections in the build report and `DATA_NOTES.md`.

### D55. Events are drawn on the map, not only listed (Aya: "the events themselves need to be displayed on the map")
- **Story:** every step draws the events that began in its years, anywhere in the world (Wikidata wars, battles, treaties, revolutions, pandemics), as diamonds sized by Wikipedia editions, the three largest named; hover names any of them. Events already listed under "Meanwhile elsewhere" keep their own marker.
- **Explore:** the Events layer is on by default. Hovering an event in the year card rings and names it on the map.

### D56. Ideas first: religions, ideologies and movements, with the events that shaped them and that they shaped (Aya: "the idea is more important than the thinker")
- **Which ideas:** the 40 religions, ideologies and movements with the most Wikipedia editions (Wikidata items of 17 idea classes, at least 60 editions; `scripts/fetch_ideas.py`), minus items filed under an idea class that are not ideas (the Taliban, an organization; humor, satire, rapping and epic poem, genres; dialectic, a method; patriotism, an attitude). Picking only movements Wikidata tags thinkers with gave 40 Western ideas and no Confucianism, Buddhism or Islam; Aya chose the most-documented rule instead.
- **Spread from data:** a thinker carries an idea when Wikidata tags them with it or a narrower item (subclass of) as movement (P135), political ideology (P1142) or religion (P140). Religion counts only for people who died before 1950, so the map labels no living person by religion. 1,150 of the 4,793 thinkers carry at least one of the 40; some ideas have none (Sikhism, Zoroastrianism, apartheid, imperialism, Nazism).
- **Events from Wikipedia, not Wikidata:** Wikidata links 21,664 items to these ideas, nearly all exhibitions, archives and articles; 31 have both a date and a place, and none records an event shaping an idea. So `python -m connected_histories ideas` has the agent read each idea's Wikipedia article (first 9,000 characters) and return where it began, up to 4 places it spread to, and up to 4 events each that shaped it and that it shaped, each with a quote. Code checks every item (`services/ideas.py`): the quote must be in the article and name the item, a year is kept only if the quote states it, an event is matched to the Wikidata events and contradicted when its year is more than one year off, and places are located through the project gazetteer, then Wikidata search. Unlocated items are listed, not drawn.
- **Chapter 5:** each century shows the five ideas with the most thinkers active, one colour each: their thinkers, the influence links between two thinkers of the same idea, and, from the agent's reading, a star where the idea began, dashed arrows where it spread by then, and outlined diamonds for events in those years. The panel lists them; clicking one opens it in Explore, where an idea's panel shows every item the agent returned, with quote, verdict and reason. Search finds ideas; a thinker's panel lists their ideas.
- **Evaluation tab:** a section counts the agent's items per idea by verdict and the reasons items failed. A caption claim kind, `idea_thinkers`, checks how many thinkers carried an idea in a century (cases t35, t36).

### D57. Israel and the Palestinian territories are drawn year by year in detail (Aya: "it still does not show the gradual loss of the palestinian territories from 1948 till today")
The world map's borders cannot show this: at world scale the West Bank is a few pixels, and CShapes codes territory by who controls it, so it draws no Oslo areas or settlements. The map draws the detail layers (`viewer/src/palestine.ts`, data `data/palestine.json` from `analysis/palestine.py`) when zoomed in over the area (D59), and the drawer gives the caption:
- **1923 to May 1948:** the British Mandate of Palestine (CShapes).
- **1948 to June 1967:** Israel within the 1949 armistice lines, the West Bank held by Jordan and the Gaza Strip held by Egypt (CShapes).
- **From June 1967:** the West Bank, Gaza Strip and Golan Heights as occupied by Israel; Sinai as occupied until the CShapes unit ends in 1979 (the return was completed in April 1982). Israel stays drawn within the 1949 lines.
- **From 1980:** East Jerusalem as annexed by Israel, with the note that the UN does not recognize the annexation. **From 1995:** Areas A and B (Palestinian civil control) and Area C (Israeli civil and security control) under Oslo II, as mapped by the Palestinian Ministry of Planning in 2004. **From 2018:** settlement built-up areas (Peace Now) and the barrier route by status (OCHA, January 2018).
- **Settlements:** a dot from each settlement's founding year, from the 209 Wikidata items of Israeli settlement (Q582706) with a founding year and coordinates; a ring from the year it was evacuated (15, mostly the Gaza settlements in 2005). An earlier founding year belongs to an earlier village on the site (Kfar Etzion, 1927), so the dot starts at the first founding year from 1967.
- **Caption:** the period's title, a legend of what is drawn, the settlement counts, Area C's share of the West Bank (58.9%), and the barrier lengths (464 km built, 51 km under construction, 196 km planned, geodesic).
- On the world map, the Golan Heights and Sinai are cut out of CShapes Israel and drawn as their own units with notes (`scripts/build_cshapes.py`). Natural Earth draws the Golan inside Israel, so the Golan is the part of a post-1967 Israel unit outside the 1949-1967 unit, north of 32.5°N.

### D58. Border changes are marked on the map as the timeline moves (Aya: "when dragged there should be highlighted points around the map for major changes")
- **Data:** `analysis/changes.py` -> `data/changes.json`, 533 changes. Up to 1886, the border maps: a territory that ends on one map and the territories that take at least 10% of its land on the next (342; the change happened between the two maps). From 1886, CShapes: units that end on a date and the overlapping units that start the next day (96, dated). The end of colonial rule from COLDAT (95). A change whose territories carry the same names before and after is left out, and so are changes under 20,000 km² on the maps and 5,000 km² in CShapes.
- **Wording:** "South Sudan splits from Sudan", "Austria-Hungary splits into Hungary and Austria", "Ghana: British rule ends". CShapes names units by present-day country with an older name in brackets; the viewer shows the name for the year (Ottoman Empire before 1923, Soviet Union 1922 to 1991, Gold Coast before 1957 and a few more). Splits out of one state in the same window are grouped (the Soviet Union's republics in 1991 are one marker).
- **Events are not causes.** Each change lists up to three wars, treaties, revolutions or rebellions from the Wikidata events whose years overlap the change's (from five years before) and whose place lies within 5 degrees of the territories, 10 degrees when the place is the centroid of the event's location or country (`scripts/fetch_event_places.py`, for the 278 events with no point of their own), and a world war in those years. The text says "In the same years, nearby". Wikidata records no "caused by" link between these events and border changes that could carry a stronger claim.
- **Viewer:** a ring at each change in the stretch of time before the year (ten years from 1886; before that, since the previous border map), sized by area and fading with age; the eight largest are named, state changes ahead of the end of colonial rule. Rings pulse while the timeline is dragged. Hover gives the source, note and nearby events; click zooms to that change's country and moves to its year. The timeline carries a tick for each change of at least 100,000 km². The "Border changes" layer chip turns them off; they are on in Explore and in the first four chapters.

### D59. Zooming in shows more; the history of a country is a lane in the time deck (Aya: "you can see more in details the entire timeline of that region"; "when you zoom into the map more information appears"; "the timeline at the bottom should be wider")
- **Click to zoom:** at world zoom, a click on the map zooms to the present-day country around it (CShapes, last year). Once zoomed in (scale 2.5 and up), a click opens the territory's details in the drawer. Zoom goes to 40 times, so the West Bank and Gaza can be read.
- **Here lane:** zoomed in, the country at the centre of the view (or the one clicked) gets a "Here" lane at the top of the time deck. The history is told for the whole country, not one point: the point can fall where the old maps draw nothing (the Western Desert, where the maps before 1886 leave much of present-day Egypt blank or to "Saharan pastoral nomads"), and a single point then misses Ancient Egypt, the Achaemenid Empire and the Ptolemaic Kingdom. The country is covered with 30 to 120 grid points; on each map, the territory covering the most points is the top row, and the next largest (at least 5% of the land) the bottom row, each shaded by its share. For present-day Egypt: Egypt, the Achaemenid Empire, the Empire of Alexander, the Ptolemaic Kingdom, Rome, the Eastern Roman Empire, the Umayyad, Abbasid and Fatimid caliphates, the Mamluk Sultanate, the Ottoman Empire, British rule and Egypt. The country is outlined with a dashed line on the map.
- **Here card:** beside the country, a card gives the largest holder in the chosen year with its share of the land and the next, the latest border change and the next one (each moves the year), and "Its whole history", which opens the drawer with every holder and every border change in the area with sources and nearby events. Clicking the lane's name opens the same.
- **More with each zoom step:** territory names appear from scale 1.8, the largest first, up to ten per zoom step; border changes, events and art and music items are named in proportion to the zoom. Zoomed in to scale 5 over Israel and the Palestinian territories, the D57 detail layers are drawn on the map for the chosen year, and hovering gives each area's note and source.
- **Timeline:** it sits below the map across the full page width.

### D60. Explore draws the yearly borders from 1886, and changes are shown before they happen (Aya: "when mandated palestine becomes israel - this should appear in the 1945 point"; "after 1945 i should be able to see both israel and palestine")
- **Borders:** before, Explore used the border maps all the way to today, so from 1945 to 1960 it showed the 1945 map and hovering gave the Mandate only. Explore now switches to CShapes from 1886, as the independence and migration chapters do: the map changes in the year a border changed, and from May 1948 hovering gives Israel, the West Bank and Gaza as separate units (from 1967, Israel and the Palestinian territories). States keep the ruler colours of the border maps; a colony takes its ruler's colour from COLDAT. Selecting a territory still uses the border maps' story for that territory.
- **Changes as they happen:** as the timeline passes a border change, dragging or playing forward, the change shows on the map at that moment: the outlines of the territories it created light up (CShapes units that start with it and carry one of its new names; a ring where there are none) with a label such as "1948: Palestine splits into Israel, West Bank and Gaza", and fade after 2.6 seconds. Each step names its two largest changes, at most three labels show at once, and a jump of more than a century shows nothing. Solid rings stay for the changes of the last years. The Here card names the latest change and the next one in the country you are zoomed into (D59).
- **Timeline:** the scale gives the recent past more room (1800 to today now takes 38% of the width, before 20%), labels are as dense as the width allows (every 25 years after 1850), and a shaded band marks the yearly borders from 1886.

### D61. Religion by country, 1945 to 2010 (Aya: "religion across the world - there must be data on religion and demographics")
- **Source:** the World Religion Project national data (Maoz and Henderson 2013, Correlates of War): the share of each religion in every independent state, every five years from 1945 to 2010 (`scripts/fetch_religion.py`, `analysis/religion.py` -> `data/religion.json`). WRP codes match the CShapes Gleditsch-Ward codes except Germany and unified Yemen, which are mapped.
- **Layer:** "Religion" colours each state by its largest religion family, stronger for a larger share; hover gives the four largest shares. Families are WRP's general columns; Taoism, Confucianism and syncretic religions are grouped. Colonies before independence and the Palestinian territories have no WRP figures and stay uncoloured. After 2010 the layer shows 2010 and says so. Before 1945 there are no country figures; the ideas chapter covers how religions spread earlier.
- **Not used:** Pew Research's 2010 and 2020 estimates would extend the series, but the data files sit behind a download form.

### D62. Art movements and music genres (Aya: "art forms and musical genres that arise in different places, and their influences")
- **Items:** Wikidata art movements (Q968159) and music genres (Q188451) with at least 20 Wikipedia editions (`scripts/fetch_arts.py`, `analysis/arts.py` -> `data/arts.json`): 723 items, 462 with a year and a place (314 genres, 148 movements). Six items filed as art movements that are genres or methods are left out (humor, satire, epic poem, poetry, dialectic).
- **When and where:** the item's inception or start time, and its location of formation, location, country of origin or country, in that order. An art movement missing these is placed where most of its artists (Wikidata, movement P135) were born and dated from when the first of them turned 25; the panel names which rule applied.
- **Influences:** influenced by and subclass of (Wikidata), plus stylistic origins, derivatives and influences from each article's Wikipedia infobox, read through DBpedia (`scripts/fetch_arts_dbpedia.py`): 1,630 links. Wikipedia's own API rate-limited both the workspace and the Mac; DBpedia carries the same infobox fields. Stylistic origins outside the set (spirituals, mento) are listed as text.
- **Layer:** "Art and music" draws the items that began in the years before the chosen one (15 years in the 20th century, up to 150 before 1500): circles for genres, squares for movements, sized by Wikipedia editions, with lines from what each grew out of. Clicking one shows its lineage, two steps back and forward; a family that more than 25 items belong to (popular music) is shown but not followed. The panel lists what it grew out of, with the source of each link, and what it led to. Search finds them.
- **Coverage:** most items are from after 1800 and from Europe and the Americas (177 placed in the United States), which reflects Wikidata, not where art and music arose. Dates follow Wikidata and can disagree with an infobox (reggae 1961, rocksteady 1966).

### D63. One map with filters, a time deck and tours (Aya: "rethink having those separate chapters ... i would rather those be filters"; "the time line could be utilized better")
- **Filters:** the datasets are chips under the title (Borders, Border changes, Conflicts and treaties, Disputed territories, UN human rights scrutiny, Colonial rule, Slave trade, Migration, Religion, Political system, Art and music), on by default: borders and border changes. Each owns one colour family, and categories inside a filter differ by shape and shade: conflicts coral, colonial rule ochre, slave trade dark brown, migration blue, religion plum, political system red to blue, art and music teal (genres circles, movements squares), border changes ink grey. The base map's ruler colours are pulled 45% toward the land colour, so the filters are the strongest colours on the map. Before this, music genres and atheism shared a teal.
- **Time deck:** the timeline has one lane per active filter: border changes (every change, height by area), the 220 most-documented conflicts and treaties, territories under colonial rule per year (COLDAT), people embarked per decade (SlaveVoyages), migrant stock per year (UN DESA), the years with religion figures plus a tick per spread step, the share of states in each political system, and art movements and genres by start year. A shaded band marks the stretch of time the map shows. Clicking a lane's name turns its filter off; clicking a genre or change selects it.
- **Ideas and thinkers** are not on the map (Aya: "remove ideas and thinkers from the map entirely"): no chip, lane, search entry or tour. The thinker data stays in `data/ideas.json` because its place gazetteer locates the places the religion reader names.
- **Tours:** the four chapters are tours in a menu (empires; colonial rule and the slave trade; independence; migration). A tour sets the year, filters (borders and border changes stay on) and steps; a card on the map shows the year, the intro on the first step, the checked sentences for the step (the chapter's supported sentences spread evenly over its steps), what happened elsewhere, and a fold-out with every sentence and verdict. Filters and search stay usable during a tour. Closing the card keeps the year and brings back the explore filters.
- **Drawer:** details open in a drawer over the right of the map on click and close with × or Escape; the map takes the full width otherwise.
- **Smaller changes:** the legend has one short line per active filter and folds away; the year card shows the year and border source, and its lists fold out; timeline labels can no longer be selected; at world zoom only the largest few border changes are named and map-to-map "redrawn" changes are not labelled (more appear as you zoom). An art movement dated from its artists leaves out births more than 150 years before the median (street art had been dated to 92 CE from one wrongly tagged artist; it is now 1983).

### D64. Disputed territories and UN human rights scrutiny (Aya: "info as well on disputed territories, and major events like genocides, and highlighting places where the UN says international and human rights are being ignored")
- **Disputed territories:** the 28 breakaway and disputed areas in Natural Earth 1:50m (public domain), each with Natural Earth's note on who administers it and who claims it ("Admin. by India; Claimed by China"). Natural Earth gives no dates, so each area is shown from the year its dispute or present control began, taken from an English Wikipedia article with the wording that gives the year (Kashmir 1947, Aksai Chin 1962, Golan Heights 1967, Western Sahara 1976, Northern Cyprus 1983, Crimea 2014, Artsakh 1991 to September 2023, and so on; `analysis/rights.py` lists them all). Drawn as a dotted area with a dashed outline; hover gives the note, the year and its source.
- **Genocides:** the 61 Wikidata items that are an instance of genocide (Q41397) or a subclass of it, with at least 8 Wikipedia editions, are in `data/rights.json`. They are not on the map (Aya: "remove ... genocides for now").
- **UN human rights scrutiny:** countries under a country-specific mandate of the UN Commission on Human Rights or Human Rights Council (special rapporteur, independent expert, special representative, working group, the High Commissioner's designated expert) or a UN commission of inquiry, fact-finding mission, group of experts, accountability project or OHCHR assessment. This is the UN's own record of where it judged rights violations serious enough to investigate or monitor by name.
  - Mandates: the UN Office at Geneva Library country guide (read 7 December 2026, last updated around 2020), checked against the table of current country mandates in the English Wikipedia article "United Nations Special Rapporteur" (read 10 December 2026; 14 countries). Mandates in the table and missing from the guide are added: Afghanistan 2021, Burundi 2021, the Russian Federation 2022 and the Syrian Arab Republic 2011. The guide's ongoing entries are corrected where a named source shows otherwise: the Côte d'Ivoire independent expert ended in June 2017 (HRC President's statement PRST 35/1); the Sudan mandate since 2021 is the High Commissioner's designated expert, still reporting in August 2026 (Human Rights Watch). 59 mandates in all.
  - Investigations: the UNOG chronological list, grouped into one span per body from the first to the last year listed (85 bodies). A span runs past the list where a named source says the body went on: the Syria commission of inquiry reported 2011 to 2025, the South Sudan commission to 2024, the Sudan fact-finding mission to 2025, the Iran fact-finding mission was extended in 2026, and the commission on the Occupied Palestinian Territory and Israel is open-ended (Wikipedia). The OHCHR assessment of Xinjiang (31 August 2022, UN Digital Library) is added.
  - Each mandate and investigation carries its source and the wording that dates it. Drawn as a red hatch on the country; hover and the Here card list them.
- **Time deck:** disputes in force with their start years, and the number of countries under UN scrutiny each year with a bar per investigation from its first to its last year.

### D65. Political system by state, and what happened in the same years (Aya: "add the type of political system over time - democracy, authoritarian, etc and what led to their shifts")
- **Categories:** V-Dem's Regimes of the World (closed autocracy, electoral autocracy, electoral democracy, liberal democracy) as Our World in Data publishes them per country and year, 1789 to 2025 (`raw/owid_political_regime.csv`, CC BY 4.0; `analysis/regimes.py` -> `data/regimes.json`). 205 countries; the classification is V-Dem's expert coding.
- **Join:** each OWID country to the CShapes units with its name, with overrides where the spellings differ or one unit is covered by successive OWID countries (German Federal Republic: West Germany to 1990, then Germany; Yugoslavia: Serbia). 186 units joined. 22 OWID countries have no CShapes unit and are not drawn (the German and Italian states before unification, Hong Kong, Vatican, Vanuatu, Seychelles, São Tomé and Príncipe).
- **Layer:** "Political system" colours each state by its category, autocracies in warm tones and democracies in cool ones, from 1886 on the yearly borders. It and Religion colour the same states, so turning one on turns the other off. A ring and a label mark each change of category as the timeline passes it (at most 6 per step). The time deck shows the share of states in each category per year.
- **Shifts and the same years:** 1,168 changes of category. For each, the coups d'état (Q45382), revolutions (Q10931) and civil wars (Q8465) Wikidata records in the same country that began in that year or the two before, matched by ISO code, country name, or a historical state mapped to its V-Dem country (Soviet Union to Russia, Weimar Republic to Germany, `STATE_OF`). 284 changes have one or more; the drawer lists them under the change. They are framed as "same years in this country", because neither source says what caused a change. Changes that came by elections or negotiated transitions (Chile 1990, Spain 1978) have no such event, and the drawer says that none is recorded.
- **Not used:** Powell and Thyne's coup list (the download returned 404) and V-Dem's Episodes of Regime Transformation (not reachable from the workspace).

### D66. How religions spread, and a key for the religion colours (Aya: "more about how the religions spread, and if they coincide with things like colonizations, trade etc."; "a key should appear showing which religion is which color maybe on the left side")
- **Reader:** a new agent command, `python -m connected_histories religions`, reads Wikipedia articles on each religion's spread (Christianity: Spread of Christianity, Christian mission; Islam: Spread of Islam; Buddhism: Silk Road transmission of Buddhism, History of Buddhism; Hinduism: Hinduism in Southeast Asia, Hinduism by country; Judaism: Jewish diaspora; Sikhism: Sikh diaspora) in parts of about 8,000 characters (up to 8 per article) and returns steps: place, year, how (trade, conquest, missionaries, colonial rule, migration, a ruler's conversion) and a quote.
- **Checks, by code:** the quote must be in the article part and name the place; a year must be written in the quote (plain years, centuries, and runs such as "the 9th and 10th centuries"); each "how" stands only when the quote uses one of its words (`KEYWORDS`), the rest are recorded as not in the quote; the place is located through the project gazetteer or Wikidata. A malformed answer loses only its own part (recorded under `part_errors`). Small models write some years as bare `1860s` or `11th`; the reader quotes them so the answer parses, and a decade counts as its first year, a century as its first year. Output `runs/religions.verified.json`, embedded by the build.
- **Colonial context:** whether a step's place was under a European power in its year comes from COLDAT through the CShapes units, worked out in the viewer, not by the agent. COLDAT covers 8 European powers only, so rule by the Ottoman, Mughal, Japanese or United States states does not count.
- **Layer:** with Religion on, every dated step up to the chosen year is a dot in the religion's colour (the last 100 years larger and the latest named); a dark ring marks a step under colonial rule at the time; hover gives the place, year, how and the quote. The religion lane in the time deck has a tick per step.
- **Key:** a panel on the left of the map lists each religion's colour with the number of states where it is the largest that year, and summarises the spread steps up to the year: how many, how many under colonial rule, and how often each means is named. It folds away. With Political system on it lists the four categories and their counts.
- **Trade:** the project has no trade-route data; "trade" means the quoted sentence names trade, and the key says so.
- **Evaluation tab:** section 3 shows each religion's steps by verdict and why steps did not pass.

### D67. Imperial or Soviet rule (Aya: COLDAT leaves out Ottoman, Russian, Japanese and US rule; "can we get data on these from another source to supplement?"; chose its own layer, separate from colonial rule)
- **Filter:** "Imperial or Soviet rule", its own colour per ruler (Ottoman brown, Russian and Soviet purple, Japanese pink, US navy, others grey), drawn as a hatch from 1886. COLDAT's colonial rule and its counts are unchanged.
- **Dependencies (CShapes 2.0 status and owner):** the CShapes R package on CRAN records each unit's status (independent, colony, protectorate, mandate, occupied) and owner; `scripts/fetch_imperial.py` keeps those properties (`raw/cshapes/cshapes_2_gw_status.json`). Every colony, protectorate or mandate whose owner is not one of COLDAT's 8 is drawn over its own unit for the unit's own years: Korea and Taiwan under Japan, the Philippines, Hawaii, Alaska and Puerto Rico under the United States, Bukhara and Khiva under Russia, Namibia under South Africa, Papua New Guinea under Australia, Iceland under Denmark. An occupation counts only where ICOW names the occupier as the country's ruler (Cuba under the United States, 1898 to 1902), so wartime occupations (Germany 1945 to 1949) and the US occupation of Haiti (1915 to 1934) are left out.
- **Rule inside an empire (ICOW Colonial History 1.1, Hensel):** ICOW names each state's colonial ruler and the state it became independent from, with the date. For the 44 country and ruler pairs with the Ottoman Empire, Russia and the Soviet Union, Japan or the United States, the country is drawn in the years its point (taken from its first unit of its own, its shape at independence) lies inside that ruler's own CShapes unit, checked on 1 July of each year from 1886: Syria, Lebanon, Iraq, Jordan and Israel inside the Ottoman Empire to 1920, the Baltic states inside Russia to 1918 and inside the Soviet Union 1940 to 1991, Ukraine and Central Asia to 1991. ICOW gives no start year, so nothing before 1886 is drawn; the country's panel lists ICOW's ruler and the year rule ended. Saudi Arabia and North Yemen get no span: their points fall outside the Ottoman unit.
- **Where it shows:** hover on the map, the Here card, the country's panel (spans and ICOW's earlier rulers), and a time-deck lane counting the territories each year.
- **Soviet rule** is drawn under this name, not as colonial rule, because whether the Soviet republics were colonies is disputed; ICOW codes their 1991 independence as independence from Russia/USSR.

### D16. License: GPL-3.0 (Aya, 2026-12-14)
The project stays free to use. The border maps are GPL-3.0, so a repository that ships the derived border data should be GPL-3.0 too. The CShapes borders (`data/cshapes.json`) are CC BY-NC-SA 4.0: they may be shared with credit, not used commercially, and derived data keeps that license. The repository is GPL-3.0 (`LICENSE`); the README lists every source and its terms. Raw downloads are not committed.

## 2026-12-14

### D68. Plant errors in the sentences the checker passed (Aya, from the Refine review plan)
`python -m connected_histories planted` takes every sentence the current checker passes (the agent's story run and the reviewed story cases), plants one error per type (a checked figure changed, a checked name swapped, an unchecked figure changed) and counts how many come back *supported*. The first run caught 16/16 and 15/15 of the first two types but only 1/6 of the third: a wrong area for the largest state passed.

### D69. Every figure in a sentence must be confirmed (agent, from the planted errors)
A supported sentence that states a figure no check reads is now *uncertain*, naming the figure. Years and decades are context, not figures. The area of a state a largest-state sentence names is confirmed against the map (within 5%). After the change all planted errors are caught, and CI gates on it.

### D70. A sentence about the end of rule cannot be a colonial_count claim (agent, from rechecking the story run)
The writer tagged four "from 1946 to 1950 … rule ended" sentences as colonial_count (rule in force in one year), so the check tested a claim the sentences did not make and called them *contradicted*. Their figures were right when tested as independence_count. Such sentences are now *uncertain*, with the kind they need. The README no longer says the model miscounted colonies. New cases t37 to t40 cover both rules and wait for review.

### D71. An agent scorecard next to the checker's eval (Aya, from the Refine review plan)
`python -m connected_histories scorecard` reads the verdicts saved with each run and reports, per task and model, how many claims were supported, wrong or uncertain, and why the rest fell short (failure modes read from the checker's reasons: wrong claim kind, malformed value, quote not found in the source, and so on). The README table is generated from it, so the agent's numbers cannot drift from the runs. Site runs count only where the model is on record in `runs/run_log.jsonl`.

### D72. The writer's prompt fits the model's context window (agent, from the failed ideas chapter)
An earlier ideas chapter came back empty: its prompt was longer than the local model's context window. The ideas chapter is gone (D63), but the colonial chapter's prompt (about 5,300 tokens, plus room for the answer) is past an 8K window too. The story writer now estimates the prompt's size against `CH_CONTEXT_TOKENS` (8192 for local models, no limit otherwise) and, when it does not fit, sends every other item of the longest fact list until it does. Every sentence is still checked against the full data; the run records what was left out under the chapter's `notes`. `narrate --recheck` drops chapters the story no longer has.

### D73. A second judge from another model family, and both must agree (Aya: gpt-oss-20b on Hugging Face)
With `--second-judge` (on `eval --live` and `narrate`), context sentences go to a panel: the local judge and gpt-oss-20b on Hugging Face (`CH_JUDGE2_PROVIDER`, `CH_JUDGE2_MODEL`). A verdict stands only when both reach it and both quotes are found in the cited source; a disagreement is *uncertain*, naming both verdicts. Every pair is kept, and the live eval reports agreement, Cohen's kappa, and the false-pass and false-alarm rates of each judge alone and of the panel. Free on the Hugging Face tier; responses are cached, so a rerun costs nothing.

## Open

- Extend the relation cases to about 50, including more multi-place claims.
- Intangible heritage countries come from Wikidata and do not always match the submitting states (see `DATA_NOTES.md`, couscous).
