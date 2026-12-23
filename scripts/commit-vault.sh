#!/bin/sh
set -eu
QL_SYNC_REPO="$HOME/apps/priorities/vault"
QL_SYNC_LABEL="vault"
QL_SYNC_MESSAGE="Record vault changes from the always-on host."
# shellcheck source=ql-git-sync.sh
. "$(dirname "$0")/ql-git-sync.sh"
