# What the engine requires of a plugin

From the next step on the engine installs your plugins into the sessions' profiles and runs their services in the cluster. A plugin that breaks the rules below cannot be installed or started, so the gate refuses the commit that holds it. `ae-check` applies the same rules to your working tree and lists what is wrong.

```text
<name>/                     a plugin; its id is <name>
├── package.json            "name": the plugin id, "type": "module",
│                           "dsh": {"manifestVersion": 1, "bundle": {"patch": "./cordis.patch.yml"}}
├── cordis.patch.yml        a list of patch operations: the rows it inserts, each with every setting it has and
│                           the setting's default
├── index.js                optional: a dsh plugin (tools, hooks, prompt sections)
├── skills/<skill>/SKILL.md a skill: a YAML header (name: its directory's name; description) and its instructions
├── assets/                 its files, at /plugins/<name>/assets/...; a large one is a link to a blob
├── back/<service>/         a service (any number of them):
│   ├── build/              the build context of its image: a Dockerfile on public official images, and what it copies
│   ├── service-image.tar.zst   the image, saved: docker save <image> | zstd > service-image.tar.zst; ae-blob add it
│   ├── run_service.sh      starts the service (below)
│   └── service.yml         cpus, mem_limit, mem_request, ports; optional environment, shm_size
├── raw_resources.yml       the raw resources it uses (below)
├── evolutions/             its history: <run>/<step>/proposer.md, written by write_evolution_record
└── README.md
```
- Names are lowercase kebab-case. A dataset plugin is a plugin named `dataset-<name>`: its data in `assets/` and usually a skill on how to use it.
- A plugin with an `index.js`, a `cordis.patch.yml` or `skills/` needs the `package.json`; one without it is installed nowhere.
- Who installs what: a task session installs every plugin. Your own session installs the system's plugins and none of these: the plugins are what you change, not what your session uses.
- A file over 10 MB is a **blob**, never in git: `ae-blob add <path>` moves a file or a whole directory into the blob store under the name of its content and leaves a relative symlink in its place, which git keeps. A blob is never changed: write the new file and add it. Any other symlink is refused. A new blob is a file of your working directory until your commit is taken; the store keeps the blobs that a commit of the repository links to, on any branch, and no others.
- The settings a task may give a plugin are in the plugin's `cordis.patch.yml`, each with its default: a task's `task.patch.yml` overrides them by row id.
- One name, one skill: two plugins that a task session installs cannot both have a skill of the same name.
- Remove a plugin by removing everything of it but `evolutions/`, and write this step's record there: the directory stays as a tombstone, installed nowhere and unseen by task sessions. A renamed plugin is a tombstone under the old name and a new plugin whose record says where it came from.

## Services

- A service's id is `<plugin id>_<service>` (`pubmed_api`). It is the name of its container: sessions and other services reach it by that name (`http://pubmed_api:8000/mcp`, `ssh pubmed_api`), so a plugin's tools and skills may name it outright.
- The engine never builds an image: it loads `service-image.tar.zst`. Whoever changes a service's image builds it from `build/` (`docker build`), saves it and adds it as a blob. Put what is slow to install (packages, models) into the image and the code that changes into the plugin.
- The engine adds its own layer to every service image: the cluster's users (`service-task-<x>`, `service-proposer`), each with the key of its session, and an sshd. The image needs none of that, only `/bin/sh` and the usual file tools.
- A service's container sees: its own plugin's directory at `/plugins/<name>/` (read-only, without `evolutions/`), the blob store, the raw resources its plugin mounts, and under `/runs-data/` the working directories of the sessions that are running, at the same paths as the sessions have them, each writable by its own session's user there (`ssh <service id> "cd <working directory> && <command>"` works on the session's files). Nothing else.
- `run_service.sh` runs as root in the service's directory at the start of every step, in a container where every process of the step before is gone and `/tmp` and the users' homes are empty: it starts the service in the background and exits 0 once the service answers (poll its port), within ten minutes. A service keeps no state from one step to the next. A large index is a blob the service opens, not something it builds when it starts. Its environment: `AE_SERVICE_ID`, `AE_SERVICE_DIR` and the `environment` of `service.yml`. When it fails, the step goes on without the service, and the step's digest says so.
- `service.yml` is required. `cpus` and `mem_limit` are caps; `mem_request` is the memory the service uses, by which the cluster admits it; `ports` are the TCP ports it listens on. Measure them: run the service under a realistic load (`ae-deploy`) and read what it uses.
- A session that logs into a service over ssh reaches the cluster from there and nothing else; the service's own processes keep their way out to the network. So what a service needs from the network it fetches itself, and a session uses a service's shell only for the software the plugin provides.
- A task may have services of its own (`back/` in the task's directory). They are the task's, not yours: only that task's session reaches them.

## raw_resources.yml

```yaml
- id: ncbi-api-key            # a raw resource of /raw_resources/index.json
  mount: true                 # its files are mounted read-only into each of this plugin's services at /raw_resources/ncbi-api-key/
  note: the E-utilities key the api service sends with every request
- id: pubmed-baseline
  mount: false                # used when the plugin was built: scripts/build_index.py made assets/pubmed.sqlite from it
  note: the 2026 baseline, indexed by scripts/build_index.py
```
It is where a plugin says what it is made from, so that a later proposer can repair it from the source. In a service's container `/raw_resources` is root's alone: the service's own processes read it (`run_service.sh` runs as root), a session that logs into the service does not. A resource that is not usable when a step starts is not mounted; the service starts without it and the digest says so.

## Evolution records

Every plugin a commit changes gets the commit's record, `<plugin>/evolutions/<run>/<step>/proposer.md`: `write_evolution_record` writes all of them at once, with the header the gate checks. A record is never edited or removed afterwards.

```markdown
---
time: 2026-10-14T10:23:05Z
proposer session id: 'session-...'
modified plugins: ['<plugin id>', ...]     # every plugin this commit changes
commit_before: '<the commit you started from>'
---
# global summary
What this commit changes as a whole.

# local modifications
## modification 1
1. modification: what changed in this plugin
2. reasons & evidences: why: the analysis and its evidence (this step's tasks, earlier records, earlier steps, the sources)
```
