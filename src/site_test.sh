#!/bin/sh
# The site as `wrangler pages dev` serves it, but with a THROWAWAY ratings store on this disk: for testing the rating box
# end to end. The "site" launcher (port 8824) writes ratings to the REAL store (wrangler.toml: remote = true); this one,
# on port 8828, never does: its own wrangler.toml in runs/site_test/ binds RATINGS to a local store and has no limiter.
#   sh src/site_test.sh          (or the "site-test" launcher)
# The bot check uses Cloudflare's always-pass test secret; TS_SECRET=2x0000000000000000000000000000000AA sh src/site_test.sh
# runs it with the always-fail one (developers.cloudflare.com/turnstile/troubleshooting/testing).
# See what was kept:  cd runs/site_test && npx --yes wrangler@4.156.0 kv key list --binding RATINGS --local --persist-to state
set -e
cd "$(dirname "$0")/.."
T=runs/site_test; mkdir -p $T; R=$(pwd)
ln -sfn "$R/web" $T/web; ln -sfn "$R/functions" $T/functions
cat > $T/wrangler.toml <<W
name = "stepchart-test"
pages_build_output_dir = "web"
compatibility_date = "2026-10-30"
[[kv_namespaces]]
binding = "RATINGS"
id = "local-test-only"
[vars]
TURNSTILE_SECRET = "${TS_SECRET:-1x0000000000000000000000000000000AA}"
W
cd $T && exec npx --yes wrangler@4.156.0 pages dev web --port 8828 --ip 127.0.0.1 --persist-to state
