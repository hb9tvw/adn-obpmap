#!/bin/sh
# adn-obpmap - copies the tops.json of your other ADN servers for the "network" card (HB9TVW)
# One server per line in netfetch.list:   <server id> <url of its tops.json>
#   2283 https://2283.adn.systems/obpdata/tops.json
# Run every minute by /etc/cron.d/obpmap-netfetch as the recorder user.
BASE=${OBPMAP_DIR:-/opt/obpmap}
LIST="$BASE/netfetch.list"
D="$BASE/data/net"
[ -f "$LIST" ] || exit 0
mkdir -p "$D"
grep -vE '^\s*(#|$)' "$LIST" | while read -r id url; do
  case "$id" in *[!0-9A-Za-z_-]*|'') continue ;; esac
  if curl -sf --max-time 25 "$url" -o "$D/$id.tmp" && head -c 1 "$D/$id.tmp" | grep -q '{'; then
    mv "$D/$id.tmp" "$D/$id.json"
  fi
  rm -f "$D/$id.tmp"
done

# Shared overview on the Insights page (opt-in): only if the file federation.on exists.
# Every 10 minutes: the list of servers that take part (servers.json on GitHub), then the
# small insights.json each of them publishes. Nobody polls dashboards: each server shares its own file.
if [ -f "$BASE/federation.on" ] && [ $(( $(date +%s) / 60 % 10 )) -eq 0 -o ! -f "$BASE/data/fed/servers.json" ]; then
  F="$BASE/data/fed"; mkdir -p "$F"
  REG=${OBP_REGISTRY:-https://raw.githubusercontent.com/hb9tvw/adn-obpmap/main/servers.json}
  if curl -sf --max-time 25 "$REG" -o "$F/servers.tmp" && head -c 1 "$F/servers.tmp" | grep -q '\['; then
    mv "$F/servers.tmp" "$F/servers.json"
  fi
  rm -f "$F/servers.tmp"
  python3 -c '
import json, sys
for s in json.load(open(sys.argv[1])):
    i, u = str(s.get("id", "")), str(s.get("url", ""))
    if i.isalnum() and u.startswith(("https://", "http://")):
        print(i, u.rstrip("/") + "/data/insights.json")
' "$F/servers.json" 2>/dev/null | while read -r id url; do
    if curl -sf --max-time 20 "$url" -o "$F/$id.tmp" && head -c 1 "$F/$id.tmp" | grep -q '{'; then
      mv "$F/$id.tmp" "$F/$id.json"
    fi
    rm -f "$F/$id.tmp"
  done
fi
