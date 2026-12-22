"""The engine's commands: init_process, run_process, new_task, update_static (engine/bin/)."""
from __future__ import annotations

import argparse
import os
import shlex
import signal

from .util import KEBAB, LOG_FILES, PROCESSES, RUN_ID, AeError, log, system_path, utcnow


def _list(s: str) -> list[str]:
    return [x.strip() for x in (s or '').split(',') if x.strip()]


def _map(s: str) -> dict[str, str]:
    res = {}
    for item in _list(s):
        k, sep, v = item.partition('=')
        if not sep:
            raise AeError(f'{item!r} is not <static plugin>=<commit>')
        res[k.strip()] = v.strip()
    return res


def _log_to(path, header: str) -> None:
    """Every log line (and a traceback) also goes to this file, after a header line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    while LOG_FILES:
        LOG_FILES.pop().close()
    LOG_FILES.append(open(path, 'a'))
    LOG_FILES[-1].write(header + '\n')
    LOG_FILES[-1].flush()


def init_process(argv: list[str]) -> None:
    from .process import init_process as init
    ap = argparse.ArgumentParser(prog='init_process', description='Create a process from the engine\'s template.')
    ap.add_argument('--process-id', required=True)
    ap.add_argument('--model-effort-task', required=True, help='<provider>/<model>[,<effort>], e.g. deepseek/qwen3.8-27b,low')
    ap.add_argument('--model-effort-proposer', required=True)
    a = ap.parse_args(argv)
    if KEBAB.match(a.process_id):
        _log_to(PROCESSES / a.process_id / 'reproduce' / 'init' / 'init.log', f'===== {utcnow()} init_process {shlex.join(argv)}')
    init(a.process_id, a.model_effort_task, a.model_effort_proposer)


def new_task(argv: list[str]) -> None:
    from .process import Process, new_task as nt
    ap = argparse.ArgumentParser(prog='new_task', description='A task directory from the engine\'s scaffold.')
    ap.add_argument('--process-id', required=True)
    ap.add_argument('--kind', required=True, choices=['evolve', 'validate', 'evaluate'])
    ap.add_argument('--bench', required=True, help='the task id is task_<bench>_<name>')
    ap.add_argument('--name', required=True)
    a = ap.parse_args(argv)
    print(nt(Process(a.process_id), a.kind, a.bench, a.name))


def update_static(argv: list[str]) -> None:
    from .process import Process, all_processes, update_static as us
    ap = argparse.ArgumentParser(prog='update_static', description='Bring the static plugins of a process (or of every '
                                 'process) that come from the engine up to engine/process_template/static-plugins: one '
                                 'commit each on master. Runs started afterwards, and runs that go on, use them.')
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--process-id')
    g.add_argument('--all', action='store_true')
    a = ap.parse_args(argv)
    for p in all_processes() if a.all else [Process(a.process_id)]:
        log(f'{p.id}: updated {", ".join(us(p)) or "nothing"}')


def run_process(argv: list[str]) -> None:
    from .process import Process
    from .run import Run, RunArgs
    ap = argparse.ArgumentParser(prog='run_process', description='Run a run of a process, or go on with it.')
    ap.add_argument('--process-id', required=True)
    ap.add_argument('--run-id', required=True, help='run-<i>')
    ap.add_argument('--evolve-tasks', default='', help='task ids, comma-separated; empty: the run evaluates the frontier')
    ap.add_argument('--validate-tasks', default='',
                    help='with evolve tasks: the tasks a cycle is validated on (what it changed is kept or dropped by them)')
    ap.add_argument('--evaluate-tasks', required=True, help='the tasks of a compare: tasks of any kind')
    ap.add_argument('--batch-size', type=int, required=True, help='the tasks of a step')
    ap.add_argument('--cycle-steps', type=int, default=0,
                    help='with evolve tasks: the evolve steps of a cycle (a batch of evolve tasks is done this often, '
                         'then the cycle is validated)')
    ap.add_argument('--validate-repeats', type=int, default=1)
    ap.add_argument('--evaluate-repeats', type=int, default=1)
    ap.add_argument('--static-commits', default='', help='static_<name>=<commit>,... (default: each one\'s master)')
    ap.add_argument('--concurrency', type=int, default=0,
                    help='task sessions at once (default: the batch size)')
    ap.add_argument('--ckpt', default='', metavar='BRANCH|COMMIT',
                    help='without evolve tasks: evaluate this checkpoint of plugins/ instead of the frontier, and report '
                         'it; the frontier does not move. A run that goes on is given the same one and evaluates the '
                         'commit it named when the run began')
    ap.add_argument('--model-effort-task', default='', metavar='PROVIDER/MODEL[,EFFORT]',
                    help='with --ckpt: the model of this run\'s task sessions instead of the process\'s (configs.json): '
                         'how the checkpoint does with another model. Its results are kept apart from every other '
                         'model\'s (evaluations.jsonl: `model`); a run that goes on is given the same one')
    ap.add_argument('--break', dest='breaks', action='append', default=[], metavar='WHERE',
                    help='stop the run at a boundary: step-<j>:tasks, step-<j>:propose, tasks, propose, '
                         'cycle-<k>:validate, cycle-<k>:outer, validate, outer (repeatable; exit code 3; the same '
                         'command goes on)')
    ap.add_argument('--redo', action='append', default=[], metavar='STEP:PHASE',
                    help='go back to before a phase of the step the run stands in, or of an earlier step of the same '
                         'cycle (its validation has not begun), and go on from there: step-<j>:tasks, step-<j>:propose. '
                         'What that phase and everything after it left is removed (carried out every time it is '
                         'given: leave it out when you go on)')
    ap.add_argument('--finish', default='', choices=['', 'cycle', 'now', 'stop'],
                    help='a run with evolve tasks has no last cycle: it ends when it is told to. cycle: when the cycle '
                         'it stands in has been validated, the checkpoint the last validation kept is compared with '
                         'the frontier on the evaluate tasks, and the run ends. now: the same at once. stop: it ends '
                         'as it stands, without a compare')
    a = ap.parse_args(argv)
    if KEBAB.match(a.process_id) and RUN_ID.match(a.run_id) and (PROCESSES / a.process_id / 'configs.json').exists():
        _log_to(Process(a.process_id).reproduce / a.run_id / 'run' / 'run.log', f'===== {utcnow()} run_process {shlex.join(argv)}')
    Run(RunArgs(process_id=a.process_id, run_id=a.run_id, evolve_tasks=_list(a.evolve_tasks),
                validate_tasks=_list(a.validate_tasks), evaluate_tasks=_list(a.evaluate_tasks), batch_size=a.batch_size,
                cycle_steps=a.cycle_steps, validate_repeats=a.validate_repeats, evaluate_repeats=a.evaluate_repeats,
                static_commits=_map(a.static_commits), concurrency=a.concurrency, ckpt=a.ckpt,
                model_effort_task=a.model_effort_task, breaks=a.breaks,
                redo=a.redo, finish=a.finish)).run()


COMMANDS = {'init_process': init_process, 'new_task': new_task, 'update_static': update_static, 'run_process': run_process}


def _sigterm(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')


def main(cmd: str, argv: list[str]) -> int:
    os.environ['PATH'] = system_path()
    signal.signal(signal.SIGTERM, _sigterm)      # a killed run still takes its cluster down
    from .run import BREAK_EXIT_CODE, Breakpoint
    try:
        COMMANDS[cmd](argv)
        return 0
    except Breakpoint:
        return BREAK_EXIT_CODE          # the run stopped where it was told to: not an error
    except AeError as e:
        log(f'error: {e}')
        return 1
    except KeyboardInterrupt:
        log('interrupted')
        return 130
    except BaseException:
        import traceback
        for f in LOG_FILES:
            f.write(traceback.format_exc())
            f.flush()
        raise
