"""Which packs hold the most songs by artists of a kind of music? The catalogue lists packs by name only, and rap, R&B,
country and Latin songs sit scattered in mixed packs. Asks stepmaniaonline.net's public artist search once per artist
(one request a second), keeps dance-single songs, and counts distinct songs per pack. -> data/catalog/artist_packs.json
  python research/scratch/artist_packs.py"""
import re, json, html, time, subprocess, urllib.parse, collections

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
KINDS = {
 "rap": """Kendrick Lamar|Drake|Kanye West|Jay-Z|Eminem|J. Cole|Nicki Minaj|Cardi B|Travis Scott|Lil Wayne|50 Cent|OutKast|Missy Elliott|Snoop Dogg|Dr. Dre|2Pac|Notorious|Nas|Wu-Tang|Tyler, The Creator|Megan Thee Stallion|Doja Cat|Post Malone|Migos|Future|A$AP Rocky|Childish Gambino|Chance the Rapper|Lil Nas X|Ludacris|T.I.|Busta Rhymes|Run-DMC|Beastie Boys|Public Enemy|A Tribe Called Quest|MF DOOM|Mac Miller|Logic|Lil Uzi Vert|Juice WRLD|XXXTENTACION|21 Savage|Flo Rida|Pitbull|Macklemore|Run The Jewels|Denzel Curry|Vince Staples|Death Grips|Black Eyed Peas|Lil Jon|Nelly|DMX|Ice Cube|N.W.A|Cypress Hill|Salt-N-Pepa|LL Cool J|MC Hammer|Will Smith|Sir Mix-A-Lot|Soulja Boy|Wiz Khalifa|Kid Cudi|Lupe Fiasco|B.o.B|Tyga|Big Sean|Rae Sremmurd|Lizzo|Jack Harlow|Playboi Carti|Lil Pump|Timbaland|Fort Minor|Gorillaz|Jurassic 5|De La Soul|House of Pain|Coolio|Fugees|Lauryn Hill|Kris Kross|Vanilla Ice|Young Thug|Gucci Mane|Chief Keef|Lil Baby|DaBaby|Roddy Ricch|Kodak Black|Tech N9ne|Twista|Xzibit|Method Man|Mos Def|Common|The Roots|Akon|T-Pain|Sean Paul|M.I.A.|Iggy Azalea""",
 "rnb": """Beyonce|Rihanna|Usher|The Weeknd|Frank Ocean|SZA|Alicia Keys|TLC|Destiny's Child|Ne-Yo|Chris Brown|Bruno Mars|Michael Jackson|Janet Jackson|Stevie Wonder|Prince|Earth, Wind & Fire|Marvin Gaye|Aretha Franklin|Anderson .Paak|Mary J. Blige|Aaliyah|Ciara|Jason Derulo|Mariah Carey|Whitney Houston|James Brown|Bee Gees|Daft Punk""",
 "country": """Johnny Cash|Dolly Parton|Shania Twain|Garth Brooks|Luke Combs|Kacey Musgraves|Morgan Wallen|Carrie Underwood|Bob Dylan|Mumford|Lumineers|Taylor Swift|Tim McGraw|Brad Paisley|Keith Urban|Zac Brown|Dixie Chicks|Willie Nelson|John Denver|Simon & Garfunkel|Fleet Foxes|Bon Iver|Rednex|Billy Ray Cyrus|Lil Nas X""",
 "latin": """Bad Bunny|Daddy Yankee|Shakira|J Balvin|Rosalia|Karol G|Marc Anthony|Enrique Iglesias|Ricky Martin|Don Omar|Luis Fonsi|Selena|Santana|Gloria Estefan|Celia Cruz|Manu Chao|Juanes|Maluma|Ozuna|Wisin""",
}

def search(artist):
    url = "https://stepmaniaonline.net/search/artist/" + urllib.parse.quote(artist, safe="")
    page = subprocess.run(["curl", "-sL", "-m", "60", "-A", UA, url], capture_output=True, text=True).stdout
    rows = []
    for tr in page.split("<tr")[1:]:
        m = re.search(r'href="/song/(\d+)">([^<]*)</a></td>\s*<td[^>]*>([^<]*)</td>\s*<td[^>]*><a href="/pack/(\d+)">([^<]*)', tr)
        if m and "dance-single" in tr:
            rows.append((html.unescape(m.group(2)).strip(), html.unescape(m.group(3)).strip(), int(m.group(4)), html.unescape(m.group(5)).strip()))
    return rows

if __name__ == "__main__":
    out = {}
    for kind, names in KINDS.items():
        for a in names.split("|"):
            rows = search(a); time.sleep(1.0)
            rows = [r for r in rows if re.sub(r"\W", "", a.lower()) in re.sub(r"\W", "", r[1].lower())]      # the artist field really names them
            out.setdefault(kind, {})[a] = rows
            print(f"{kind:8s} {a:22s} {len(rows):4d} rows, {len({(r[0].lower(), r[2]) for r in rows})} songs in {len({r[2] for r in rows})} packs", flush=True)
    json.dump(out, open("data/catalog/artist_packs.json", "w"))
