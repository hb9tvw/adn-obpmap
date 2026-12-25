# adn-obpmap

**Mappa OpenBridge in tempo reale, statistiche e pagina ADN Live per i server DMR ADN Systems**

[🇬🇧 English](README.md) · 🇮🇹 Italiano

`adn-obpmap` aggiunge a un server **ADN Systems** (ADN Server v2 + ADN Monitor) una pagina all'indirizzo `https://<tua-dashboard>/obpmap/`. Mostra dove si trovano i tuoi partner OpenBridge (OBP), quale traffico entra ed esce, quanto è affidabile ogni collegamento e quali talkgroup e operatori sono i più attivi.

Funziona **accanto** ad ADN Monitor e **non lo modifica**. La pagina legge gli stessi dati in tempo reale della dashboard, dal websocket `/ws` del Monitor. Un piccolo registratore in Python puro, senza librerie aggiuntive, salva lo storico.

Scritto da zero da **Gabriele Biscetti, HB9TVW** per ADN 2280 (Svizzera). L'esempio funzionante è su <https://2280.adn.systems/obpmap/>.

💡 L'idea di una mappa OpenBridge viene dalla mappa di **Antonios SV0XAL** (ADN 2022, Grecia, [2022.adn.systems/openbridge](https://2022.adn.systems/openbridge)), e anche i forward soppressi dal BCSQ sono stati un suo suggerimento: grazie, Antonios! (vedi [Ringraziamenti](#10-ringraziamenti-e-licenza))

---

## Indice

1. [Cosa si vede nella pagina](#1-cosa-si-vede-nella-pagina)
2. [Come funziona](#2-come-funziona)
3. [Requisiti](#3-requisiti)
4. [Installazione](#4-installazione)
5. [Configurazione (`config.js`)](#5-configurazione-configjs)
6. [Come attivare ogni funzione](#6-come-attivare-ogni-funzione)
7. [Aggiornamento e disinstallazione](#7-aggiornamento-e-disinstallazione)
8. [Problemi frequenti](#8-problemi-frequenti)
9. [File](#9-file)
10. [Ringraziamenti e licenza](#10-ringraziamenti-e-licenza)

---

## 1. Cosa si vede nella pagina

*Screenshot dal server ADN 2280 (telefono).*

| Mappa in tempo reale | Attività OpenBridge | Flussi OpenBridge |
|:-:|:-:|:-:|
| <img src="docs/screenshot-map.jpg" width="240"> | <img src="docs/screenshot-activity.jpg" width="240"> | <img src="docs/screenshot-flows.jpg" width="240"> |

| Stato dei link | Scheda rete | Talkgroup più attivi |
|:-:|:-:|:-:|
| <img src="docs/screenshot-health.jpg" width="240"> | <img src="docs/screenshot-network.jpg" width="240"> | <img src="docs/screenshot-talkgroups.jpg" width="240"> |


### 1.1 La mappa in tempo reale

| Elemento | Significato |
|---|---|
| **Etichetta turchese con alone** | **Il tuo server** (il centro), con bandiera e numero del server. |
| **Etichette sopra / sotto il centro** | Gli altri tuoi server nello stesso luogo (opzione `stacked`), impilati per non coprirsi. |
| **Etichetta con bandiera e numero** | Un **partner OBP**. Il numero è il numero di server ADN del partner (le prime 4 cifre del suo `NETWORK_ID` OpenBridge, es. `20220` → `2022`). |
| **Etichetta verde lampeggiante + linea tratteggiata verde** | **RX**: quel partner ti sta inviando una chiamata in questo momento. |
| **Etichetta rossa lampeggiante + linea tratteggiata rossa** | **TX**: stai inviando una chiamata a quel partner in questo momento. |
| **Etichetta grigia** | Il collegamento OBP è **offline** (non collegato). |
| **Riquadro accanto a un'etichetta** (bordo arancione) | Le chiamate in corso su quel collegamento: direzione (RX/TX), nominativo, talkgroup e secondi in aria. I riquadri si dispongono da soli per non uscire dai bordi e non coprire gli altri riquadri o le etichette. |
| **Puntini azzurri** (bandiera in un anello azzurro) | Il **paese dell'operatore**. Le prime tre cifre di un DMR ID sono il codice del paese (MCC); per esempio `2284017` → `228` = Svizzera. Per ogni chiamata in corso compare un puntino azzurro sul paese dell'operatore, con una **linea azzurra punteggiata** verso l'OBP da cui è entrata la chiamata, oppure verso il tuo server per i tuoi utenti locali. **Tocca o passa sopra un puntino** per vedere quali operatori parlano da quel paese. Così si scopre, per esempio, che una chiamata arrivata dalla Grecia viene in realtà da un operatore in Belgio. |
| **⛶ Schermo intero** | Mappa a schermo intero; la mappa si riadatta alla nuova dimensione. |

Sul telefono la mappa si apre centrata sull'Atlantico, così Europa e Americhe si vedono insieme.

**🔔 Avvisami quando…** Pulsante nella barra in alto della mappa: scrivi nominativi o talkgroup e, finché la pagina è aperta, il browser mostra una notifica quando uno di essi va in aria su questo server (collegamenti OpenBridge e ripetitori/hotspot del server stesso). La lista resta nel browser del visitatore. Link diretto: `/obpmap/?watch=HB9TVW`; la pagina Insights lo propone accanto a ogni ricerca di nominativo.

### 1.2 Attività OpenBridge

Un grafico del traffico per ogni OBP e per tutta la rete: **ricevuto (RX) sopra la linea, inviato (TX) sotto**.
- Scegli **Streams** (numero di chiamate) o **Tempo di parlato**.
- Scegli il periodo: **15 min, 1 h, 3 h, 6 h, 12 h, 24 h o 7 giorni** (7 giorni usa intervalli di 10 minuti).
- **Banda grigia tratteggiata (BCSQ)**: inoltri che l'altro server ha rifiutato subito. Nella rete ADN a maglia quasi tutti i server ricevono una chiamata direttamente dalla sua origine, quindi quando il tuo server inoltra la stessa chiamata l'altro risponde con un **BCSQ** ("ce l'ho già") e l'inoltro si ferma in una frazione di secondo. Questi inoltri non sono traffico vero: un TX conta solo se dura almeno **0,5 s**, e quelli rifiutati sono mostrati a parte in grigio (solo nella vista Streams; non hanno tempo di parlato). Il diagramma dei Flussi e le classifiche contano solo gli inoltri passati davvero.
- **BCSQ %** accanto a ogni OBP: la quota di inoltri verso quell'OBP che sono stati rifiutati. Un collegamento vicino al 100 % è ridondante (l'altro server riceve quasi tutto per un'altra strada); un cambiamento improvviso può indicare un problema di instradamento.

### 1.3 Flussi OpenBridge

Un diagramma di flusso. **A sinistra:** da dove arriva ogni chiamata (un OBP, oppure gli "utenti locali" del tuo server). **A destra:** gli OBP verso cui il tuo server l'ha inoltrata. Più è spessa la banda, più traffico c'è. Passa sopra una banda per evidenziarla.

### 1.4 Stato dei link

Per ogni OBP: lo stato attuale (**collegato da** / **SCOLLEGATO da**), la **disponibilità** su **24 h / 7 giorni / 30 giorni**, il numero di **interruzioni** e una **linea del tempo**.
- Il **rosso** indica un'interruzione. Il **grigio** è il periodo prima dell'inizio del monitoraggio.
- Un collegamento conta come caduto solo dopo **2 minuti** senza connessione, così le brevi cadute non vengono contate.

### 1.5 Scheda rete *(facoltativa)*

Se gestisci più server ADN, le loro schede compaiono affiancate. Ogni scheda mostra:
- se il suo registratore è attivo;
- quanti OBP sono collegati;
- chiamate e tempo di parlato nell'ultima ora, chiamate e operatori in 24 h;
- un'etichetta per ogni OBP (rossa = scollegato);
- i suoi 5 talkgroup più usati;
- il link alla sua dashboard.

### 1.6 Talkgroup e operatori più attivi

Classifiche per **1 h, 24 h o 7 giorni**, per **numero di chiamate** o **tempo di parlato**:
- **talkgroup**, con il loro nome;
- **operatori**, con nome, bandiera, link a QRZ e ultimo talkgroup usato ("via OBP-xxx" oppure "locale").

I nomi vengono dal Last Heard del Monitor.

### 1.7 Tabella OpenBridge e scheda di dettaglio

La tabella elenca tutti gli OBP: paese, nome, `NETWORK_ID`, stato e chiamate in corso.

**Tocca una riga, oppure un'etichetta sulla mappa,** per aprire la scheda di dettaglio:
- lo stato in tempo reale e le chiamate in aria;
- la disponibilità su 24 h e 7 giorni, le interruzioni nelle 24 h;
- un grafico dell'attività RX/TX delle ultime 24 ore;
- i talkgroup più usati;
- le ultime chiamate, con link a QRZ.

Sul telefono la scheda sale dal basso.

### 1.8 Pulsanti 🎧 e pagina ADN Live

Accanto ai talkgroup c'è un pulsante **🎧**. Apre **`/obpmap/live/?tg=…`** e **ADN Live** (`listen.adn.systems/?tg=…`) parte direttamente su quel talkgroup.

`/obpmap/live/` è una pagina con la **tua** barra in alto (logo, Dashboard, Mappa OpenBridge, selettore lingua) e ADN Live incorporato sotto. **↗ App** apre ADN Live originale, dove si può installare la sua app ufficiale.

### 1.9 App installabile

Chrome ed Edge propongono **"Installa ADN Systems <tuo numero>"** (menu ⋮ → *Installa app*). L'app si apre a schermo intero sulla pagina ADN Live, con Dashboard e Mappa nella barra.

### 1.10 17 lingue

Il selettore in alto ha le stesse 17 lingue di ADN Monitor: EN, ES, PT, FR, DE, IT, NL, CA, BG, ZH, ET, EL, PL, SR, TH, TR e UK. La scelta è salvata nello **stesso cookie `language` del Monitor**, quindi se cambi lingua nella dashboard cambia anche nella mappa, e viceversa.

### 1.11 Avvisi Telegram *(facoltativi)*

Il registratore può inviare un messaggio Telegram quando un OBP **resta scollegato per più di 2 minuti**, e quando **torna collegato**, indicando quanto è rimasto giù. I messaggi sono in inglese o in italiano.

### 1.12 📊 Pagina Insights (`/obpmap/insights/`)

Una seconda pagina su **cosa è successo davvero** sul tuo server. È tutto misurato dal registratore, niente è simulato:

- **Dove mi sentono?** Ogni operatore scrive il proprio nominativo e vede le sue ultime chiamate attraverso il tuo server (7 giorni): talkgroup, da dove è arrivata ogni chiamata e verso quali OBP e paesi è stata inoltrata. Link diretto a un nominativo: `/obpmap/insights/?call=HB9TVW`.
- **🎆 Onda di Capodanno** *(15 dicembre – 31 gennaio)*: la notte di Capodanno, dal 31 dicembre alle 10:00 UTC al 1° gennaio alle 12:00 UTC, il registratore conta le chiamate di ogni paese (dal DMR ID) a passi di 10 minuti (`data/newyear-AAAA.json`). La pagina mostra poi i paesi nell’ordine in cui è arrivata la loro mezzanotte, con le chiamate e i nominativi sentiti nella mezz’ora attorno. Prima di Capodanno mostra un’anteprima.
- **💬 I QSO del giorno**: i passaggi sullo stesso talkgroup a meno di 90 s l’uno dall’altro vengono raggruppati in conversazioni (almeno 2 stazioni e 3 passaggi). Per oggi e ieri la pagina mostra la più lunga, quella con più paesi e quella con più stazioni, più le ultime conversazioni (`data/qsos.json`).
- **👋 Nuovi su questo server**: nominativi sentiti qui per la prima volta, ultimi 30 giorni, con talkgroup e OBP di provenienza (`data/newcalls.json`). La prima settimana serve solo a imparare chi c’è già. Avviso Telegram facoltativo, vedi 6.2.
- **🔍 E se?** (pulsante in *Valore di ogni collegamento*): cosa è arrivato al server prima di tutto da quell’OBP negli ultimi 7 giorni, e quali talkgroup e paesi di chi chiama sono arrivati **sempre** prima da lì (`data/origins.json`).
- **Qualità dei collegamenti**: il registratore fa un ping a ogni partner OBP ogni 10 minuti e disegna tempo di andata e ritorno e pacchetti persi per 7 giorni. Arriva un avviso Telegram quando, in 30 minuti, un collegamento perde in media il 30 % dei ping o il suo tempo di andata e ritorno raddoppia (almeno +100 ms), e quando torna a posto; al massimo un avviso per collegamento ogni 6 ore. I partner che non rispondono mai al ping (firewall) vengono indicati come tali e non danno avvisi. Gli indirizzi dei partner vengono dalla configurazione del tuo server ADN: `obpmap-partners` (installato da `install.sh`, gira come root ogni 15 minuti) legge **solo** nome, `NETWORK_ID` e `TARGET_IP` di ogni OpenBridge da `adn-server.yaml` e li scrive in `/etc/obpmap/partners.json` (leggibile solo dal registratore; le password non vengono mai lette). Se il tuo file è altrove: `OBP_ADN_CONFIG=/percorso/adn-server.yaml /usr/local/sbin/obpmap-partners` (serve `ping`, pacchetto `iputils-ping`; `OBP_PING=0` lo disattiva).
- **Diario della rete**: i collegamenti OBP aggiunti o tolti vengono notati da soli, con chiamate all'ora e quota BCSQ dei 3 giorni prima e dopo ogni cambiamento.
- **Quando era giù** (colonna di *Valore di ogni collegamento*): quanto sono cambiate le chiamate di tutto il server mentre quel collegamento era giù, rispetto alle 2 ore prima e dopo. Una risposta misurata a "e se questo collegamento mancasse?".
- **Valore di ogni collegamento** (7 giorni): per ogni OBP, le chiamate arrivate al tuo server **per prime** attraverso di lui (le copie arrivate dopo da altri OBP vengono rifiutate dal tuo server con BCSQ e il Monitor non le vede), gli inoltri accettati e quelli rifiutati con BCSQ. Ogni collegamento riceve un giudizio: **indispensabile** (porta almeno il 10 % del traffico utile), **ridondante** (meno del 20 % del suo traffico è utile) o **utile**.
- **Ritmo della rete**: una mappa di calore delle chiamate per ogni ora della settimana, per tutti i talkgroup o per uno solo. Mostra quando ci sono i net e quali ore sono tranquille, utile per organizzare un net o una manutenzione. I dati si sommano settimana dopo settimana.
- **Calendario dei net**: i net che si ripetono ogni settimana vengono trovati automaticamente (un talkgroup chiaramente più attivo del solito alla stessa ora in almeno 3 delle ultime 5 settimane), mostrati nel tuo fuso orario e scaricabili per qualsiasi app di calendario (`data/nets.ics`, pulsante *📅 Aggiungi al calendario*). Servono circa 3 settimane di dati.
- **Viaggio di un talkgroup** (7 giorni): da dove sono arrivate le sue chiamate (OBP o utenti locali), dove sono state inoltrate e gli operatori più attivi.
- **Linea del tempo dei collegamenti** (7 giorni): tutti i collegamenti OBP sulla stessa linea. Le interruzioni **contemporanee su più collegamenti** vengono elencate, perché di solito indicano un problema del tuo server o della tua rete e non dei partner.
- **Rapporto mensile**: chiamate, tempo di parlato, operatori, talkgroup e operatori più attivi di ogni mese (13 mesi conservati), stampabile come PDF.
- **Server ADN che usano adn-obpmap** *(su adesione)*: chi è attivo nell'ultima ora, i talkgroup più attivi della rete condivisa e il suo traffico abituale a quest'ora, poi un quadro condiviso dei server i cui sysop hanno scelto di partecipare (vedi 6.9). Ogni server pubblica il proprio piccolo `insights.json`; nessuno interroga le dashboard degli altri.

---

## 2. Come funziona

```
 ADN Server ──report──► ADN Monitor ──websocket /ws──┬──► browser: /obpmap/ (mappa, riquadri live, tabella)
                                                     │
                                                     └──► obp-recorder (python3, utente obprec)
                                                            │ scrive ogni 30 s / 1 min
                                                            ▼
                                     /opt/obpmap/data/history.json  (24 h, attività + flussi)
                                     /opt/obpmap/data/stats.json    (7 giorni, talkgroup / operatori)
                                     /opt/obpmap/data/tops.json     (piccolo: classifiche, stato dei link)
                                                            │
                                     il browser li legge ◄──┘   (+ avvisi Telegram facoltativi)

 netfetch.sh (cron, ogni minuto) ──► copia il tops.json dei tuoi ALTRI server in data/net/ (scheda rete)
```

- La pagina si collega a `wss://<tua-dashboard>/ws`, lo stesso proxy websocket della dashboard. **Per questo la mappa deve essere servita dallo stesso sito Apache della dashboard.**
- Senza il registratore la mappa in tempo reale funziona lo stesso, ma Attività, Flussi, Stato dei link, classifiche e scheda di dettaglio restano vuoti.
- Il browser carica Leaflet, topojson, i confini del mondo e le bandiere da CDN pubblici (cdnjs, jsDelivr, flagcdn). Nessun dato dei tuoi utenti viene inviato altrove.

---

## 3. Requisiti

- Un server **ADN Systems** con **ADN Server v2** e **ADN Monitor** (provato con **2.6.1 e 2.7.0**).
- **Apache 2** che serve la dashboard del Monitor, con `ProxyPass /ws ws://127.0.0.1:<porta>/ws` (configurazione standard del Monitor).
- **python3** (solo libreria standard) e **curl** (solo per la scheda rete).
- *Facoltativi:* `python3-pil` e `fonts-dejavu-core`, per creare le icone dell'app.
- Accesso root.

---

## 4. Installazione

Ci sono due modi, a seconda di come è installato il tuo server ADN:
- **4.1 Server standard** (ADN Monitor sull'host, Apache): segui il 4.1 qui sotto.
- **4.2 Installazione ADN con Docker** (ADN-Install, container, Traefik): vai direttamente al [4.2](#42-installazione-adn-con-docker-traefik). **Non** eseguire `install.sh`.

### 4.1 Server standard (Apache)

```bash
cd /opt
git clone https://github.com/hb9tvw/adn-obpmap.git adn-obpmap-src
cd adn-obpmap-src
sudo apt install -y python3-pil fonts-dejavu-core   # facoltativo: icone dell'app
sudo ./install.sh
```

*(Se lavori come root e `sudo` non è installato, togli semplicemente `sudo` da tutti i comandi.)*

L'installatore fa quattro domande: il **numero del server**, il **nome** per titoli e avvisi, la **porta del Monitor** (propone quella a cui il tuo Apache inoltra `/ws`) e la **lingua degli avvisi** (en/it). Poi:
- crea l'utente di sistema **`obprec`**;
- copia la pagina in **`/opt/obpmap`**;
- crea `config.js` e le icone dell'app;
- installa e avvia il servizio **`obp-recorder`** e il cron di `netfetch`.

**Poi tre passi a mano.**

**1. Apache.** Aggiungi le righe di [`system/apache-obpmap.conf`](system/apache-obpmap.conf) **dentro il `<VirtualHost>` della tua dashboard** (quello HTTPS, se usi Let's Encrypt). Poi:
```bash
sudo apache2ctl configtest && sudo systemctl reload apache2
```

**2. Configurazione.** Modifica `/opt/obpmap/config.js`: paese, città, coordinate, fuso orario e così via (vedi la sezione seguente).

**3. Apri** `https://<tua-dashboard>/obpmap/`.

### 4.2 Installazione ADN con Docker (Traefik)

Per i server installati con [ADN-Install](https://github.com/ce5rpy/ADN-Install) (container `adn-traefik`, `adn-monitor`, …). Funziona su ADN 2021 (Grecia). Questa guida è scritta per **quella** installazione Docker (ADN-Install di Rodrigo, con Traefik). Altre installazioni Docker di ADN possono usare nomi diversi di container, rete o proxy: l'idea è la stessa (la mappa entra nella rete dei container ADN, il registratore parla con il container del Monitor e il tuo proxy manda `/obpmap` al container della mappa), ma i nomi vanno adattati. Se usi una di queste installazioni e riesci a farla funzionare, facci sapere come. La mappa gira come **progetto compose separato**, quindi `adn-docker update` non la tocca mai. Sull'host non si installa nulla e `install.sh` non si usa.

Cartella `/opt/obpmap-docker` (va bene qualsiasi posto):
```
docker-compose.obpmap.yml   da docker/
nginx.conf                  da docker/
recorder.py                 da recorder/   (non pubblico)
site/                       copia di web/, con il tuo config.js (copia config.example.js)
data/                       vuota; il registratore scrive qui history.json, stats.json, tops.json
```

1. Controlla il nome della rete dello stack ADN: `docker network ls | grep adn` (atteso `adn_adn`) e il nome del container del Monitor (`docker ps`, atteso `adn-monitor`). Se sono diversi, cambiali nel file compose (passo 5).
2. Scarica il progetto: `cd /opt && git clone https://github.com/hb9tvw/adn-obpmap.git adn-obpmap-src`
3. Crea le cartelle: `mkdir -p /opt/obpmap-docker/site /opt/obpmap-docker/data` e `cd /opt/obpmap-docker`
4. Copia i file (l'esempio Traefik **non** si copia, va in `dynamic.yml` al passo 7):
   ```bash
   cp -r /opt/adn-obpmap-src/web/* site/
   cp site/config.example.js site/config.js
   cp /opt/adn-obpmap-src/recorder/recorder.py ./recorder.py
   cp /opt/adn-obpmap-src/docker/docker-compose.obpmap.yml /opt/adn-obpmap-src/docker/nginx.conf .
   ls -l recorder.py docker-compose.obpmap.yml nginx.conf
   ```
5. Modifica `site/config.js` (numero del server, nome, città, coordinate, fuso orario, vedi sezione 5) e `docker-compose.obpmap.yml` (`OBP_SERVER_NAME`, `OBP_ALERT_LANG`, `TZ`).
6. Avvia: `docker compose -f docker-compose.obpmap.yml up -d`, poi controlla: `docker logs adn-obpmap-recorder --tail 5` e `ls -l /opt/obpmap-docker/data/`. Il log deve dire `history loaded: 0 buckets`, `stats loaded: 0 buckets` e `connected to ADN Monitor websocket`.
7. Prima fai un backup: `cp /opt/adn-docker/state/traefik/dynamic.yml /opt/adn-docker/state/traefik/dynamic.yml.bak`. Poi apri il file **vero** `/opt/adn-docker/state/traefik/dynamic.yml` (non l'esempio) e aggiungi i tre blocchi contrassegnati «ADDED for obpmap» nell'esempio completo [`docker/traefik-obpmap.example.yml`](docker/traefik-obpmap.example.yml): `obpmap-slash` sotto `middlewares:`, `obpmap` sotto `routers:` e `obpmap` sotto `services:`. Non aggiungere una seconda riga `http:`. Traefik rilegge il file da solo.
8. Apri `https://<il-tuo-host>/obpmap/`.

Da controllare:
- Il router deve avere una **`priority` più alta** del router che manda tutto il resto a `adn-monitor`.
- La pagina usa il `/ws` del Monitor sullo stesso host, che Traefik già serve.
- Il registratore raggiunge il Monitor dentro la rete Docker (`OBP_WS_HOST: adn-monitor`, `OBP_WS_PORT: "8080"`), non passando da Traefik.
- Aggiornamento: copia il nuovo `web/*` in `site/` (tieni il tuo `config.js`) e `recorder/recorder.py` sopra `recorder.py`, poi `docker compose -f docker-compose.obpmap.yml restart obpmap-recorder`.
- Log: `docker logs adn-obpmap-recorder` (deve dire: connected to ADN Monitor websocket).
- Dopo `adn-docker update` controlla che `https://<il-tuo-host>/obpmap/` risponda ancora. L'aggiornamento può rigenerare i file di Traefik: tieni una copia del tuo `dynamic.yml`. La mappa è un progetto compose separato e riparte da sola dopo un riavvio.

---

## 5. Configurazione (`config.js`)

`/opt/obpmap/config.js` contiene tutto ciò che riguarda il **tuo** server. Gli aggiornamenti non lo sovrascrivono mai. Le modifiche si vedono ricaricando la pagina, senza riavviare niente.

| Chiave | Esempio | Significato |
|---|---|---|
| `serverId` | `'2280'` | Numero sull'etichetta centrale e nei titoli. |
| `serverName` | `'ADN 2280'` | Nome nei riquadri e nei flussi. |
| `homeNetworkId` | `'22810'` | Facoltativo: il `NETWORK_ID` OBP con cui ti conoscono i partner (riquadro del centro). |
| `country`, `cc`, `city` | `'Switzerland'`, `'ch'`, `'Basel'` | Intestazione e centro. `cc` è il codice ISO di due lettere usato per la bandiera. |
| `lat`, `lon` | `47.56, 7.59` | Dove viene disegnata l'etichetta centrale. |
| `timeZone`, `tzLabel`, `locale` | `'Europe/Zurich'`, `'CH'`, `'de-CH'` | Fuso orario e formato di tutti gli orari della pagina. |
| `stacked` | `['2283','22812']` | `NETWORK_ID` degli OBP verso altri tuoi server nello stesso luogo, disegnati sopra e sotto il centro. |
| `locations` | `{'22210': ['it',41.9,12.5,'Italy','left']}` | Posizione di partner OBP che la mappa non conosce, oppure correzioni: codice, latitudine, longitudine, nome del paese, lato preferito del riquadro. Gli ID sconosciuti vengono messi nel loro paese, ricavato dalle prime 3 cifre. |
| `labels` | `{'22810': '2280'}` | Numero del server mostrato sulla pillola di un partner. Di solito un `NETWORK_ID` di 5 cifre mostra le prime 4 (20820 → 2082); impostalo quando è sbagliato. |
| `networkTitle`, `network` | vedi l'esempio | La scheda rete (sezione 6.3). Lista vuota = scheda nascosta. |
| `adnLiveUrl` | `'https://listen.adn.systems/'` | Pagina incorporata da `/obpmap/live/`. |
| `updateCheck` | `true` | Mostra "nuova versione disponibile" nel piè di pagina quando su GitHub c'è una versione più recente. `false` lo disattiva. |
| `footer` | `'ADN Systems 2280 · …'` | Testo del piè di pagina. |

---

## 6. Come attivare ogni funzione

### 6.1 Mappa in tempo reale, tabella e scheda di dettaglio
Funzionano appena Apache serve `/obpmap` sul sito della dashboard. Non serve altro.

### 6.2 Storico, classifiche e stato dei link (`obp-recorder`)
L'installatore ha già avviato il registratore. Per controllarlo:
```bash
systemctl status obp-recorder
journalctl -u obp-recorder -n 20     # deve dire: connected to ADN Monitor websocket
ls -l /opt/obpmap/data/              # history.json, stats.json, tops.json aggiornati ogni minuto
```
Le impostazioni sono in `/etc/systemd/system/obp-recorder.service`:
- `OBP_SERVER_NAME`: nome negli avvisi;
- `OBP_WS_PORT`: porta di ADN Monitor;
- `OBP_ALERT_LANG`: `en` o `it`;
- `OBP_WEEKLY`: `0` disattiva il riepilogo settimanale su Telegram;
- `OBP_NET_TGS`: avvisi di inizio net su Telegram: `auto` (di serie, i net del calendario), un elenco di talkgroup, o entrambi (`auto,22261`); vuoto = spento;
- `OBP_SMART_ALERTS`: `0` disattiva gli avvisi di silenzio, BCSQ e net;
- `OBP_WATCH`: nominativi e talkgroup che ricevono un avviso Telegram quando vanno in aria (`HB9TVW,22266`; al massimo ogni 30 minuti ciascuno); vuoto = spento;
- `OBP_NEWCALLS`: `1` manda i nuovi nominativi su Telegram (al massimo un messaggio all’ora, dopo la prima settimana);
- `OBP_WAKE`: ore (per esempio `3`): avviso Telegram quando **un qualsiasi** talkgroup torna attivo dopo almeno tante ore di silenzio; `0` = spento (di serie);
- `OBP_PING`: `0` disattiva il ping dei partner OBP (Qualità dei collegamenti);
- `OBPMAP_DIR`: cartella di installazione.

Dopo una modifica: `systemctl daemon-reload && systemctl restart obp-recorder`.

Il registratore si ricollega da solo quando ADN Monitor si riavvia.

### 6.3 Scheda rete con i tuoi altri server
Su **ognuno degli altri server**:
1. Installa adn-obpmap. Lì basta il registratore, ma l'installatore completo non fa danni.
2. Pubblica il suo `tops.json`, aggiungendo al suo sito Apache le righe facoltative `Alias /obpdata/tops.json …` di `system/apache-obpmap.conf`.

Sul **server che mostra la scheda**:
1. In `/opt/obpmap/netfetch.list` aggiungi una riga per server: `<id> <url del suo tops.json>`. Per esempio:
   ```
   2283 https://2283.adn.systems/obpdata/tops.json
   ```
2. In `config.js` compila `network`: una voce per server, compreso questo con `url: 'data/tops.json'`, e gli altri con `url: 'data/net/<id>.json'`.

Il cron `/etc/cron.d/obpmap-netfetch` copia i file ogni minuto.

### 6.4 Avvisi Telegram
1. Crea un bot con **@BotFather** e copia il suo **token**.
2. Scrivi un messaggio al bot (o aggiungilo a un gruppo), poi apri `https://api.telegram.org/bot<token>/getUpdates` per trovare il **chat_id**.
3. Crea il file di configurazione:
   ```bash
   sudo mkdir -p /etc/obpmap
   echo '{"token": "123456:ABC...", "chat_id": "-100123456789"}' | sudo tee /etc/obpmap/telegram.json
   sudo chown root:obprec /etc/obpmap/telegram.json && sudo chmod 640 /etc/obpmap/telegram.json
   sudo systemctl restart obp-recorder
   ```

Se il file non c'è, non viene inviato nessun avviso.

**Riepilogo settimanale.** Con lo stesso file, ogni **lunedì dalle 09:00** (ora del server) il registratore manda un riepilogo degli ultimi 7 giorni: chiamate, tempo di parlato, i 5 talkgroup e operatori più attivi, la disponibilità di ogni collegamento OBP e la quota BCSQ. Per disattivarlo aggiungi `Environment=OBP_WEEKLY=0` al servizio.

**Rapporto mensile.** Il **1° di ogni mese dalle 09:00** il registratore manda il riepilogo del mese appena finito.

**Avvisi intelligenti.** Oltre agli scollegamenti, il registratore segnala anche:
- un **silenzio insolito**: nessuna chiamata nell'ultima ora mentre a quell'ora di solito c'è traffico (dopo 3 settimane di dati), e quando il traffico riprende;
- un collegamento la cui **quota BCSQ cambia all'improvviso** (40 punti o più nelle ultime 6 ore rispetto alla settimana prima): di solito un cambio di instradamento da qualche parte nella rete;
- l'**inizio di un net**: di serie per i net del **calendario dei net**, alla loro ora abituale (`OBP_NET_TGS=auto`). Puoi anche aggiungere talkgroup a mano, `Environment=OBP_NET_TGS=auto,22261` (un avviso quando una chiamata parte dopo almeno 30 minuti di silenzio su quel talkgroup), oppure disattivarlo con `OBP_NET_TGS=`.

`Environment=OBP_SMART_ALERTS=0` disattiva gli avvisi di silenzio, BCSQ e net.

### 6.5 Pagina ADN Live e pulsanti 🎧
Funzionano subito su `/obpmap/live/`. Per cambiare la pagina incorporata, imposta `adnLiveUrl` in `config.js`.

### 6.6 App installabile
L'installatore crea `manifest.webmanifest` e le icone `icon-192.png` / `icon-512.png`, dal logo della dashboard più il numero del tuo server.

Se mancano le icone:
```bash
sudo apt install python3-pil fonts-dejavu-core
sudo rm -f /opt/obpmap/icon-*.png && sudo ./install.sh --update
```
Poi Chrome propone *Installa app*. Serve HTTPS.

### 6.7 Lingue
Non serve fare niente: il selettore compare da solo nella barra in alto. Per aggiungere o correggere una traduzione, modifica il dizionario in `web/i18n.js`. `{SRV}` sta per il numero del tuo server.

### 6.8 Voci nel menu della dashboard ADN Monitor
In `adn-monitor.yaml` aggiungi le voci a `nav_links`, poi riavvia il Monitor. Per trovare il file: `systemctl cat adn-monitor | grep ExecStart` (è il percorso dopo `-c`, per esempio `/opt/ADN-Monitor/monitor/adn-monitor.yaml`).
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

### 6.9 Pagina Insights e quadro condiviso
La pagina Insights funziona subito su `/obpmap/insights/` dopo l'aggiornamento (il registratore scrive `data/insights.json` ogni minuto; i primi numeri compaiono dopo qualche chiamata, la mappa del ritmo si riempie nel corso delle settimane). Puoi aggiungerla al menu della dashboard come le altre pagine (`url: "/obpmap/insights/"`).

**Partecipare al quadro condiviso** (facoltativo):
1. Attivalo sul tuo server: `sudo touch /opt/obpmap/federation.on`. Da quel momento `netfetch.sh` legge ogni 10 minuti l'elenco dei server che partecipano ([`servers.json`](servers.json) in questo repository) e i loro `insights.json`.
2. Per comparire tu stesso nell'elenco, chiedi a HB9TVW (gruppo sysop ADN su Telegram, o una issue su GitHub) indicando numero del server, nome, codice del paese e indirizzo della tua mappa (es. `https://NNNN.adn.systems/obpmap/`). Il tuo `data/insights.json` deve essere raggiungibile da internet (con la configurazione Apache standard lo è).

Per uscire, cancella `federation.on` e chiedi di essere tolto da `servers.json`.

---

## 7. Aggiornamento e disinstallazione

**Aggiornare.** Restano invariati `config.js`, `netfetch.list`, i dati e le impostazioni del servizio:
```bash
cd /opt/adn-obpmap-src && git pull && sudo ./install.sh --update
```

**Disinstallare:**
```bash
sudo systemctl disable --now obp-recorder
sudo rm -f /etc/systemd/system/obp-recorder.service /etc/cron.d/obpmap-netfetch
sudo rm -rf /opt/obpmap /etc/obpmap
sudo userdel obprec
```
Poi togli le righe `/obpmap` dal sito Apache e ricarica Apache.

---

## 8. Problemi frequenti

| Sintomo | Cosa controllare |
|---|---|
| "riconnessione…" e mappa vuota | `/ws` deve arrivare ad ADN Monitor. La mappa deve stare sullo **stesso sito Apache** della dashboard, e la dashboard stessa deve mostrare dati live. |
| Mappa ok, ma Attività, Flussi, Stato e classifiche restano "caricamento" | `journalctl -u obp-recorder`: verifica che la porta sia giusta (`OBP_WS_PORT`) e che `/opt/obpmap/data/*.json` si aggiorni ogni minuto e sia leggibile da Apache. |
| Un OBP non ha l'etichetta | Il suo `NETWORK_ID` non è conosciuto: aggiungilo in `locations` in `config.js`. |
| Orari sbagliati | `timeZone` e `locale` in `config.js`. |
| La scheda rete dice "no data" | `sudo -u obprec /opt/obpmap/netfetch.sh`, poi `ls /opt/obpmap/data/net/`. Verifica che gli URL di `netfetch.list` si aprano nel browser. |
| Nessun avviso Telegram | `/etc/obpmap/telegram.json` deve essere leggibile dal gruppo `obprec`; cerca "telegram error" in `journalctl -u obp-recorder`. |
| Nessun "Installa app" | Servono HTTPS e le icone (sezione 6.6). Il pulsante verde "Installa" **dentro** ADN Live installa l'app di ADN Live, non la tua: usa il menu del browser. |
| Pagina vecchia dopo un aggiornamento | Ricarica con Ctrl+F5, oppure chiudi e riapri la scheda sul telefono. |

---

## 9. File

```
web/                      → copiati in /opt/obpmap
  index.html              la pagina della mappa
  config.example.js       modello di config.js (le tue impostazioni)
  common.js               applica config.js alla pagina
  origin.js               puntini azzurri del paese dell'operatore
  health.js               Stato dei link
  tops.js                 Talkgroup e operatori più attivi
  details.js              scheda di dettaglio OBP
  network.js              scheda rete
  listen.js               pulsanti 🎧
  i18n.js                 17 lingue
  live/index.html         pagina ADN Live
  insights/index.html     pagina 📊 Insights
  manifest.template.webmanifest, sw.js   app installabile
recorder/
  recorder.py             obp-recorder (python3, solo libreria standard)
  netfetch.sh             copia il tops.json degli altri tuoi server
  netfetch.example.list   modello di netfetch.list
system/
  obp-recorder.service    servizio systemd
  obpmap-netfetch.cron    cron
  apache-obpmap.conf      righe da aggiungere ad Apache
tools/make_icons.py       crea le icone dell'app
tools/obp_probe.py        misura in sola lettura degli inoltri OBP
servers.json              server del quadro condiviso Insights
install.sh                installatore / aggiornamento
```

---

## 10. Ringraziamenti e licenza

- Scritto da **Gabriele Biscetti, HB9TVW**, presidente del Funk-Amateur-Club Basel **HB9CSR**, per la rete ADN Systems.
- L'idea di una mappa OpenBridge nasce dalla mappa di Antonios **SV0XAL**, ADN 2022 Grecia ([2022.adn.systems/openbridge](https://2022.adn.systems/openbridge)). Questo codice è stato scritto in modo indipendente e da zero. Antonios ha anche fatto notare che gli inoltri fermati dal BCSQ vanno separati dal TX vero: grazie!
- **ADN Monitor**, la dashboard accanto a cui gira questa mappa, è interamente opera di **Adán**: grazie di cuore.
- Grazie a **Rodrigo Pérez** per il collegamento `?tg=` in ADN Live, usato dai pulsanti 🎧, e a tutto il team di **ADN Systems**.
- Dati della mappa © **Natural Earth** (world-atlas), libreria **Leaflet**, bandiere **flagcdn.com**.

Rilasciato con [licenza MIT](LICENSE). 73!
