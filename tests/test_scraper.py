"""Run with:  python -m pytest"""
import asyncio, importlib, json, os, pathlib, sys
import pytest
sys.path[:0] = [str(pathlib.Path(__file__).parents[1]), str(pathlib.Path(__file__).parent)]
import shops

C = ["Brand", "Model", "CPU", "CPU Family", "RAM", "Storage", "Screen Size", "Screen Type", "Touch Screen", "Graphics", "NPU (Tops)", "OS", "Bundle", "RRP", "Promo"]
N = None
EXPECT = {
 "Shop A": [
  ["Apple", "Apple MacBook Air 13 M5 10 Core CPU 8 Core GPU 16GB", "M5", "Apple Silicon", "16GB", "512GB", '13"', "Liquid Retina Display", N, "Apple GPU", N, "macOS", N, 24999, 23999],
  ["ASUS", "ASUS Vivobook X1504", "120U", "Core 5", "16GB", "512GB", '15.6"', "FHD", N, "Intel Graphics", N, "Windows 11 Home", N, 19999, 12999],
  ["Dell", "Dell Pro 15 Essential", "1355U", "Core i7", "16GB", "512GB", '15"', "IPS", N, "Intel UHD", N, "Windows 11 Home", N, 21999, N],
  ["HP", "HP OmniBook X Flip 16", "350", "Ryzen AI 7", "16GB", "1TB", '16"', "OLED", "Yes", "Radeon Graphics", 50, "Windows 11 Home", N, 32999, N]],
 "Shop B": [
  ["Acer", "Acer Nitro V 15", "9777HX", "Ryzen 7", "16GB", "512GB", '15.6"', "IPS", N, "RTX 5050", N, "Windows 11 Home", N, 21999, 18999],
  ["Lenovo", "Lenovo V15 G4", "N4500", "Celeron", "8GB", "256GB", '15.6"', "TN", N, "Intel UHD", N, "No OS", N, 9999, N],
  ["Lenovo", "Lenovo Yoga Slim 7x", "X1E78100", "Snapdragon X Elite", "32GB", "1TB", '14.5"', "OLED", "Yes", "Qualcomm Adreno", 45, "Windows 11 Home", N, 27999, N],
  ["MSI", "MSI Katana 15", "13620H", "Core i7", "16GB", "1TB", '15.6"', "IPS", N, "RTX 4060", N, "Windows 11 Home", N, 29999, 24999]],
 "Shop C": [
  ["Huawei", "Huawei MateBook D16 2024", "12450H", "Core i5", "16GB", "512GB", '16"', "IPS", N, "Intel UHD", N, "Windows 11 Home", N, 13999, N],
  ["Lenovo", "Lenovo LOQ 15IRX9", "13450HX", "Core i5", "24GB", "512GB", '15.6"', "IPS", "No", "RTX 5050", N, "Windows 11 Home", "Mouse", 26999, 22999],
  ["Microsoft", "Microsoft Surface Pro 11 for Business", "268V", "Core Ultra 7", "32GB", "1TB", '13"', "PixelSense Flow Display", "Yes", "Intel Arc", N, "Windows 11 Pro", N, 34999, N]],
 "Shop D": [
  ["ASUS", "ASUS TUF Gaming A16", "260", "Ryzen 7", "16GB", "1TB", '16"', "IPS", N, "RTX 5060", 16, "Windows 11 Home", N, 25999, N],
  ["Dell", "Dell Latitude 7450", "165H", "Core Ultra 7", "32GB", "512GB", '14"', "IPS", "No", "Intel Graphics", N, "Windows 11 Pro", N, 38999, N],
  ["HP", "HP 15", "3500U", "Ryzen 5", "12GB", "2TB", '15.6"', "IPS", N, "Radeon Graphics", N, "Windows 11 Home", "Backpack", 12999, 11499]],
}


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    os.environ["LPS_DATA"] = str(d)
    from scraper import run
    importlib.reload(run)
    base = f"http://127.0.0.1:{shops.start().server_port}"
    links = [("a", "Shop A", "/a/laptops"), ("b", "Shop B", "/b/list"), ("c", "Shop C", "/c/shop/"), ("d", "Shop D", "/d/specials"),
             ("one", "Single", "/c/product/lenovo-loq/"), ("x", "Blocked", "/blocked/laptops"), ("r", "Robots", "/private/laptops")]
    (d / "retailers.json").write_text(json.dumps({"links": [{"id": i, "name": n, "url": base + u, "enabled": True} for i, n, u in links], "settings": {"delay_seconds": 0}}))
    (d / "library.json").write_text((pathlib.Path(__file__).parents[1] / "docs/data/library.json").read_text(encoding="utf-8"), encoding="utf-8")
    asyncio.run(run.scrape(log=print))
    return run, d, json.loads((d / "results.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("shop", EXPECT)
def test_shop(result, shop):
    got = [[r[c] for c in C] for r in result[2]["rows"] if r["Retailer"] == shop]
    assert got == EXPECT[shop]


def test_status(result):
    s = result[2]["status"]
    assert s["a"]["found"] == 5 and s["a"]["skipped"] == 1 and s["a"]["state"] == "ok"
    assert s["x"]["state"] == "blocked" and s["r"]["state"] == "error" and "robots" in s["r"]["message"]
    assert [r["Model"] for r in result[2]["rows"] if r["Retailer"] == "Single"] == ["Lenovo LOQ 15IRX9"]


def test_new_cpu_is_offered_for_review_then_renamed(result):
    run, d, res = result
    assert any(r["field"] == "cpu" and "9777HX" in r["raw"] for r in res["review"])
    lib = json.loads((d / "library.json").read_text(encoding="utf-8"))
    lib["fields"]["cpu"].append({"name": "R7-9777HX", "family": "Ryzen 7", "aliases": ["Ryzen 7 9777HX"]})
    next(e for e in lib["fields"]["gpu"] if e["name"] == "RTX 4060").update(name="GeForce 4060", aliases=["RTX 4060"])
    (d / "library.json").write_text(json.dumps(lib), encoding="utf-8")
    run.reapply()
    rows = json.loads((d / "results.json").read_text(encoding="utf-8"))["rows"]
    assert next(r for r in rows if "Nitro" in r["Model"])["CPU"] == "R7-9777HX"
    assert next(r for r in rows if "Katana" in r["Model"])["Graphics"] == "GeForce 4060"


def test_quick_mode_keeps_specs(result):
    run, d, _ = result
    asyncio.run(run.scrape(["a"], quick=True, log=print))
    r = next(r for r in json.loads((d / "results.json").read_text(encoding="utf-8"))["rows"] if r["Model"] == "ASUS Vivobook X1504")
    assert (r["RRP"], r["Promo"], r["Screen Size"]) == (19999, 12999, '15.6"')
