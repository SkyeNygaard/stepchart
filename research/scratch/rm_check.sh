#!/bin/bash
# remove only the entries whose note says they are the deploy check; leave everything else
cd ~/Programming/ddr-chart-gen
W="npx --yes wrangler@4.156.0"
KEYS=$($W kv key list --binding RATINGS --remote | .venv/bin/python -c "import json, sys; print(' '.join(k['name'] for k in json.load(sys.stdin)))")
echo "entries before: $(echo $KEYS | wc -w | tr -d ' ')"
for k in $KEYS; do
  v=$($W kv key get "$k" --binding RATINGS --remote)
  case "$v" in *"deploy check, to be removed"*) $W kv key delete "$k" --binding RATINGS --remote > /dev/null 2>&1 && echo "removed my check entry $k";; *) echo "kept (not mine): $k";; esac
done
sleep 2; echo "entries after: $($W kv key list --binding RATINGS --remote | .venv/bin/python -c "import json, sys; print(len(json.load(sys.stdin)))")"
