#!/bin/bash

set -o nounset
set -o errexit
set -o pipefail

readonly DEV_SOURCE_PATH="${DEV_SOURCE_PATH:-}"
readonly LOCK_REQUIREMENTS="${LOCK_REQUIREMENTS:-1}"


log_message() {
    echo "$@" >&2
}

install_local_deps() {
    local src_path_list editable_args=()
    IFS=':' read -ra src_path_list <<< "$DEV_SOURCE_PATH"

    for item in "${src_path_list[@]}"; do
        [[ -z "$item" ]] && continue
        src_path="/src/${item}"
        if [[ -d "$src_path" ]]; then
            log_message "Installing path ${item} in editable mode."
            editable_args+=(--editable "$src_path")

            nginx_config="${src_path}/${item}/app/webserver_snippets/nginx.conf"

            # use cp since ln doesn't work on mounted files
            if [[ -f $nginx_config ]]; then
                cp "${nginx_config}" "/etc/nginx/pulp/${item}.conf"
            fi

        else
            log_message "WARNING: Source path ${item} is not a directory."
        fi
    done

    if (( ${#editable_args[@]} > 0 )); then
        # Fast path: resolve offline without build isolation using pre-installed deps and shared uv cache.
        # Avoid re-scanning all pre-compiled site-packages on the offline editable fast path.
        # Falls back to online resolution if any plugin adds or updates dependencies.
        if ! UV_COMPILE_BYTECODE=0 uv pip install --offline --no-build-isolation "${editable_args[@]}" >/dev/null 2>&1; then
            log_message "Offline editable install needed dependency resolution; falling back to online uv install."
            uv pip install "${editable_args[@]}" >/dev/null
        fi
    fi
}

create_super_user() {
    pulpcore-manager createsuperuser --no-input --email admin@example.com
}

set_nginx_port() {
    echo "setting nginx port"
    # the nginx s6 service templates/copies the file from /nginx/nginx.conf.j2;/nginx/nginx.conf,
    # which overwrites our changes, so we have to change the source file.
    if [[ -f /nginx/nginx.conf ]]; then
      /usr/bin/sed -i s/listen\ 80/listen\ "${NGINX_PORT}"/g /nginx/nginx.conf
      /usr/bin/sed -i s/listen\ 443/listen\ "${NGINX_SSL_PORT}"/g /nginx/ssl_nginx.conf
    fi
    if [[ -f /nginx/nginx.conf.j2 ]]; then
      /usr/bin/sed -i s/\}\}80/\}\}"${NGINX_PORT}"/g /nginx/nginx.conf.j2
      /usr/bin/sed -i s/\}\}443/\}\}"${NGINX_SSL_PORT}"/g /nginx/nginx.conf.j2
      /usr/bin/sed -i s/listen\ 80/listen\ "${NGINX_PORT}"/g /nginx/nginx.conf.j2
      /usr/bin/sed -i s/listen\ 443/listen\ "${NGINX_SSL_PORT}"/g /nginx/nginx.conf.j2
    fi

    # this is the older command. Leaving this in for backwards compatibility for devs that haven't
    # updated their images.
    /usr/bin/sed -i s/listen\ 80/listen\ "${NGINX_PORT}"/g /etc/nginx/nginx.conf
}

init_container() {
    install_local_deps
    set_nginx_port
}

run_profile_init_scripts() {
    bash /opt/oci_env/.compiled/${COMPOSE_PROJECT_NAME}/init.sh
}

$1
