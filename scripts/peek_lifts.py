import json

with open("data/raw/lifts.geojson") as f:
    data = json.load(f)

features = data["features"]

avoriaz_lifts = []

for lift in features:
    for area in lift["properties"]["skiAreas"]:
        if area["properties"]["name"] == "Avoriaz":
            avoriaz_lifts.append(lift)
            break

print("avoriaz lifts:", len(avoriaz_lifts))

for lift in avoriaz_lifts:
    p = lift["properties"]
    print(p["liftType"], "|", p["name"], "|", p["status"])