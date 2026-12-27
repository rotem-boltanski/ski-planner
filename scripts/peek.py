import json

with open("data/raw/ski_areas.geojson") as f:
    data = json.load(f)

features = data["features"]

for feature in features:
    props = feature["properties"]

    if props["name"] is None:
        continue

    name = props["name"].lower()

    if "avoriaz" in name or "portes du soleil" in name or "bansko" in name:
        print("==", props["name"])
        for place in props["places"]:
            loc = place["localized"]["en"]
            print("   place:", loc.get("locality"), "|", loc.get("country"))
        print("   lifts by type:", props["statistics"]["lifts"]["byType"])