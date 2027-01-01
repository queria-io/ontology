#!/usr/bin/env bash
export FDL_DBT_PREPARE=1
exec "$(dirname "$0")/../shared/scripts/build-fdl.sh" "$@"
