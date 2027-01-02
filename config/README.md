# Configuration Files

Reference for the Asterisk configuration in this directory, which is baked into the image, and for the design of the web UI. Installation, update and backup: [README](../README.md).

## Configuration Files

### extensions.conf

Fixed helper routines of the dialplan: lists, call log, display on the phone, music rounds. At the end it includes `kerberos/ablaeufe.conf` with the call flows.

### kerberos/ (only in the volume)

The configuration edited in Kerberos under *Setup*. `web/anlage.py` checks it and translates it, used by both the web UI and the helper in the Asterisk container:

| File | |
| --- | --- |
| `aktiv.json`, `versionen/<n>.json` | active version and the last 50, never changed afterwards |
| `entwurf.json` | the draft, if there is one |
| `ablaeufe.conf`, `musik.conf` | generated, included by `extensions.conf` and `musiconhold.conf` |
| `ansagen.json` | names and texts of own announcements. The sound files are in the volume `asterisk_data` under `sounds/de` |
| `post.json`, `post-zugang.json`, `post-stand.json` | e-mail settings, mailbox password (only readable for Asterisk), last result |
| `schalter.conf` | until when each switch is on, as Unix time. Read by the dialplan with every call, applies at once, not part of a version |
| `system.json` | country and how long calls and recordings are kept. Applies at once, not part of a version |
| `zugang.json` | passwords of the lines, only readable for Asterisk. The configuration refers to them by an id |
| `anschluesse.conf` | generated, included by `pjsip.conf`. Contains the passwords, only readable for Asterisk |

Without `aktiv.json` the start creates version 1 from `DEFAULT` in `anlage.py`. A flow consists only of these blocks: announcement, playlist, pause, ring, record, menu, back to menu, repeat, voicemail, switch, other flow, hang up.

Tests: `python3 -m unittest discover web`

### listen.conf

Whitelist and blacklist for incoming calls, one `+49... = Name` per line in E.164 format. The name is required. Without the file, every caller is treated as unknown. Changes apply from the next call on, no reload needed.

The file in the `asterisk_config` volume is the original. Maintain it with the web UI (see below), which rewrites the whole file, so your own comments are lost.

Back up and restore:

```bash
docker compose cp asterisk:/etc/asterisk/listen.conf ./config/listen.conf # backup
docker compose cp ./config/listen.conf asterisk:/etc/asterisk/listen.conf # restore, overwrites changes made in the UI
```

`config/listen.conf` is ignored by Git and Docker. The format is described in `listen.conf.example`.

### pjsip.conf

Only the SIP transport. At the end it includes `kerberos/anschluesse.conf` with the lines entered in Kerberos.

## Web UI ("Kerberos")

Languages: the code contains German texts in `tr("…")` (Python) and ``tr`…` `` (`app.js`), `web/en.json` translates them. The unit tests fail if a translation is missing or no longer needed. Names and announcements entered by users are never translated. E-mails are sent in the language in which they were set up.

Path of a request: HTTPS in front → `nginx` (limits, visitor address) → `web`. In front is one of these, chosen with `COMPOSE_FILE`:

| | In front of nginx | Published port | Visitor's address from |
| --- | --- | --- | --- |
| `docker-compose.yml` alone | Cloudflare edge → `cloudflared` | none | `CF-Connecting-IP` |
| with `docker-compose.lan.yml` | `caddy`, own certificate | 443, IPv4 | `X-Forwarded-For` |
| with `docker-compose.proxy.yml` | your proxy | 8080 on 127.0.0.1 | `X-Forwarded-For` |

Only the header of the chosen way counts (`nginx/visitor/`). Otherwise visitors could make up an address and get around the login lock.

Setup: [README, New installation](../README.md#new-installation).

What protects the UI:

- The `web` container runs unprivileged and read-only without capabilities or internet access. It cannot read the passwords of the lines, change files or reach the Asterisk console. Changes go through `agent.py` in the Asterisk container, which accepts only a few fixed, validated requests on a socket.
- `cloudflared` or `caddy` reach nginx only, neither `web` nor any secrets of the other services.
- nginx limits requests, connections, sizes and methods per visitor.

Authentication, authorization and accounting follow OWASP ASVS / Cheat Sheets and NIST SP 800-63B-4 (AAL2):

| | |
| --- | --- |
| Password | scrypt hash (N=2^14, r=8, p=5), at least 15 characters |
| Second factor | TOTP, mandatory, asked for after the password, every code works once |
| Guessing | 5 failures lock an address (IPv6: its /64) for one minute, doubling up to one hour. After 100 failures in a row on a name, attempts from anywhere are slowed down, whether the name exists or not |
| Sessions | random 256 bit token, only its hash is kept, `__Host-` cookie. End after 1 hour without use or 24 hours, and on every restart. Background refreshes do not count as use |
| Authorization | every address requires one right (`GET_RIGHTS`, `POST_RIGHTS` in `server.py`), unknown addresses are denied. Three roles bundle the rights. The web process itself has no write access |
| Further users | invitation with a random token, only its hash is stored, valid once for 48 hours. Files: `kerberos/benutzer.json`, readable only for Asterisk and the web UI |
| Configuration | checked by the web UI and again by the helper. Only fixed blocks, never free dialplan, and only internal FRITZ!Box numbers without speed dials (`**7…`), and on other phone systems two to four digits without a leading 0 and without 11x. The addresses must be in the home network. Calls are only accepted from these addresses, with the password of the line. Publishing needs a fresh TOTP code. Passwords can be set but never shown |
| Accounting | `/var/log/asterisk/kerberos-audit.log` (JSON, UTC): logins, lockouts, list, user and configuration changes, opened, downloaded and deleted recordings, listening in. Written by the helper, the web process can only append through it. Rotated at 5 MB, 5 files. Also on the administration page and in `docker compose logs web` |

## Recordings

They are in the volume `asterisk_recordings`, in the container under `/opt/asterisk/recordings`. Play and download them in the web UI, or copy all of them:

```bash
docker compose cp asterisk:/opt/asterisk/recordings ./recordings
```

## Verification

After starting the container:

```bash
# Check loaded modules
docker compose exec asterisk asterisk -rx "module show"

# Check codecs (should show only alaw, ulaw, g722)
docker compose exec asterisk asterisk -rx "core show codecs"

# Check PJSIP registration
docker compose exec asterisk asterisk -rx "pjsip show endpoints"
docker compose exec asterisk asterisk -rx "pjsip show registrations"
```
