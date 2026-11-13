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
STYLE_OF = {pid: style for style, ids in PACKS.items() for pid in ids}
