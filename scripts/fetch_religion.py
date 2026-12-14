"""World Religion Project, national data (Maoz and Henderson 2013, Correlates of War): the share of each religion in every
state, every five years from 1945 to 2010. -> raw/wrp/WRP_national.csv"""
import pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = "https://correlatesofwar.org/wp-content/uploads/WRP_national.csv"

if __name__ == "__main__":
    out = ROOT / "raw" / "wrp"; out.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "connected-histories/0.1"}), timeout=120).read()
    (out / "WRP_national.csv").write_bytes(data)
    print(len(data), "bytes")
