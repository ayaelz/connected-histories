"""Inputs for the "Imperial or Soviet rule" layer.

1. raw/icow/coldata110.csv: ICOW Colonial History Data Set 1.1 (Paul R. Hensel), https://www.paulhensel.org/icowcol.html.
   One row per state in the COW interstate system 1816 to 2018: its colonial ruler (ColRuler), the state it became
   independent from (IndFrom) and the date (IndDate). Free to use with citation.
2. raw/cshapes/cshapes_2_gw_status.json: the status (independent, colony, protectorate, mandate, occupied) and owner of
   every CShapes 2.0 unit, from the CShapes R package on CRAN (inst/extdata/cshapes_2_gw.topojson). The units are the
   same 710 as in raw/cshapes/CShapes-2.0.geojson; only their properties are kept. CC BY-NC-SA 4.0.
"""
import io, json, lzma, pathlib, tarfile, urllib.request, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "connected-histories/0.1 (portfolio project)"}
ICOW = "https://www.paulhensel.org/Data/colhist.zip"
CRAN = "https://cran.r-project.org/src/contrib/cshapes_2.0.tar.gz"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()


def main():
    out = ROOT / "raw" / "icow"
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(get(ICOW))) as z:
        for n in z.namelist():
            if n.endswith(("coldata110.csv", "colcode.pdf")):
                (out / pathlib.Path(n).name).write_bytes(z.read(n))
    with tarfile.open(fileobj=io.BytesIO(get(CRAN)), mode="r:gz") as t:
        raw = lzma.decompress(t.extractfile("cshapes/inst/extdata/cshapes_2_gw.topojson.xz").read())
    topo = json.loads(raw)
    props = [g["properties"] for g in next(iter(topo["objects"].values()))["geometries"]]
    (ROOT / "raw" / "cshapes" / "cshapes_2_gw_status.json").write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
    print(len(props), "CShapes units with status and owner;", "ICOW files in", out)


if __name__ == "__main__":
    main()
