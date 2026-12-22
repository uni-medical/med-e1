"""A run's cluster: made when the run starts, gone when it ends or stops.

  who and where       Who a session is and which network it is on are two things. Who: the i-th task of a step is
                      done by the cluster user task-<i> (its uid, home, keys, hostname, its directory task-<i>/),
                      made once on the host by install.sh, as many as a batch may have (ae/util.py MAX_TASK_USERS).
                      Where: a network slot, of which the cluster has as many as task sessions run at once
                      (--concurrency): net-1 .. net-<c>. A task takes a slot that is free when it starts, keeps it
                      until it has ended (its session, its verify_last, its own services, what it left in the plugin
                      services) and gives it back for the next task. So the cluster's size goes with the
                      concurrency, not with the batch.
  a holder            A small container that holds a network namespace for the whole run: one a network slot, and
                      the proposer's own in a run with evolve tasks. It is on the cluster network (the plugin services,
                      by name), on the egress network (the way out) and, a slot's, on that slot's own LAN (the services
                      of the task done on it).
  a box               What a session runs in: a mount namespace whose root holds only what the session may have
                      (the host's /usr and /etc read-only, and the binds the step names, at the paths the session
                      knows them by), its own PID, UTS and IPC namespaces, the network namespace of its slot (of the
                      proposer's holder), and a cgroup (no limits: accounting, and ending all of it at once). A box is
                      made for one session and removed after it; verify_last and the gate get boxes of their own, with
                      root's view.
  <plugin id>_<svc>   A plugin's service: a docker container from its image and the engine's layer, kept while its
                      image and the raw resources mounted into it are the same; all of them made anew when the run
                      switches between evaluate and evolve steps. It sees its own plugin's directory, the blob
                      store, the raw resources its plugin declares, and the working directories of the sessions
                      that run (at the same paths as they do).
  a task's service    One container a service of the task done on a slot, on that slot's LAN, for that task only.

Addresses are static (the cluster network and the LANs are internal networks carved out of 10.231.0.0/16), and
every box and container gets a hosts file with the names it may use. Nobody reaches a session; sessions reach the
plugin services and their own task's services; in a plugin service, a session that logged in over ssh reaches the
cluster and nothing else (ae/firewall.py, and a rule in each service's own namespace). Two tasks done one after
the other on the same slot have the same addresses; a plugin service tells who logged in by the key (the user
service-task-<i>), not by the address.
"""
from __future__ import annotations

import concurrent.futures as cf
import ipaddress
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import firewall, gitx, images, rawres
from .process import Process
from .util import (CGROUP_ROOT, CLUSTERS, EGRESS_NET, HOLDER_IMAGE, KEYS, MAX_TASK_USERS, PNPM_STORE, POOL, PROPOSER,
                   PROPOSER_UID, RUNTIME, STATE, TOOLS, AeError, host_problems, log, out, run, uid_of, write_text)

sys.path.insert(0, str(RUNTIME / 'lib'))
import aerules  # noqa: E402

BOX_MEM_REQUEST = 0.75 * 2**30        # what a session is expected to use; admission only, never a cap
BOX_OOM_SCORE_ADJ = 500               # a session's processes go first when the host runs out of memory
HOST_RESERVE = 2 * 2**30
WEB_PORT_BASE = 39000                 # a web session's port on the host's loopback
SERVICE_ROOM = 32                     # addresses of the cluster and egress networks kept for the plugin services
READY_TIMEOUT = 300
SERVICE_TIMEOUT = 600
BOX_PATH = '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'
ENGINE_PATH = '/opt/ae/bin:' + BOX_PATH        # with the engine's tools: root's commands, and the proposer's
DOCKER_DATA = '/var/lib/ae-docker'             # a rootless docker's data in a box


@dataclass
class Holder:
    """A network namespace held for the whole run: a network slot's (net-<s>) or the proposer's."""
    name: str                       # net-3 | proposer
    container: str
    ip: str = ''                    # on the cluster network
    egress: str = ''
    lan: str = ''                   # a slot's address on its own LAN
    pid: int = 0                    # its init on the host: the way to its network namespace
    web_port: int = 0               # a slot's port on the host's loopback, published for a web session


@dataclass
class Service:
    sid: str                        # pubmed_api, static_scripted-llm_llm; task-2.patient for a task's own
    container: str
    kind: str                       # plugin | static | task
    ip: str = ''
    egress: str = ''
    lan: str = ''                   # a task's service: its address on the LAN of the task's slot
    user: str = ''                  # a task's service: the user doing that task
    net: str = ''                   # a task's service: the network slot the task is done on
    content: str = ''               # what its image is made of
    image: str = ''
    conf: dict = field(default_factory=dict)
    dir_in: str = ''                # its directory in the container
    raw: dict = field(default_factory=dict)      # the raw resources mounted into it: id -> host path


class Box:
    """A session's box (see the module's docstring). `user`: the cluster user whose home and keys it has; commands
    run as that user or as root. `net`: the holder whose network namespace it has (a network slot, or the
    proposer's)."""

    def __init__(self, cluster: 'Cluster', name: str, user: str, binds: list[list[str]], hosts: str, *, net: str,
                 docker: bool = False, keep_docker: bool = False, root_key: bool = False, hosts_writable: bool = False):
        self.c, self.name, self.user, self.binds, self.hosts, self.net = cluster, name, user, binds, hosts, net
        self.docker, self.keep_docker, self.root_key, self.hosts_writable = docker, keep_docker, root_key, hosts_writable
        self.dir = cluster.dir / 'boxes' / name
        self.cgroup = CGROUP_ROOT / cluster.project / name
        self.pid = 0

    # ---- lifecycle
    def start(self) -> 'Box':
        c, d, uid = self.c, self.dir, uid_of(self.user)
        self.destroy()
        for sub, mode, owner in (('root', 0o755, 0), ('home', 0o700, uid), ('tmp', 0o1777, 0), ('var-tmp', 0o1777, 0),
                                 ('etc/ssh', 0o755, 0), ('keys', 0o755, 0)):
            (d / sub).mkdir(parents=True, exist_ok=True)
            os.chown(d / sub, owner, owner)
            (d / sub).chmod(mode)
        write_text(d / 'etc/hosts', self.hosts)
        if self.hosts_writable:                     # a proposer names its test deployments there (ae-deploy)
            os.chown(d / 'etc/hosts', uid, uid)
        write_text(d / 'etc/resolv.conf', _resolv_conf())
        write_text(d / 'etc/gitconfig', '[safe]\n\tdirectory = *\n[init]\n\tdefaultBranch = master\n'
                   f'[user]\n\tname = {self.user}\n\temail = {self.user}@cluster.local\n[advice]\n\tdetachedHead = false\n')
        ssh = (f'Match localuser {self.user}\n    User service-{self.user}\n    IdentityFile /opt/ae-keys/{self.user}\n'
               'Host *\n    StrictHostKeyChecking no\n    UserKnownHostsFile /dev/null\n    LogLevel ERROR\n'
               '    IdentitiesOnly yes\n')
        for u, owner in ((self.user, uid),) + ((('root', 0),) if self.root_key else ()):
            shutil.copyfile(KEYS / u, d / 'keys' / u)
            os.chown(d / 'keys' / u, owner, owner)
            (d / 'keys' / u).chmod(0o400)
            shutil.copyfile(KEYS / f'{u}.pub', d / 'keys' / f'{u}.pub')     # (ae-deploy: a test deployment's layer)
        if self.root_key:
            ssh = 'Match localuser root\n    User root\n    IdentityFile /opt/ae-keys/root\n' + ssh
        write_text(d / 'etc/ssh/ae.conf', ssh)
        binds = [[str(RUNTIME), '/opt/ae', 'ro'], [str(TOOLS), '/opt/ae-tools', 'ro'], [str(d / 'keys'), '/opt/ae-keys', 'ro'],
                 [str(d / 'etc/ssh'), '/etc/ssh/ssh_config.d', 'ro'], [str(d / 'etc/gitconfig'), '/etc/gitconfig', 'ro'],
                 [str(d / 'tmp'), '/tmp', 'rw'], [str(d / 'var-tmp'), '/var/tmp', 'rw'],
                 [str(d / 'home'), f'/home/{self.user}', 'rw'], [str(PNPM_STORE), '/var/cache/pnpm-store', 'rw']]
        if self.docker:
            data = c.dir / 'docker' / self.user if self.keep_docker else d / 'docker'
            data.mkdir(parents=True, exist_ok=True)
            os.chown(data, uid, uid)
            data.chmod(0o700)
            binds.append([str(data), DOCKER_DATA, 'rw'])
        write_text(d / 'conf.json', json.dumps({
            'name': self.name, 'hostname': self.user, 'root': str(d / 'root'), 'binds': binds + self.binds,
            'hosts': str(d / 'etc/hosts'), 'resolv': str(d / 'etc/resolv.conf'), 'hide': [str(STATE.resolve())]}, indent=1))
        self.cgroup.mkdir(parents=True, exist_ok=True)
        holder = c.holders[self.net]
        with open(d / 'init.log', 'ab') as logf:
            proc = subprocess.Popen(
                ['sh', '-c', f'echo $$ > {self.cgroup}/cgroup.procs && echo {BOX_OOM_SCORE_ADJ} > /proc/$$/oom_score_adj && exec "$@"',
                 'ae-box', 'nsenter', f'--net=/proc/{holder.pid}/ns/net', '--', 'unshare', '--mount', '--uts', '--ipc',
                 '--pid', '--fork', '--propagation', 'private', '/usr/bin/python3', str(RUNTIME / 'bin/ae-box-init'),
                 str(d / 'conf.json')],
                stdin=subprocess.DEVNULL, stdout=logf, stderr=logf, start_new_session=True)
        deadline = time.time() + 60
        while time.time() < deadline and not self.pid:
            kids = _children(proc.pid)
            if kids and Path(f'/proc/{kids[0]}/root/run/ae-ready').exists():
                self.pid = kids[0]
            elif proc.poll() is not None:
                break
            else:
                time.sleep(0.05)
        if not self.pid:
            raise AeError(f'box {self.name} did not start:\n{(d / "init.log").read_text()[-3000:]}')
        write_text(d / 'init.pid', f'{self.pid}\n')         # (bin/ae-enter: a person's way into a box)
        self.run(['sh', '-c', f'mkdir -p /run/user/{uid} && chown {uid}:{uid} /run/user/{uid} && chmod 700 /run/user/{uid}'])
        return self

    def destroy(self) -> None:
        """End every process of the box and remove what it kept on the host."""
        _kill_cgroup(self.cgroup)
        self.pid = 0
        if self.dir.exists():
            shutil.rmtree(self.dir, ignore_errors=True)
            if self.dir.exists():                   # (a rootless docker's files: other owners, odd modes)
                run(['rm', '-rf', '--one-file-system', str(self.dir)], check=False)

    def __enter__(self) -> 'Box':
        return self.start()

    def __exit__(self, *exc) -> None:
        self.destroy()

    # ---- commands
    def env(self, user: str = 'root', extra: dict | None = None) -> dict:
        """The whole environment of a command in the box. Keys go here, never on a command line (every user of a
        host reads a process's arguments)."""
        env = {'HOME': '/root' if user == 'root' else f'/home/{user}', 'USER': user, 'LOGNAME': user, 'LANG': 'C.UTF-8',
               'LC_ALL': 'C.UTF-8', 'TERM': 'xterm-256color', 'PATH': ENGINE_PATH, 'DSH_TELEMETRY_MODE': 'DISABLED',
               'DSH_PERMISSION_MODE': 'danger-full-access'}
        if user == 'root':
            env['npm_config_store_dir'] = '/var/cache/pnpm-store'
        else:
            env['XDG_RUNTIME_DIR'] = f'/run/user/{uid_of(user)}'
            if self.docker:
                env['DOCKER_HOST'] = f'unix:///run/user/{uid_of(user)}/docker.sock'
        env.update(extra or {})
        return env

    def argv(self, cmd: list[str], user: str = 'root', cwd: str = '/', masks: list[str] | tuple = ()) -> list[str]:
        """The host's command line of `cmd` in the box: into its cgroup, into its namespaces, then (ae-exec) with the
        masks over the gated programs, as the user, in cwd."""
        inner = ['/opt/ae/bin/ae-exec', user, cwd, *[x for m in masks for x in ('--mask', m)], '--', *cmd]
        return ['sh', '-c', f'echo $$ > {self.cgroup}/cgroup.procs && echo {BOX_OOM_SCORE_ADJ} > /proc/$$/oom_score_adj && exec "$@"',
                'ae-enter', 'nsenter', '-t', str(self.pid), '-m', '-p', '-n', '-u', '-i', '--', *inner]

    def run(self, cmd: list[str], *, user: str = 'root', cwd: str = '/', masks: list[str] | tuple = (),
            env: dict | None = None, check: bool = True, timeout: float | None = None, input: str | None = None):
        return run(self.argv(cmd, user, cwd, masks), env=self.env(user, env), env_exact=True, check=check,
                   timeout=timeout, input=input)

    def popen(self, cmd: list[str], *, user: str, cwd: str, masks: list[str] | tuple = (), env: dict | None = None,
              stdout=None, stderr=None) -> subprocess.Popen:
        return subprocess.Popen(self.argv(cmd, user, cwd, masks), env=self.env(user, env), stdin=subprocess.DEVNULL,
                                stdout=stdout, stderr=stderr, start_new_session=True)

    def alive(self) -> bool:
        return bool(self.pid) and Path(f'/proc/{self.pid}').exists()

    def oom_kills(self) -> int:
        """How many processes of the box the kernel's OOM killer has killed (its cgroup's memory.events)."""
        try:
            for line in (self.cgroup / 'memory.events').read_text().splitlines():
                k, _, v = line.partition(' ')
                if k == 'oom_kill':
                    return int(v)
        except (OSError, ValueError):
            pass
        return 0

    def start_docker(self) -> None:
        """The user's rootless dockerd, in the box (its containers' bind mounts see the box's view)."""
        uid = uid_of(self.user)
        logf = f'/run/user/{uid}/dockerd.log'
        self.run(['sh', '-c', f'setsid -f dockerd-rootless.sh --data-root {DOCKER_DATA} >{logf} 2>&1'], user=self.user)
        for _ in range(120):
            if self.run(['docker', 'info'], user=self.user, check=False, timeout=30).returncode == 0:
                break
            time.sleep(1)
        else:
            tail = self.run(['sh', '-c', f'tail -c 2000 {logf}'], check=False).stdout
            raise AeError(f'the rootless dockerd of {self.user} did not start:\n{tail}')
        # the images stay (a cache for the run), the containers of an earlier session do not
        self.run(['sh', '-c', 'ids=$(docker ps -aq); [ -z "$ids" ] || docker rm -f $ids >/dev/null'], user=self.user,
                 check=False, timeout=300)


class Cluster:
    def __init__(self, proc: Process, run_id: str, concurrency: int, evolve: bool, statics: dict[str, str]):
        self.p = proc
        self.run_id = run_id
        self.concurrency = max(1, concurrency)          # how many task sessions run at once: the network slots
        self.evolve = evolve                            # a run with evolve tasks: the cluster has the proposer
        self.statics = statics                          # static plugin name -> commit
        self.project = f'ae_{proc.id}_{run_id}'.replace('-', '')
        self.dir = CLUSTERS / self.project
        self.tree = self.dir / 'plugins'                # the checkpoint of the step: its tree without history
        self.static_dir = self.dir / 'static-plugins'   # the run's static plugins at their commits
        self.view = self.dir / 'view'                   # the services' /runs-data: the directories of what runs
        self.conf = self.dir / 'conf'
        self.holders: dict[str, Holder] = {}
        self.services: dict[str, Service] = {}
        self.task_services: dict[str, Service] = {}
        self.view_mounts: list[Path] = []
        self.kind: str | None = None                    # evolve | evaluate: the kind of the last step
        self.commit: str | None = None
        self._used: set[str] = set()
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ names
    def cname(self, name: str) -> str:
        return f'{self.project}-{name}'

    def slots(self) -> list[str]:
        """The network slots, net-1 .. net-<concurrency>: a task takes one that is free when it starts."""
        return [f'net-{s}' for s in range(1, self.concurrency + 1)]

    def nets(self) -> list[str]:
        """Every holder of the cluster: the slots, and the proposer's in a run with evolve tasks."""
        return self.slots() + ([PROPOSER] if self.evolve else [])

    def labels(self, kind: str) -> list[str]:
        return ['--label', f'org.auto-evolving.process={self.p.id}', '--label', f'org.auto-evolving.cluster={self.project}',
                '--label', f'org.auto-evolving.kind={kind}']

    # ------------------------------------------------------------------ create
    def create(self) -> None:
        problems = host_problems()
        if problems:
            raise AeError('the host is not ready for the engine (run install/install.sh): ' + '; '.join(problems))
        self._remove_leftovers()
        for d in (self.dir, self.view, self.conf, self.dir / 'boxes', self.tree / aerules.BLOBS):
            d.mkdir(parents=True, exist_ok=True)
        for name, commit in sorted(self.statics.items()):
            gitx.export(self.p.static / name, commit, self.static_dir / name)
            gitx.link_ignored(self.p.static / name, self.static_dir / name)     # what was built there (r2 grills D43)
        self.static_dir.mkdir(exist_ok=True)
        self.admit(self.concurrency * BOX_MEM_REQUEST, f'{self.concurrency} task session(s) at once')
        self._networks()
        self._cgroups()
        port = WEB_PORT_BASE
        for name in self.nets():
            h = Holder(name=name, container=self.cname(name), ip=self._ip(self.cluster_net), egress=self._egress_ip())
            if name != PROPOSER:
                h.lan = str(list(self.lans[name].hosts())[1])       # .2 (.1 is the gateway docker keeps)
                while not _port_free(port):
                    port += 1
                h.web_port, port = port, port + 1
            self.holders[name] = h
        slots = self.slots()
        log(f'cluster {self.project}: {len(slots)} network slot(s) ({slots[0]}' + (f' .. {slots[-1]}' if len(slots) > 1 else '')
            + ')' + (' and the proposer\'s' if self.evolve else '') + f': {len(self.holders)} holder(s), '
            f'{len(self.lans) + 1} network(s); a step\'s i-th task is done by the user task-<i>, on a slot that is free')
        with cf.ThreadPoolExecutor(min(8, len(self.holders))) as ex:
            list(ex.map(self._create_holder, self.holders.values()))
        firewall.apply(self)

    def _create_holder(self, h: Holder) -> None:
        args = ['docker', 'create', '--name', h.container, '--hostname', h.name, '--init', *self.labels('holder'),
                '--network', EGRESS_NET, '--ip', h.egress]
        if h.web_port:
            args += ['-p', f'127.0.0.1:{h.web_port}:3080']
        run(args + [HOLDER_IMAGE])
        run(['docker', 'network', 'connect', '--ip', h.ip, f'{self.project}_cluster', h.container])
        if h.lan:
            run(['docker', 'network', 'connect', '--ip', h.lan, f'{self.project}_lan-{h.name}', h.container])
        run(['docker', 'start', h.container], timeout=300)
        h.pid = int(out(['docker', 'inspect', '-f', '{{.State.Pid}}', h.container]))

    def vacate(self, net: str, what: str) -> None:
        """A slot is given back: nothing of the task done on it stays in its network namespace. Every process a box
        starts is in the box's cgroup and ends with the box; a process found there now all the same is ended here."""
        h = self.holders.get(net)
        if h is None or not h.pid:
            return
        strays = _netns_strays(h.pid)
        for pid in strays:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        if strays:
            log(f'{net}: {len(strays)} process(es) were still in its network after {what}; ended')

    def _remove_leftovers(self) -> None:
        """What a killed run left: boxes, containers, networks, mounts, firewall chains. One run holds the host, so
        everything of the kind that is there is nobody's."""
        _kill_cgroup(CGROUP_ROOT, keep_root=True)
        ids = out(['docker', 'ps', '-aq', '--filter', 'label=org.auto-evolving.cluster'])
        if ids:
            run(['docker', 'rm', '-f', *ids.split()], check=False, timeout=900)
            log(f'removed {len(ids.split())} container(s) an earlier run left')
        for d in sorted(CLUSTERS.iterdir()) if CLUSTERS.is_dir() else []:
            _umount_under(d)
            run(['rm', '-rf', '--one-file-system', str(d)], check=False)
        for n in out(['docker', 'network', 'ls', '-q', '--filter', 'label=org.auto-evolving.cluster']).split():
            run(['docker', 'network', 'rm', n], check=False)
        firewall.sweep()

    def _networks(self) -> None:
        """The cluster network and a LAN a slot, after checking that the networks have room for the slots: a /24 of
        the pool each, and an address each on the cluster network and on the egress network (where the plugin
        services and the tasks' own services need theirs too)."""
        used = _docker_subnets()
        free = [net for net in ipaddress.ip_network(POOL).subnets(new_prefix=24) if not any(net.overlaps(u) for u in used)]
        if len(free) < 2:
            raise AeError(f'no free /24 left in {POOL} for the cluster\'s networks')
        self.egress = _egress_network()
        others = len(self.nets()) - self.concurrency            # the proposer's holder
        room = min(len(free) - 1,
                   len(list(free[0].hosts())[9:]) - others - SERVICE_ROOM,             # (what self._ip hands out)
                   self.egress['subnet'].num_addresses - 2 - len(self.egress['used']) - others - SERVICE_ROOM)
        if self.concurrency > room:
            raise AeError(f'--concurrency {self.concurrency}: the cluster\'s networks have room for {max(room, 0)} task sessions '
                          f'at once (each takes a network slot: a /24 of {POOL}, an address on the cluster network and one '
                          f'on {EGRESS_NET}; {SERVICE_ROOM} addresses are kept for the services)')
        self.cluster_net = free[0]
        self.lans = dict(zip(self.slots(), free[1:]))
        nets = [(f'{self.project}_cluster', self.cluster_net)] + [(f'{self.project}_lan-{s}', n) for s, n in self.lans.items()]
        with cf.ThreadPoolExecutor(min(8, len(nets))) as ex:
            list(ex.map(lambda x: run(['docker', 'network', 'create', '--internal', '--subnet', str(x[1]),
                                       *self.labels('net'), x[0]]), nets))

    def _cgroups(self) -> None:
        for d in (CGROUP_ROOT, CGROUP_ROOT / self.project):
            d.mkdir(exist_ok=True)
            for ctl in ('cpu', 'memory', 'pids'):
                try:
                    (d / 'cgroup.subtree_control').write_text(f'+{ctl}\n')
                except OSError as e:
                    log(f'cgroup {d}: +{ctl}: {e}')

    def _ip(self, net: ipaddress.IPv4Network) -> str:
        with self._lock:
            for h in list(net.hosts())[9:]:
                if str(h) not in self._used:
                    self._used.add(str(h))
                    return str(h)
        raise AeError(f'no free address left in {net}')

    def _egress_ip(self) -> str:
        with self._lock:
            taken = set(self.egress['used']) | {ipaddress.ip_address(x) for x in self._used}
            for ip in reversed(list(self.egress['subnet'].hosts())):
                if ip not in taken:
                    self._used.add(str(ip))
                    return str(ip)
        raise AeError(f'the egress network {EGRESS_NET} has no free address left')

    def _free(self, *ips: str) -> None:
        with self._lock:
            for ip in ips:
                self._used.discard(ip)

    # ------------------------------------------------------------------ admission
    def admit(self, mem: float, what: str) -> None:
        """Admission by expected use: nothing is capped, so what is about to start must fit."""
        avail = _mem_available()
        if mem + HOST_RESERVE > avail:
            raise AeError(f'{what} would need {mem / 2**30:.1f} GiB and the host keeps {HOST_RESERVE / 2**30:.0f} GiB '
                          f'free; {avail / 2**30:.1f} GiB are available: use a smaller --concurrency')
        log(f'resources: {what}: about {mem / 2**30:.1f} GiB of {avail / 2**30:.1f} GiB available')

    # ------------------------------------------------------------------ boxes
    def hosts(self, user: str, net: str, extra: dict[str, str] | None = None) -> str:
        """A hosts file: the box's own name (its user's) at its holder's address, the plugin services by their ids,
        and what `extra` names (a task's own services)."""
        lines = ['127.0.0.1\tlocalhost', '::1\tlocalhost ip6-localhost ip6-loopback']
        if net in self.holders:
            lines.append(f'{self.holders[net].ip}\t{user}')
        lines += [f'{s.ip}\t{s.sid}' for s in sorted(self.services.values(), key=lambda s: s.sid)]
        lines += [f'{ip}\t{name}' for name, ip in sorted((extra or {}).items())]
        return '\n'.join(lines) + '\n'

    def box(self, name: str, user: str, binds: list[list[str]], *, net: str, extra_hosts: dict[str, str] | None = None,
            **kw) -> Box:
        """A box for `user` in the network namespace of the holder `net` (a slot, or the proposer's)."""
        return Box(self, name, user, binds, self.hosts(user, net, extra_hosts), net=net, **kw)

    # ------------------------------------------------------------------ the step's checkpoint
    def checkout(self, commit: str) -> Path:
        """The tree the task sessions and the services see as /plugins: a commit without the plugins' history (no
        .git, no evolutions/) and without the step proposers' strategy, updated in place. Its blobs/ is where the
        store is bound."""
        if self.commit != commit:
            gitx.export(self.p.plugins, commit, self.tree, strip_history=True, keep=('/' + aerules.BLOBS,),
                        drop=(aerules.PROPOSER_BUNDLE,))
            (self.tree / aerules.BLOBS).mkdir(exist_ok=True)
            self.commit = commit
        return self.tree

    # ------------------------------------------------------------------ plugin services
    def desired_services(self) -> dict[str, dict]:
        """{service id: {kind, host_dir, dir_in, tar, content, plugin_root, mounts}} of the checkpoint's plugins and
        the run's static plugins."""
        res: dict[str, dict] = {}
        for sid, s in aerules.service_map(self.tree).items():
            res[sid] = {'kind': 'plugin', 'host_dir': s['dir'], 'dir_in': f'/plugins/{s["rel"]}/back/{s["service"]}',
                        'tar': self.p.blobs / s['blob'] if s['blob'] else None, 'content': s['blob'],
                        'plugin_root': self.tree / s['rel'],
                        'mounts': [(self.tree / s['rel'], f'/plugins/{s["rel"]}'), (self.p.blobs, f'/plugins/{aerules.BLOBS}')]}
        for name in sorted(self.statics):
            root = self.static_dir / name
            for svc in aerules.service_dirs(root):
                # a static plugin's image is a file of the process's own copy (it is not in git)
                tar = self.p.static / name / 'back' / svc / aerules.SERVICE_IMAGE
                res[aerules.service_id(f'static_{name}', svc)] = {
                    'kind': 'static', 'host_dir': root / 'back' / svc, 'dir_in': f'/static-plugins/{name}/back/{svc}',
                    'tar': tar if tar.exists() else None, 'content': None, 'plugin_root': root,
                    'mounts': [(root, f'/static-plugins/{name}')]}
        return res

    def sync_services(self, commit: str, kind: str) -> dict:
        """Make the plugin services those of a commit: a service that is gone is removed, a new one started, one
        whose image or mounted raw resources changed replaced; all of them made anew when the kind of step changes.
        Returns {removed, added, broken: {service id: why it does not run}}."""
        self.checkout(commit)
        fresh = self.kind is not None and self.kind != kind
        self.kind = kind
        want = self.desired_services()
        broken: dict[str, str] = {}
        usable = rawres.usable(self.p.raw)
        for sid, d in list(want.items()):
            try:
                d['conf'] = aerules.read_service_yml(Path(d['host_dir']) / aerules.SERVICE_YML)
                if d['tar'] is None:
                    raise aerules.RuleError(f'{aerules.SERVICE_IMAGE} is missing' + (' or no blob link' if d['kind'] == 'plugin' else ''))
                if not (Path(d['host_dir']) / aerules.SERVICE_SCRIPT).is_file():
                    raise aerules.RuleError(f'{aerules.SERVICE_SCRIPT} is missing')
                if d['content'] is None:
                    d['content'] = images.content_id(d['tar'])
                d['raw'], lacking = {}, []
                for rid in aerules.mounted_raw(d['plugin_root']):
                    if rid in usable:
                        d['raw'][rid] = str(usable[rid])
                    else:
                        lacking.append(rid)
                if lacking:         # the service runs without them; its run_service.sh decides what that means
                    broken[sid] = f'raw resource(s) not usable now, so not mounted: {", ".join(lacking)}'
            except (aerules.RuleError, OSError) as e:
                broken[sid] = str(e)
                del want[sid]
        gone = [sid for sid, s in self.services.items()
                if fresh or sid not in want or want[sid]['content'] != s.content or want[sid]['raw'] != s.raw]
        self._remove_services(gone)
        new = [sid for sid in want if sid not in self.services]
        if new:
            self.admit(sum(want[s]['conf']['mem_request'] for s in new), f'{len(new)} new service(s)')
            log(f'cluster: starting {len(new)} service(s): {", ".join(new)}' + (' (all made anew: the kind of step changed)' if fresh else ''))

        def make(sid: str) -> None:
            d = want[sid]
            s = Service(sid=sid, container=self.cname(sid), kind=d['kind'], content=d['content'], conf=d['conf'],
                        dir_in=d['dir_in'], raw=d['raw'])
            try:
                s.image = images.ensure(d['tar'], d['content'], self.p.id, f'{d["kind"]}/{sid}', 'plugin')
                s.ip, s.egress = self._ip(self.cluster_net), self._egress_ip()
                self._create_service(s, d['mounts'])
                with self._lock:
                    self.services[sid] = s
            except AeError as e:
                broken[sid] = str(e)[:1500]
                run(['docker', 'rm', '-f', s.container], check=False)
                self._free(s.ip, s.egress)
        if new:
            with cf.ThreadPoolExecutor(min(8, len(new))) as ex:
                list(ex.map(make, new))
        for s in self.services.values():          # every container resolves the services as they are now
            write_text(self.conf / s.sid / 'hosts', self._service_hosts(s))
        firewall.apply(self)
        if broken:
            log(f'cluster: service problems: {json.dumps(broken, ensure_ascii=False)[:1500]}')
        self._prune_images()
        return {'removed': gone, 'added': [s for s in new if s in self.services], 'broken': broken}

    def _prune_images(self) -> None:
        """The host keeps the images of the plugin services that run and of the frontier's; the others go (every
        version of a service a proposer ever built would stay otherwise)."""
        keep = {s.image for s in self.services.values()}
        try:
            for (rel, svc), blob in gitx.service_images(self.p.plugins, self.p.frontier()).items():
                keep.add(images.tag_of(self.p.id, f'plugin/{aerules.service_id(aerules.plugin_id(rel), svc)}', blob))
            gone = images.prune(self.p.id, keep)
            if gone:
                log(f'cluster: {len(gone)} image(s) of services that no longer run removed from the host')
        except (AeError, aerules.RuleError) as e:
            log(f'cluster: pruning images: {e}')

    def _service_hosts(self, s: Service) -> str:
        lines = ['127.0.0.1\tlocalhost', '::1\tlocalhost ip6-localhost ip6-loopback',
                 f'{s.ip}\t{s.sid} {s.sid.replace("_", "-")}']
        lines += [f'{x.ip}\t{x.sid}' for x in sorted(self.services.values(), key=lambda x: x.sid) if x is not s]
        return '\n'.join(lines) + '\n'

    def _create_service(self, s: Service, mounts: list[tuple[Path, str]]) -> None:
        conf = self.conf / s.sid
        conf.mkdir(parents=True, exist_ok=True)
        write_text(conf / 'resolv.conf', _resolv_conf())
        write_text(conf / 'hosts', self._service_hosts(s))
        c = s.conf
        args = ['docker', 'create', '--name', s.container, '--hostname', s.sid.replace('_', '-'), '--init',
                '--user', '0:0', *self.labels('service'), '--cpus', f'{c["cpus"]:g}', '--memory', str(int(c['mem_limit'])),
                '--network', EGRESS_NET, '--ip', s.egress, '--entrypoint', '/opt/ae/bin/ae-service-init']
        if c.get('shm_size'):
            args += ['--shm-size', str(int(c['shm_size']))]
        binds = [(src, dst, 'readonly') for src, dst in mounts]
        binds += [(Path(src), f'/raw_resources/{rid}', 'readonly') for rid, src in sorted(s.raw.items())]
        binds += [(self.view, '/runs-data', 'bind-propagation=rslave'), (RUNTIME, '/opt/ae', 'readonly'),
                  (conf, '/opt/ae-conf', 'readonly'), (conf / 'resolv.conf', '/etc/resolv.conf', 'readonly')]
        for src, dst, opt in binds:
            args += ['--mount', f'type=bind,source={src},target={dst},{opt}']
        env = {**c['environment'], 'AE_SERVICE_ID': s.sid, 'AE_SERVICE_DIR': s.dir_in, 'AE_SERVICE_TIMEOUT': str(SERVICE_TIMEOUT)}
        for k, v in env.items():
            args += ['-e', f'{k}={v}']
        run(args + [s.image])
        run(['docker', 'network', 'connect', '--ip', s.ip, f'{self.project}_cluster', s.container])
        run(['docker', 'start', s.container], timeout=300)
        self._wait_ready(s.container)
        self._wall_users(s)

    def _wait_ready(self, container: str) -> None:
        deadline = time.time() + READY_TIMEOUT
        while time.time() < deadline:
            if run(['docker', 'exec', container, 'test', '-e', '/run/ae-ready'], check=False).returncode == 0:
                return
            time.sleep(0.5)
        logs = run(['docker', 'logs', '--tail', '40', container], check=False)
        raise AeError(f'{container} was not ready after {READY_TIMEOUT}s:\n{((logs.stdout or "") + (logs.stderr or ""))[-2000:]}')

    def _wall_users(self, s: Service) -> None:
        """In a plugin service, the cluster's users (sessions logged in over ssh) reach the service itself and the
        cluster, nothing else: its shell is for the plugin's software, not a way out. The service's own processes
        keep theirs."""
        pid = out(['docker', 'inspect', '-f', '{{.State.Pid}}', s.container])
        users = f'{PROPOSER_UID}-{PROPOSER_UID + MAX_TASK_USERS}'
        ns = ['nsenter', '-t', pid, '-n']
        for rule in (['-N', 'AE-USERS'], ['-A', 'AE-USERS', '-o', 'lo', '-j', 'RETURN'],
                     ['-A', 'AE-USERS', '-d', str(self.cluster_net), '-j', 'RETURN'], ['-A', 'AE-USERS', '-j', 'REJECT'],
                     ['-I', 'OUTPUT', '-m', 'owner', '--uid-owner', users, '-j', 'AE-USERS']):
            run(ns + ['iptables', '-w', *rule])
        run(ns + ['ip6tables', '-w', '-I', 'OUTPUT', '-m', 'owner', '--uid-owner', users, '!', '-o', 'lo', '-j', 'REJECT'],
            check=False)

    def _remove_services(self, sids: list[str]) -> None:
        if not sids:
            return
        run(['docker', 'rm', '-f', *[self.services[s].container for s in sids]], check=False, timeout=600)
        for sid in sids:
            s = self.services.pop(sid)
            self._free(s.ip, s.egress)

    def service_exec(self, s: Service, cmd: list[str], env: dict | None = None, timeout: float | None = None):
        args = ['docker', 'exec', '-u', '0:0']
        for k, v in (env or {}).items():
            args += ['-e', f'{k}={v}']
        return run(args + [s.container] + cmd, check=False, timeout=timeout)

    def deploy_services(self, env: dict) -> dict[str, str]:
        """Every plugin service starts the step clean (all at once): what the last step left in it is gone, then its
        run_service.sh. Returns the ones that failed: {service id: why}."""
        failed: dict[str, str] = {}

        def one(s: Service) -> None:
            p = self.service_exec(s, ['/opt/ae/bin/ae-service-step'], env, SERVICE_TIMEOUT + 120)
            if p.returncode != 0:
                failed[s.sid] = f'run_service.sh exited {p.returncode}: {(p.stderr or p.stdout or "").strip()[-800:]}'
        if self.services:
            with cf.ThreadPoolExecutor(min(8, len(self.services))) as ex:
                list(ex.map(one, list(self.services.values())))
        if failed:
            log(f'services that failed to deploy: {json.dumps(failed, ensure_ascii=False)[:1500]}')
        return failed

    def clean_services(self, uids: list[int]) -> None:
        """A user turns to its next task: what it left in the plugin services goes (its processes, its files in
        /tmp and its home there), so the next task's session finds every service as the step's first sessions did.
        The services keep running: the other users' sessions use them."""
        nodes = list(self.services.values())
        if nodes and uids:
            with cf.ThreadPoolExecutor(min(8, len(nodes))) as ex:
                list(ex.map(lambda s: self.service_exec(s, ['/opt/ae/bin/ae-service-turn', *map(str, uids)], timeout=120), nodes))

    # ------------------------------------------------------------------ what the services see of runs-data
    def add_view(self, dirs: list[Path]) -> None:
        """Bind directories of the process's runs-data into the services' /runs-data, each at its own path."""
        with self._lock:
            for real in dirs:
                target = self.view / Path(real).relative_to(self.p.runs)
                target.mkdir(parents=True, exist_ok=True)
                run(['mount', '--bind', str(real), str(target)])
                self.view_mounts.append(target)

    def drop_view(self, dirs: list[Path]) -> None:
        with self._lock:
            for real in dirs:
                target = self.view / Path(real).relative_to(self.p.runs)
                if target in self.view_mounts:
                    run(['umount', '-l', str(target)], check=False)
                    self.view_mounts.remove(target)

    def clear_view(self) -> None:
        with self._lock:
            self.view_mounts = []
            _umount_under(self.view)
            for d in list(self.view.iterdir()) if self.view.is_dir() else []:
                shutil.rmtree(d, ignore_errors=True)

    # ------------------------------------------------------------------ a task's own services
    def start_task_services(self, user: str, net: str, task_root: Path, out_root: Path, env: dict) -> tuple[dict, dict]:
        """The services of the task a user is about to do (its back/<svc>/), on the LAN of the slot `net` it is done
        on: reached from its session by their names, by nobody else. Each sees the whole task directory read-only at
        /taskdir and writes what verify_last should find into /out. Returns ({name: address}, {name: why it does not
        run})."""
        names, broken = {}, {}
        for svc in aerules.service_dirs(task_root):
            d = Path(task_root) / 'back' / svc
            key = f'{user}.{svc}'
            s = Service(sid=key, container=self.cname(f'{user}-svc-{svc}'), kind='task', user=user, net=net,
                        dir_in=f'/taskdir/back/{svc}')
            try:
                problems = aerules.check_service(d, blob_image=False)
                if problems:
                    raise AeError('; '.join(problems))
                s.conf = aerules.read_service_yml(d / aerules.SERVICE_YML)
                s.content = images.content_id(d / aerules.SERVICE_IMAGE)
                s.image = images.ensure(d / aerules.SERVICE_IMAGE, s.content, self.p.id, f'task/{svc}', 'task')
                s.egress = self._egress_ip()
                with self._lock:
                    taken = {t.lan for t in self.task_services.values() if t.net == net}
                    s.lan = next(str(h) for h in list(self.lans[net].hosts())[2:] if str(h) not in taken)
                    self.task_services[key] = s
                out_dir = Path(out_root) / svc
                out_dir.mkdir(parents=True, exist_ok=True)
                conf = self.conf / key
                conf.mkdir(parents=True, exist_ok=True)
                write_text(conf / 'resolv.conf', _resolv_conf())
                write_text(conf / 'hosts', f'127.0.0.1\tlocalhost\n{s.lan}\t{svc}\n')
                c = s.conf
                args = ['docker', 'create', '--name', s.container, '--hostname', svc, '--init', '--user', '0:0',
                        *self.labels('task-service'), '--cpus', f'{c["cpus"]:g}', '--memory', str(int(c['mem_limit'])),
                        '--network', EGRESS_NET, '--ip', s.egress, '--entrypoint', '/opt/ae/bin/ae-service-init']
                for src, dst, opt in ((task_root, '/taskdir', ',readonly'), (out_dir, '/out', ''), (RUNTIME, '/opt/ae', ',readonly'),
                                      (conf, '/opt/ae-conf', ',readonly'), (conf / 'resolv.conf', '/etc/resolv.conf', ',readonly')):
                    args += ['--mount', f'type=bind,source={src},target={dst}{opt}']
                for k, v in {**c['environment'], 'AE_SERVICE_ID': svc, 'AE_SERVICE_DIR': s.dir_in, 'AE_OUT': '/out',
                             'AE_SERVICE_TIMEOUT': str(SERVICE_TIMEOUT)}.items():
                    args += ['-e', f'{k}={v}']
                run(args + [s.image])
                run(['docker', 'network', 'connect', '--ip', s.lan, f'{self.project}_lan-{net}', s.container])
                run(['docker', 'start', s.container], timeout=300)
                self._wait_ready(s.container)
                p = self.service_exec(s, ['/opt/ae/bin/ae-service-step'], env, SERVICE_TIMEOUT + 120)
                if p.returncode != 0:
                    raise AeError(f'run_service.sh exited {p.returncode}: {(p.stderr or p.stdout or "").strip()[-800:]}')
                names[svc] = s.lan
            except (AeError, aerules.RuleError, OSError) as e:
                broken[svc] = str(e)[:1500]
        if names:
            with self._lock:
                firewall.apply(self)
        return names, broken

    def stop_task_services(self, user: str | None = None) -> None:
        with self._lock:
            gone = [k for k, s in self.task_services.items() if user is None or s.user == user]
            if not gone:
                return
            run(['docker', 'rm', '-f', *[self.task_services[k].container for k in gone]], check=False, timeout=300)
            for k in gone:
                s = self.task_services.pop(k)
                self._free(s.egress)
            firewall.apply(self)

    # ------------------------------------------------------------------ teardown
    def teardown(self) -> None:
        """Remove everything of the cluster. A signal that arrives meanwhile waits until that is done."""
        pending: list[int] = []
        saved = {}
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGTERM, signal.SIGINT):
                saved[sig] = signal.signal(sig, lambda signum, frame: pending.append(signum))
        try:
            log(f'cluster {self.project}: tearing down')
            _kill_cgroup(CGROUP_ROOT / self.project)
            ids = out(['docker', 'ps', '-aq', '--filter', f'label=org.auto-evolving.cluster={self.project}'])
            if ids:
                run(['docker', 'rm', '-f', *ids.split()], check=False, timeout=900)
            _umount_under(self.dir)
            for n in out(['docker', 'network', 'ls', '-q', '--filter', f'label=org.auto-evolving.cluster={self.project}']).split():
                run(['docker', 'network', 'rm', n], check=False)
            firewall.remove(self.project)
            run(['rm', '-rf', '--one-file-system', str(self.dir)], check=False)
        finally:
            for sig, handler in saved.items():
                signal.signal(sig, handler)
            if pending:
                log(f'signal {pending[0]} arrived during the teardown; handled now that the cluster is gone')
                raise KeyboardInterrupt(f'signal {pending[0]}')


# ---------------------------------------------------------------------- host helpers
def _children(pid: int) -> list[int]:
    try:
        return [int(x) for x in Path(f'/proc/{pid}/task/{pid}/children').read_text().split()]
    except (OSError, ValueError):
        return []


def _ppid(pid: int) -> int:
    try:
        return int(Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def _netns_strays(holder: int) -> list[int]:
    """The processes in the network namespace of a holder (its init's pid) that are not the holder's own: its init
    and what that runs (its sleep, which comes anew now and then: a process whose parent is the holder's is its own)."""
    try:
        st = os.stat(f'/proc/{holder}/ns/net')
    except OSError:
        return []
    ns = (st.st_dev, st.st_ino)
    own, todo = set(), [holder]
    while todo:
        x = todo.pop()
        if x not in own:
            own.add(x)
            todo += _children(x)
    strays = []
    for name in os.listdir('/proc'):
        if not name.isdigit() or int(name) in own:
            continue
        try:
            st = os.stat(f'/proc/{name}/ns/net')
        except OSError:
            continue
        if (st.st_dev, st.st_ino) == ns and _ppid(int(name)) not in own:
            strays.append(int(name))
    return strays


def _kill_cgroup(root: Path, keep_root: bool = False) -> None:
    """End every process in a cgroup and the cgroups below it, and remove them."""
    if not root.is_dir():
        return
    cgs = sorted((d for d in root.rglob('*') if d.is_dir()), key=lambda d: len(d.parts), reverse=True) + [root]
    for d in cgs:
        if (d / 'cgroup.kill').exists() and d != CGROUP_ROOT:
            try:
                (d / 'cgroup.kill').write_text('1\n')
            except OSError:
                pass
    deadline = time.time() + 30
    for d in cgs:
        if d == CGROUP_ROOT or (keep_root and d == root):
            continue
        while time.time() < deadline:
            try:
                if not (d / 'cgroup.procs').read_text().strip():
                    break
            except OSError:
                break
            time.sleep(0.1)
        try:
            d.rmdir()
        except OSError:
            pass


def _umount_under(root: Path) -> None:
    """Unmount everything mounted below a directory (a killed engine's binds were in its memory)."""
    prefix = str(root).rstrip('/') + '/'
    for line in reversed(Path('/proc/self/mounts').read_text().splitlines()):
        parts = line.split()
        if len(parts) > 1 and parts[1].replace('\\040', ' ').startswith(prefix):
            run(['umount', '-l', parts[1].replace('\\040', ' ')], check=False)


def _docker_subnets() -> list[ipaddress.IPv4Network]:
    res = []
    ids = out(['docker', 'network', 'ls', '-q']).split()
    for n in json.loads(out(['docker', 'network', 'inspect', *ids])) if ids else []:
        for c in (n.get('IPAM') or {}).get('Config') or []:
            try:
                net = ipaddress.ip_network(c['Subnet'], strict=False)
            except (KeyError, ValueError):
                continue
            if net.version == 4:
                res.append(net)
    return res


def _egress_network() -> dict:
    hint = 'install/install.sh makes it; AE_EGRESS_NETWORK names another bridge network'
    p = run(['docker', 'network', 'inspect', EGRESS_NET], check=False)
    if p.returncode != 0:
        raise AeError(f'the egress network {EGRESS_NET} does not exist: {hint}')
    n = json.loads(p.stdout)[0]
    if n.get('Driver') != 'bridge' or n.get('Internal'):
        raise AeError(f'the egress network {EGRESS_NET} must be a bridge network that is not internal')
    subnet = gateway = None
    for c in (n.get('IPAM') or {}).get('Config') or []:
        try:
            net = ipaddress.ip_network(c.get('Subnet', ''), strict=False)
        except ValueError:
            continue
        if net.version == 4:
            subnet, gateway = net, c.get('Gateway')
            break
    if subnet is None:
        raise AeError(f'the egress network {EGRESS_NET} has no IPv4 subnet: {hint}')
    used = {ipaddress.ip_address(gateway) if gateway else next(subnet.hosts())}
    for c in (n.get('Containers') or {}).values():
        addr = (c.get('IPv4Address') or '').split('/')[0]
        if addr:
            used.add(ipaddress.ip_address(addr))
    return {'subnet': subnet, 'used': used}


def _resolv_conf() -> str:
    servers = []
    for p in ('/run/systemd/resolve/resolv.conf', '/etc/resolv.conf'):
        try:
            for line in Path(p).read_text().splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0] == 'nameserver':
                    ip = ipaddress.ip_address(parts[1])
                    if ip.version == 4 and not ip.is_loopback and parts[1] not in servers:
                        servers.append(parts[1])
        except (FileNotFoundError, ValueError):
            pass
    servers += [s for s in ('1.1.1.1', '8.8.8.8') if s not in servers]
    return ''.join(f'nameserver {s}\n' for s in servers[:3]) + 'options timeout:2 attempts:2\n'


def _mem_available() -> float:
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return float(line.split()[1]) * 1024
    return 0.0


def _port_free(port: int) -> bool:
    with socket.socket() as so:
        try:
            so.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False
