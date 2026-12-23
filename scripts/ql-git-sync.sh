#!/bin/sh
# Commit local always-on writes, catch up with the laptop, then push.
# Used by the vault and accounting minute timers and post-receive hooks.
set -eu

REPO=${QL_SYNC_REPO:?QL_SYNC_REPO is required}
LABEL=${QL_SYNC_LABEL:?QL_SYNC_LABEL is required}
MESSAGE=${QL_SYNC_MESSAGE:?QL_SYNC_MESSAGE is required}

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_PREFIX || true

LOCK_DIR=${XDG_CACHE_HOME:-"$HOME/.cache"}/ql-apps
mkdir -p "$LOCK_DIR"
LOCK_FILE="$LOCK_DIR/commit-$LABEL.lock"

release_lock() {
  if [ -n "${LOCK_DIR_HELD:-}" ]; then
    rmdir "$LOCK_DIR_HELD" 2>/dev/null || true
  fi
}

acquire_lock() {
  if command -v flock >/dev/null 2>&1; then
    exec 9>"$LOCK_FILE"
    if [ "${QL_SYNC_FROM_HOOK:-}" = "1" ]; then
      # A push hook must not wait on the sync that is already pushing.
      if ! flock -n 9; then
        echo "$LABEL sync already running"
        exit 0
      fi
    elif ! flock -w 50 9; then
      echo "$LABEL sync could not get the lock" >&2
      exit 1
    fi
    return 0
  fi

  LOCK_DIR_HELD="$LOCK_FILE.d"
  waited=0
  while ! mkdir "$LOCK_DIR_HELD" 2>/dev/null; do
    if [ "${QL_SYNC_FROM_HOOK:-}" = "1" ]; then
      echo "$LABEL sync already running"
      exit 0
    fi
    waited=$((waited + 1))
    if [ "$waited" -ge 50 ]; then
      echo "$LABEL sync could not get the lock" >&2
      exit 1
    fi
    sleep 1
  done
  trap release_lock EXIT
}

acquire_lock

cd "$REPO"

if [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ] || [ -f .git/MERGE_HEAD ]; then
  echo "$LABEL has an unfinished Git operation" >&2
  exit 1
fi

remove_untracked_junk() {
  git ls-files --others --exclude-standard | while IFS= read -r path; do
    [ -n "$path" ] || continue
    base=${path##*/}
    case "$base" in
      FETCH_HEAD|ORIG_HEAD|MERGE_HEAD|CHERRY_PICK_HEAD|REVERT_HEAD|COMMIT_EDITMSG|BISECT_LOG|HEAD)
        rm -f -- "$path"
        echo "$LABEL removed stray $path"
        ;;
    esac
  done

  branch=$(git rev-parse --abbrev-ref HEAD)
  if [ -f "$branch" ] && [ ! -s "$branch" ] && ! git ls-files --error-unmatch -- "$branch" >/dev/null 2>&1; then
    rm -f -- "$branch"
    echo "$LABEL removed empty stray $branch"
  fi
}

has_real_changes() {
  if ! git diff --quiet || ! git diff --cached --quiet; then
    return 0
  fi
  extras=$(git ls-files --others --exclude-standard || true)
  [ -n "$extras" ]
}

commit_local_changes() {
  remove_untracked_junk
  if ! has_real_changes; then
    return 0
  fi
  git add -A
  if git diff --cached --quiet; then
    return 0
  fi
  git -c user.name="ql-apps" -c user.email="ubuntu@ov-012766" commit -m "$MESSAGE"
}

sync_with_remote() {
  git fetch origin
  LOCAL=$(git rev-parse @)
  REMOTE=$(git rev-parse @{u})
  if [ "$LOCAL" = "$REMOTE" ]; then
    return 0
  fi
  BASE=$(git merge-base @ @{u})
  if [ "$LOCAL" = "$BASE" ]; then
    git merge --ff-only @{u}
    return 0
  fi
  if [ "$REMOTE" = "$BASE" ]; then
    return 0
  fi
  if ! git rebase @{u}; then
    git rebase --abort >/dev/null 2>&1 || true
    echo "$LABEL rebase conflict; left the working copy as it was" >&2
    exit 1
  fi
}

commit_local_changes
sync_with_remote

if [ "$(git rev-parse @)" != "$(git rev-parse @{u})" ]; then
  git push origin HEAD
else
  echo "$LABEL clean"
fi
