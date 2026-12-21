"""One-off: download AUTO.RIA dictionaries into docs/catalog.json so the setup page needs no API calls."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from run import ria, ROOT

LISTS = {
    "marka_id": "/auto/categories/1/marks",
    "body_id": "/auto/categories/1/bodystyles",
    "type": "/auto/type",
    "gearbox": "/auto/categories/1/gearboxes",
    "drive_id": "/auto/categories/1/driverTypes",
    "color_id": "/auto/colors",
    "state": "/auto/states",
    "brandOrigin": "/auto/countries",
}
path = os.path.join(ROOT, "docs", "catalog.json")
try:
    with open(path, encoding="utf-8") as f:
        cat = json.load(f)
except FileNotFoundError:
    cat = {"lists": {}, "models": {}}
for key, url in LISTS.items():
    if cat["lists"].get(key):
        continue
    try:
        cat["lists"][key] = [{"value": str(x.get("value", x.get("id"))), "name": x.get("name")} for x in ria(url, {})]
        print("ok", key, len(cat["lists"][key]))
    except RuntimeError as e:
        print("fail", key, e)
        break
with open(path, "w", encoding="utf-8") as f:
    json.dump(cat, f, ensure_ascii=False, separators=(",", ":"))
