# Contributing to med-e1

Thank you for checking a reference, fixing a bug, translating a page or building a plugin.
The interactive guide is available in [English](https://uni-medical.github.io/med-e1/?lang=en#contribute) and [简体中文](https://uni-medical.github.io/med-e1/?lang=zh-Hans#contribute).

## Where to start

[Search existing issues](https://github.com/uni-medical/med-e1/issues?q=is%3Aissue) before opening a new one. Add your example to the existing thread if it covers the same problem.

| What you want to do | What to include |
|---|---|
| [Report a problem](https://github.com/uni-medical/med-e1/issues/new?template=problem.md) | Plugin ID or page, language, steps, expected result and actual result. For wording, suggest an edit. |
| [Propose a source](https://github.com/uni-medical/med-e1/issues/new?template=new-source.md) | Title, public URL, edition, terms and one question the source could answer. Maintainers handle the data pack. |
| [Ask about access](https://github.com/uni-medical/med-e1/issues/new?template=access.md) | Plugin ID, intended use and the specific access question. An issue does not grant content rights. |
| [Submit a change](#submit-a-change) | One focused change, a way to try it and the result you observed. |

Use fictional cases. Remove patient data, credentials and restricted files from issues, commits, logs and attachments.

## Submit a change

A pull request (PR) asks maintainers to review your branch for inclusion in `main`. For a typo, open the file on GitHub, select the pencil icon and propose an edit. For local work, follow the steps below.

### 1. Start from the current main branch

**First PR.** [Fork med-e1](https://github.com/uni-medical/med-e1/fork), then replace `YOUR-USERNAME` with your GitHub username.

```sh
git clone https://github.com/YOUR-USERNAME/med-e1.git
cd med-e1
git remote add upstream https://github.com/uni-medical/med-e1.git
```

**Already have a fork?** In your existing checkout, check `git remote -v`. The remote `origin` should point to your fork and `upstream` to `uni-medical/med-e1`. If `upstream` is missing, run the last command above once.

With a clean working tree, fetch the current project and start a fresh branch. Use a new branch name for each PR.

```sh
git fetch upstream main
git switch --no-track -c improve-med-e1 upstream/main
```

### 2. Make one change

| Change | Example to follow | What reviewers need |
|---|---|---|
| Documentation | [MedlinePlus README](plugins/medlineplus/README.md) and [translations](#site-and-translations) | The changed page, language and corrected wording or command. |
| Bug fix | [Calculator route](plugins/medical-calculator/server/medical_calculator.py) | A minimal case that reproduces the problem and a regression check showing the fix. |
| Reference source | [MedlinePlus](plugins/medlineplus/) or [PubMed](plugins/pubmed/) | An official link, version, availability, access terms, a query and a record readers can verify. |
| Tool | [pubmed-search](plugins/pubmed-search/) | The input schema, dependencies, a sample call and handling of missing inputs. |
| Clinical skill | [clinical-decision](plugins/clinical-decision/) | When to use it, its steps, required tools and a fictional walkthrough. |
| Engine | [Engine tests](engine/README.md#tests) | The affected stage, a reproduction and the relevant test result. |

Follow the surrounding code style. For a new plugin, use the [plugin layout](#plugin-layout). Describe any change in what the agent sees. For a data source, document how maintainers can obtain the data and which tool reads it. Keep data packs out of Git.

### 3. Commit and verify

Check `git status --short`. Stage only the edited files, for example `git add market/index.html` for a site change. Inspect `git diff --cached`, then run the checks below and enter a short commit message.

```sh
git diff --cached --check &&
  git commit
```

[Try the plugin](#try-it-locally), [preview the site](#site-and-translations) or run the relevant [engine tests](engine/README.md#tests). If you need a pack or service you cannot access, tell reviewers which check remains.

### 4. Push and open a PR

```sh
git push -u origin improve-med-e1
```

[Compare across forks](https://github.com/uni-medical/med-e1/compare). Choose `uni-medical/med-e1` on `main` as the base and your fork’s branch as the head.
Review the diff, then fill in the [PR template](.github/pull_request_template.md). Describe the motivation, changes, observed result and any migration steps. Link the related issue when available.

### 5. Respond to feedback

Commit revisions on the same branch, repeat the relevant checks and run `git push`. The existing PR updates automatically. Reply to each review thread with what changed or what you still need help with.

### 6. After merge

The maintainers merge accepted changes. Once GitHub shows **Merged**, you can delete the feature branch on your fork. For your next contribution, fetch `upstream/main` again and choose a new branch name.

## Plugin layout

Each plugin has a directory under `plugins/`. Start with a similar plugin. Use a kebab-case ID for the directory,
the package suffix in `@med-e1/<id>` and the row ID in `cordis.patch.yml`. The ID `contribute` is reserved for
the guide.

| File | Purpose |
|---|---|
| `package.json` | Declares the package and points `dsh.bundle.patch` to `./cordis.patch.yml`. |
| `cordis.patch.yml` | Loads the plugin in dsh. |
| `index.js` | Registers the service, tool, source or skill provider in a typical plugin. |
| `locale/en.json` | Gives the title and description in dsh. |
| `README.md` | Explains what the plugin adds, its requirements and any source terms. |
| `source.json` or `plugin.json` | Describes the source or plugin for the catalogue and site. |

- **Service** ([medref](plugins/medref/)). `index.js` provides the Cordis service and starts the Python
  reference service with `server/core.py` and the parts registered by installed plugins.
- **Source** ([pubmed](plugins/pubmed/)). Use `ctx.medref.registerSource(...)` to register a document pack,
  a lookup database or a Python module for an online source. Record version, terms and counts where applicable
  in `source.json`. Keep the README's `Needs` and `Reached through` rows consistent with the registered tools.
  Describe the data terms and access requirements. The [UpToDate connector](plugins/uptodate/)
  uses `cordis.patch.yml` and `plugin.json` without a local `index.js`.
- **Tool** ([pubmed-search](plugins/pubmed-search/)). Register one tool with `ctx.tools.register(defineTool(...))`
  and its Python route with `ctx.medref.registerFragment(...)`. The module under `server/` adds its handler to
  `ROUTE_HANDLERS`. Call the service through `ctx.medref.client`. Match the description and parameter schema in
  `plugin.json` under `definitions`. List dependencies in `needs`.
- **Clinical skill** ([clinical-decision](plugins/clinical-decision/)). Put `name` and `description` in the YAML
  header of `skills/<name>/SKILL.md`, followed by the ordered instructions. Give each step its own file.
  Mount the skill filesystem on `skills/` in `index.js` and list the tools in `plugin.json` under `uses`.

Register the plugin in `catalog.json` with its ID, kind, category and path. Follow the README sections of the
example plugin. Check the generated install command and external destinations.

## Try it locally

From the repository root, link the checkout's plugins into a separate dsh profile and start a session.

```sh
./install.sh --profile med-e1-dev
dsh --profile med-e1-dev
```

Use `--git COMMIT` with `install.sh` to install a specific revision instead of linking local files.
The dsh plugin writes service events to `$MEDREF_DATA/run/medref.log` (default `~/.dsh/med-e1/run/medref.log`).

To test the service without dsh, start it from the checkout. The standalone command skips missing packs
and reports them on standard error. Use `--data DIR` to choose its data directory.

```sh
python3 plugins/medref/server/standalone.py . --port 8000
```

In a second terminal, try a search with a fictional query.

```sh
curl -X POST localhost:8000/search -d '{"query":"kawasaki disease treatment"}'
```

## Upload data packs

Maintainers handle publication. If you are suggesting a source, use the [source template](https://github.com/uni-medical/med-e1/issues/new?template=new-source.md) to share the public link and intended use.

From a checkout with the full `blobs/` directory, run `python3 upload_blobs.py` for an offline check.
This verifies every SHA-256 filename, checks pack sizes against `source.json` and lists additional blobs
without plugin references. Review those files and source permissions for the dataset's audience.
The upload includes both SQLite files and compressed archives.

With write access to [med-e/med-e1](https://huggingface.co/datasets/med-e/med-e1), run

```sh
python3 -m pip install -U huggingface_hub
hf auth login
python3 upload_blobs.py --upload
```

You can set `HF_TOKEN` instead of logging in. The script creates a private dataset if needed, keeps
existing visibility and checks the uploaded files on `main`. For an existing public dataset, use
`--allow-public` only if all files can be distributed publicly. Keep local copies for standalone use.

## Site and translations

Edit the page's `WORDS` in `market/index.html` for `en` and `zh-Hans`. In the Simplified Chinese table,
add a short `topics` entry for the plugin and a `summary` for a service, tool or skill. Use the plugin ID as
the key. The English summary is the fallback. Keep tool definitions and skill text in English.

The plugin sections and interactive views use `market/guides.js` and `market/guides.css`. Check the
English and Simplified Chinese views of the plugin, its `.navigator` route and any `.compare-1` route.

- Save verified requests and concise response fields in `market/examples.json`. Skills use their step files.
- Keep only reviewed excerpts in `market/evidence.json`. Pair the same model, task ID and input hash at
  the empty and final R3 checkpoints. Verify each highlighted value in the tool response and final answer.
  Omit private inputs and reasoning. Include at most three distinct tasks per plugin.
- On Linux with local packs available, run `python3 market/measure.py "$out/site.json" > measurements.json`
  against a freshly built site. Check the measurements before replacing `market/resources.json`.
  UpToDate uses separate Docker measurements, recorded alongside the chart in `market/guides.js`.

The builder reads committed files with `git show`. Commit your changes before previewing them. From the
repository root, build into a fresh directory and serve it locally.

```sh
out=$(mktemp -d)
python3 -I market/build.py HEAD "$out" --repo https://github.com/uni-medical/med-e1
python3 -m http.server 8001 --bind 127.0.0.1 --directory "$out"
```

Open `http://127.0.0.1:8001/?lang=en#contribute`. Use `--results FILE` with the builder to include benchmark
results. The generated site and market index are published together on `gh-pages`.

## Before opening a pull request

- [ ] Keep the PR to one plugin or one change across plugins. Describe the effect on a session.
- [ ] If a tool description, skill or source data changes, explain what the model sees and the intended effect.
- [ ] Check the relevant manifest, catalogue entry, README, dependencies and data terms.
- [ ] Try the affected workflow in a separate profile or check the affected site languages and links.
- [ ] Remove patient data and credentials from examples, logs and attachments.
