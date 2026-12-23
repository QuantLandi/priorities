#!/bin/sh
# Install the hardened always-on Git sync scripts and hooks.
set -eu

SRC=${1:-/tmp/ql-git-sync-install}
sed -i 's/\r$//' \
  "$SRC/ql-git-sync.sh" \
  "$SRC/commit-vault.sh" \
  "$SRC/commit-accounting.sh" \
  "$SRC/install-git-sync.sh"

install -m 755 "$SRC/ql-git-sync.sh" "$HOME/apps/priorities/scripts/ql-git-sync.sh"
install -m 755 "$SRC/commit-vault.sh" "$HOME/apps/priorities/scripts/commit-vault.sh"
install -m 755 "$SRC/commit-accounting.sh" "$HOME/apps/accounting/scripts/commit-accounting.sh"

EXCLUDE="$HOME/apps/priorities/vault/.git/info/exclude"
mkdir -p "$(dirname "$EXCLUDE")"
touch "$EXCLUDE"
for name in FETCH_HEAD ORIG_HEAD MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD COMMIT_EDITMSG BISECT_LOG HEAD; do
  grep -qx "$name" "$EXCLUDE" || echo "$name" >> "$EXCLUDE"
done

cat > "$HOME/git/vault.git/hooks/post-receive" <<'EOF'
#!/bin/sh
set -eu
unset GIT_DIR
unset GIT_WORK_TREE
QL_SYNC_FROM_HOOK=1
export QL_SYNC_FROM_HOOK
exec "$HOME/apps/priorities/scripts/commit-vault.sh"
EOF
chmod +x "$HOME/git/vault.git/hooks/post-receive"

cat > "$HOME/git/accounting.git/hooks/post-receive" <<'EOF'
#!/bin/sh
set -eu
unset GIT_DIR
unset GIT_WORK_TREE
QL_SYNC_FROM_HOOK=1
export QL_SYNC_FROM_HOOK
exec "$HOME/apps/accounting/scripts/commit-accounting.sh"
EOF
chmod +x "$HOME/git/accounting.git/hooks/post-receive"

"$HOME/apps/priorities/scripts/commit-vault.sh"
"$HOME/apps/accounting/scripts/commit-accounting.sh"
echo "git sync scripts installed"
