"""Creates the starter docs/data/library.json. Only needed once; edit the library on the website afterwards."""
import json, pathlib
def e(name, *aliases, **k): return {"name": name, **k, "aliases": list(aliases)}
CPUS = {
 "Core i3": "1215U 1305U 1315U 10100", "Core i5": "1135G7 1235U 1334U 1335U 13420H 13450HX 12450H 12450HX",
 "Core i7": "1255U 1355U 13620H 13650HX 14650HX 14700HX", "Core i9": "13980HX 14900HX",
 "Core 3": "100U 304 N355", "Core 5": "120U 210H 315 320", "Core 7": "150U 240H 350",
 "Core Ultra 5": "125H 125U 225H 225U 226V 228V 235U 236V", "Core Ultra 7": "155H 155U 238V 251HX 255H 255HX 255U 256V 258V 355 356H",
 "Core Ultra 9": "185H 275HX 285H 288V 290HX 386H 388H", "Celeron": "N4020 N4500", "Intel Pentium": "6500Y", "Intel N": "N95 N97 N100 N150 N200",
 "Ryzen 3": "30 3200U 3250C 3250U 5400U 7320U 7330U", "Ryzen 5": "40 130 150 230 3450U 3501 7430U 7520U 7530U 7535HS 8645HS",
 "Ryzen 7": "155 170 250 260 5825U 7730U 7735HS 8840HS 8845HS", "Ryzen 9": "8945HS 9955HX",
 "Ryzen AI 5": "330 340", "Ryzen AI 7": "350 445 450 455", "Ryzen AI 9": "465 HX370", "AMD Ryzen AI MAX": "388",
 "Snapdragon X": "X126100 X126101", "Snapdragon X Plus": "X1P39100 X1P42100 X1P64100", "Snapdragon X Elite": "X1E78100 X1E80100", "Snapdragon X2 Elite": "X2E94100",
 "Apple Silicon": "A18PRO M1 M2 M3 M4 M4PRO M4MAX M5 M5PRO M5MAX M6", "NVIDIA Grace": "N1X",
}
cpu = [e(c, family=f) for f, cs in CPUS.items() for c in cs.split()]
cpu += [e("KOMPANIO520", "MT8186", "Kompanio 520", "MediaTek 520", family="MediaTek"),
        e("KOMPANIO540", "Kompanio 540", "Kompiano 540", "Kompiano540", family="MediaTek")]
fields = {
 "brand": [e("Acer"), e("Apple", "MacBook"), e("ASUS"), e("Dell", "Alienware"), e("Gigabyte", "Aorus"), e("Honor"), e("HP", "Hewlett Packard", "OmniBook", "Victus"), e("Huawei"),
           e("Lenovo", "ThinkPad", "IdeaPad"), e("LG"), e("Mecer"), e("Microsoft", "Surface", "Surface Pro", "Surface Laptop"), e("MSI"), e("Orion"), e("Packard Bell"), e("Proline"), e("Razer"), e("Samsung"), e("Connex"), e("RCT")],
 "cpu": cpu,
 "gpu": [e(f"RTX {n}") for n in "2050 3050 4050 4060 4070 4080 4090 5050 5060 5070 5080 5090".split()] + [e("RTX 5070 Ti"),
         e("Intel Arc", "Arc Graphics", "Arc 130V", "Arc 140V", "Intel Arc Graphics", "Intel Arc 130V", "Intel Arc 140V", "Intel Arc 140T"),
         e("Intel Iris Xe", "Iris Xe", "Iris Xe Graphics"), e("Intel UHD", "UHD Graphics", "Intel UHD Graphics", "UHD"),
         e("Intel Graphics", "Integrated Intel Graphics", "Intel Integrated Graphics", "Intel HD Graphics"),
         e("Radeon Graphics", "AMD Radeon", "AMD Radeon Graphics", "Radeon", "Radeon 610M", "Radeon 660M", "Radeon 680M", "Radeon 760M", "Radeon 780M", "Radeon 840M", "Radeon 860M", "Radeon 880M", "Radeon 890M", "Radeon Vega", "Vega 8"),
         e("Qualcomm Adreno", "Adreno", "Adreno GPU", "Adreno X1 45", "Adreno X1 85"),
         e("Apple GPU", "5 Core GPU", "8 Core GPU", "10 Core GPU", "16 Core GPU", "20 Core GPU", "32 Core GPU", "40 Core GPU"),
         e("NVIDIA Graphics", "NVIDIA RTX Spark")],
 "screen_type": [e("Liquid Retina Display", "Liquid Retina", "Liquid Retina XDR", "Super Retina"), e("OLED", "AMOLED", "Lumina OLED"), e("Mini LED", "MiniLED"), e("PixelSense Flow Display", "PixelSense", "PixelSense Flow"),
                 e("IPS", "In Plane Switching", "IPS level", "WVA"), e("TN", "Twisted Nematic"), e("QHD", "WQXGA", "2.5K", "2.8K", "3K", "WQHD", "2560x1600", "2560 x 1600", "2880 x 1800"), e("WUXGA", "1920x1200", "1920 x 1200", "FHD+", "Full HD+"),
                 e("FHD", "Full HD", "1920x1080", "1920 x 1080", "1080p"), e("HD", "HD+", "1366x768", "1366 x 768", "1600 x 900"), e("LCD"), e("LED", "LED backlit")],
 "os": [e("Windows 11 Home", "Win 11 Home", "Win11 Home", "W11H", "W11 Home", "Windows 11 Home Single Language", "Windows 11 Home SL", "Windows 11 Home 64"),
        e("Windows 11 Pro", "Win 11 Pro", "Win11 Pro", "W11P", "W11 Pro", "Windows 11 Professional"), e("Windows 11", "Win 11", "Win11"),
        e("macOS", "mac OS", "OS X"), e("Chrome OS", "ChromeOS", "Google Chrome OS", "Chromebook"), e("No OS", "FreeDOS", "DOS", "Linux", "Ubuntu")],
 "touch": [e("Yes", "touch", "touchscreen", "touch screen", "multi touch", "2 in 1", "x360", "Flip")],
 "bundle": [e("Backpack", "Back pack"), e("Bag", "Carry bag", "Carry case", "Laptop bag"), e("Sleeve"), e("Mouse", "Wireless mouse"), e("Headset", "Headphones"), e("Stylus", "Pen", "Active pen", "Stylus pen"), e("Type Cover", "Keyboard cover")],
 "model": [e("Vivobook"), e("Zenbook"), e("OmniBook"), e("IdeaPad"), e("MacBook", "MB"), e("ASUS"), e("Lenovo"), e("Huawei"), e("ThinkPad"), e("ExpertBook"), e("Chromebook")],
}
labels = {
 "brand": ["brand", "manufacturer", "make"],
 "cpu": ["processor model number", "processor model", "cpu model", "processor number", "processor", "processor type", "processor name", "processor family", "cpu", "cpu type", "chip", "chipset"],
 "ram": ["ram capacity", "ram size", "ram", "memory", "memory size", "memory capacity", "system memory", "installed ram", "installed memory", "unified memory", "memory ram"],
 "storage": ["ssd capacity", "hdd capacity", "storage capacity", "storage", "storage size", "ssd", "hdd", "hard drive", "hard drive capacity", "internal storage", "hard drive size", "emmc capacity", "internal memory"],
 "screen_size": ["screen size", "display size", "screen size inches", "screen size in", "diagonal", "screen", "display"],
 "screen_type": ["display technology", "panel type", "screen type", "display type", "panel", "screen technology", "display", "screen", "screen resolution", "display resolution", "resolution"],
 "touch": ["touch screen", "touchscreen", "touch", "touch display"],
 "gpu": ["graphics card", "graphics", "graphics processor", "gpu", "graphics card model", "video card", "graphics model", "graphics chipset", "integrated graphics", "discrete graphics", "graphics memory type"],
 "npu": ["npu", "npu tops", "npu performance", "ai performance", "tops", "neural processor", "neural processing unit"],
 "os": ["operating system", "os", "operating system version", "os version", "software", "platform"],
 "bundle": ["bundle", "bundle includes", "free gift", "bonus item"],
}
lib = {"fields": fields, "labels": labels,
 "gpu_by_cpu": {"Apple Silicon": "Apple GPU", "Snapdragon": "Qualcomm Adreno", "Ryzen": "Radeon Graphics", "Athlon": "Radeon Graphics", "Core": "Intel Graphics", "Celeron": "Intel UHD", "Intel N": "Intel UHD", "Pentium": "Intel UHD"},
 "not_laptops": ["desktop", "all in one", "aio", "mini pc", "gaming pc", "tower", "imac", "mac mini", "monitor", "printer", "ipad", "galaxy tab", "laptop bag only", "docking station", "charger", "laptop stand", "keyboard"]}
p = pathlib.Path(__file__).parents[1] / "docs/data/library.json"
p.write_text(json.dumps(lib, indent=1, ensure_ascii=False))
