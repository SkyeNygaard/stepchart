"""Which StepMania Online packs we train on, grouped by where the charts come from.
ddr_ac = official arcade DDR, ddr_cs = official home-console DDR, itg = official In The Groove,
community = fan-made packs with a good reputation."""
PACKS = {
    "ddr_ac": [796, 9764, 6335, 901, 9777, 1112, 1185, 9609, 9604, 5208, 9319, 9611, 9778],
    "ddr_cs": [841, 1148, 1147, 8998, 8944, 8945, 8946, 9758, 9756, 9768],
    "itg": [2088, 2079, 2080, 2086, 2085],
    "community": [1855, 1856, 6807, 1857, 1718, 1719, 4020, 4021, 5113,   # Fraxtil / Tsunamix
                  1483, 1484, 1485, 1486, 1487, 1488,                      # Easy As Pie
                  4517, 2714, 2715, 2716, 2717, 2718, 2719, 2720, 7481,    # Mute Sims
                  631, 632, 630, 628, 627,                                 # Cirque du ...
                  2811, 2810, 9983,                                        # Notice Me Benpai
                  5631, 5209],                                             # ITL Online 2024, 2025
}
# Added 2026-11-13: packs built on pop music (the songs this project's author likes to play).
POP = {
    # official console / European arcade releases with licensed pop
    "ddr_cs": [1199, 1200, 1201, 1203, 1202, 9739, 1210, 1131, 1132, 1144, 9772, 9776, 9766, 819, 9752, 1146, 1130, 1120, 9775],
    # fan-made pop packs, plus the Dance Praise games (official charts, pop/rock)
    "community": [214, 216, 218, 220, 5550, 5551, 5553, 5554,            # Andrei's Pop-Packs
                  435, 5767, 5768, 8173, 4073,                            # Billboard, Pop Hits Collection, Ultimate Hits Revolution
                  9577, 2550, 2549, 3029, 4558, 9573, 9572, 1882, 396,    # Mainstream, Pop Candy, Hits of 2010, 80s hits
                  10277, 9554, 1205, 1204, 9842, 6347, 7833, 7834, 8133, 6862,   # K-pop/J-pop, Dancing Stage HyperMix, misc pop
                  1182, 1175, 1178, 1181, 1176, 1177],                    # Dance Praise
}
for _style, _ids in POP.items():
    PACKS[_style] = PACKS[_style] + _ids
POP_PACKS = {pid for ids in POP.values() for pid in ids}
# Models that are told the pack know packs by position in ORDER. The first 119 positions (everything above, sorted) are
# what timing model v3 was trained with; anything added later is appended, never inserted, so old models stay valid.
ORDER = sorted(pid for ids in PACKS.values() for pid in ids)

# Added 2026-11-13 (second batch): fan-made "DDR mixes" - DDR-style charts in five difficulties, much of it on J-pop and
# pop. Quality varies, so these get their training weight from the automatic checks in quality.py, not from reputation.
FANMIX = [10169, 806, 6344, 815, 10160, 6369, 10768, 10090, 6234, 810, 6224, 10147, 844, 845, 6229, 6228, 6223, 10077,
          6352, 6357, 6356, 10145, 6350, 6222, 6221, 1186, 10164, 10163, 6329, 1116, 1115, 829, 830]
PACKS["community"] = PACKS["community"] + FANMIX
ORDER = ORDER + FANMIX
STYLE_OF = {pid: style for style, ids in PACKS.items() for pid in ids}
