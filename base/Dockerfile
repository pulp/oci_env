ARG BASE_IMAGE=ghcr.io/pulp/pulp-ci-centos10:latest
FROM $BASE_IMAGE

# configure S6 to use env variables
ENV S6_KEEP_ENV=1
# Pre-compile Python bytecode so unprivileged pulp processes avoid re-parsing .py files on every boot
ENV UV_COMPILE_BYTECODE=1
# Avoid hardlink warnings when uv cache is bind-mounted across filesystems
ENV UV_LINK_MODE=copy
# Skip fsync during ephemeral dev database cluster initialization
ENV POSTGRES_INITDB_ARGS="--no-sync"

COPY dev_requirements.txt /dev_requirements.txt

COPY switch_python /usr/bin/switch_python
ARG PYTHON_VERSION=3.12
RUN switch_python "$PYTHON_VERSION"

# Pre-install pulpcore's runtime dependencies, build backend (for --no-build-isolation),
# and dev tools together so Django matches pulpcore's version constraints and bytecode is compiled.
RUN uv pip install --no-cache-dir pulpcore setuptools wheel -r dev_requirements.txt && \
    uv pip uninstall pulpcore

RUN dnf -y install gettext && dnf clean all

# Pre-configure shell helpers and sudoers for the pulp user at build time
RUN echo "source /opt/oci_env/base/container_scripts/install_phelpers.sh" >> /root/.bashrc && \
    echo 'Defaults    secure_path = /sbin:/bin:/usr/sbin:/usr/bin:/usr/local/bin:/usr/local/sbin' > /etc/sudoers.d/secure_path && \
    echo 'Defaults    env_keep += "DJANGO_SETTINGS_MODULE PULP_SETTINGS XDG_CONFIG_HOME"' > /etc/sudoers.d/preserve_env && \
    printf '%s\n' '%wheel ALL=(ALL) NOPASSWD: ALL' 'Defaults !pam_acct_mgmt' > /etc/sudoers.d/nopasswd && \
    usermod -aG wheel pulp

# Tune PostgreSQL for fast ephemeral dev/test environments and pre-initialize a cluster template
RUN mkdir -p /etc/postgresql && \
    chmod 700 /etc/postgresql && \
    printf '%s\n' \
      'fsync = off' \
      'synchronous_commit = off' \
      'full_page_writes = off' \
      'checkpoint_timeout = 1h' \
      'max_wal_size = 2GB' \
      > /etc/postgresql/postgresql.auto.conf && \
    chown -R postgres:postgres /etc/postgresql && \
    chmod 600 /etc/postgresql/postgresql.auto.conf && \
    mkdir -p /var/lib/pgsql-template /var/run/postgresql && \
    chown postgres:postgres /var/lib/pgsql-template /var/run/postgresql && \
    chmod 700 /var/lib/pgsql-template && \
    su -s /bin/bash postgres -c "initdb -E UTF8 --locale=C.UTF-8 --no-sync --pgdata=/var/lib/pgsql-template" && \
    cp -a /etc/postgresql/postgresql.auto.conf /var/lib/pgsql-template/postgresql.auto.conf && \
    su -s /bin/bash postgres -c "pg_ctl -D /var/lib/pgsql-template -o '-c listen_addresses=' -w start && createuser pulp && createdb --encoding=utf-8 --locale=en_US.UTF-8 -T template0 -O pulp pulp && pg_ctl -D /var/lib/pgsql-template -m fast -w stop"

COPY settings.py /etc/pulp/settings.py
COPY s6-rc.d/oci-env-prepare/ /etc/s6-overlay/s6-rc.d/oci-env-prepare/
COPY s6-rc.d/oci-env-profiles /etc/s6-overlay/s6-rc.d/oci-env-profiles/
RUN cd /etc/s6-overlay/s6-rc.d/user/contents.d && touch oci-env-prepare oci-env-profiles

# Modify postgres so it starts after oci-env gets a chance to initialize the plugins from source
COPY s6-rc-modifications/postgres-prepare/dependencies.d /etc/s6-overlay/s6-rc.d/postgres-prepare/dependencies.d

COPY utils.sh /utils.sh
