#!/usr/bin/env bash
# install.sh -- make a host ready for the auto-evolving engine. Run it as root; run it again any time (it changes
# only what is missing). `install.sh --check` changes nothing and says what is missing.
#
# What a host needs, and what this script does about each:
#   1. packages        git rsync zstd uidmap iptables iproute2 python3-yaml openssh-client curl       (apt)
#   2. docker          the host's docker runs the cluster's holders and service containers           (apt: docker.io)
#   3. rootless docker rootlesskit, slirp4netns, dockerd-rootless.sh: the proposer's own docker, and a task
#                      session's when its task allows docker                                         (GitHub releases)
#   4. node, dsh       the sessions are DeepSeek Harness sessions: the versions of versions.env      (nodejs.org, npm)
#   5. the state dir   /lib/auto-evolving (0700): keys/, tools/, clusters/, pnpm-store/
#   6. cluster users   proposer (uid 2000), task-1 .. task-1024 (uid 2001 ..): no password, no home on the host; a
#                      range of subordinate ids each (rootless docker), no two of them overlapping
#   7. ssh keys        one a cluster user, and root's: the public halves go into the service images' layer
#   8. dropbearmulti   a static sshd for the service containers, built once in docker (images/dropbear)
#   9. ae-holder       the image of the containers that hold the users' network namespaces (images/ae-holder)
#  10. container-net   the docker bridge that is the cluster's way out (AE_EGRESS_NETWORK names another)
#  11. firewall        nothing of the cluster's own networks (10.231.0.0/16) opens a connection to the host; kept
#                      across reboots by auto-evolving-input.service
#  12. small things    /etc/gitconfig, /etc/ssh/ssh_config.d (a box binds its own over them), the tun and
#                      br_netfilter modules
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ENGINE=$(cd "$HERE/.." && pwd)
STATE=${AE_STATE:-/lib/auto-evolving}
EGRESS=${AE_EGRESS_NETWORK:-container-net}
EGRESS_SUBNET=${AE_EGRESS_SUBNET:-172.31.0.0/24}
POOL=10.231.0.0/16
MAX_TASK_USERS=1024            # the i-th task of a step is done by task-<i>: the largest batch (ae/util.py)
. "$HERE/versions.env"          # NODE_VERSION, DSH_VERSION
PROPOSER_UID=2000
ROOTLESSKIT_VERSION=${ROOTLESSKIT_VERSION:-2.3.5}
SLIRP4NETNS_VERSION=${SLIRP4NETNS_VERSION:-1.3.3}
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH

say() { echo "[install] $*"; }
die() { echo "[install] error: $*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

if [ "${1:-}" = "--check" ]; then
  exec /usr/bin/python3 - "$ENGINE" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
from ae.util import host_problems
problems = host_problems()
for p in problems:
    print(f'missing: {p}')
print('the host is ready for the engine' if not problems else f'{len(problems)} thing(s) missing: run install/install.sh')
sys.exit(1 if problems else 0)
EOF
fi
[ "$(id -u)" = 0 ] || die "run as root"

# ---- 1. packages
need=()
for pair in git:git rsync:rsync zstd:zstd newuidmap:uidmap iptables:iptables ip:iproute2 ssh:openssh-client curl:curl; do
  have "${pair%%:*}" || need+=("${pair##*:}")
done
/usr/bin/python3 -c 'import yaml' 2>/dev/null || need+=(python3-yaml)
if [ ${#need[@]} -gt 0 ]; then
  say "apt: ${need[*]}"
  DEBIAN_FRONTEND=noninteractive apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${need[@]}"
fi

# ---- 2. docker
if ! have docker; then
  say "apt: docker.io"
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq docker.io
fi
docker info >/dev/null 2>&1 || die "the docker daemon does not answer (systemctl start docker)"

# ---- 3. rootless docker
arch=$(uname -m)
if ! have rootlesskit; then
  say "rootlesskit $ROOTLESSKIT_VERSION (GitHub release)"
  curl -fsSL --retry 5 "https://github.com/rootless-containers/rootlesskit/releases/download/v${ROOTLESSKIT_VERSION}/rootlesskit-${arch}.tar.gz" \
    | tar -xz -C /usr/local/bin rootlesskit rootlesskit-docker-proxy 2>/dev/null \
    || curl -fsSL --retry 5 "https://github.com/rootless-containers/rootlesskit/releases/download/v${ROOTLESSKIT_VERSION}/rootlesskit-${arch}.tar.gz" | tar -xz -C /usr/local/bin
fi
if ! have slirp4netns; then
  say "slirp4netns $SLIRP4NETNS_VERSION (GitHub release)"
  curl -fsSL --retry 5 -o /usr/local/bin/slirp4netns \
    "https://github.com/rootless-containers/slirp4netns/releases/download/v${SLIRP4NETNS_VERSION}/slirp4netns-${arch}"
  chmod 755 /usr/local/bin/slirp4netns
fi
if ! have dockerd-rootless.sh; then
  say "dockerd-rootless.sh (moby)"
  curl -fsSL --retry 5 -o /usr/local/bin/dockerd-rootless.sh \
    "https://raw.githubusercontent.com/moby/moby/master/contrib/dockerd-rootless.sh"
  chmod 755 /usr/local/bin/dockerd-rootless.sh
fi

# ---- 4. node and dsh: the sessions' harness, at the versions of versions.env
if ! have node; then
  case "$(uname -m)" in x86_64) arch=x64 ;; aarch64) arch=arm64 ;; *) die "no node build is known for $(uname -m)" ;; esac
  say "node $NODE_VERSION (nodejs.org)"
  curl -fsSL --retry 5 "https://nodejs.org/dist/v$NODE_VERSION/node-v$NODE_VERSION-linux-$arch.tar.xz" \
    | tar -xJ -C /usr/local --strip-components=1 --no-same-owner --wildcards '*/bin' '*/lib' '*/include' '*/share'
fi
have npm || die "npm is not installed (it comes with node)"
if [ "$(dsh --version 2>/dev/null || true)" != "$DSH_VERSION" ]; then
  say "dsh $DSH_VERSION (npm: @deepseek-ai/dsh)"
  npm install -g --no-fund --no-audit --loglevel=error "@deepseek-ai/dsh@$DSH_VERSION"
fi
[ "$(dsh --version)" = "$DSH_VERSION" ] || die "dsh $DSH_VERSION did not install"

# ---- 5. the state directory
mkdir -p "$STATE"/{keys,tools,clusters,pnpm-store}
chmod 700 "$STATE" "$STATE/keys" "$STATE/pnpm-store"

# ---- 6. the cluster's users
ensure_user() {         # <name> <uid>
  local u=$1 id=$2
  if getent passwd "$u" >/dev/null; then
    [ "$(id -u "$u")" = "$id" ] || die "user $u exists with uid $(id -u "$u"), the engine needs $id"
  else
    getent passwd "$id" >/dev/null && die "uid $id (for $u) is taken by $(getent passwd "$id" | cut -d: -f1)"
    getent group "$u" >/dev/null || groupadd -g "$id" "$u"
    useradd -u "$id" -g "$id" -M -d "/home/$u" -s /bin/bash "$u"
    passwd -l "$u" >/dev/null
  fi
  # (useradd gives a new user a range of its own on most hosts; when it did not, the range starts where the last one
  # of the file ends, so that no two overlap)
  local f start
  for f in /etc/subuid /etc/subgid; do
    touch "$f"
    grep -q "^$u:" "$f" && continue
    start=$(awk -F: 'BEGIN { m = 100000 } NF >= 3 && $2 + $3 > m { m = $2 + $3 } END { print m }' "$f")
    echo "$u:$start:65536" >> "$f"
  done
}
made=0
getent passwd proposer >/dev/null || made=1
ensure_user proposer "$PROPOSER_UID"
for x in $(seq 1 "$MAX_TASK_USERS"); do ensure_user "task-$x" $((PROPOSER_UID + x)); done
[ "$made" = 1 ] && say "users: proposer, task-1 .. task-$MAX_TASK_USERS"
# (what earlier versions of the engine left on a host)
getent group ae-implementors >/dev/null && groupdel ae-implementors 2>/dev/null || true

# ---- 7. ssh keys
for u in root proposer $(seq -f 'task-%g' 1 "$MAX_TASK_USERS"); do
  [ -f "$STATE/keys/$u" ] || ssh-keygen -q -t ed25519 -N '' -C "$u@cluster" -f "$STATE/keys/$u"
done
chmod 600 "$STATE"/keys/*
chmod 644 "$STATE"/keys/*.pub

# ---- 8. the static sshd
if [ ! -x "$STATE/tools/dropbearmulti" ]; then
  say "building dropbearmulti (docker build; it downloads dropbear's source from GitHub)"
  docker build -q -t ae-dropbear:build "$HERE/images/dropbear" >/dev/null
  id=$(docker create ae-dropbear:build /dropbearmulti)
  docker cp "$id:/dropbearmulti" "$STATE/tools/dropbearmulti"
  docker rm "$id" >/dev/null
  chmod 755 "$STATE/tools/dropbearmulti"
fi

# ---- 9. the holder image
want=$(sha256sum "$HERE/images/ae-holder/Dockerfile" | cut -c1-16)
got=$(docker image inspect -f '{{index .Config.Labels "org.auto-evolving.build"}}' ae-holder 2>/dev/null || true)
if [ "$got" != "$want" ]; then
  say "building the image ae-holder"
  docker build -q --label "org.auto-evolving.build=$want" -t ae-holder "$HERE/images/ae-holder" >/dev/null
fi

# ---- 10. the egress network
if ! docker network inspect "$EGRESS" >/dev/null 2>&1; then
  say "docker network $EGRESS ($EGRESS_SUBNET)"
  docker network create --driver bridge --subnet "$EGRESS_SUBNET" "$EGRESS" >/dev/null
fi

# ---- 11. the cluster's networks open no connection to the host
cat > "$STATE/input-rule.sh" <<EOF
#!/bin/sh
# Written by engine/install/install.sh: new connections from the cluster's own networks to the host are dropped.
iptables -w -C INPUT -s $POOL -m conntrack --ctstate NEW -m comment --comment auto-evolving -j DROP >/dev/null 2>&1 \\
  || iptables -w -I INPUT 1 -s $POOL -m conntrack --ctstate NEW -m comment --comment auto-evolving -j DROP
EOF
chmod 755 "$STATE/input-rule.sh"
"$STATE/input-rule.sh"
if have systemctl; then
  cat > /etc/systemd/system/auto-evolving-input.service <<EOF
[Unit]
Description=auto-evolving: the cluster's networks open no connections to the host
After=network.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=$STATE/input-rule.sh

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable -q auto-evolving-input.service 2>/dev/null || true
fi

# ---- 12. small things
[ -e /etc/gitconfig ] || touch /etc/gitconfig
mkdir -p /etc/ssh/ssh_config.d
modprobe tun 2>/dev/null || true
modprobe br_netfilter 2>/dev/null || true
[ -e /dev/net/tun ] || die "/dev/net/tun is missing (rootless docker needs it)"
sysctl -q -w net.bridge.bridge-nf-call-iptables=1 2>/dev/null || true
if [ -e /proc/sys/kernel/unprivileged_userns_clone ]; then sysctl -q -w kernel.unprivileged_userns_clone=1; fi
if [ -e /proc/sys/kernel/apparmor_restrict_unprivileged_userns ]; then sysctl -q -w kernel.apparmor_restrict_unprivileged_userns=0; fi
mkdir -p /sys/fs/cgroup/ae 2>/dev/null || true

"$0" --check
