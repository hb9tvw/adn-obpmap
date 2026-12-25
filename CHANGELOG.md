# Changelog

## 1.8.1 – 2026-12-26

- ⏰ `OBP_WAKE=3`: Telegram notice when any talkgroup comes back on the air after at least 3 hours of silence (works for all talkgroups without flooding the chat)
- Tip: put recorder settings in a systemd drop-in (`/etc/systemd/system/obp-recorder.service.d/`), updates never touch it

## 1.8.0 – 2026-12-26

- 🔔 Notify me when…: on the map page every visitor can list callsigns and talkgroups and get a browser notification when they come on the air (OpenBridge and local repeaters/hotspots); `/obpmap/?watch=CALL`. Sysops can get the same on Telegram with `OBP_WATCH`
- 💬 QSOs of the day on the Insights page: overs grouped into conversations; longest, most countries, most stations, latest conversations
- 👋 New on this server: callsigns heard for the first time (30 days, after a learning week); optional Telegram notice with `OBP_NEWCALLS=1`
- 🔍 What if?: per OBP, the talkgroups and countries that always reached the server first through that link (7 days)

## 1.7.0 – 2026-12-20

- 🎆 New Year wave on the Insights page: on New Year’s Eve the recorder counts the calls of every country around its local midnight; the page shows the greetings travelling around the world, country by country (preview from 15 December, results until 31 January)

## 1.6.5 – 2026-12-14

- Insights: the header no longer stays fixed on phones (it covered the page)
- "When it was down": with fewer than 3 outages it shows "few data" instead of a number that is mostly chance

## 1.6.4 – 2026-12-11

- Link quality alerts less sensitive: 30 % average loss over 30 minutes or round trip doubled (+100 ms at least), at most one notice per link every 6 hours

## 1.6.3 – 2026-12-11

- The server name in the service is now quoted: with a space (`ADN 2280`) systemd kept only `ADN`, so Telegram messages showed the wrong name. `install.sh --update` fixes existing services

## 1.6.2 – 2026-12-10

- Link quality: no alert for partners that never answer ping (firewall); the page says so instead of drawing an empty line

## 1.6.1 – 2026-12-10

- Link quality: the ADN Monitor does not send the partner addresses, so the new root helper `obpmap-partners` (cron, every 15 min) reads only name, NETWORK_ID and TARGET_IP of each OpenBridge from `adn-server.yaml` into `/etc/obpmap/partners.json` (root:obprec 640)

## 1.6.0 – 2026-12-10

Insights page:
- **Where am I heard?**: an operator's last calls through the server and the OBPs and countries they were forwarded to (`?call=CALLSIGN`)
- **Link quality**: ping to every OBP partner every 10 minutes (round-trip time and lost packets, 7 days) and a Telegram notice when a link stays slow or lossy
- **Network diary**: OBP links added or removed, with calls per hour and BCSQ share before and after
- **When it was down**: calls of the whole server during each outage of a link, compared with the hours around it

## 1.5.0 – 2026-12-10

- **Net calendar** on the Insights page: weekly nets found automatically, shown in your time zone, downloadable as a calendar file (`data/nets.ics`)
- **Smart Telegram alerts**: unusual silence (and back), sudden change of a link's BCSQ share, start of a net (by default the nets of the net calendar at their usual hour, `OBP_NET_TGS=auto`, or chosen talkgroups); `OBP_SMART_ALERTS=0` switches them off
- Insights: "Received first" instead of "Unique in"; the duplicates column appears only if the Monitor ever shows duplicates
- **Monthly report**: on the Insights page (13 months, printable) and on Telegram on the 1st of every month
- **Heartbeat of the shared network**: who is active in the last hour, busiest talkgroups of all participating servers, usual traffic at this hour

## 1.4.0 – 2026-12-10

New **📊 Insights** page (`/obpmap/insights/`), everything measured by the recorder:
- **Value of each link** (7 days): unique calls in, duplicates in, forwards accepted and refused by BCSQ, useful share, uptime and a verdict (essential / useful / redundant)
- **Rhythm of the network**: calls per hour of the week, all talkgroups or one, summed week after week
- **Journey of a talkgroup** (7 days): where its calls came from, where they were forwarded, most active operators
- **Link timeline** (7 days): all OBP links on one time line, with outages that happened on several links at the same time
- **ADN servers using adn-obpmap**: opt-in shared overview (`federation.on`, list of servers in `servers.json`)

Recorder: counts calls that arrive twice over different OBPs (duplicates), records talkgroup journeys, keeps the weekly rhythm (`data/rhythm.json`) and writes `data/insights.json` every minute.

## 1.3.2 – 2026-12-05

- **Docker:** new section 4.2 in the README and the folder `docker/` for ADN servers installed with ADN-Install (Traefik): separate compose project (web + recorder), nginx config and a Traefik example. Tested on ADN 2021 (Greece) by Stavros
- Link health and the Network card know the same partner countries as the map (Nicaragua, Guatemala, Honduras, Panama, Peru, Colombia, Venezuela); Nicaragua was missing there in 1.3.1. Reported by Stavros

## 1.3.1 – 2026-12-05

- Time labels on the charts and in the lists are always 24-hour, whatever the page language (with a 12-hour locale such as Greek the axis labels overlapped)
- More partner countries are placed on the map from the first 3 digits of the NETWORK_ID: Nicaragua (710, was shown with the UN flag), Guatemala, Honduras, Panama, Peru, Colombia, Venezuela
- Reported by Stavros (ADN 2021), who runs the map in Docker

## 1.3.0 – 2026-11-26

- **BCSQ %** per OBP and for the whole network: share of forwards quenched by BCSQ (a link near 100 % is redundant)
- **7 days** view in OpenBridge Activity (10-minute buckets, kept for 7 days; seeded from the 24 h history on first start)
- **Weekly Telegram summary** every Monday from 09:00: calls, talk time, top talkgroups and operators, link uptime, BCSQ share (`OBP_WEEKLY=0` switches it off)
- **"New version available"** notice in the footer (`updateCheck: false` switches it off); new file `VERSION`
- All remaining notes translated (17 languages); country names shown in the page language
- install.sh: every update gets its own `?v=` on the scripts, so browsers never keep old copies

## 1.2.0 – 2026-11-25

- **BCSQ-quenched forwards are no longer counted as TX.** A TX forward counts only if it is visible for at least 0.5 s (summed: after a BCSQ the TX chip can blink again later in the call); shorter ones (the other server answered BCSQ: it already had the stream) are stored apart and drawn as a grey dashed band in OpenBridge Activity. Flows and rankings count only forwards that really went through. Idea by Antonios SV0XAL (ADN 2022). Measured on ADN 2280: about two thirds of the TX forwards were quenched; probe and recorder agree (331/709 vs 326/706 in the same 4 minutes).
- New read-only tool `tools/obp_probe.py` to measure OBP forward legs on your own server.
- TX recorded before this version cannot be split afterwards.

## 1.1.1 – 2026-11-22

- New option `labels` in config.js: server number shown on a partner pill when the first 4 digits of its NETWORK_ID are wrong
- Map zoom buttons no longer cover the sticky header when scrolling
- install.sh: Monitor port detected from the running adn-monitor service; short message with `--update`

## 1.1.0 – 2026-11-21

- 🎧 buttons open ADN Live directly on the talkgroup (`listen.adn.systems/?tg=…`, thanks Rodrigo); no more copy & paste

## 1.0.1 – 2026-11-21

- install.sh: the questions are visible again (they were hidden by mistake)

## 1.0.0 – 2026-11-21

First public release, extracted from the map running on ADN 2280 (Switzerland).

- Live OpenBridge world map (server pins, animated RX/TX lines, live stream boxes, operator country dots)
- OpenBridge Activity chart, Flows diagram and OBP table with detail panel
- Link health (uptime 24 h / 7 d / 30 d, outages, timeline) and optional Telegram alerts
- Top talkgroups & operators (1 h / 24 h / 7 days)
- Optional "network" card for several ADN servers
- 🎧 listen buttons and `/obpmap/live/` page embedding ADN Live
- Installable web app (manifest, icons, service worker)
- 17 languages, shared with ADN Monitor through the `language` cookie
- Everything server-specific moved to `config.js`; installer `install.sh`
