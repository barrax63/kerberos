# =============================================================================
# Stage 1: Builder - compile and install Asterisk 20 on Debian 12 (bookworm)
# =============================================================================
FROM debian:bookworm-slim AS builder

# Track the latest Asterisk 20 LTS release. Override with
# --build-arg ASTERISK_VERSION=20.x.y to pin a specific release.
ARG ASTERISK_VERSION=20-current

# Non-interactive apt
ENV DEBIAN_FRONTEND=noninteractive

# Build dependencies and useful tools for the build process
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
        build-essential \
        git \
        wget \
        libxml2-dev \
        libncurses5-dev \
        libsqlite3-dev \
        uuid-dev \
        libjansson-dev \
        libssl-dev \
        libedit-dev \
        ca-certificates \
        curl \
        iproute2 \
        net-tools \
        procps && \
    rm -rf /var/lib/apt/lists/*

# Build Asterisk in /usr/src (as in your guide)
WORKDIR /usr/src

# Download, extract, build, and install Asterisk plus sample configs & init scripts
RUN wget "https://downloads.asterisk.org/pub/telephony/asterisk/asterisk-${ASTERISK_VERSION}.tar.gz" && \
    tar xf "asterisk-${ASTERISK_VERSION}.tar.gz" && \
    cd asterisk-20.* && \
    # install_prereq shells out to apt-get install; the apt cache was purged in
    # the previous layer, so it must be refreshed before it runs.
    apt-get update && \
    # Install additional script dependencies (force apt-get, not aptitude)
    ASTERISK_PREFER_APTITUDE=no contrib/scripts/install_prereq install && \
    # Asterisk collects 32 KB before it writes to a recording, a full second of
    # wav16. Smaller buffer, so that listening in live is not that far behind.
    sed -i 's/ast_malloc(32768)/ast_malloc(4096)/; s/_IOFBF, 32768)/_IOFBF, 4096)/' main/file.c && \
    grep -q '_IOFBF, 4096)' main/file.c && \
    # Record drops to 8 kHz as soon as it listens for silence. Keep 16 kHz, otherwise
    # voicemails sound muffled.
    sed -i 's/ast_set_read_format(chan, ast_format_slin)/ast_set_read_format(chan, ast_format_slin16)/; s/sildet = ast_dsp_new();/sildet = ast_dsp_new_with_rate(16000);/' apps/app_record.c && \
    grep -q 'chan, ast_format_slin16)' apps/app_record.c && grep -q 'ast_dsp_new_with_rate(16000)' apps/app_record.c && \
    # Configure the build
    ./configure && \
    # Build menuselect binary/options
    make menuselect.makeopts && \
    # Disable modules for lean IVR-only build (keeping only PJSIP + alaw/ulaw/g722)
    menuselect/menuselect \
      --disable BUILD_NATIVE \
      --disable res_config_pgsql \
      --disable res_config_ldap \
      --disable res_config_odbc \
      --disable res_odbc \
      --disable res_odbc_transaction \
      --disable func_odbc \
      --disable cdr_pgsql \
      --disable cel_pgsql \
      --disable cdr_odbc \
      --disable cel_odbc \
      --disable cdr_tds \
      --disable cel_tds \
      --disable cdr_radius \
      --disable cel_radius \
      --disable res_calendar_icalendar \
      --disable res_calendar_ews \
      --disable res_calendar_caldav \
      --disable res_calendar_exchange \
      --disable app_jack \
      --disable chan_alsa \
      --disable format_ogg_vorbis \
      --disable res_phoneprov \
      --disable chan_sip \
      --disable chan_iax2 \
      --disable chan_mgcp \
      --disable chan_skinny \
      --disable chan_unistim \
      --disable chan_ooh323 \
      --disable chan_dahdi \
      --disable chan_mobile \
      --disable chan_console \
      --disable app_voicemail \
      --disable app_directory \
      --disable app_minivm \
      --disable app_confbridge \
      --disable app_meetme \
      --disable app_queue \
      --disable app_agent_pool \
      --disable app_chanspy \
      --disable res_parking \
      --disable res_fax \
      --disable res_fax_spandsp \
      --disable app_celgenuserevent \
      --disable app_morsecode \
      --disable app_getcpeid \
      --disable app_adsiprog \
      --disable app_alarmreceiver \
      --disable app_amd \
      --disable app_festival \
      --disable app_dictate \
      --disable app_dumpchan \
      --disable app_externalivr \
      --disable app_followme \
      --disable app_forkcdr \
      --disable app_page \
      --disable app_sms \
      --disable app_speech_utils \
      --disable app_test \
      --disable app_zapateller \
      --disable res_ari \
      --disable res_ari_applications \
      --disable res_ari_asterisk \
      --disable res_ari_bridges \
      --disable res_ari_channels \
      --disable res_ari_device_states \
      --disable res_ari_endpoints \
      --disable res_ari_events \
      --disable res_ari_mailboxes \
      --disable res_ari_model \
      --disable res_ari_playbacks \
      --disable res_ari_recordings \
      --disable res_ari_sounds \
      --disable res_http_websocket \
      --disable res_hep \
      --disable res_hep_pjsip \
      --disable res_hep_rtcp \
      --disable res_snmp \
      --disable res_corosync \
      --disable res_xmpp \
      --disable chan_motif \
      --disable codec_ilbc \
      --disable codec_lpc10 \
      --disable codec_speex \
      --disable codec_opus \
      --disable codec_silk \
      --disable codec_siren7 \
      --disable codec_siren14 \
      --disable codec_g726 \
      --disable codec_adpcm \
      --disable codec_gsm \
      --disable codec_resample \
      --disable codec_dahdi \
      --disable format_g719 \
      --disable format_g723 \
      --disable format_g726 \
      --disable format_g729 \
      --disable format_siren7 \
      --disable format_siren14 \
      --disable format_sln \
      --disable format_vox \
      --disable format_ilbc \
      --disable format_h263 \
      --disable format_h264 \
      menuselect.makeopts && \
    # BUILD_NATIVE optimizes for the processor of the machine that builds. The published image has to
    # run on others as well, where Asterisk would stop with "Illegal instruction".
    ! grep '^MENUSELECT_CFLAGS=.*BUILD_NATIVE' menuselect.makeopts && \
    # Compile using all available CPU cores
    make -j"$(nproc)" && \
    # Install the compiled binaries and modules
    make install && \
    # Create minimal config directories (no samples)
    mkdir -p /etc/asterisk && \
    # Install startup scripts / system integration
    make config && \
    # Refresh runtime linker cache
    ldconfig && \
    # Clean up build sources to keep builder stage smaller
    cd /usr/src && \
    rm -rf asterisk-20.* asterisk-${ASTERISK_VERSION}.tar.gz

# The same for everything that came along: no AVX (amd64) and no SVE (arm64), not every processor has them.
RUN objdump -d /usr/sbin/asterisk /usr/lib/libasterisk*.so* /usr/lib/asterisk/modules/*.so > /tmp/code && \
    [ "$(wc -l < /tmp/code)" -gt 100000 ] && \
    ! grep -m 3 -E '%[yz]mm[0-9]|[[:space:]]z[0-9]+\.[bhsd]' /tmp/code && \
    rm /tmp/code


# =============================================================================
# Stage 2: Runtime image - minimal Asterisk runtime on Debian 12 (bookworm)
# =============================================================================
FROM debian:bookworm-slim

# Re-declare so the requested version can be reflected in the image label below.
ARG ASTERISK_VERSION=20-current

# OCI Image Specification Labels
LABEL org.opencontainers.image.title="kerberos-asterisk" \
      org.opencontainers.image.description="Asterisk 20 with the helper of Kerberos, a phone system behind a FRITZ!Box" \
      org.opencontainers.image.authors="barrax63" \
      org.opencontainers.image.url="https://github.com/barrax63/kerberos" \
      org.opencontainers.image.source="https://github.com/barrax63/kerberos" \
      org.opencontainers.image.documentation="https://github.com/barrax63/kerberos/blob/main/README.md" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later AND GPL-2.0-only" \
      org.opencontainers.image.base.name="docker.io/library/debian:bookworm-slim" \
      org.opencontainers.image.version="${ASTERISK_VERSION}"

# Non-interactive apt and Asterisk user/group defaults
ENV DEBIAN_FRONTEND=noninteractive \
    ASTERISK_USER=asterisk \
    ASTERISK_GROUP=asterisk

# Runtime dependencies only (toolchain and -dev headers are *not* installed here).
# These are the runtime shared-library packages the compiled asterisk binary and
# modules actually link against (verified via ldd), swapped in for the -dev
# packages the builder stage needed.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libxml2 \
        libsqlite3-0 \
        libuuid1 \
        libjansson4 \
        libssl3 \
        libedit2 \
        libxslt1.1 \
        liburiparser1 \
        libneon27-gnutls \
        libcurl4 \
        libgsm1 \
        libsnmp40 \
        libpq5 \
        libiksemel3 \
        libodbc2 \
        libldap-2.5-0 \
        libsrtp2-1 \
        liblua5.2-0 \
        libgmime-3.0-0 \
        libspandsp2 \
        libspeex1 \
        libspeexdsp1 \
        libcodec2-1.0 \
        libvorbis0a \
        libvorbisenc2 \
        libresample1 \
        libogg0 \
        libportaudio2 \
        libjack-jackd2-0 \
        libsybdb5 \
        libradcli4 \
        libunbound8 \
        libcap2-bin \
        ca-certificates \
        iproute2 \
        procps \
        rsync \
        tzdata \
        python3 \
        gosu && \
    ldconfig && \
    rm -rf /var/lib/apt/lists/*

# Copy Asterisk binaries, modules, configs and runtime skeleton from builder
# - Binary: /usr/sbin/asterisk
# - Modules: /usr/lib/asterisk
# - Config: /etc/asterisk
# - Data: /var/lib/asterisk
# - Spool: /var/spool/asterisk
# - Logs: /var/log/asterisk
COPY --from=builder /usr/sbin/asterisk /usr/sbin/asterisk
COPY --from=builder /usr/lib/asterisk /usr/lib/asterisk
COPY --from=builder /usr/lib/libasterisk*.so* /usr/lib/
COPY --from=builder /var/lib/asterisk /var/lib/asterisk
COPY --from=builder /var/spool/asterisk /var/spool/asterisk
COPY --from=builder /var/log/asterisk /var/log/asterisk

# Copy configuration files
COPY config/ /etc/asterisk/

# Preserve pristine configuration files for bind-mount restores
RUN cp -a /etc/asterisk /usr/share/asterisk-config && \
    chown -R root:root /usr/share/asterisk-config

# Copy data and sound files
COPY data/ /var/lib/asterisk/

# Preserve pristine runtime tree (including XML docs and data) for bind-mount restores
RUN cp -a /var/lib/asterisk /usr/share/asterisk-runtime && \
    chown -R root:root /usr/share/asterisk-runtime

# Copy entrypoint script for environment variable substitution
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Helper for the web UI container (started by the entrypoint)
COPY web/agent.py web/anlage.py web/ansagen.py web/benutzer.py web/lists.py web/post.py web/sprache.py web/system.py web/en.json /usr/local/share/web-agent/
# Fail here instead of at runtime if the helper does not run with the Python of this image.
# Debian's version is older than the one of the web container.
RUN cd /usr/local/share/web-agent && python3 -B -c "import agent"

# Create a dedicated asterisk user/group and fix permissions,
# and configure the history file location.
RUN set -eux; \
    # Create group and user (without fixed UID/GID, home at /var/lib/asterisk)
    # The entrypoint will dynamically adjust UID/GID based on mounted volumes
    groupadd -r "${ASTERISK_GROUP}" && \
    useradd  -r -d /var/lib/asterisk -g "${ASTERISK_GROUP}" "${ASTERISK_USER}" && \
    \
    # Ensure directories exist (COPY above should have created them, but we
    # re-create idempotently in case of future changes)
    mkdir -p /opt/asterisk /etc/asterisk /var/lib/asterisk /var/log/asterisk /var/spool/asterisk && \
    \
    # Set ownership for Asterisk directories
    chown -R "${ASTERISK_USER}:${ASTERISK_GROUP}" /etc/asterisk && \
    chown -R "${ASTERISK_USER}:${ASTERISK_GROUP}" /var/lib/asterisk /var/log/asterisk /var/spool/asterisk && \
    chown -R "${ASTERISK_USER}:${ASTERISK_GROUP}" /usr/lib/asterisk && \
    \
    # Prepare call recording path used by the dialplan
    mkdir -p /opt/asterisk/recordings && \
    chown -R "${ASTERISK_USER}:${ASTERISK_GROUP}" /opt/asterisk && \
    \
    # Enable runuser/rungroup in /etc/asterisk/asterisk.conf
    sed -i 's/;runuser/runuser/g'   /etc/asterisk/asterisk.conf && \
    sed -i 's/;rungroup/rungroup/g' /etc/asterisk/asterisk.conf && \
    \
    # Create directory for Asterisk CLI history
    mkdir -p /var/lib/asterisk/.asterisk && \
    chown "${ASTERISK_USER}:${ASTERISK_GROUP}" /var/lib/asterisk/.asterisk && \
    \
    # Ensure astctlhistory is configured (append only if not already present)
    grep -q 'astctlhistory' /etc/asterisk/asterisk.conf || \
      printf '\n[options]\nastctlhistory => /var/lib/asterisk/.asterisk/.asterisk_history\n' \
      >> /etc/asterisk/asterisk.conf && \
    \
    # Ensure runtime PID/control dir exists and is owned by asterisk
    mkdir -p /var/run/asterisk && \
    chown -R "${ASTERISK_USER}:${ASTERISK_GROUP}" /var/run/asterisk && \
    ldconfig

# Volumes for persistent configuration, data and logs inside the container.
VOLUME ["/opt/asterisk", "/etc/asterisk", "/var/lib/asterisk", "/var/log/asterisk", "/var/spool/asterisk"]

# Work inside Asterisk data directory
WORKDIR /var/lib/asterisk

# SIP signalling and RTP ports
EXPOSE 5060/tcp 5060/udp 10000-20000/udp

# Default health check so the image is self-contained even when run without
# docker-compose. docker-compose.yml defines the same check, which takes
# precedence for compose-managed deployments.
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD ["asterisk", "-rx", "core show version"]

# Entrypoint runs as root and drops privileges to asterisk user when launching Asterisk
# This allows the entrypoint to handle bind-mount permissions and documentation restoration
# Use entrypoint script to handle environment variable substitution
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["asterisk", "-f", "-vvv"]
