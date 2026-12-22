#!/bin/sh
# The engine's layer on a service image, run as root by the engine's `docker build` (FROM the image a
# service-image.tar.zst holds; this directory copied to /tmp/ae-layer):
#   - the cluster's users under their service names (the file `users`, a line each: <name> <uid> <host user>; none
#     for a task's own service): passwd, group and shadow entries, a home /home/<name> whose authorized_keys is
#     keys/<host user>.pub, the login shell /opt/ae/bin/ae-shell (the engine mounts /opt/ae into every container);
#   - root's authorized_keys = keys/root.pub (verify_last and the engine log in as root);
#   - the static sshd (dropbear) in /opt/ae-layer.
# The image only needs /bin/sh and the usual file tools (mkdir, cp, chown, chmod, grep, cut, sed).
set -eu
L=/tmp/ae-layer
fail() { echo "ae-layer: $*" >&2; exit 1; }
[ -d /etc ] || fail "no /etc"
touch /etc/passwd /etc/group
if [ -s "$L/users" ]; then
  while read -r u id key; do
    [ -n "$u" ] || continue
    if grep -q "^$u:" /etc/passwd; then continue; fi
    if cut -d: -f3 /etc/passwd | grep -qx "$id"; then fail "uid $id (for $u) is taken in this image"; fi
    echo "$u:x:$id:$id::/home/$u:/opt/ae/bin/ae-shell" >> /etc/passwd
    grep -q "^$u:" /etc/group || echo "$u:x:$id:" >> /etc/group
    if [ -f /etc/shadow ]; then grep -q "^$u:" /etc/shadow || echo "$u:*:19000:0:99999:7:::" >> /etc/shadow; fi
    mkdir -p "/home/$u/.ssh"
    cp "$L/keys/$key.pub" "/home/$u/.ssh/authorized_keys"
    chown -R "$id:$id" "/home/$u"
    chmod 700 "/home/$u" "/home/$u/.ssh"
    chmod 600 "/home/$u/.ssh/authorized_keys"
  done < "$L/users"
fi
grep -qx /opt/ae/bin/ae-shell /etc/shells 2>/dev/null || echo /opt/ae/bin/ae-shell >> /etc/shells
mkdir -p /root/.ssh
cp "$L/keys/root.pub" /root/.ssh/authorized_keys
chmod 700 /root/.ssh
chmod 600 /root/.ssh/authorized_keys
# a locked root (shadow "!") cannot log in with a key in dropbear: unlocked for key logins only
if [ -f /etc/shadow ] && grep -q '^root:!' /etc/shadow; then sed -i 's/^root:![^:]*:/root:*:/' /etc/shadow 2>/dev/null || true; fi
mkdir -p /opt/ae-layer /etc/dropbear
cp "$L/dropbearmulti" /opt/ae-layer/dropbearmulti
chmod 755 /opt/ae-layer/dropbearmulti
for p in dropbear dbclient dropbearkey; do ln -sf dropbearmulti "/opt/ae-layer/$p"; done
cp "$L/version" /opt/ae-layer/version
rm -rf "$L"
