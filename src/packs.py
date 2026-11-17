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
# Added 2026-11-16 at Skye's request ("I'm passing in full songs with their down times, whereas the training data is these
# clipped 2 minute songs"): stamina packs - full-length songs (typically 4-5 min) charted to the end, one hardest chart a
# song. Not in ORDER: models know them as pack 0, "not specified" (the trained timing models' pack tables stay as they are).
STAMINA = [9177, 8801, 6496, 5640]          # East Coast Stamina 14 / 13 - Lower, Girls Coast Stamina 1, Stamina RPG 1
PACKS["community"] = PACKS["community"] + STAMINA
# Added 2026-11-16 (evening) at Skye's request ("I want to get broad coverage of training data. Kpop packs are also relevant.
# Want to have more variation than just edm"): fan packs picked by the kind of music, plus three official console releases.
# Nobody vouches for the fan packs: quality.py grades each from the data (auto_weight). Not in ORDER (pack 0, "not specified").
VARIETY = {"hiphop": [4999, 7679, 2748, 2091, 9145, 10371, 7919, 10245, 10607],
           "kpop": [8130, 9251, 7051, 7053, 7054, 7055, 7056, 7057, 7058, 7059, 7060, 5597, 5556, 5557, 777, 10254, 8936, 10581, 4514, 2703, 8952, 5251],
           "rock": [8828, 6859, 7999, 6860, 3211, 3030, 4559, 8287, 2442, 1833, 2610, 2694, 3614, 8110],
           "other": [940, 941, 8312, 3217, 523, 6800, 6802, 3896, 6926, 3174, 504, 2490, 6165, 6267, 938, 418, 7309, 76, 637, 6270, 7061, 1708, 1710, 5552, 8829, 6358, 1253, 3452, 3037, 7877, 4555, 3720, 8115, 4418, 3454, 9962, 3719, 3721, 3455, 9120, 8373, 8900, 417, 8616, 8600, 8639, 8498, 6839, 5213, 6989, 6990, 6991, 6992, 1960, 5549, 1169, 1163, 376, 6533, 3613, 1711, 9819, 1384, 1047, 1048, 1049, 1050, 6185, 7215, 5360]}      # (mixed packs: rap songs are found by artist, research/scratch/kinds.py)
VARIETY_PACKS = {pid for ids in VARIETY.values() for pid in ids}
PACKS["community"] = PACKS["community"] + sorted(VARIETY_PACKS)
PACKS["ddr_cs"] = PACKS["ddr_cs"] + [9751, 9765, 9757]     # Disney Channel Edition (PS2), Winx Club (Wii), Hottest Party 3 (Wii)
STYLE_OF = {pid: style for style, ids in PACKS.items() for pid in ids}
