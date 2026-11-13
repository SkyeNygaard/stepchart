"""Download the StepMania Online pack catalogue (names, sizes, song counts) to data/catalog/packs.json."""
import html, json, re, subprocess, time, urllib.parse

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
rows, start = [], 0
while True:
    q = urllib.parse.urlencode({"draw": 1, "start": start, "length": 200, "style_filters": "dance-single",
                                "order[0][column]": 1, "order[0][dir]": "asc"})
    out = subprocess.run(["curl", "-s", "-m", "60", "-A", UA, f"https://stepmaniaonline.net/api/packs/datatables?{q}"],
                         capture_output=True, text=True).stdout
    data = json.loads(out)["data"]
    if not data:
        break
    for r in data:
        rows.append({
            "id": int(re.search(r"/pack/(\d+)", r[1]).group(1)),
            "name": html.unescape(re.sub(r"<[^>]+>", "", r[1])),
            "bytes": int(re.search(r'data-sort="(\d+)"', r[2]).group(1)),
            "songs": int(re.sub(r"<[^>]+>", "", r[3]) or 0),
            "types": re.findall(r'alt="(\w+)"', r[4]),
            "date": re.sub(r"<[^>]+>", "", r[5]),
        })
    start += 200
    print(start, len(rows), flush=True)
    time.sleep(0.5)
json.dump(rows, open("data/catalog/packs.json", "w"), indent=0)
