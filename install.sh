#!/bin/sh
# Install every med-e1 plugin into a dsh profile (dsh does not install a plugin's dependencies by itself).
#
#   ./install.sh [--profile NAME] [--git COMMIT]
#
# By default the plugins of this checkout (plugins/) are linked; with --git they are installed from GitHub at that
# commit.
set -eu
PROFILE=med-e1
COMMIT=
while [ $# -gt 0 ]; do
  case "$1" in
    --profile) PROFILE=$2; shift 2 ;;
    --git) COMMIT=$2; shift 2 ;;
    *) echo "usage: $0 [--profile NAME] [--git COMMIT]" >&2; exit 2 ;;
  esac
done
cd "$(dirname "$0")"
HERE=$(pwd)
SPECS=
for d in plugins/*/; do
  d=${d%/}
  [ -f "$d/package.json" ] || continue
  if [ -n "$COMMIT" ]; then
    SPECS="$SPECS git+https://github.com/uni-medical/med-e1.git#$COMMIT&path:/$d"
  else
    SPECS="$SPECS link:$HERE/$d"
  fi
done
if [ ! -d "${DSH_HOME:-$HOME/.dsh}/profiles/$PROFILE" ]; then
  dsh --profile "$PROFILE" --from-default-profile headless --dump-config >/dev/null
fi
# shellcheck disable=SC2086
dsh plugin --profile "$PROFILE" add $SPECS
echo "med-e1 is installed in the dsh profile '$PROFILE': dsh --profile $PROFILE"
