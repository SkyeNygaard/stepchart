"""Release and level codes the networks are told: which game release or fan pack a chart's style comes from, and its
level number.

(Timing model v3 - the step-timing network told the level, the pack and the density, v3e the last - and its training
went on 11-19: the rhythm writer, src/writer.py, replaced it. NOTEBOOK 11-19, "Old pipeline deleted"; git history has it.)
"""
from packs import ORDER

PACK_INDEX = {pid: i + 1 for i, pid in enumerate(ORDER)}                 # 0 = pack not specified; ORDER only ever grows at the end
NMETER = 26                                                               # level numbers 1..25; 0 = not specified


def meter_index(m):
    return int(m) if 1 <= m <= 25 else 0
