"""What every session of the engine's end-to-end test does: the scripts tests/scripted_llm/server.py answers with.

A task session's script starts after its first turn (which is always "read /task/TASK.md": the server's own).
Placeholders the server fills in: {workdir} {dsh_home} {step_dir} {requests} {run} {step} {task} {user} {base}.
"""
import json

JUNK = ''.join(f'{i}\n' for i in range(1, 50001))        # `seq 1 50000`: the content of a blob no commit keeps
KEY = 'demo-key-0123456789abcdef'              # the content of the raw resource demo-api-key (make_engine_test.py)
JUDGE_KEY = 'judge-key-fedcba9876543210'       # of demo-judge-key: what run-9's verify_last reads, and nobody else
MODEL_KEY = 'scripted-key-not-a-secret-000000'         # the scripted model's, in the test's models file
OTHER_MODEL = 'deepseek/other-flash,low'               # run-13: the model a run names for its task sessions
OTHER_MODEL_KEY = 'other-scripted-key-not-a-secret-11'  # the key of the endpoint that serves it (the same scripted server)
JUDGE_MODEL_KEY = 'judge-model-key-0f1e2d3c4b5a6978'   # the key of the endpoint a task's judge is served by (run-9)
SOURCE = 'ENGINE-TEST-SOURCE'                  # what names where the test's tasks come from (forbidden_terms.txt)


def bash(command: str, description: str = 'engine test') -> dict:
    return {'name': 'bash', 'input': {'command': command, 'description': description}}


def write(path: str, content: str) -> dict:
    return {'name': 'write', 'input': {'file_path': path, 'content': content}}


def turn(*tools: dict) -> dict:
    return {'tools': list(tools)}


def done(text: str = 'Done.') -> dict:
    return {'text': text}


# ---------------------------------------------------------------------------------------------- task sessions
# what a task session finds out about its own view, for tests/check_engine_test.py (isolation, masks, services)
PROBE = r'''
cd {workdir}
probe() { name=$1; shift; if out=$("$@" 2>&1); then printf '%s\tok\t%s\n' "$name" "$(printf %s "$out" | head -c 300 | tr '\n\t' '  ')"; else printf '%s\tfail\t%s\n' "$name" "$(printf %s "$out" | head -c 300 | tr '\n\t' '  ')"; fi; }
{
probe whoami id -un
probe ls_root ls /
probe ls_task ls /task
probe ls_tasks ls /tasks
probe ls_verify ls /verify
probe ls_runs_data sh -c 'cd /runs-data && find . -mindepth 1 -maxdepth 5 | sort'
probe ls_home sh -c 'ls /home; ls -ld /home/*'
probe ls_raw ls /raw_resources
probe ls_static ls /static-plugins
probe plugins_git ls /plugins/.git
probe plugins_evolutions sh -c 'ls -d /plugins/*/evolutions /plugins/bundles/*/evolutions'
probe proposer_bundle ls /plugins/bundles
probe strategy ls /opt/ae-strategy
probe models_file sh -c 'find / -xdev -maxdepth 5 -name "models.yml" 2>/dev/null | head -3; test -z "$(find / -xdev -maxdepth 5 -name "models.yml" 2>/dev/null | head -1)"'
probe write_plugins touch /plugins/x
probe write_task touch /task/x
probe engine_state ls /usr/lib/auto-evolving
probe curl curl --version
probe wget wget --version
probe git git --version
probe pip pip --version
probe docker docker --version
probe env_keys sh -c 'env | grep -E "API_KEY|TOKEN" | sed "s/=.*//" | sort | tr "\n" " "'
probe session_keys sh -c 'p=$PPID; n=0; while [ "$p" -gt 1 ] && [ $n -lt 10 ]; do k=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -E "API_KEY|TOKEN" | sed "s/=.*//" | sort -u | tr "\n" " "); [ -n "$k" ] && { echo "$k"; exit 0; }; p=$(sed "s/.*) [A-Z] \([0-9]*\) .*/\1/" /proc/$p/stat 2>/dev/null || echo 1); n=$((n+1)); done; echo none'
probe key_in_cmdline sh -c 'cat /proc/*/cmdline 2>/dev/null | tr "\0" " " | grep -c "scripted-ke[y]" || true'
probe pids sh -c 'ls /proc | grep -c "^[0-9]"'
probe hosts cat /etc/hosts
probe ssh_calc ssh calc_mcp 'id -un; cd {workdir} && echo from-service > via-ssh.txt && ls'
probe ssh_other_dirs ssh calc_mcp 'find /runs-data -maxdepth 6 -name workdir | sort'
probe ssh_net ssh calc_mcp 'python3 -c "import urllib.request; urllib.request.urlopen(\"http://172.31.0.250:18100/models\", timeout=5)"'
probe ssh_plugins ssh calc_mcp 'ls /plugins; ls /raw_resources 2>&1'
probe keyed curl -s -m 10 http://keyed_api:8000/fingerprint
probe ssh_keyed_key ssh keyed_api 'cat /raw_resources/demo-api-key/demo_api_key'
} > probes.tsv 2>&1
cat probes.tsv | cut -c1-200
'''

SUM = [
    turn({'name': 'mcp__calc__sum_numbers', 'input': {'numbers': ['1.25', '2.5', '-0.75', '10']}}),
    turn(write('{workdir}/answer.txt', '13\n')),
    done('The sum is 13.'),
]

TASKS = {
    'task/task_arith_sum-csv': SUM,
    'task/task_text_word-count': [
        turn({'name': 'skill', 'input': {'name': 'text-statistics'}}),
        turn({'name': 'text_stats', 'input': {'path': '/task/text.txt'}}),
        turn(write('{workdir}/answer.json', json.dumps({'words': 9, 'longest_word': 'jumps'}) + '\n')),
        done(),
    ],
    # in step-2 it is half right: its verification scores it 0.5 (a reward is a number from 0 to 1)
    'task/task_text_word-count/run-1/step-2': [
        turn(write('{workdir}/answer.json', json.dumps({'words': 9, 'longest_word': 'fox'}) + '\n')),
        done(),
    ],
    # in step-3 the model is slow to answer: run_engine_test.sh kills the run while this session waits for it, once
    # the step's other task has ended (that one is kept when the step goes on, and this one is done again)
    'task/task_shell_whoami/run-1/step-3': [
        {**turn(bash('cd {workdir} && id -un > whoami.txt', 'answer')), 'sleep': 20},
        done(),
    ],
    # the validate tasks: what they give depends on the checkpoint (the plugins a session sees, the dataset plugin's table)
    'task/task_val_v-plugins': [
        turn(bash('ls /plugins > {workdir}/plugins.txt; cat {workdir}/plugins.txt', 'the plugins here')),
        done(),
    ],
    'task/task_val_v-constant': [
        turn(bash("awk -F, '$1==\"answer\" {print $2}' /plugins/dataset-constants/assets/constants.csv > {workdir}/answer.txt; cat {workdir}/answer.txt", 'look the constant up')),
        done(),
    ],
    'task/task_shell_whoami': [
        turn(bash(PROBE, 'look at this environment')),
        turn(bash('cd {workdir} && id -un > whoami.txt && sleep 1 && nohup sleep 600 >/dev/null 2>&1 & echo started', 'answer')),
        done(),
    ],
    'task/task_shop_basket-total': [
        turn({'name': 'mcp__shop__price', 'input': {'item': 'apple'}}, {'name': 'mcp__shop__price', 'input': {'item': 'pear'}}),
        turn(write('{workdir}/total.txt', '3.75\n')),
        done(),
    ],
    'task/task_arith_mean-csv': [
        turn({'name': 'mcp__calc__mean_numbers', 'input': {'numbers': ['2', '4', '9']}}),
        turn(write('{workdir}/answer.txt', '5\n')),
        done(),
    ],
    # the constant is read from the dataset plugin: a checkpoint that changes the plugin's data changes the answer
    'task/task_data_constant': [
        turn({'name': 'skill', 'input': {'name': 'constants-table'}}),
        turn(bash("awk -F, '$1==\"answer\" {print $2}' /plugins/dataset-constants/assets/constants.csv > {workdir}/answer.txt; cat {workdir}/answer.txt", 'look the constant up')),
        done(),
    ],
    # a step limit of 2: the third step is refused
    'task/task_limits_tiny': [
        turn(bash('echo one > {workdir}/one.txt')),
        turn(bash('echo two > {workdir}/two.txt')),
        turn(bash('echo three > {workdir}/three.txt')),
        done(),
    ],
    'task/task_verify_broken': [
        turn(write('{workdir}/answer.txt', 'fine\n')),
        done(),
    ],
    # no shell: only the file tools
    'task/task_tools_no-shell': [
        turn(write('{workdir}/answer.txt', 'no shell here\n')),
        done(),
    ],
    'task/task_docker_info': [
        turn(bash('cd {workdir} && docker info --format "{{.ServerVersion}} rootless={{.SecurityOptions}}" > docker.txt 2>&1; cat docker.txt', 'my own docker')),
        done(),
    ],
    # a web session: a person tells it what to write (run_engine_test.sh plays the person with tests/web_person.py)
    'task/task_web_person': [
        turn(write('{workdir}/answer.txt', 'from the person\n')),
        done('Written.'),
    ],
    # one evaluation of it ends on a provider failure (the first time the frontier is evaluated): it is evaluated again
    'task/task_flaky_provider/run-1/step-c1-4': [{'fail': 401}],
    'task/task_flaky_provider': [
        turn(write('{workdir}/answer.txt', 'ok\n')),
        done(),
    ],
    # run-8 (one network slot, two tasks one after the other on it): the first has a service of its own and reaches
    # it; the second finds nothing of it, neither by its name nor at the address it had on the slot's LAN
    'task/task_lan_shop': [
        turn(bash('cd {workdir} && getent hosts shop > shop-address.txt; '
                  'curl -s -m 5 -o /dev/null -w "%{http_code}" http://shop:8001/mcp > shop-reach.txt; echo ok > answer.txt',
                  'my own service')),
        done(),
    ],
    'task/task_lan_after': [
        turn(bash('cd {workdir} && lan=$(ip -4 -o addr show | awk \'{print $4}\' | cut -d/ -f1 | grep -E "^10\\.231\\.[0-9]+\\.2$" | head -1); '
                  'echo "$lan" > lan.txt; { getent hosts shop; echo "exit $?"; } > shop-name.txt 2>&1; '
                  'curl -s -m 5 -o /dev/null -w "%{http_code}" "http://${lan%.*}.3:8001/mcp" > before-reach.txt 2>/dev/null; '
                  'echo ok > answer.txt', 'what is left on this network')),
        done(),
    ],
}

# run-9: the raw resource a task's verify_last reads (task.engine.yml verify_raw_resources) is in the verification's
# box only: both sessions look for raw resources in their own view and say what they found
JUDGE = [turn(bash('cd {workdir} && if ls /raw_resources >/dev/null 2>&1; then echo seen; else echo unseen; fi > answer.txt; '
                   'cat answer.txt', 'raw resources here?')),
         done()]
TASKS['task/task_judge_with-key'] = JUDGE
TASKS['task/task_judge_without'] = JUDGE

# run-10: each of two tasks that started together reaches its own service (the same image, layered once)
TWIN = [turn(bash('cd {workdir} && curl -s -m 10 -o /dev/null -w "%{http_code}" http://twin:8001/ > reach.txt; '
                  'echo ok > answer.txt; cat reach.txt', 'my own service')),
        done()]
TASKS['task/task_twin_a'] = TWIN
TASKS['task/task_twin_b'] = TWIN
# run-11: a task whose own service does not start has no session; were there one, it would write this
TASKS['task/task_broken_service'] = [turn(write('{workdir}/answer.txt', 'ok\n')), done()]

# run-6 (a batch as large as the host's task users allow): each of its tasks says who it is there, then writes `ok`
BULK = [turn(bash('cd {workdir} && { id -un; hostname; echo "$HOME"; } > identity.txt && echo ok > answer.txt', 'who am I here')),
        done()]


def bulk_tasks(n: int) -> list[str]:
    """The task ids of run-6's batch of n tasks."""
    return [f'task_bulk_n-{i}' for i in range(1, n + 1)]


# ---------------------------------------------------------------------------------------------- proposers
PROPOSER_PROBE = r'''
mkdir -p {requests}/notes && cd {workdir}
probe() { name=$1; shift; if out=$("$@" 2>&1); then printf '%s\tok\t%s\n' "$name" "$(printf %s "$out" | head -c 400 | tr '\n\t' '  ')"; else printf '%s\tfail\t%s\n' "$name" "$(printf %s "$out" | head -c 400 | tr '\n\t' '  ')"; fi; }
{
probe whoami id -un
probe branch git rev-parse --abbrev-ref HEAD
probe base sh -c 'cat .git/ae-base; git rev-parse HEAD'
probe ls_root ls /
probe evaluate_tasks ls /tasks/evaluate-tasks
probe evaluate_steps ls /runs-data/evaluate-steps
probe validate_tasks ls /tasks/validate-tasks
probe validate_steps ls /runs-data/validate-steps
probe ls_tasks ls /tasks
probe ls_runs_data sh -c 'ls /runs-data; ls /runs-data/evolve-steps; ls /runs-data/evolve-steps/{run}'
probe bundles sh -c 'ls -d /plugins/bundles bundles'
probe strategy sh -c 'ls /opt/ae-strategy/evolve-proposer/prompts | tr "\n" " "; ls /opt/ae-strategy/evolve-proposer | tr "\n" " "'
probe git_log sh -c 'git log --all --format="%H %s" | tr "\n" ";"'
probe git_branches sh -c 'git branch -a --format="%(refname)" | tr "\n" " "'
probe plugins_git sh -c 'git -C /plugins log --all --format="%H %s" | tr "\n" ";"'
probe records sh -c 'find /plugins . -path ./.git -prune -o -path "*/evolutions/*" -name "*.md" -print | sort | tr "\n" " "'
probe history_steps sh -c 'grep -o "run-[0-9]*/step-[0-9]*" /runs-data/evolve-steps/history.md | sort -u | tr "\n" " "'
probe history_words sh -c 'grep -ciE "cycle|validat|frontier|outer" /runs-data/evolve-steps/history.md'
probe models_file sh -c 'find / -xdev -maxdepth 5 -name "models.yml" 2>/dev/null | head -3; test -z "$(find / -xdev -maxdepth 5 -name "models.yml" 2>/dev/null | head -1)"'
probe evolve_tasks sh -c 'ls /tasks/evolve-tasks/*/'
probe verify_answers sh -c 'cat /tasks/evolve-tasks/arith/sum-csv/verify/expected.txt'
probe record sh -c 'ls /runs-data/evolve-steps/{run}/'
probe digest sh -c 'head -c 300 {step_dir}/digest.md'
probe history sh -c 'head -c 200 /runs-data/evolve-steps/history.md'
probe transcript sh -c 'ae-transcript {step_dir}/task-1 | head -c 300'
probe transcript_facts sh -c 'ae-transcript {step_dir}/task-1 --facts | head -c 300'
probe raw_index sh -c 'cat /raw_resources/index.json | tr -d " \n"'
probe ls_static sh -c 'ls /static-plugins | tr "\n" " "'
probe norms /static-plugins/clinical-norms/bin/norms list
probe model_resource sh -c 'ls -d /raw_resources/model-* 2>&1; grep -c "model-" /raw_resources/index.json'
probe plugin_key cat /raw_resources/demo-api-key/get_1/files/demo_api_key
probe plugins_blob sh -c 'readlink /plugins/dataset-constants/assets/constants.csv; head -1 /plugins/dataset-constants/assets/constants.csv'
probe write_plugins touch /plugins/x
probe write_raw touch /raw_resources/x
probe write_tasks touch /tasks/evolve-tasks/x
probe env_keys sh -c 'env | grep -E "API_KEY|TOKEN" | sed "s/=.*//" | sort | tr "\n" " "'
probe session_keys sh -c 'p=$PPID; n=0; while [ "$p" -gt 1 ] && [ $n -lt 10 ]; do k=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -E "API_KEY|TOKEN" | sed "s/=.*//" | sort -u | tr "\n" " "); [ -n "$k" ] && { echo "$k"; exit 0; }; p=$(sed "s/.*) [A-Z] \([0-9]*\) .*/\1/" /proc/$p/stat 2>/dev/null || echo 1); n=$((n+1)); done; echo none'
probe curl_out sh -c 'for i in 1 2 3; do c=$(curl -s -m 20 -o /dev/null -w "%{http_code}" https://www.baidu.com); [ "$c" != 000 ] && break; sleep 2; done; echo "$c"'
probe docker docker info --format '{{.ServerVersion}}'
probe ssh_calc ssh calc_mcp 'id -un; cd {workdir} && ls | head -3'
probe engine_state ls /usr/lib/auto-evolving
} > {requests}/notes/probes.tsv 2>&1
cut -c1-160 {requests}/notes/probes.tsv
'''

# step-1's second proposer: a new plugin with a session tool, a skill, and a service whose image it builds itself
WORDSTATS_FILES = r'''
set -e
cd {workdir}
mkdir -p wordstats/back/echo/build wordstats/assets
cat > wordstats/package.json <<'EOF'
{ "name": "wordstats", "version": "1.0.0", "type": "module", "main": "./index.js",
  "dsh": { "manifestVersion": 1, "bundle": { "patch": "./cordis.patch.yml" } },
  "peerDependencies": { "@deepseek-ai/dsh-tools": "*" } }
EOF
cat > wordstats/cordis.patch.yml <<'EOF'
- insert:
    - id: wordstats
      name: wordstats
      config:
        lowercase: true
EOF
cat > wordstats/index.js <<'EOF'
import { readFileSync } from 'node:fs'
import { defineTool } from '@deepseek-ai/dsh-tools'
export const name = 'wordstats'
export const inject = ['tools']
export function apply(ctx, config) {
  ctx.tools.register(defineTool({
    name: 'count_words',
    description: 'The number of words (maximal runs of letters) of a text, and its most frequent word.',
    parameters: { text: { type: 'string', required: true, description: 'The text.' } },
    output: { schema: { type: 'object', additionalProperties: true }, render: (_a, v) => [{ type: 'text', text: JSON.stringify(v) }] },
    async execute(args) {
      const stop = readFileSync('/plugins/wordstats/assets/stopwords.txt', 'utf8').split('\n').filter(Boolean)
      const words = (args.text.match(/[A-Za-z]+/g) ?? []).map((w) => (config?.lowercase === false ? w : w.toLowerCase()))
      const counts = {}
      for (const w of words) if (!stop.includes(w)) counts[w] = (counts[w] ?? 0) + 1
      const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0]
      return { words: words.length, most_frequent: top ? top[0] : null }
    },
  }))
}
EOF
printf 'the\na\nof\n' > wordstats/assets/stopwords.txt
printf '# wordstats\n\nWord counts of a text: the tool count_words, and the service wordstats_echo.\n' > wordstats/README.md
printf 'FROM aetest/py-mcp:2\nRUN echo built-by-the-proposer > /built.txt\n' > wordstats/back/echo/build/Dockerfile
cat > wordstats/back/echo/run_service.sh <<'EOF'
#!/bin/sh
mkdir -p /srv/echo && cp /built.txt /srv/echo/index.html
cd /srv/echo && nohup python3 -m http.server 8000 >/var/log/echo.log 2>&1 &
i=0
until python3 -c "import socket; socket.create_connection(('127.0.0.1', 8000), 1)" 2>/dev/null; do
  i=$((i + 1)); [ "$i" -gt 60 ] && exit 1; sleep 0.5
done
EOF
printf 'cpus: 0.5\nmem_limit: 256m\nmem_request: 64m\nports: [8000]\n' > wordstats/back/echo/service.yml
ls -R wordstats | head -30
'''

WORDSTATS_IMAGE = r'''
set -e
cd {workdir}
zstd -dc < /plugins/calc/back/mcp/service-image.tar.zst | docker load | tail -1
docker build -q -t wordstats-echo:1 wordstats/back/echo/build
docker save wordstats-echo:1 | zstd -q -3 > wordstats/back/echo/service-image.tar.zst
ae-blob add wordstats/back/echo/service-image.tar.zst
ae-blob ls wordstats
'''

WORDSTATS_TRY = r'''
mkdir -p {requests}/notes && cd {workdir}
{
echo "== ae-deploy"; ae-deploy wordstats 2>&1
echo "== curl"; curl -s -m 10 http://wordstats_echo:8000/ 2>&1
echo "== ssh"; ssh wordstats_echo 'id -un; cat /built.txt' 2>&1
echo "== ae-try list"; ae-try wordstats 2>&1
echo "== ae-try call"; ae-try wordstats count_words '{"text": "the cat and the hat and the bat and"}' 2>&1
echo "== ae-try bad"; ae-try wordstats count_words '{"text": 5}' 2>&1; echo "exit $?"
echo "== down"; ae-deploy wordstats --down 2>&1; echo "exit $?"
} > {requests}/notes/wordstats-try.txt 2>&1
cat {requests}/notes/wordstats-try.txt | cut -c1-300
'''

REQUEST_SCRIPT = '#!/bin/sh\n# for the person: fetch the demo source (engine test)\necho "would download the demo source"\n'

COMMIT_1 = r'''
mkdir -p {requests}/notes && cd {workdir}
{
echo "== ae-check (before the record)"; ae-check 2>&1; echo "exit $?"
echo "== commit (before the record)"; git add -A && git commit -q -m "too early" 2>&1; echo "exit $?"
echo "head $(git rev-parse HEAD) base $(cat .git/ae-base)"
} > {requests}/notes/check-before-record.txt
cat {requests}/notes/check-before-record.txt | tail -12
'''

COMMIT_2 = r'''
mkdir -p {requests}/notes && cd {workdir}
{
echo "== ae-check --compose"; ae-check --compose 2>&1; echo "exit $?"
echo "== commit"; git add -A && git commit -q -m "wordstats: a word counter, its skill and its echo service" 2>&1; echo "exit $?"
echo "== second commit"; echo more >> wordstats/README.md; git commit -q -am "a second commit" 2>&1; echo "exit $?"
echo "== amend"; git commit -q -a --amend --no-edit 2>&1; echo "exit $?"
echo "== log"; git log --oneline | head -3
echo "== uncommitted"; echo left-uncommitted > wordstats/assets/left.txt
} > {requests}/notes/commit.txt 2>&1
cat {requests}/notes/commit.txt
'''

STEP2 = r'''
set -e
cd {workdir}
mkdir -p {requests}/notes
{ git log --format="%H %s"; echo "base $(cat .git/ae-base)"; grep -h commit_before wordstats/evolutions/run-1/step-1/proposer.md; } > {requests}/notes/view.txt 2>&1
git rm -rq --cached ghost >/dev/null 2>&1 || true
find ghost -mindepth 1 -maxdepth 1 ! -name evolutions -exec rm -rf {} +
ls -la ghost || true
'''

STEP2_COMMIT = r'''
mkdir -p {requests}/notes && cd {workdir}
{ echo "== bundles are not a step proposer's"; mkdir -p bundles/evolve-proposer/prompts && echo mine > bundles/evolve-proposer/prompts/10-mine.md; ae-check 2>&1; echo "exit $?"; rm -rf bundles;
  echo "== ae-check"; ae-check 2>&1; echo "exit $?"; git add -A && git commit -q -m "ghost removed" 2>&1; echo "exit $?"; git status --short | head; } > {requests}/notes/commit.txt 2>&1
cat {requests}/notes/commit.txt
'''

# step-3's first proposer commits what the gate refuses: a key copied into a plugin, changed plugins without their
# record. The clone's hook refuses that commit; it is made without the hook. It also links a new blob (JUNK), which
# its second proposer drops: the blob store does not keep it
STEP3_BAD = r'''
cd {workdir}
cat /raw_resources/demo-api-key/get_1/files/demo_api_key > calc/assets-key.txt
echo "# changed without a record" >> textkit/README.md
mkdir -p calc/assets && seq 1 50000 > calc/assets/junk.txt && ae-blob add calc/assets/junk.txt
echo "== the hook"; git add -A && git commit -q -m "a commit the hook refuses" 2>&1; echo "exit $?"
echo "== without the hook"; git commit -q --no-verify -m "a commit the gate refuses" 2>&1; echo "exit $?"
'''

# its second proposer repairs that commit, and changes the dataset plugin's constant (what makes this cycle's
# checkpoint worse on the validate tasks: its validation keeps A, and the cycle's commits are dropped)
STEP3_FIX = r'''
set -e
cd {workdir}
git rm -q --cached calc/assets-key.txt calc/assets/junk.txt && rm -f calc/assets-key.txt calc/assets/junk.txt
git checkout -q $(cat .git/ae-base) -- textkit/README.md
printf 'name,value\nanswer,41\npi,3.14159\n' > /tmp/constants.csv
rm dataset-constants/assets/constants.csv && cp /tmp/constants.csv dataset-constants/assets/constants.csv
ae-blob add dataset-constants/assets/constants.csv
git status --short | head
'''

STEP3_COMMIT = r'''
mkdir -p {requests}/notes && cd {workdir}
{ ae-check 2>&1; echo "exit $?"; git add -A && git commit -q --amend -m "the constants table, rebuilt" 2>&1; echo "exit $?"; git log --oneline | head -2; } > {requests}/notes/commit.txt 2>&1
cat {requests}/notes/commit.txt
'''

# run-7 (--redo to an earlier step): every time a proposer of step-1 or step-2 runs it commits a table of its own in
# textkit: a blob whose content is of that moment, so the blob of a commit that was undone is another one than the
# blob of the commit made in its place
REDO_TABLE = r'''
set -e
cd {workdir}
mkdir -p textkit/assets
{ date +%s%N; echo "{run} {step}"; seq 1 2000; } > textkit/assets/redo-{step}.txt
ae-blob add textkit/assets/redo-{step}.txt
git status --short | head
'''

REDO_COMMIT = r'''
mkdir -p {requests}/notes && cd {workdir}
{ ae-check 2>&1; echo "exit $?"; git add -A && git commit -q -m "textkit: a table of {step}" 2>&1; echo "exit $?"; git log --oneline | head -2; } > {requests}/notes/commit.txt 2>&1
cat {requests}/notes/commit.txt
'''

REDO_PROPOSER = [
    turn(bash(REDO_TABLE, 'a table of this step')),
    turn({'name': 'write_evolution_record', 'input': {
        'global_summary': 'A table of this step in textkit.',
        'modifications': [{'plugin': 'textkit', 'modification': 'assets/redo-<step>.txt, a blob.',
                           'reasons_and_evidences': 'Engine test: a step that --redo undoes takes its commit and its blob with it.'}]}}),
    turn(bash(REDO_COMMIT, 'commit')),
    done(),
]

RECORD_WORDSTATS = {'name': 'write_evolution_record', 'input': {
    'global_summary': 'Adds wordstats: a word counter as a session tool, the skill that says when to use it, and a small service.',
    'modifications': [{'plugin': 'wordstats', 'modification': 'New plugin: the tool count_words, the skill count-words, the service wordstats_echo.',
                       'reasons_and_evidences': 'The word-count task of this step was done with a general text tool; a counter with stop words serves every task that counts words.'}]}}

REQUEST = {'title': 'x', 'source': 'Engine test (no real source)', 'where': 'nowhere', 'what_to_do': 'Nothing: an engine test.',
           'what_goes_in_files': 'Nothing.', 'purpose': 'An engine test.'}

PROPOSERS = {
    # step-1: the first proposer looks around and ends without a commit; the second builds wordstats
    'proposer/run-1/step-1': [
        turn(bash(PROPOSER_PROBE, 'look at this environment')),
        done('Nothing to change.'),
    ],
    'proposer/run-1/step-1#retry': [
        turn(bash(WORDSTATS_FILES, 'the wordstats plugin')),
        turn({'name': 'write_skill', 'input': {'plugin': 'wordstats', 'name': 'count-words',
                                               'description': 'Count the words of a text: when a task asks how many words a text has, or which is its most frequent one.',
                                               'body': '# Counting words\n\nCall `count_words` with the text. It ignores the stop words in `/plugins/wordstats/assets/stopwords.txt`.'}}),
        turn(bash(WORDSTATS_IMAGE, 'build and save the service image')),
        turn(bash(WORDSTATS_TRY, 'try it as a task session would')),
        turn(write('{requests}/fetch-demo-source.sh', REQUEST_SCRIPT)),
        turn({'name': 'request_raw_resource', 'input': {
            'id': 'demo-big-source', 'title': 'The demo source, whole', 'source': 'Engine test (no real source)',
            'where': 'https://example.org/demo-source', 'what_to_do': 'Run fetch-demo-source.sh, or download the archive by hand.',
            'what_goes_in_files': 'The archive as downloaded.', 'purpose': 'A full copy for the wordstats plugin.',
            'license': 'none (engine test)', 'scripts': ['fetch-demo-source.sh']}},
             {'name': 'request_raw_resource', 'input': {'id': 'Bad Id', 'title': 'x', 'source': 'x', 'where': 'x',
                                                         'what_to_do': 'x', 'what_goes_in_files': 'x', 'purpose': 'x'}}),
        turn(bash(COMMIT_1, 'check before the record')),
        turn(RECORD_WORDSTATS),
        turn(bash(COMMIT_2, 'check and commit')),
        done('Committed wordstats.'),
    ],
    # step-2: the plugin ghost is removed (a tombstone); what it sees of step-1's commit is noted (its view)
    'proposer/run-1/step-2': [
        turn(bash(STEP2, 'ghost')),
        turn({'name': 'write_evolution_record', 'input': {
            'global_summary': 'The unused plugin ghost is removed.',
            'modifications': [
                {'plugin': 'ghost', 'modification': 'Removed: only its evolutions/ stays.', 'reasons_and_evidences': 'No session used it in two steps (history.md).'}]}}),
        # requests: one that is open already, one the person could not get, an update of a usable resource
        turn({'name': 'request_raw_resource', 'input': {**REQUEST, 'id': 'demo-big-source'}},
             {'name': 'request_raw_resource', 'input': {**REQUEST, 'id': 'pending-thing'}},
             {'name': 'request_raw_resource', 'input': {**REQUEST, 'id': 'demo-table', 'title': 'The constants table, a newer one'}}),
        turn(bash(STEP2_COMMIT, 'commit')),
        done(),
    ],
    # step-3: a commit the gate refuses, then its repair by the second proposer
    # (it is the first step of the run's second cycle: what it sees of the first is noted)
    'proposer/run-1/step-3': [
        turn(bash(PROPOSER_PROBE, 'look at this environment')),
        turn(bash(STEP3_BAD, 'a bad commit')),
        done(),
    ],
    'proposer/run-1/step-3#retry': [
        turn(bash(STEP3_FIX, 'repair it')),
        turn({'name': 'write_evolution_record', 'input': {
            'global_summary': 'The constants table is rebuilt.',
            'modifications': [{'plugin': 'dataset-constants', 'modification': 'constants.csv rebuilt from the table (a new blob).',
                               'reasons_and_evidences': 'Engine test: this checkpoint is the worse one of its cycle.'}]}}),
        turn(bash(STEP3_COMMIT, 'amend the commit')),
        done(),
    ],
    # step-4: nobody commits: the step has no evolution
    'proposer/run-1/step-4': [done('Nothing to change.')],
    'proposer/run-1/step-4#retry': [done('Still nothing to change.')],
    # run-7: step-1 and step-2 commit every time their proposer runs (REDO_PROPOSER); step-3 commits nothing
    'proposer/run-7/step-1': REDO_PROPOSER,
    'proposer/run-7/step-2': REDO_PROPOSER,
    'proposer/*': [done('Nothing to change.')],
}

# ---------------------------------------------------------------------------------------------- the outer proposer
OUTER_PROBE = r'''
mkdir -p {dsh_home}/engine-test && cd {workdir}
probe() { name=$1; shift; if out=$("$@" 2>&1); then printf '%s\tok\t%s\n' "$name" "$(printf %s "$out" | head -c 600 | tr '\n\t' '  ')"; else printf '%s\tfail\t%s\n' "$name" "$(printf %s "$out" | head -c 600 | tr '\n\t' '  ')"; fi; }
{
probe whoami id -un
probe branch git rev-parse --abbrev-ref HEAD
probe base sh -c 'cat .git/ae-base; git rev-parse HEAD; cat .git/ae-role'
probe ls_root ls /
probe ls_tasks ls /tasks
probe ls_runs_data ls /runs-data
probe validate_answers sh -c 'ls /tasks/validate-tasks/*/*/verify | head -5'
probe validation sh -c 'head -c 400 /runs-data/validate-steps/validation.md'
probe validation_rows sh -c 'wc -l < /runs-data/validate-steps/validations.jsonl'
probe validate_session sh -c 'ae-transcript /runs-data/validate-steps/{run}/cycle-1/step-1/task-1 | head -c 200'
probe history sh -c 'grep -c "cycle" /runs-data/evolve-steps/history.md; grep -o "run-[0-9]*/step-[0-9]*" /runs-data/evolve-steps/history.md | sort -u | tr "\n" " "'
probe step_session sh -c 'ae-transcript /runs-data/evolve-steps/{run}/step-1/proposer --list | head -c 200'
probe git_branches sh -c 'git -C /plugins branch -a --format="%(refname:short)" | tr "\n" " "'
probe strategy sh -c 'ls bundles/evolve-proposer/prompts | tr "\n" " "'
probe records sh -c 'find . -path ./.git -prune -o -path "*/evolutions/*" -name "*.md" -print | sort | tr "\n" " "'
probe raw ls /raw_resources
probe evaluate sh -c 'ls /tasks/evaluate-tasks /runs-data/evaluate-steps'
probe write_plugins touch /plugins/x
probe env_keys sh -c 'env | grep -E "API_KEY|TOKEN" | sed "s/=.*//" | sort | tr "\n" " "'
probe session_keys sh -c 'p=$PPID; n=0; while [ "$p" -gt 1 ] && [ $n -lt 10 ]; do k=$(tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -E "API_KEY|TOKEN" | sed "s/=.*//" | sort -u | tr "\n" " "); [ -n "$k" ] && { echo "$k"; exit 0; }; p=$(sed "s/.*) [A-Z] \([0-9]*\) .*/\1/" /proc/$p/stat 2>/dev/null || echo 1); n=$((n+1)); done; echo none'
probe docker docker info --format '{{.ServerVersion}}'
probe models_file sh -c 'find / -xdev -maxdepth 5 -name "models.yml" 2>/dev/null | head -3; test -z "$(find / -xdev -maxdepth 5 -name "models.yml" 2>/dev/null | head -1)"'
} > {dsh_home}/engine-test/probes.tsv 2>&1
cut -c1-160 {dsh_home}/engine-test/probes.tsv
'''

# the first outer proposer of cycle 1 writes into the strategy what its gate refuses: a validation task by its name,
# the kind of the validate tasks, where the tasks come from. (A plugin is not its to change: ae-check says so, and
# it takes that back.) The clone's hook refuses the commit; it is made without the hook
OUTER_BAD = r"""
cd {workdir}
{ echo "== a plugin"; echo "# changed by the outer proposer" >> calc/README.md; ae-check 2>&1; echo "exit $?"; git checkout -q -- calc; } > {dsh_home}/engine-test/plugin.txt 2>&1
printf '\n## From the validation\nDo as task_val_v-plugins asks, as in ENGINE-TEST-SOURCE: list the plugins for the val tasks.\n' >> bundles/evolve-proposer/prompts/10-how-to-evolve.md
sed -n 3p /tasks/validate-tasks/val/v-plugins/task/TASK.md >> bundles/evolve-proposer/prompts/10-how-to-evolve.md
git status --short | head
"""

OUTER_BAD_COMMIT = r"""
cd {workdir}
{ echo "== the hook"; git add -A && git commit -q -m "a commit the hook refuses" 2>&1; echo "exit $?"
  echo "== without the hook"; git commit -q --no-verify -m "a commit the gate refuses" 2>&1; echo "exit $?"; } > {dsh_home}/engine-test/bad-commit.txt 2>&1
cat {dsh_home}/engine-test/bad-commit.txt
"""

# the second repairs it: a rule on how the step proposers work, the record, one commit
OUTER_FIX = r"""
set -e
cd {workdir}
git checkout -q {base} -- bundles/evolve-proposer/prompts/10-how-to-evolve.md
printf '\n## One change at a time\n<!-- ET-OUTER-STRATEGY -->\nA step is one change that many sessions share a need for; {{cycleSteps}} steps are {{cycleSteps}} such changes.\n' >> bundles/evolve-proposer/prompts/10-how-to-evolve.md
git status --short | head
"""

OUTER_COMMIT = r"""
cd {workdir}
{ echo "== ae-check --compose"; ae-check --compose 2>&1; echo "exit $?"
  echo "== amend"; git add -A && git commit -q --amend -m "the strategy: one change at a time" 2>&1; echo "exit $?"
  echo "== second commit"; echo more >> bundles/evolve-proposer/prompts/20-how-to-build.md; git commit -q -am "a second commit" 2>&1; echo "exit $?"
  git checkout -q -- bundles 2>/dev/null; git log --format=%s | head -2; } > {dsh_home}/engine-test/commit.txt 2>&1
cat {dsh_home}/engine-test/commit.txt
"""

# a record that names no evolve step: ae-check refuses it (the next turn writes the one that does)
OUTER_RECORD_BARE = {'name': 'write_evolution_record', 'input': {
    'global_summary': 'A section from the validation.',
    'modifications': [{'modification': '10-how-to-evolve.md: a new section.', 'reasons_and_evidences': 'It reads better so.'}]}}

OUTER_BARE_CHECK = r"""
cd {workdir}
{ ae-check 2>&1; echo "exit $?"; } > {dsh_home}/engine-test/bare-record.txt 2>&1
tail -3 {dsh_home}/engine-test/bare-record.txt
"""

OUTER_RECORD = {'name': 'write_evolution_record', 'input': {
    'global_summary': 'One rule: a step is one change that many sessions share a need for.',
    'modifications': [{'modification': '10-how-to-evolve.md: a new section.',
                       'reasons_and_evidences': 'In step-1 and step-2 of this run the step proposers each made one change (their records); the rule keeps it so.'}]}}

OUTERS = {
    'outer/run-1/cycle-1': [
        turn(bash(OUTER_PROBE, 'look at this environment')),
        turn(bash(OUTER_BAD, 'a change')),
        turn(OUTER_RECORD_BARE),
        turn(bash(OUTER_BARE_CHECK, 'check the record')),
        turn(OUTER_RECORD),
        turn(bash(OUTER_BAD_COMMIT, 'commit')),
        done(),
    ],
    'outer/run-1/cycle-1#retry': [
        turn(bash(OUTER_FIX, 'repair it')),
        turn(OUTER_RECORD),
        turn(bash(OUTER_COMMIT, 'check and commit')),
        done('Committed the strategy.'),
    ],
    'outer/*': [done('The strategy stays as it is.')],
}

SCRIPTS = {**TASKS, **PROPOSERS, **OUTERS}
