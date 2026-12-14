"""Download UNESCO's own World Heritage files, as published by the World Heritage Centre.

  raw/unesco_whc_list.xlsx        the World Heritage List, one row per property  (https://whc.unesco.org/en/list/xls/)
  raw/unesco_states_parties.xlsx  the States Parties, with region and accession date (https://whc.unesco.org/en/statesparties/?action=xls)

Run: python scripts/fetch_unesco.py
"""
import datetime, json, pathlib
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = {
    "unesco_whc_list.xlsx": "https://whc.unesco.org/en/list/xls/",
    "unesco_states_parties.xlsx": "https://whc.unesco.org/en/statesparties/?action=xls",
}
log = {}
for name, url in FILES.items():
    r = requests.get(url, headers={"User-Agent": "connected-histories/0.1"}, timeout=120)
    r.raise_for_status()
    assert "spreadsheetml" in r.headers.get("content-type", ""), f"{url} did not return a spreadsheet"
    (ROOT / "raw" / name).write_bytes(r.content)
    log[name] = {"url": url, "retrieved": datetime.date.today().isoformat(), "bytes": len(r.content)}
    print(name, len(r.content), "bytes")
(ROOT / "raw" / "unesco_sources.json").write_text(json.dumps(log, indent=1))
