# adn-obpmap

**Live OpenBridge map, statistics and ADN Live page for ADN Systems DMR servers**

🇬🇧 English · [🇮🇹 Italiano](README.it.md)

`adn-obpmap` adds a page at `https://<your-dashboard>/obpmap/` to an **ADN Systems** server (ADN Server v2 + ADN Monitor). It shows where your OpenBridge (OBP) partners are, which traffic comes in and goes out, how reliable each link is, and which talkgroups and operators are the most active.

It runs **beside** ADN Monitor and **does not change it**. The page reads the same live data as the dashboard, from the Monitor's `/ws` websocket. A small recorder written in plain Python, with no extra libraries, stores the history.

It was written from scratch by **Gabriele Biscetti, HB9TVW** for ADN 2280 (Switzerland). The live example is at <https://2280.adn.systems/obpmap/>.

💡 The idea of an OpenBridge map comes from the map of **Antonios SV0XAL** (ADN 2022, Greece, [2022.adn.systems/openbridge](https://2022.adn.systems/openbridge)), and the BCSQ-quenched forwards were his suggestion too: thank you, Antonios! (see [Credits](#10-credits-and-license))

---

## Contents

1. [What you see on the page](#1-what-you-see-on-the-page)
2. [How it works](#2-how-it-works)
3. [Requirements](#3-requirements)
4. [Installation](#4-installation)
5. [Configuration (`config.js`)](#5-configuration-configjs)
6. [Enabling each feature](#6-enabling-each-feature)
7. [Updating and uninstalling](#7-updating-and-uninstalling)
8. [Troubleshooting](#8-troubleshooting)
9. [Files](#9-files)
10. [Credits and license](#10-credits-and-license)

---

## 1. What you see on the page

*Screenshots from ADN 2280 (phone).*

| Live map | OpenBridge Activity | OpenBridge Flows |
|:-:|:-:|:-:|
| <img src="docs/screenshot-map.jpg" width="240"> | <img src="docs/screenshot-activity.jpg" width="240"> | <img src="docs/screenshot-flows.jpg" width="240"> |

| Link health | Network card | Top talkgroups |
|:-:|:-:|:-:|
| <img src="docs/screenshot-health.jpg" width="240"> | <img src="docs/screenshot-network.jpg" width="240"> | <img src="docs/screenshot-talkgroups.jpg" width="240"> |


### 1.1 The live map

| Element | Meaning |
|---|---|
| **Teal pill with a halo** | **Your server** (the hub), with its flag and server number. |
| **Pills above / below the hub** | Your other servers at the same place (option `stacked`), so they do not hide each other. |
| **Pill with a flag and a number** | An **OBP partner**. The number is the partner's ADN server number (the first 4 digits of its OpenBridge `NETWORK_ID`, e.g. `20220` → `2022`). |
| **Green blinking pill + green dashed line** | **RX**: that partner is sending a call **to you** right now. |
| **Red blinking pill + red dashed line** | **TX**: you are sending a call **to that partner** right now. |
| **Grey pill** | The OBP link is **offline** (not connected). |
| **Box next to a pill** (orange border) | The calls on that link right now: direction (RX/TX), callsign, talkgroup and seconds on air. Boxes place themselves so they do not overlap the edges, the other boxes or the pins. |
| **Blue dots** (flag in a blue ring) | The **operator's country**. The first three digits of a DMR ID are the country code (MCC); for example `2284017` → `228` = Switzerland. For every live call a blue dot appears on the operator's country, with a **dotted blue line** to the OBP that brought the call in, or to your server for your local users. **Tap or hover a dot** to see which operators are talking from that country. This shows that a call arriving through Greece may in fact come from an operator in Belgium. |
| **⛶ Fullscreen** | Map in full screen; the map fits itself to the new size. |

On phones the map opens on a view centred on the Atlantic, so that Europe and the Americas are visible together.

**🔔 Notify me when…** Button in the top bar of the map: type callsigns or talkgroups and, while the page is open, the browser shows a notification when one of them comes on the air on this server (OpenBridge links and the server's own repeaters/hotspots). The list stays in the visitor's browser. Link straight to it: `/obpmap/?watch=HB9TVW`; the Insights page offers it next to every callsign search.

### 1.2 OpenBridge Activity

A chart of the traffic for each OBP and for the whole network: **received (RX) above the line, sent (TX) below**.
- Choose **Streams** (number of calls) or **Talk time**.
- Choose the period: **15 min, 1 h, 3 h, 6 h, 12 h, 24 h or 7 days** (7 days uses 10-minute steps).
- **Grey dashed band (BCSQ)**: forwards the other server refused at once. On the ADN mesh most servers get a call directly from its source, so when your server forwards the same call it answers with a **BCSQ** ("I already have it") and the forward stops within a fraction of a second. These forwards are not real traffic: a TX counts only if it lasts at least **0.5 s**, and the refused ones are shown apart in grey (Streams view only; they carry no talk time). The Flows diagram and the rankings count only the forwards that really went through.
- **BCSQ %** next to each OBP: the share of forwards to that OBP that were quenched. A link close to 100 % is redundant (the peer gets almost everything another way); a sudden change can point to a routing problem.

### 1.3 OpenBridge Flows

A flow diagram. **Left:** where each call came from (an OBP, or "local users" of your server). **Right:** the OBPs your server forwarded it to. The thicker the band, the more traffic. Hover a band to highlight it.

### 1.4 Link health

For every OBP: current status (**up for** / **DOWN since**), **uptime** over **24 h / 7 days / 30 days**, number of **outages**, and a **timeline**.
- **Red** marks an outage. **Grey** is the time before monitoring started.
- A link counts as down only after **2 minutes** without connection, so short drops do not count.

### 1.5 Network card *(optional)*

If you run several ADN servers, their cards appear side by side. Each card shows:
- whether its recorder is alive;
- how many OBPs are up;
- calls and talk time in the last hour, calls and operators in 24 h;
- a chip for every OBP (red = down);
- its top 5 talkgroups;
- a link to its dashboard.

### 1.6 Top talkgroups & operators

Rankings for **1 h, 24 h or 7 days**, by **calls** or **talk time**:
- **talkgroups**, with their names;
- **operators**, with name, flag, QRZ link and the last talkgroup used ("via OBP-xxx" or "local").

The names come from the Monitor's Last Heard.

### 1.7 OpenBridge table and detail panel

The table lists every OBP: country, name, `NETWORK_ID`, status and active calls.

**Click a row, or a pin on the map,** to open the detail panel:
- live status and the calls on air;
- uptime over 24 h and 7 days, outages in 24 h;
- a 24-hour RX/TX activity graph;
- the top talkgroups;
- the last calls, with QRZ links.

On phones the panel slides up from the bottom.

### 1.8 🎧 Listen buttons and the ADN Live page

Next to the talkgroups there is a **🎧** button. It opens **`/obpmap/live/?tg=…`**, and **ADN Live** (`listen.adn.systems/?tg=…`) starts directly on that talkgroup.

`/obpmap/live/` is a page with **your** header (logo, Dashboard, OpenBridge Map, language selector) and ADN Live embedded below it. **↗ App** opens the original ADN Live, where its own app can be installed.

### 1.9 Installable app

Chrome and Edge offer **"Install ADN Systems <your number>"** (menu ⋮ → *Install app*). The app opens full screen on the ADN Live page, with Dashboard and Map in the header.

### 1.10 17 languages

The selector in the header has the same 17 languages as ADN Monitor: EN, ES, PT, FR, DE, IT, NL, CA, BG, ZH, ET, EL, PL, SR, TH, TR and UK. The choice is stored in the **same `language` cookie as the Monitor**, so changing it on the dashboard also changes the map, and the other way round.

### 1.11 Telegram alerts *(optional)*

The recorder can send a Telegram message when an OBP **stays disconnected for more than 2 minutes**, and when it **comes back**, telling how long it was down. Messages are in English or Italian.

### 1.12 📊 Insights page (`/obpmap/insights/`)

A second page about **what really happened** on your server. Everything is measured by the recorder, nothing is simulated:

- **Where am I heard?** Any operator types a callsign and sees their last calls through your server (7 days): talkgroup, where each call came from and to which OBPs and countries it was forwarded. Link straight to a callsign: `/obpmap/insights/?call=HB9TVW`.
- **🎆 New Year wave** *(15 December – 31 January)*: on New Year’s Eve, from 31 December 10:00 UTC to 1 January 12:00 UTC, the recorder counts the calls of every country (from the DMR ID) in 10-minute steps (`data/newyear-YYYY.json`). The page then lists the countries in the order their midnight arrived, with the calls and callsigns heard in the half hour around it. Before New Year’s Eve it shows a preview.
- **💬 QSOs of the day**: overs on the same talkgroup less than 90 s apart are grouped into conversations (at least 2 stations and 3 overs). For today and yesterday the page shows the longest one, the one with most countries and the one with most stations, plus the latest conversations (`data/qsos.json`).
- **👋 New on this server**: callsigns heard here for the first time, last 30 days, with talkgroup and the OBP they came from (`data/newcalls.json`). The first week only learns who is already around. Optional Telegram notice, see 6.2.
- **🔍 What if?** (button in *Value of each link*): what reached the server first through that OBP in the last 7 days, and which talkgroups and caller countries came **always** first through it (`data/origins.json`).
- **Link quality**: the recorder pings every OBP partner every 10 minutes and draws round-trip time and lost packets for 7 days. A Telegram notice comes when, over 30 minutes, a link loses on average 30 % of the pings or its round-trip time doubles (at least +100 ms), and when it is fine again; at most one notice per link every 6 hours. Partners that never answer ping (firewall) are shown as such and never alert. The partner addresses come from your ADN server configuration: `obpmap-partners` (installed by `install.sh`, runs as root every 15 minutes) reads **only** the name, `NETWORK_ID` and `TARGET_IP` of each OpenBridge from `adn-server.yaml` and writes them to `/etc/obpmap/partners.json` (readable by the recorder only; passwords are never read). If your file is elsewhere: `OBP_ADN_CONFIG=/path/adn-server.yaml /usr/local/sbin/obpmap-partners` (needs `ping`, package `iputils-ping`; `OBP_PING=0` switches it off).
- **Network diary**: OBP links added or removed are noticed automatically, with the calls per hour and the BCSQ share of the 3 days before and after each change.
- **When it was down** (column of *Value of each link*): how much the calls of the whole server changed while that link was down, compared with the 2 hours before and after. A real-life answer to "what if this link was missing?".
- **Value of each link** (7 days): for every OBP, the calls that reached your server **first** through it (later copies over other OBPs are refused by your server with BCSQ and are not visible to the Monitor), the forwards it accepted and the ones it refused with BCSQ. Each link gets a verdict: **essential** (it carries at least 10 % of the useful traffic), **redundant** (less than 20 % of its traffic is useful) or **useful**.
- **Rhythm of the network**: a heat map of calls for every hour of the week, for all talkgroups or one of them. It shows when the nets are on and which hours are quiet, which is handy for planning a net or maintenance. The data add up week after week.
- **Net calendar**: the nets that repeat every week are found automatically (a talkgroup clearly busier than usual at the same hour in at least 3 of the last 5 weeks), shown in your time zone and downloadable for any calendar app (`data/nets.ics`, button *📅 Add to calendar*). It needs about 3 weeks of data.
- **Journey of a talkgroup** (7 days): where its calls came from (OBP or local users), where they were forwarded, and the most active operators.
- **Link timeline** (7 days): every OBP link on the same time line. Outages that happen **at the same time on several links** are listed, because they usually point to your own server or network rather than to the partners.
- **Monthly report**: calls, talk time, operators, top talkgroups and operators of every month (13 months kept), printable as PDF.
- **ADN servers using adn-obpmap** *(opt-in)*: who is active in the last hour, the busiest talkgroups of the shared network and its usual traffic at this hour, then a shared overview of the servers whose sysops chose to take part (see 6.9). Each server publishes its own small `insights.json`; nobody polls other dashboards.

---

## 2. How it works

```
 ADN Server ──report──► ADN Monitor ──/ws websocket──┬──► browser: /obpmap/ (live map, live boxes, table)
                                                     │
                                                     └──► obp-recorder (python3, user obprec)
                                                            │ writes every 30 s / 1 min
                                                            ▼
                                     /opt/obpmap/data/history.json  (24 h, activity + flows)
                                     /opt/obpmap/data/stats.json    (7 days, talkgroups / operators)
                                     /opt/obpmap/data/tops.json     (small: rankings, link health)
                                                            │
                                     browser reads them ◄───┘   (+ optional Telegram alerts)

 netfetch.sh (cron, every minute) ──► copies the tops.json of your OTHER servers into data/net/ (network card)
```

- The page connects to `wss://<your-dashboard>/ws`, the same websocket proxy the dashboard uses. **The map must therefore be served by the same Apache site as your dashboard.**
- Without the recorder the live map still works, but Activity, Flows, Link health, rankings and the detail panel stay empty.
- The browser loads Leaflet, topojson, the world borders and the flags from public CDNs (cdnjs, jsDelivr, flagcdn). No data about your users is sent anywhere.

---

## 3. Requirements

- An **ADN Systems** server with **ADN Server v2** and **ADN Monitor** (tested with **2.6.1 and 2.7.0**).
- **Apache 2** serving the Monitor dashboard, with `ProxyPass /ws ws://127.0.0.1:<port>/ws` (the standard Monitor setup).
- **python3** (standard library only) and **curl** (only for the network card).
- *Optional:* `python3-pil` and `fonts-dejavu-core`, to generate the app icons.
- Root access.

---

## 4. Installation

There are two ways, depending on how your ADN server was installed:
- **4.1 Standard server** (ADN Monitor on the host, Apache): follow 4.1 below.
- **4.2 ADN Docker installation** (ADN-Install, containers, Traefik): go straight to [4.2](#42-adn-docker-installation-traefik). Do **not** run `install.sh`.

### 4.1 Standard server (Apache)

```bash
cd /opt
git clone https://github.com/hb9tvw/adn-obpmap.git adn-obpmap-src
cd adn-obpmap-src
sudo apt install -y python3-pil fonts-dejavu-core   # optional: app icons
sudo ./install.sh
```

*(If you work as root and `sudo` is not installed, simply leave out `sudo` in all commands.)*

The installer asks four questions: your **server number**, the **name** used in titles and alerts, the **Monitor port** (it suggests the one your Apache proxies `/ws` to), and the **language of the alerts** (en/it). It then:
- creates the system user **`obprec`**;
- copies the page to **`/opt/obpmap`**;
- creates `config.js` and the app icons;
- installs and starts the **`obp-recorder`** service and the `netfetch` cron job.

**Then three manual steps.**

**1. Apache.** Add the lines of [`system/apache-obpmap.conf`](system/apache-obpmap.conf) **inside the `<VirtualHost>` of your dashboard** (the HTTPS one, if you use Let's Encrypt). Then:
```bash
sudo apache2ctl configtest && sudo systemctl reload apache2
```

**2. Configuration.** Edit `/opt/obpmap/config.js`: country, city, coordinates, time zone and so on (see the next section).

**3. Open** `https://<your-dashboard>/obpmap/`.

### 4.2 ADN Docker installation (Traefik)

For servers installed with [ADN-Install](https://github.com/ce5rpy/ADN-Install) (containers `adn-traefik`, `adn-monitor`, …). Running on ADN 2021 (Greece). This guide is written for **that** Docker installation (ADN-Install by Rodrigo, with Traefik). Other Docker setups of ADN may use other container, network or proxy names: the idea is the same (the map joins the network of the ADN containers, the recorder talks to the Monitor container, and your proxy sends `/obpmap` to the map container), but you must adapt the names. If you run such a setup and get it working, please tell us how. The map runs as a **separate compose project**, so `adn-docker update` never touches it. Nothing is installed on the host and `install.sh` is not used.

Folder `/opt/obpmap-docker` (any place is fine):
```
docker-compose.obpmap.yml   from docker/
nginx.conf                  from docker/
recorder.py                 from recorder/   (not public)
site/                       copy of web/, with your own config.js (copy config.example.js)
data/                       empty; the recorder writes history.json, stats.json, tops.json here
```

1. Check the network name of the ADN stack: `docker network ls | grep adn` (expected `adn_adn`) and the Monitor container name (`docker ps`, expected `adn-monitor`). If they differ, change them in the compose file (step 5).
2. Get the project: `cd /opt && git clone https://github.com/hb9tvw/adn-obpmap.git adn-obpmap-src`
3. Create the folders: `mkdir -p /opt/obpmap-docker/site /opt/obpmap-docker/data` and `cd /opt/obpmap-docker`
4. Copy the files (the Traefik example is **not** copied, it goes into `dynamic.yml` in step 7):
   ```bash
   cp -r /opt/adn-obpmap-src/web/* site/
   cp site/config.example.js site/config.js
   cp /opt/adn-obpmap-src/recorder/recorder.py ./recorder.py
   cp /opt/adn-obpmap-src/docker/docker-compose.obpmap.yml /opt/adn-obpmap-src/docker/nginx.conf .
   ls -l recorder.py docker-compose.obpmap.yml nginx.conf
   ```
5. Edit `site/config.js` (server number, name, city, coordinates, time zone, see section 5) and `docker-compose.obpmap.yml` (`OBP_SERVER_NAME`, `OBP_ALERT_LANG`, `TZ`).
6. Start it: `docker compose -f docker-compose.obpmap.yml up -d`, then check: `docker logs adn-obpmap-recorder --tail 5` and `ls -l /opt/obpmap-docker/data/`. The log should say `history loaded: 0 buckets`, `stats loaded: 0 buckets` and `connected to ADN Monitor websocket`.
7. First make a backup: `cp /opt/adn-docker/state/traefik/dynamic.yml /opt/adn-docker/state/traefik/dynamic.yml.bak`. Then open the **real** file `/opt/adn-docker/state/traefik/dynamic.yml` (not the example) and add the three blocks marked "ADDED for obpmap" in the complete example [`docker/traefik-obpmap.example.yml`](docker/traefik-obpmap.example.yml): `obpmap-slash` under `middlewares:`, `obpmap` under `routers:` and `obpmap` under `services:`. Do not add a second `http:` line. Traefik reloads the file by itself.
8. Open `https://<your-host>/obpmap/`.

Points to check:
- The router needs a **higher `priority`** than the router that sends everything to `adn-monitor`.
- The page uses the Monitor's `/ws` on the same host, which Traefik already serves.
- The recorder reaches the Monitor inside the Docker network (`OBP_WS_HOST: adn-monitor`, `OBP_WS_PORT: "8080"`), not through Traefik.
- Update: copy the new `web/*` into `site/` (keep your `config.js`) and `recorder/recorder.py` over `recorder.py`, then `docker compose -f docker-compose.obpmap.yml restart obpmap-recorder`.
- Logs: `docker logs adn-obpmap-recorder` (should say: connected to ADN Monitor websocket).
- After `adn-docker update` check that `https://<your-host>/obpmap/` still answers. The update may regenerate the Traefik files; keep a copy of your `dynamic.yml`. The map itself is a separate compose project and starts again by itself after a reboot.

---

## 5. Configuration (`config.js`)

`/opt/obpmap/config.js` holds everything that belongs to **your** server. Updates never overwrite it. Changes are visible after reloading the page; there is nothing to restart.

| Key | Example | Meaning |
|---|---|---|
| `serverId` | `'2280'` | Number on the hub pill and in titles. |
| `serverName` | `'ADN 2280'` | Name in tooltips and flows. |
| `homeNetworkId` | `'22810'` | Optional: the OBP `NETWORK_ID` partners know you by (hub tooltip). |
| `country`, `cc`, `city` | `'Switzerland'`, `'ch'`, `'Basel'` | Header and hub. `cc` is the ISO two-letter code used for the flag. |
| `lat`, `lon` | `47.56, 7.59` | Where the hub pill is drawn. |
| `timeZone`, `tzLabel`, `locale` | `'Europe/Zurich'`, `'CH'`, `'de-CH'` | Time zone and time format for all times on the page. |
| `stacked` | `['2283','22812']` | `NETWORK_ID`s of OBPs to your own servers at the same place, drawn above and below the hub. |
| `locations` | `{'22210': ['it',41.9,12.5,'Italy','left']}` | Position of OBP partners the map does not know, or overrides: code, latitude, longitude, country name, preferred side of the box. Unknown IDs are placed by their country code (first 3 digits). |
| `labels` | `{'22810': '2280'}` | Server number shown on a partner's pill. By default a 5-digit `NETWORK_ID` shows its first 4 digits (20820 → 2082); set it when that is wrong. |
| `networkTitle`, `network` | see the example | The network card (section 6.3). An empty list hides it. |
| `adnLiveUrl` | `'https://listen.adn.systems/'` | Page embedded by `/obpmap/live/`. |
| `updateCheck` | `true` | Shows "new version available" in the footer when GitHub has a newer version. `false` switches it off. |
| `footer` | `'ADN Systems 2280 · …'` | Footer text. |

---

## 6. Enabling each feature

### 6.1 Live map, table and detail panel
They work as soon as Apache serves `/obpmap` on the dashboard site. Nothing else is needed.

### 6.2 History, rankings and link health (`obp-recorder`)
The installer has already started the recorder. To check it:
```bash
systemctl status obp-recorder
journalctl -u obp-recorder -n 20     # should say: connected to ADN Monitor websocket
ls -l /opt/obpmap/data/              # history.json, stats.json, tops.json updated every minute
```
Its settings are in `/etc/systemd/system/obp-recorder.service`:
- `OBP_SERVER_NAME`: name used in the alerts;
- `OBP_WS_PORT`: the ADN Monitor port;
- `OBP_ALERT_LANG`: `en` or `it`;
- `OBP_WEEKLY`: `0` switches off the weekly Telegram summary;
- `OBP_NET_TGS`: net start notices on Telegram: `auto` (default, nets of the calendar), a list of talkgroups, or both (`auto,22261`); empty = off;
- `OBP_SMART_ALERTS`: `0` switches off the silence, BCSQ and net notices;
- `OBP_PING`: `0` switches off the ping of the OBP partners (Link quality);
- `OBP_WATCH`: callsigns and talkgroups that get a Telegram notice when they come on the air (`HB9TVW,22266`; at most every 30 minutes each); empty = off;
- `OBP_NEWCALLS`: `1` sends new callsigns to Telegram (at most one message per hour, after the first week);
- `OBP_WAKE`: hours (e.g. `3`): Telegram notice when **any** talkgroup comes back after at least that much silence; `0` = off (default);
- `OBPMAP_DIR`: the installation folder.

After editing the file, run `systemctl daemon-reload && systemctl restart obp-recorder`.

The recorder reconnects by itself when ADN Monitor restarts.

### 6.3 Network card with your other servers
On **each other server**:
1. Install adn-obpmap. Only the recorder is needed there, but the whole installer does no harm.
2. Publish its `tops.json` by adding the optional `Alias /obpdata/tops.json …` lines from `system/apache-obpmap.conf` to its Apache site.

On **the server that shows the card**:
1. In `/opt/obpmap/netfetch.list`, add one line per server: `<id> <url of its tops.json>`. For example:
   ```
   2283 https://2283.adn.systems/obpdata/tops.json
   ```
2. In `config.js`, fill in `network`: one entry per server, including this one with `url: 'data/tops.json'`, and the others with `url: 'data/net/<id>.json'`.

The cron job `/etc/cron.d/obpmap-netfetch` copies the files every minute.

### 6.4 Telegram alerts
1. Create a bot with **@BotFather** and copy its **token**.
2. Send a message to the bot (or add it to a group), then open `https://api.telegram.org/bot<token>/getUpdates` to find the **chat_id**.
3. Create the configuration file:
   ```bash
   sudo mkdir -p /etc/obpmap
   echo '{"token": "123456:ABC...", "chat_id": "-100123456789"}' | sudo tee /etc/obpmap/telegram.json
   sudo chown root:obprec /etc/obpmap/telegram.json && sudo chmod 640 /etc/obpmap/telegram.json
   sudo systemctl restart obp-recorder
   ```

If the file is missing, no alerts are sent.

**Weekly summary.** With the same file, every **Monday from 09:00** (server time) the recorder sends a summary of the last 7 days: calls, talk time, top 5 talkgroups and operators, uptime of each OBP link and the BCSQ share. To switch it off add `Environment=OBP_WEEKLY=0` to the service.

**Monthly report.** On the **1st of every month from 09:00** the recorder sends the summary of the month that just ended.

**Smart alerts.** Besides disconnections, the recorder also tells you about:
- an **unusual silence**: no calls in the last hour while this hour usually has traffic (after 3 weeks of data), and when traffic is back;
- a link whose **BCSQ share changes suddenly** (40 points or more in the last 6 hours compared with the week before): usually a routing change somewhere in the network;
- the **start of a net**: by default for the nets of the **net calendar**, at their usual hour (`OBP_NET_TGS=auto`). You can also list talkgroups yourself, `Environment=OBP_NET_TGS=auto,22261` (a notice when a call starts after at least 30 minutes of quiet on that talkgroup), or switch it off with `OBP_NET_TGS=`.

`Environment=OBP_SMART_ALERTS=0` switches off the silence, BCSQ and net notices.

### 6.5 ADN Live page and 🎧 buttons
They work out of the box at `/obpmap/live/`. To change the embedded page, set `adnLiveUrl` in `config.js`.

### 6.6 Installable app
The installer generates `manifest.webmanifest` and the icons `icon-192.png` / `icon-512.png`, made from the dashboard logo plus your server number.

If the icons are missing:
```bash
sudo apt install python3-pil fonts-dejavu-core
sudo rm -f /opt/obpmap/icon-*.png && sudo ./install.sh --update
```
Chrome then offers *Install app*. It requires HTTPS.

### 6.7 Languages
Nothing to do: the selector appears in the header by itself. To add or fix a translation, edit the dictionary in `web/i18n.js`. `{SRV}` stands for your server number.

### 6.8 Menu entries in the ADN Monitor dashboard
In `adn-monitor.yaml`, add the items to `nav_links`, then restart the Monitor. To find the file: `systemctl cat adn-monitor | grep ExecStart` (it is the path after `-c`, e.g. `/opt/ADN-Monitor/monitor/adn-monitor.yaml`).
```yaml
  nav_links:
    name: "Links"
    items:
      - name: "OBP Map"
        url: "/obpmap/"
      - name: "ADN Live"
        url: "/obpmap/live/"
```
```bash
sudo systemctl restart adn-monitor
```

### 6.9 Insights page and the shared overview
The Insights page works out of the box at `/obpmap/insights/` after the update (the recorder writes `data/insights.json` every minute; the first figures appear after a few calls, the rhythm map fills up over the weeks). You can add it to the dashboard menu like the other pages (`url: "/obpmap/insights/"`).

**Taking part in the shared overview** (optional):
1. Switch it on for your server: `sudo touch /opt/obpmap/federation.on`. From then on `netfetch.sh` reads every 10 minutes the list of participating servers ([`servers.json`](servers.json) in this repository) and their `insights.json`.
2. To appear in the list yourself, ask HB9TVW (ADN sysop group on Telegram, or a GitHub issue) with your server number, name, country code and the address of your map (e.g. `https://NNNN.adn.systems/obpmap/`). Your `data/insights.json` must be reachable from the internet (it is, with the standard Apache setup).

To leave, delete `federation.on` and ask to be removed from `servers.json`.

---

## 7. Updating and uninstalling

**Update.** This keeps `config.js`, `netfetch.list`, the data and the service settings:
```bash
cd /opt/adn-obpmap-src && git pull && sudo ./install.sh --update
```

**Uninstall:**
```bash
sudo systemctl disable --now obp-recorder
sudo rm -f /etc/systemd/system/obp-recorder.service /etc/cron.d/obpmap-netfetch
sudo rm -rf /opt/obpmap /etc/obpmap
sudo userdel obprec
```
Then remove the `/obpmap` lines from the Apache site and reload Apache.

---

## 8. Troubleshooting

| Symptom | Check |
|---|---|
| "reconnecting…" and an empty map | `/ws` must reach ADN Monitor. The map has to be on the **same Apache site** as the dashboard, and the dashboard itself must show live data. |
| Map OK, but Activity, Flows, Health and rankings stay "loading" | `journalctl -u obp-recorder`: check that the port is right (`OBP_WS_PORT`) and that `/opt/obpmap/data/*.json` is updated every minute and readable by Apache. |
| An OBP has no pin | Its `NETWORK_ID` is not known: add it to `locations` in `config.js`. |
| Wrong times | `timeZone` and `locale` in `config.js`. |
| Network card shows "no data" | `sudo -u obprec /opt/obpmap/netfetch.sh`, then `ls /opt/obpmap/data/net/`. Check that the URLs in `netfetch.list` open in a browser. |
| No Telegram alerts | `/etc/obpmap/telegram.json` must be readable by the group `obprec`; look for "telegram error" in `journalctl -u obp-recorder`. |
| No "Install app" | It needs HTTPS and the icons (section 6.6). The green "Install" button **inside** ADN Live installs the ADN Live app, not yours. Use the browser menu instead. |
| Old page after an update | Reload with Ctrl+F5, or close and reopen the tab on the phone. |

---

## 9. Files

```
web/                      → copied to /opt/obpmap
  index.html              the map page
  config.example.js       template of config.js (your settings)
  common.js               applies config.js to the page
  origin.js               blue operator-country dots
  health.js               Link health
  tops.js                 Top talkgroups & operators
  details.js              OBP detail panel
  network.js              network card
  listen.js               🎧 buttons
  i18n.js                 17 languages
  live/index.html         ADN Live page
  insights/index.html     📊 Insights page
  manifest.template.webmanifest, sw.js   installable app
recorder/
  recorder.py             obp-recorder (python3, standard library only)
  netfetch.sh             copies tops.json of your other servers
  netfetch.example.list   template of netfetch.list
system/
  obp-recorder.service    systemd unit
  obpmap-netfetch.cron    cron job
  apache-obpmap.conf      lines to add to Apache
tools/make_icons.py       creates the app icons
tools/obp_probe.py        read-only measurement of OBP forwards
servers.json              servers in the shared Insights overview
install.sh                installer / updater
```

---

## 10. Credits and license

- Written by **Gabriele Biscetti, HB9TVW**, president of the Funk-Amateur-Club Basel **HB9CSR**, for the ADN Systems network.
- The idea of an OpenBridge map comes from the map of Antonios **SV0XAL**, ADN 2022 Greece ([2022.adn.systems/openbridge](https://2022.adn.systems/openbridge)). This code was written independently and from scratch. Antonios also pointed out that forwards quenched by BCSQ must be kept apart from real TX: thank you!
- **ADN Monitor**, the dashboard this map runs beside, is entirely the work of **Adán**: many thanks.
- Thanks to **Rodrigo Pérez** for the `?tg=` link in ADN Live, used by the 🎧 buttons, and to the whole **ADN Systems** team.
- Map data © **Natural Earth** (world-atlas), map library **Leaflet**, flags **flagcdn.com**.

Released under the [MIT License](LICENSE). 73!
