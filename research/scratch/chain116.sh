#!/bin/bash
# 12-04: f15's scoring (queue115, restarted after its training began, floor 25 GB), then f16 (queue116), one after the other.
# A file of its own, so that no process's command line names the queues it waits for.
cd ~/Programming/ddr-chart-gen
bash research/scratch/queue115.sh >> runs/queue115.log 2>&1
bash research/scratch/queue116.sh > runs/queue116.log 2>&1
