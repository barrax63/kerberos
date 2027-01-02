# Kerberos

A small phone system behind a FRITZ!Box. It sorts callers into whitelist, blacklist and everyone else, and decides per phone number and time of day what happens to them: ring the phone at once, a waiting queue with music, a menu, a hotline without end, or the voicemail.

The phone system is Asterisk 20. In the web UI you build the call flows, record announcements and maintain the lists, and see the call log, call details with a timeline, a live view and recordings. The interface speaks English and German. It follows the language of the browser, and a link at the bottom switches it.

![A call in Kerberos: timeline with caller, announcements, music and the ringing phone](docs/call.png)

| Call log | Call flow editor |
| --- | --- |
| ![List of calls with names, results and lists](docs/calls.png) | ![Blocks of a call flow: play, record, menu](docs/editor.png) |

The pictures show made up people and numbers.

- [How it fits together](#how-it-fits-together)
- [New installation](#new-installation)
- [Update](#update)
- [Backup and restore](#backup-and-restore)
- [Changing things](#changing-things)
- [Troubleshooting](#troubleshooting)
- [Uninstall](#uninstall)
- [Security](SECURITY.md)
- [License](#license)

## How it fits together

```text
Phone network ── FRITZ!Box ── asterisk (host network) ── internal phone (**610)
                                  │ helper socket, shared volumes
Browser ── HTTPS: Cloudflare, home network or your own proxy ── nginx ── web (Kerberos)
```

| Service | Task |
| --- | --- |
| `asterisk` | Asterisk 20, built from source, and the helper for the web UI |
| `web` | Kerberos. Unprivileged, read-only, no internet access |
| `nginx` | Limits requests, determines the visitor's address, delivers recordings |
| `cloudflared` | Tunnel to Cloudflare, if you choose [this way](#3-choose-how-to-reach-kerberos) |
| `caddy` | HTTPS in the home network, if you choose that way instead |

| Volume | Content |
| --- | --- |
| `asterisk_asterisk_config` | `/etc/asterisk`, including the lists (`listen.conf`) |
| `asterisk_asterisk_recordings` | Recordings |
| `asterisk_asterisk_logs` | Call log, call events, security log |
| `asterisk_asterisk_data` | Announcements, music and ads added in Kerberos |
| `asterisk_agent_storage` | Socket between `asterisk` and `web`, no data |
| `asterisk_caddy_data` | Certificate for the home network |

Reference for the configuration files and the security design: [config/README.md](config/README.md).

## New installation

### 1. Requirements

- Linux host in the same network as the FRITZ!Box, with Docker Engine and the Compose plugin. Runs on a Raspberry Pi 5
- FRITZ!Box with a phone number for Asterisk. **Asterisk answers every call to this number**, so do not use one that other phones should ring for directly
- Authenticator app for the second factor

Made for the FRITZ!Box in Germany, but the country can be changed under *Setup → Country and deletion period*. It is guessed from the time zone and says what numbers without a country code mean.

### 2. FRITZ!Box

1. **Telephony → Telephony Devices → Configure New Device → Telephone → LAN/WLAN (IP telephone)**
2. User name `asterisk`, and a long random password.
3. For incoming calls, select only the number meant for Asterisk. For more than one number see [Several phone numbers](#several-phone-numbers).
4. Note the internal number of the phone that should ring. Kerberos starts with `**610`, the first cordless phone. For another one see [Changing things](#call-flows).

Do not forward any port in the FRITZ!Box.

### 3. Choose how to reach Kerberos

Kerberos always needs HTTPS. You can change the way later, all settings stay.

| | Reachable | You need |
| --- | --- | --- |
| a) Cloudflare | from everywhere | Cloudflare account with a domain |
| b) Home network | at home, or from outside over the VPN of the FRITZ!Box | nothing |
| c) Your own reverse proxy | as your proxy decides | Reverse proxy with HTTPS on this host |

#### a) Cloudflare

1. Zero Trust dashboard → **Networks → Tunnels** → create a tunnel of type Cloudflared and copy its token.
2. Add a public hostname to the tunnel with the service `http://nginx:8080`.
3. For the domain, turn on **SSL/TLS → Edge Certificates → Always Use HTTPS**.
4. Recommended: put a Cloudflare Access policy in front of the hostname. Then only people you allow see the login page at all.
5. In `.env` (step 5), enter the token as `CLOUDFLARED_TUNNEL_TOKEN`.

#### b) Home network

1. In the FRITZ!Box under **Home Network → Network**, let the host always have the same IPv4 address.
2. In `.env` (step 5), leave `CLOUDFLARED_TUNNEL_TOKEN=` empty and enter this address:

   ```bash
   COMPOSE_FILE=docker-compose.yml:docker-compose.lan.yml
   KERBEROS_ADDRESS=192.168.178.10
   ```

   A name like `raspberrypi.fritz.box` works as well, but then only the name, not the address. If port 443 is taken, set `KERBEROS_PORT`.
3. Open `https://192.168.178.10` after the start. The browser warns, because it does not know the certificate. To get rid of the warning, copy the certificate from the host and install it on your devices as a trusted authority:

   ```bash
   docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt kerberos.crt
   ```

Do not forward the port in the FRITZ!Box. For access from outside, use its WireGuard VPN. On a server with a public address, use a) or c): Docker opens published ports past UFW.

#### c) Your own reverse proxy

1. In `.env` (step 5), leave `CLOUDFLARED_TUNNEL_TOKEN=` empty and enter:

   ```bash
   COMPOSE_FILE=docker-compose.yml:docker-compose.proxy.yml
   ```

2. Point the proxy to `http://127.0.0.1:8080`, or the port from `KERBEROS_PORT`. Only programs on this host can reach it.
3. The proxy must pass on `Host`, and add the visitor's address to `X-Forwarded-For`, otherwise all visitors share one login lock. Caddy does both by itself:

   ```text
   kerberos.example.org {
       reverse_proxy 127.0.0.1:8080
   }
   ```

   nginx needs this:

   ```nginx
   location / {
       proxy_pass http://127.0.0.1:8080;
       proxy_set_header Host $http_host;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header X-Forwarded-Proto $scheme;
       client_max_body_size 6m;
   }
   ```

### 4. Get the code

```bash
git clone https://github.com/barrax63/kerberos.git
cd kerberos
cp .env.example .env
chmod 600 .env
```

### 5. Fill in `.env`

| Variable | Value |
| --- | --- |
| `TZ` | Time zone |
| `CLOUDFLARED_TUNNEL_TOKEN` | Way a): token of the tunnel. Otherwise empty |
| `COMPOSE_FILE` | Ways b) and c): selects the way, see step 3 |
| `KERBEROS_ADDRESS` | Way b): address or name of this host |
| `KERBEROS_PORT` | Ways b) and c): another port, if the usual one is taken |

To change the way later, edit these lines and run `docker compose up -d --remove-orphans`. Coming from Cloudflare, also run `docker compose rm -sf cloudflared`.

### 6. Firewall

With UFW, let the FRITZ!Box reach Asterisk. Replace the address with that of your FRITZ!Box:

```bash
sudo ufw allow from 192.168.178.1 to any port 5060 proto udp comment 'asterisk sip'
sudo ufw allow from 192.168.178.1 to any port 10000:20000 proto udp comment 'asterisk rtp'
```

The web UI needs no rule.

Without a firewall on the host, port 5060 is reachable from your home network. Asterisk only takes calls from the address of the FRITZ!Box. Never make this port reachable from the internet.

### 7. Start

```bash
docker compose pull      # ready-made images for amd64 and arm64, for example a Raspberry Pi
docker compose up -d
docker compose ps        # all services must become "healthy"
```

Then create your login. The link for this is in the log, works once, and belongs to nobody else:

```bash
docker compose logs web | grep address/first | tail -1
```

Put the address of your Kerberos in front of it, open it in the browser, and choose user name, password and authenticator app.

### 8. Connect and check

1. Open Kerberos and log in with password and TOTP code.
2. *Setup → Lines → +*: enter the address of the FRITZ!Box, and user name and password of the IP telephone. Then *Publish*, with a fresh TOTP code.
3. **Administration**: "Connected" to the FRITZ!Box, and a response time after about half a minute.
4. Call from a mobile phone. The internal phone must ring, and the call appears under *Live* and *Calls*.
5. Put the mobile number on the blacklist and call again. The call must end at once, and the internal phone must stay silent. Remove the number afterwards.

## Update

Take a [backup](#backup-and-restore) first. An update interrupts running calls for a few seconds.

```bash
git pull
# New or removed variables? ">" is new, "<" is only in your .env, for example your choice from step 3.
diff <(grep -oE '^[A-Z0-9_]+' .env | sort) <(grep -oE '^[A-Z0-9_]+' .env.example | sort)

docker compose pull
docker compose up -d
docker compose restart nginx             # reads nginx/nginx.conf only at start
docker compose ps
```

Lists, recordings and logs stay. You have to log in again, because sessions end with every restart.

The images are built anew once a month with the current Asterisk 20 and all security updates. So run `docker compose pull && docker compose up -d` from time to time, even without `git pull`.

To build the images yourself instead, for example after changing the code, use `docker compose build --pull` in place of `docker compose pull`. Compiling Asterisk takes a while.

### Which configuration wins?

At every start the container copies the files from `config/` and `data/` in the image into the volumes, but **only files newer than the ones already there**. `extensions.conf`, `musiconhold.conf`, `pjsip.conf` and the two `cel` files always come from the image, because Kerberos depends on them. So a change from `git pull` arrives, and a file you copied into the container by hand stays until the repository has a newer one. Files that are only in the volume, such as `listen.conf` and the configuration from Kerberos in `kerberos/`, are never replaced by the image.

If a change does not arrive, copy the file yourself, for example `docker compose cp config/rtp.conf asterisk:/etc/asterisk/`, and restart the container.

### Back to the previous version

```bash
git log --oneline -5
git checkout <commit>
docker compose build && docker compose up -d
```

Without building: every image also has a tag with the first seven characters of its commit. Put it in place of `latest` at `image:` in `docker-compose.yml`, then `docker compose pull && docker compose up -d`.

An older version cannot read a configuration that was published with a newer one. So take a [backup](#backup-and-restore) before the update, and restore the volume `config` from it when going back.

Return to the current version with `git checkout main`.

## Backup and restore

*Setup → Backup* downloads setup, call lists and announcements as one file, *Import* reads it again, also on another installation. Announcements and numbers are added to the existing ones, the setup becomes the draft. Passwords, recordings, users and the mailbox are not in it. For these, back up the volumes as follows.

Back up `.env` and four volumes. `data` holds the announcements recorded in Kerberos. The backup contains passwords, phone numbers and voices, so keep it in a safe place. The certificate for the home network is not part of it, a new host creates its own.

```bash
mkdir -p ~/asterisk-backup && chmod 700 ~/asterisk-backup
cp .env ~/asterisk-backup/env
for v in config data recordings logs; do
  docker run --rm -v asterisk_asterisk_$v:/v:ro -v ~/asterisk-backup:/b busybox tar czf /b/$v.tar.gz -C /v .
done
```

Restore, also on a new host after steps 4 and 6 of the installation. This overwrites what is in the volumes:

```bash
cp ~/asterisk-backup/env .env
docker compose pull
docker compose down
docker compose up --no-start
for v in config data recordings logs; do
  docker run --rm -v asterisk_asterisk_$v:/v -v ~/asterisk-backup:/b:ro busybox tar xzf /b/$v.tar.gz -C /v
done
docker compose up -d
```

The lists alone can also be downloaded in Kerberos under *Call lists → Backup*. Put them back with:

```bash
docker compose cp listen.conf asterisk:/etc/asterisk/listen.conf
```

## Changing things

### Whitelist and blacklist

In Kerberos, under *Call lists* or directly from the call log. Changes apply from the next call on.

### Further users

*Administration → Users and roles → +* creates an invitation link. It works once, for 48 hours. The person sets the password and the authenticator app, nobody else sees them.

| Role | |
| --- | --- |
| Administrator | everything |
| Operator | calls, recordings, the lists and the switches |
| Viewer | calls only |

Inviting somebody again resets password and second factor. Role changes and removal end all sessions of that user at once.

### How long calls and recordings are kept

Calls, recordings and voicemail messages are deleted after 90 days. *Setup → Country and deletion period* changes this, from 7 days to never. Kerberos looks once an hour, for the first time one hour after the start, and notes in the security log how many were deleted.

To delete everything at once, use *Administration → Danger zone*. It clears the call log, or deletes all recordings together with all voicemail messages. Both need the role administrator and a fresh TOTP code, cannot be undone, and are not possible during a call.

### E-mail on new voicemail and recordings

*Setup → E-mail for messages and recordings*: recipients, and a mailbox that sends the message (SMTP server, port 465 or 587, user name, password). Many providers require an app password for this. Try it with *Send test message*.

The Asterisk container sends the e-mail, always encrypted. If that fails, it tries again for one day, the panel shows the reason. *Attach the sound file* puts the recording into the e-mail, so it leaves your network and stays in the mailbox. Recordings longer than about eight minutes are too large for most mailboxes, the e-mail then only contains the link.

Recordings are sent if you choose so in the call flow: the block *Record* has the option *Send the recording by e-mail*. If a phone rings after it, the conversation is sent as well, the editor points that out.

### Lost password or authenticator

Another administrator can invite you again under *Administration → Users and roles*. If you are the only one, remove your login on the server. After that a new setup link is in the log, all settings stay:

```bash
docker compose exec -u asterisk:10001 asterisk python3 /usr/local/share/web-agent/benutzer.py remove <name>
docker compose restart web
docker compose logs web | grep address/first | tail -1
```

Installations with `WEB_PASSWORD_HASH` and `WEB_TOTP_SECRET` in `.env` keep that login. Delete `WEB_USER` and these two from `.env` and run `docker compose up -d` to switch to a login created in the browser.

### FRITZ!Box password or address

In Kerberos under *Setup → Lines*. Publishing waits up to 20 seconds for the lines to log in to the FRITZ!Box. If one does not, the previous version stays active.

### Several phone numbers

Kerberos shows which number was called. This needs one IP telephone on the FRITZ!Box per number, up to five:

1. FRITZ!Box: create another IP telephone as in [step 2](#2-fritzbox), for example `asterisk2`, with its own password and only the additional number for incoming calls. The first one keeps only its own number, otherwise both answer.
2. Kerberos: *Setup → Lines → +*, enter name, user name and password, then publish.
3. Call each number once.

What callers hear can differ per number, see [Who gets what](#who-gets-what-and-when).

If you only want Asterisk to answer more numbers and do not need to tell them apart, select them all in the first IP telephone.

### Another phone system

Besides the FRITZ!Box, or instead of it, Kerberos can register at up to two more phone systems or SBCs in your home network. Phones of all of them can ring together.

1. On the other phone system, create a SIP account for Kerberos. **Do not allow it to call outside numbers.** Kerberos only accepts internal numbers with two to four digits, but cannot know what the other system makes of them.
2. Kerberos: *Setup → Lines → Another phone system*, enter a name and its fixed IPv4 address in the home network.
3. *Setup → Lines → +*: choose the phone system, enter user name and password of the account.
4. *Setup → House phones → +*: choose the phone system, enter the internal number of the phone. Use it in a call flow and publish.
5. Firewall: allow its address as in [step 6](#6-firewall).

It must take registrations by user name and password over UDP and offer G.722 or G.711. A provider on the internet or phones that register directly at Kerberos are not supported.

### Who gets what, and when

In Kerberos under *Setup → Who gets what*. For the whitelist, the blacklist and everyone else you choose a call flow: straight through, waiting queue, hotline or voicemail. *Rule for one number* sets this separately for one phone number, all others follow the common rule.

*Times* defines when something else applies, each with its own choice of flows. There are three kinds:

| Kind | Example |
| --- | --- |
| Every week | "Night, 22:00 to 07:00". A time that passes midnight belongs to the day on which it starts |
| On certain days | "Holidays, 24 to 26 December 2027". Applies around the clock, for up to 40 periods |
| By hand, with a switch | "On vacation". See below |

If two times overlap, the upper one counts. New switches go to the top, followed by certain days. The time zone is `TZ` in `.env`.

### Switches

*Create a switch* on the overview leads through it, as long as there is none. Once published, a switch is on the overview. Turn it on for an hour, until midnight, until a point in time or until you turn it off. It applies from the next call on, even while somebody is on the phone, and needs neither publishing nor a TOTP code. Administrators and operators can use it. While one is on, every page says so, and the security log notes who changed it. A restart does not change a switch.

Use it like any other time: under *Who gets what*, or in the block *Switch* by time of day.

The **voicemail** plays an announcement and a tone, then records until the caller hangs up, presses # or is silent for 8 seconds. Messages are in the call log and under *Recordings*.

### Call flows

In Kerberos under *Setup*. Every flow is a list of building blocks. *New call flow* starts an empty one, the icons on a flow edit, copy or delete it. Blocks can be dragged or moved with the arrows, and a menu or a repetition contains blocks itself.

| Block | |
| --- | --- |
| Play | announcements, or a playlist for a number of titles, for minutes or until the maximum length |
| Ring house phone | rings one or more internal phones at once. The caller hears the ringing tone or a playlist. *Busy* can have its own path |
| Menu | the caller presses a key, each key has its own blocks, as do *no key* and *wrong key*. *Back to the menu* returns to it |
| Switch | different paths by time of day, list, called number or chance |
| Another call flow, Hang up | continues with another flow; ends the call |
| Voicemail | tone, then records a message. Ends a running recording of the call |
| Pause | silence |
| Repeat | plays its blocks several times or until the maximum length |
| Record | records the call from here on, and sends the recording by e-mail if you like |

Kerberos checks the flow while you edit it, for example that callers are told before they are recorded. Before a voicemail this notice must come after the last ringing. The maximum length of a flow does not end a conversation once somebody has picked up, and has its own blocks for what comes then.

1. *Save as draft*. Nothing changes for callers yet.
2. Choose the flow under [Who gets what](#who-gets-what-and-when).
3. *Publish* shows the differences and asks for a fresh TOTP code. The change applies from the next call on. This is not possible while a call is running.

If Asterisk does not accept the new version, the previous one stays active. The last 50 versions are kept and can be brought back as a draft. *Backup* and *Import* save and load everything as a file, see [Backup and restore](#backup-and-restore).

The internal phones are listed under *House phones*. The FRITZ!Box shows their numbers under **Telephony → Telephony Devices**. Numbers that would dial out are refused.

### Trying out a call flow

*Try it out* at the top of the editor plays through an imagined call: who calls, when, which keys they press, whether somebody answers. The blocks it passes are highlighted. It also works with changes you have not saved yet. It does not measure time, so the maximum length only matters where a flow would never end.

*Keep as test case* remembers the result, for example "Nothing rings on vacation". When a later change leads to something else, Kerberos warns you before publishing. It also warns when a phone still rings after the voicemail, which is usually a forgotten *Hang up*. Warnings do not prevent publishing.

### Other configuration files

Edit the file in `config/` and commit it, then `docker compose build && docker compose up -d`.

`config/extensions.conf` only holds the fixed helper routines. The flows themselves are generated at every start and with every publication into `/etc/asterisk/kerberos/`, so changes to those files are lost.

### Playlists

*Setup → Playlists*. A list contains music, ads and announcements. If a phone is not picked up in time, music stops at once, but an ad or announcement that is playing finishes first. They play in order, or shuffled without repetition: either whole songs, each caller starting with a different one than the caller before, or all parts of all songs mixed. In between, up to four groups can be mixed in, for example an ad after every title, or "You are caller number three" after every second one. A title can consist of several files that always play together.

A list can be used in several flows and blocks. Within a call it continues where it stopped.

### Announcements, music and ads

Kerberos starts without announcements, only with the tone for the voicemail. Until you add some, all calls ring straight through and the blacklist is turned away.

In Kerberos under *Announcements*: listen to all of them, record new ones with the microphone (*Record*) or upload a file (*Upload*), any format the browser can play, up to two minutes. Kerberos removes silence at the edges, adjusts the volume and converts the file.

A new recording is not used anywhere yet:

- Announcement: *Setup*, edit the flow, choose it there, then publish.
- Music, ads and queue positions: put them into a playlist under *Setup → Playlists* and choose the list in the flow, then publish.

If the announcement tells callers that they are being recorded, choose *Announcement that mentions the recording*. Recording flows require one.

- Music: upload a file with the type *Music*. Up to 200 seconds are used and cut into parts. Use only music you are allowed to play to callers.


Everything that is not in use can be deleted. Existing files are never overwritten, so older versions of the configuration still sound the same.

## Troubleshooting

Start with the state and the logs:

```bash
docker compose ps
docker compose logs --tail 50
docker compose exec asterisk asterisk -rx "pjsip show registrations"   # must say "Registered"
docker compose exec asterisk asterisk -rvvv                            # live console, leave with "exit"
```

| Symptom | Check |
| --- | --- |
| Compose does not start: `… must be set in .env` | The named variable is missing or empty |
| Calls do not arrive | Registration (above), firewall rules for UDP 5060, number assigned to the IP telephone. The log shows `PFAD …` for every call that arrives |
| Registration fails | User name, password and address in Kerberos under *Setup → Lines* |
| Call connects but there is no sound | Firewall rule for UDP 10000–20000 |
| Caller hears silence instead of music | `asterisk -rx "moh show classes"` must list classes named `warte-<letters>-1` to at least `-12` |
| Whitelist or blacklist has no effect | The log line `PFAD …` shows the number as Asterisk sees it. It must match the list entry |
| "Asterisk did not accept the new setup" | `docker compose logs asterisk`. An old `extensions.conf` in the volume lacks the `#include` at the end, see [Which configuration wins?](#which-configuration-wins) |
| Cloudflare error page 502 or 1033 | `docker compose ps`. 1033: `cloudflared` is not connected, check the token. 502: public hostname must point to `http://nginx:8080` |
| Home network: the browser shows an empty page or a connection error | Use exactly the address from `KERBEROS_ADDRESS`, with `https://` in front |
| "Kerberos is not set up yet" | Open the link from `docker compose logs web \| grep address/first \| tail -1` |
| "The login in the .env is incomplete" | `docker compose logs web` names the invalid variable |
| "Zu viele Versuche" | Wait, or lift the lock with `docker compose restart web` |
| TOTP code is always wrong | The clocks of phone and host must agree: `timedatectl` |
| Lost password or authenticator | See [above](#lost-password-or-authenticator) |
| No internet | Calls and lists keep working. Kerberos is only reachable if you chose the home network |

## Uninstall

```bash
docker compose down                 # stops everything, keeps all data
docker compose down -v --rmi all    # also deletes lists, recordings, logs and images for good
```

Then remove the firewall rules, the IP telephone on the FRITZ!Box and the tunnel at Cloudflare, if you have one.

## Legal note

Recording a call without telling the caller can be a criminal offence, in Germany under § 201 StGB. Kerberos therefore insists on an announcement before every recording, but it cannot check what you say in it. People who pick up the internal phone have to know about a recording as well. Calls, phone numbers and recordings are deleted after 90 days, unless you choose another period.

## License

Copyright (C) 2026 barrax63

Kerberos is free software under the [GNU Affero General Public License](LICENSE), version 3 or later. It comes without any warranty. Anyone who runs a modified version for others has to offer them its source code, the link for this is in the sidebar (`SOURCE` in `web/static/app.js`).

The image for the phone system contains [Asterisk](https://www.asterisk.org), which is licensed under the GPL version 2. The `Dockerfile` downloads its source code and changes two files, `main/file.c` and `apps/app_record.c`. Kerberos runs as a separate program next to it. The ready-made image contains the compiled version. `docker compose exec asterisk asterisk -V` shows its number, the matching source code is at `https://downloads.asterisk.org/pub/telephony/asterisk/releases/asterisk-<version>.tar.gz`, and the changes are in the `Dockerfile` of the commit the image is tagged with. Asterisk, FRITZ!Box and Cloudflare are trademarks of their owners, this project is not affiliated with them.
