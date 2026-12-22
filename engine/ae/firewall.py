"""The cluster's iptables rules, rewritten whenever its containers change.

A chain AE-<hash> is jumped to from DOCKER-USER (traffic between the cluster's bridges passes FORWARD) and a chain
AE-<hash>-IN from INPUT:

  - nobody opens a connection to an address the cluster has on the egress network (it is only the way out), and
    nothing of the cluster opens one to the host from it (install.sh's INPUT rule covers the cluster's own networks);
  - nobody opens a connection to a session: to a network slot (the tasks done on two slots never talk) or to the
    proposer's holder;
  - a plugin service accepts connections from the slots, from the proposer and from the other plugin services;
  - a task's own service accepts connections from the slot its task is done on only (on that slot's LAN).

The slots are there from the cluster's start to its end: a task that takes a slot changes no rule. A task's own
services do, when they start and when they are removed.
"""
from __future__ import annotations

import hashlib
import re

from .util import run

HOOKS = (('DOCKER-USER', ''), ('INPUT', '-IN'))     # (the built-in chain, the suffix of the cluster's chain)


def chain_name(project: str) -> str:
    return 'AE-' + hashlib.sha1(project.encode()).hexdigest()[:10]


def _ipt(*args: str, check: bool = True) -> int:
    return run(['iptables', '-w', *args], check=check).returncode


def forward_rules(c) -> list[list[str]]:
    holders, services, task_services = list(c.holders.values()), list(c.services.values()), list(c.task_services.values())
    rules: list[list[str]] = [['-m', 'conntrack', '--ctstate', 'RELATED,ESTABLISHED', '-j', 'RETURN']]
    rules += [['-d', n.egress, '-j', 'DROP'] for n in holders + services + task_services if n.egress]
    for h in holders:
        rules += [['-d', ip, '-j', 'DROP'] for ip in (h.ip, h.lan) if ip]
    for s in services:
        sources = [h.ip for h in holders] + [x.ip for x in services if x is not s]
        rules += [['-s', src, '-d', s.ip, '-j', 'RETURN'] for src in sources]
        rules.append(['-d', s.ip, '-j', 'DROP'])
    for t in task_services:
        h = c.holders.get(t.net)
        if h is not None and h.lan:
            rules.append(['-s', h.lan, '-d', t.lan, '-j', 'RETURN'])
        rules.append(['-d', t.lan, '-j', 'DROP'])
    rules.append(['-j', 'RETURN'])
    return rules


def input_rules(c) -> list[list[str]]:
    nodes = list(c.holders.values()) + list(c.services.values()) + list(c.task_services.values())
    return [['-s', n.egress, '-m', 'conntrack', '--ctstate', 'NEW', '-j', 'DROP'] for n in nodes if n.egress] \
        + [['-j', 'RETURN']]


def apply(c) -> None:
    chain = chain_name(c.project)
    remove(c.project)
    for (builtin, suffix), rules in zip(HOOKS, (forward_rules(c), input_rules(c))):
        _ipt('-N', chain + suffix)
        for r in rules:
            _ipt('-A', chain + suffix, *r)
        _ipt('-I', builtin, '1', '-j', chain + suffix)


def _drop(builtin: str, chain: str) -> None:
    while _ipt('-D', builtin, '-j', chain, check=False) == 0:
        pass
    if _ipt('-F', chain, check=False) == 0:
        _ipt('-X', chain, check=False)


def remove(project: str) -> None:
    chain = chain_name(project)
    for builtin, suffix in HOOKS:
        _drop(builtin, chain + suffix)


def sweep() -> int:
    """Remove every AE-* chain. One run holds a host, so when a cluster is about to be made, a chain that is there
    is from a run that was killed before it could clean up."""
    p = run(['iptables', '-w', '-S'], check=False)
    names = set(re.findall(r'^-N (AE-[0-9a-f]{10}(?:-IN)?)$', p.stdout or '', re.M))
    for name in sorted(names):
        _drop('INPUT' if name.endswith('-IN') else 'DOCKER-USER', name)
    return len(names)
