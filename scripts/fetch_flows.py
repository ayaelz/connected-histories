"""Download the inputs for analysis/flows.py.

  raw/coldat/        COLDAT, Colonial Dates Dataset (Becker 2019), Harvard Dataverse doi:10.7910/DVN/T9SDEW, CC0
  raw/slavevoyages/  Trans-Atlantic Slave Trade Database export tastdb-exp-2019.csv, SlaveVoyages; codebook from the
                     UNC Dataverse record doi:10.15139/S3/12193 (cite the source in any use)
  raw/undesa/        International Migrant Stock 2024, destination and origin, UN DESA Population Division, CC BY 3.0 IGO

The SlaveVoyages file is fetched rather than stored in the repository, because its reuse terms ask for citation and
are not an open license. Run: python scripts/fetch_flows.py
"""
import pathlib
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
H = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
FILES = {
    "coldat/COLDAT_dyads.tab": "https://dataverse.harvard.edu/api/access/datafile/7416947",
    "coldat/COLDAT_colonies.tab": "https://dataverse.harvard.edu/api/access/datafile/7416946",
    "coldat/read_me.txt": "https://dataverse.harvard.edu/api/access/datafile/7416948",
    "slavevoyages/tastdb-exp-2019.csv": "https://www.slavevoyages.org/documents/download/tastdb-exp-2019.csv",
    "slavevoyages/Voyages_Codebook_SPSS_2022.pdf": "https://dataverse.unc.edu/api/access/datafile/7529916",
    "undesa/undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx":
        "https://www.un.org/development/desa/pd/sites/www.un.org.development.desa.pd/files/undesa_pd_2024_ims_stock_by_sex_destination_and_origin.xlsx",
}
for rel, url in FILES.items():
    out = ROOT / "raw" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(url, headers=H, timeout=180)
    r.raise_for_status()
    out.write_bytes(r.content)
    print(rel, len(r.content), "bytes")
