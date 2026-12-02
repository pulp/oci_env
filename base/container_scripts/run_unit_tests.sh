#!/bin/bash

declare PACKAGE="$1"
declare PROJECT="${PACKAGE//-/_}"

if [[ ${PACKAGE} == "pulp_file" || ${PACKAGE} == "pulp_certguard" ]]
then
    declare PACKAGE="pulpcore"
fi

set -e

cd "/src/${PACKAGE}/"

sudo -u pulp -E PULP_DATABASES__default__USER=postgres \
    python3 /opt/oci_env/base/container_scripts/run_pytest.py "${PROJECT}.tests.unit" \
    -r sx --color=yes "${@:2}"
