<p align="center">
  <a href="https://uni-medical.github.io/med-e1/" title="Open the med-e1 website">
    <img src=".github/assets/med-e1.svg" width="100%" alt="med-e1 — Action Infrastructure for Medical Agents">
  </a>
</p>

<p align="center">
  <a href="README_cn.md" title="简体中文"><img src=".github/assets/nav/language.svg" width="15%" height="46" alt="中文"></a>
  <a href="https://uni-medical.github.io/med-e1/" title="Browse medical plugins"><img src=".github/assets/nav/plugins.svg" width="19%" height="46" alt="Plugins"></a>
  <a href="#contributing" title="How to contribute"><img src=".github/assets/nav/contribute.svg" width="25%" height="46" alt="Contribute"></a>
  <a href="#evolution-engine" title="Explore the evolution engine"><img src=".github/assets/nav/engine.svg" width="19%" height="46" alt="Engine"></a>
  <a href="https://arxiv.org/abs/2612.35112" title="Read the paper on arXiv"><img src=".github/assets/nav/paper.svg" width="15%" height="46" alt="Paper"></a>
</p>

[![med-e1](.github/assets/med-e1-inline.svg)](https://uni-medical.github.io/med-e1/) adds [89 medical plugins](#plugins) to [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) for literature searches, drug label checks and clinical calculations. The repository includes the [evolution engine](#evolution-engine) that built them.

<p align="center">
  <a href="https://uni-medical.github.io/med-e1/#.plugins" title="Find a plugin and see how to install it"><img src=".github/assets/guide.svg" width="32%" height="46" alt="Browse the plugin guide"></a>
  <a href="https://uni-medical.github.io/med-e1/#drugbank.navigator" title="Step through a DrugBank lookup"><img src=".github/assets/demo.svg" width="32%" height="46" alt="Follow a DrugBank lookup"></a>
  <a href="https://huggingface.co/datasets/med-e/med-e1" title="Download data packs from Hugging Face"><img src=".github/assets/data.svg" width="32%" height="46" alt="Download data packs from Hugging Face"></a>
</p>

[![Figure 3. The width of each ribbon shows how many of the 75 sources belong to that category. The right side groups the 15 tools and 4 clinical skills.](.github/assets/library.png)](.github/assets/library.png)

<sub><strong>Model deployment</strong> &nbsp;·&nbsp; To comply with the terms of some of the reference sources, we deployed all task models in the paper ourselves and served them with vLLM, and none was reached through an online API.</sub>

## Benchmark results

**8 models scored higher on all three benchmarks** with plugins enabled. The chart and table show their scores across 4,190 tasks.

[![Figure 1. Gray bars show the baseline. Hatched green bars show the same model with the plugins. Values next to the bars show the change in points.](.github/assets/benchmarks.png)](.github/assets/benchmarks.png)

Each cell shows **baseline → score with plugins**, followed by the paired gain in points and its standard error in parentheses. Darker green indicates a larger gain within each column.

<a href=".github/assets/benchmark-table.svg">
  <picture>
    <source media="(max-width: 700px)" srcset=".github/assets/benchmark-table-mobile.svg">
    <img src=".github/assets/benchmark-table.svg" width="100%" alt="Baseline and plugin scores, paired gains and standard errors for the models in Figure 1. LingSante-3.1-flash is in progress: its MentalHealthBench result is still running.">
  </picture>
</a>

## Quick start

**Add a clinical calculator to your DeepSeek Harness.** It includes 42 formulas and needs no data pack. [Install another plugin →](#install-one-plugin)

<details>
<summary><strong>Install in the terminal</strong> · Skip steps 1 and 2 below</summary>

Run these commands from any directory. Replace `web` with the profile you actually use, such as `tui`, `headless` or your own profile name. Install the shared `medref` service once per profile. Skip this command if it is already installed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medref'
```

Add the calculator to the same profile.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medical-calculator'
```

Check the installed packages with `dsh plugin --profile web list --depth=0`. Restart that profile if it was running. For a headless session, pass the prompt in step 3 to `dsh headless "your prompt"`. [Setup and profile options](#install)

</details>

**1. Add the plugin market.** In `dsh web`, open **Plugins**. Under **Experimental plugins**, turn on **Custom plugin indexes**. In dsh 0.2, choose **More → Custom plugin markets**. In **Discover → Add index source**, paste this URL and select **Add**. Do this once per profile.

```text
https://uni-medical.github.io/med-e1/index.json
```

**2. Install and enable the calculator.** Search **Discover** for each name below. Select **Install**, confirm and choose **Enable now** each time.

- [`medref`](https://uni-medical.github.io/med-e1/#medref.install) runs the shared service using Python 3.10+ with SQLite FTS5. Skip it if already enabled.
- [`medical-calculator`](https://uni-medical.github.io/med-e1/#medical-calculator.install) adds the `medical_calculator` tool. Check that both switches are on under **Installed**.

[![DeepSeek Harness with medical_calculator and medref enabled](.github/assets/dsh-installed.png)](.github/assets/dsh-installed.png)

**3. Try CURB-65 in a new chat.** With your model configured, paste this fictional case into Harness.

```text
Use medical_calculator with the curb65 formula for a 72-year-old with
community-acquired pneumonia, no new confusion, respiratory rate 32/min
and blood pressure 112/68 mmHg. First report the range without urea.
Then add BUN 28 mg/dL, recalculate and explain each point.
```

Look for **two tool calls**. The first returns **2–3 points** because the urea result is pending. The second returns **3 points** after converting BUN to 10 mmol/L of urea. [Replay both calls](https://uni-medical.github.io/med-e1/#medical-calculator.navigator) · [Check the five criteria](plugins/medical-calculator/formulas/curb65/README.md) · [Compare another case](https://uni-medical.github.io/med-e1/#medical-calculator.compare-1)

## Install

<details>
<summary><strong>New to DeepSeek Harness?</strong> Set up dsh</summary>

Use Git and Node.js 24. The shared [medref service](plugins/medref/README.md) also uses Python 3.10+ with SQLite FTS5. Harness starts the service for you. The calculator was tested on [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) `0.2.1-rc.5` and `0.3.0-rc.4`.

```sh
npm install -g @deepseek-ai/dsh@0.3.0-rc.4
dsh web
```

Configure a model in Harness and follow the [quick start](#quick-start). To run a direct request without an agent, see [medref](plugins/medref/README.md#without-dsh).

</details>

### Install one plugin

Choose a plugin in the [guide](https://uni-medical.github.io/med-e1/#.plugins). Check **Dependencies** for services or tools your profile still needs. Use the [plugin market](#quick-start) or enter your profile name under **Install** and copy the generated command. Install any missing dependencies in the **same profile**.

| You normally start | Use in `dsh plugin` |
| --- | --- |
| `dsh web` | `--profile web` |
| `dsh tui` | `--profile tui` |
| `dsh headless` | `--profile headless` |
| `dsh --profile research` | `--profile research` |

For example, this command adds only the [MedlinePlus source](https://uni-medical.github.io/med-e1/#medlineplus.install) to `web`. Its 6.7 MB [data pack](#data) requires access to the private Hugging Face dataset.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medlineplus'
```

<details>
<summary><strong>Try MedlinePlus</strong> · Search a source and read the first hit</summary>

A source supplies documents. The agent needs [medref](plugins/medref/README.md), a [search tool](plugins/search-medical-references/README.md) and a [reader](plugins/get-reference/README.md) to use them. Run only the commands for components you still need.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medref'
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/search-medical-references'
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/get-reference'
```

After [loading the pack](#data), open a new chat in that profile and paste this request.

```text
Use search_medical_references to find asthma in medlineplus.
Read the first hit with get_reference. Return its ID, title and URL.
```

Check for [Asthma](https://medlineplus.gov/asthma.html) and record ID `medlineplus:2`. [Replay the lookup](https://uni-medical.github.io/med-e1/#medlineplus.navigator)

</details>

<details>
<summary><strong>Manage a plugin</strong> · Verify, pin or remove it</summary>

In **Plugins**, check that the plugin is enabled. To see installed packages, run `dsh plugin --profile web list --depth=0`. The market pins each install to the displayed Git commit. To pin a terminal install, replace `#main` with `#` followed by the commit hash.

To remove just the calculator from `web`, run `dsh plugin --profile web remove @med-e1/medical-calculator`. Keep `medref` if other tools use it.

</details>

### Install all plugins

<details>
<summary>Optional · All 89 plugins in a separate headless profile</summary>

Use Bash and Git. The script links this checkout to the `med-e1` profile and creates the profile if missing. Keep the directory after linking.

```sh
git clone https://github.com/uni-medical/med-e1.git
cd med-e1
./install.sh
```

Use `--profile NAME` for another profile or `--git COMMIT` for a specific revision. The [70 SQLite packs](#data) total **2.38 GB**. The combined index used another **1.85 GB** in a clean setup. Complete the separate [UpToDate](https://uni-medical.github.io/med-e1/#uptodate.install) and [AACOM glossary](https://uni-medical.github.io/med-e1/#aacom-glossary.dependencies) setup before starting this profile with `dsh --profile med-e1 "your prompt"`.

</details>

## Data

The built-in calculator works without a data pack. Many reference sources need a SQLite file from the **private** [med-e/med-e1 dataset](https://huggingface.co/datasets/med-e/med-e1#file-directory). You need an account with access to download these files. Installing a source plugin alone does not provide its documents.

- **Automatic download in Harness** · Set `HF_TOKEN` to an authorized read token in the environment that starts `dsh`. [medref](plugins/medref/README.md#configuration) downloads missing packs for enabled sources and verifies their SHA-256 hashes.
- **Manual download** · Open the plugin’s **Install** page, download its linked file and keep the original `<sha256>.sqlite` filename. Save it in `~/.dsh/med-e1/blobs/` for the default configuration, or `$MEDREF_DATA/blobs/` if customized. Restart Harness after adding the file.
- **UpToDate** · Set `UPTODATE_MCP_URL` for an existing server. The [separate server image](plugins/uptodate/README.md#data) is for internal deployment at the subscribing institution.

<details>
<summary>All 70 SQLite packs · 2.38 GB</summary>

From the [full installation](#install-all-plugins) checkout, use the Hugging Face CLI with an authorized account. These commands populate the local `blobs/` directory.

```sh
python3 -m pip install -U huggingface_hub
hf auth login
python3 market/download.py
```

The [download script](market/download.py) checks file sizes and hashes against the plugin manifests. It skips the UpToDate image. On first use, `medref` combines the 67 full-text packs into one index and keeps it for later sessions.

</details>

<details>
<summary>Cache paths, optional API keys and source terms</summary>

- `MEDREF_DATA` defaults to `~/.dsh/med-e1`, or `$DSH_HOME/med-e1` if set. Put manual downloads in its `blobs/` subdirectory to share them across profiles.
- For authenticated downloads, set `HF_TOKEN` with read access in the environment running `dsh`. [PubMed](https://uni-medical.github.io/med-e1/#pubmed.credentials) and [openFDA](https://uni-medical.github.io/med-e1/#openfda.credentials) accept optional `NCBI_API_KEY` and `OPENFDA_API_KEY` values.
- Check **License** in the source README before downloading. Installing a plugin does not grant content rights. For unclear terms, [ask the maintainers](https://github.com/uni-medical/med-e1/issues/new) or contact the rights holder. Keep credentials and patient data out of issues.

</details>

### Data flow and privacy

Keep patient identifiers out of queries. Review the model provider and any external servers separately.
The default client uses loopback. The Python HTTP service listens on `0.0.0.0`. Restrict access to its port.

<details>
<summary>Local processing, external requests and logs</summary>

**On the service host**

The nine tools send JSON arguments to `medref`, which runs locally by default. Set `MEDREF_URL` to use a remote service. Once the data is present, index searches, document reads, calculations, LOINC and ClinVar lookups run on the service host.

**External requests**

- **Literature and documents.** Search terms, filters and record IDs may go to `eutils.ncbi.nlm.nih.gov` or `www.ebi.ac.uk`. Reading external records may also send IDs to `www.ncbi.nlm.nih.gov`. For Bookshelf chapters, `web.archive.org` and `archive.org` may receive a URL containing the NBK ID.
- **Drug labels and recalls.** `api.fda.gov` may receive drug or product names and search parameters. NCBI and openFDA may receive their respective API keys.
- **Glossary.** Terms stay on the service host. If the file is missing, `web.archive.org` may receive a fixed resource URL.
- **UpToDate.** Tool arguments go to `UPTODATE_MCP_URL`, which defaults to `http://127.0.0.1:8000/mcp`.
- **Data packs.** `HF_ENDPOINT` (default `huggingface.co`) can receive the dataset name, pack ID and configured access token.

**Logs and caches**

Service events and errors go to `$MEDREF_DATA/run/medref.log`. HTTP request lines and status go to standard error. The Bookshelf chapter cache defaults to `/tmp/medref-chapters`. Review both logs and caches before sharing.

</details>

## Plugins

A **source** supplies the material, a **tool** retrieves or processes it, and a **skill** guides the agent through a task.
For example, an agent answering a patient’s question can search MedlinePlus, read the matching section and
use the [patient question skill](plugins/patient-clinical-question-reply/README.md) to explain it in plain language.

The [89 plugins](catalog.json) comprise **75 sources**, **9 tool plugins**, **4 skills** and **1 shared service**,
[medref](plugins/medref/README.md). Each tool plugin registers one tool. One source, [UpToDate](plugins/uptodate/README.md),
adds six more through its own MCP server. That brings the total to **15 callable tools**.

<details>
<summary><strong>15 tools</strong> · What can the agent call?</summary>

**Search and read**

- [`search_medical_references`](plugins/search-medical-references/README.md) finds matching passages and document IDs in the local index.
- [`get_reference`](plugins/get-reference/README.md) reads a document or a section by ID.
- [`pubmed_search`](plugins/pubmed-search/README.md) searches PubMed or Europe PMC and retrieves open full text when available.

**Check medications and calculate scores**

- [`drug_profile`](plugins/drug-profile/README.md) returns drug identifiers, labels and relevant monograph sections.
- [`drug_recall`](plugins/drug-recall/README.md) finds FDA enforcement records for a product.
- [`medical_calculator`](plugins/medical-calculator/README.md) computes 42 formulas and scores, with the formula text and source.

**Look up codes, variants and terms**

- [`loinc_lookup`](plugins/loinc-lookup/README.md) matches laboratory tests to LOINC codes in either direction.
- [`clinvar_lookup`](plugins/clinvar-lookup/README.md) finds ClinVar classifications for a germline variant or gene.
- [`osteopathic_terminology`](plugins/osteopathic-terminology/README.md) returns definitions from the AACOM glossary.

**Connect to UpToDate**

[Six MCP tools](plugins/uptodate/README.md#tools) support topic search, topic reading, drug monographs, renal dosing, interaction checks and calculators.

</details>

<details>
<summary><strong>4 clinical skills</strong> · How does the agent use the evidence?</summary>

| Skill | When to use it |
|---|---|
| [Clinical decisions](plugins/clinical-decision/README.md) | Compare next steps for a case and explain the choice. |
| [Clinical notes](plugins/ehr-clinical-note/README.md) | Review the chart and draft a note, assessment or plan. |
| [Patient questions](plugins/patient-clinical-question-reply/README.md) | Explain symptoms, tests, reports or treatment in language the reader can follow. |
| [Mental health support](plugins/mental-health-support-reply/README.md) | Respond to emotional distress or relationship concerns and identify immediate safety needs. |

</details>

<details>
<summary><strong>75 sources</strong> · Browse all 11 categories</summary>

### Sources by type

The [medref service](plugins/medref/README.md) handles 67 indexed collections (93,375 documents), three lookup databases,
three live services and the AACOM glossary. UpToDate connects separately. Each link below opens the source README.

**Textbooks and references (23)**<br>
[Adams & Victor](plugins/adams/README.md) · [Braunwald](plugins/braunwald/README.md) · [Campbell’s Orthopaedics](plugins/campbell-ortho/README.md) · [Campbell Walsh Wein Urology](plugins/campbell-walsh/README.md) · [DSM-5-TR](plugins/dsm5/README.md) · [Foundations of Osteopathic Medicine](plugins/foundations-omt/README.md) · [Goodman & Gilman](plugins/goodman/README.md) · [Gordis](plugins/gordis/README.md) · [Guyton & Hall](plugins/guyton/README.md) · [Harrison’s](plugins/harrison/README.md) · [Jawetz](plugins/jawetz/README.md) · [Katzung](plugins/katzung/README.md) · [Langman](plugins/langman/README.md) · [Merck Manual](plugins/merck/README.md) · [Moore](plugins/moore/README.md) · [Neligan](plugins/neligan/README.md) · [Nelson](plugins/nelson/README.md) · [PathologyOutlines](plugins/pathologyoutlines/README.md) · [Robbins & Cotran](plugins/robbins/README.md) · [Savarese](plugins/savarese/README.md) · [StatPearls](plugins/statpearls/README.md) · [Williams Gynecology](plugins/williams-gyn/README.md) · [Williams Hematology](plugins/williams-hem/README.md)

**Clinical guidelines (30)**<br>
[AAD](plugins/aad/README.md) · [AAN](plugins/aan/README.md) · [AAO-HNS](plugins/aao-hns/README.md) · [AAO PPP](plugins/aao-ppp/README.md) · [AAOS](plugins/aaos/README.md) · [AAP](plugins/aap/README.md) · [ACC](plugins/acc/README.md) · [ACEP](plugins/acep/README.md) · [ACG](plugins/acg/README.md) · [ACOG](plugins/acog/README.md) · [ACR Rheumatology](plugins/acr/README.md) · [ACR Appropriateness Criteria](plugins/acr-ac/README.md) · [ADA](plugins/ada/README.md) · [AHA](plugins/aha/README.md) · [APA](plugins/apa/README.md) · [ASH](plugins/ash/README.md) · [ASPEN](plugins/aspen/README.md) · [ASTRO](plugins/astro/README.md) · [ATS/CHEST](plugins/ats-chest/README.md) · [AUA](plugins/aua/README.md) · [CDC MEC](plugins/cdc-mec/README.md) · [CDC STI](plugins/cdc-sti/README.md) · [CDC TB](plugins/cdc-tb/README.md) · [Endocrine Society](plugins/endocrine/README.md) · [ESC](plugins/esc/README.md) · [ESE](plugins/ese/README.md) · [IDSA](plugins/idsa/README.md) · [KDIGO](plugins/kdigo/README.md) · [NCCN](plugins/nccn/README.md) · [USPSTF](plugins/uspstf/README.md)

| Category | Sources |
|---|---|
| Standards, policy and ethics (5) | [ACGME](plugins/acgme/README.md) · [AMA Ethics](plugins/ama-ethics/README.md) · [Clinical criteria](plugins/criteria/README.md) · [FSMB](plugins/fsmb/README.md) · [Joint Commission](plugins/joint-commission/README.md) |
| Systematic reviews (1) | [Cochrane](plugins/cochrane/README.md) |
| Drug information (5) | [DailyMed](plugins/dailymed/README.md) · [DrugBank](plugins/drugbank/README.md) · [NIH ODS](plugins/ods/README.md) · [openFDA](plugins/openfda/README.md) · [RxNorm](plugins/rxnorm/README.md) |
| Terms and codes (5) | [AACOM glossary](plugins/aacom-glossary/README.md) · [HPO](plugins/hpo/README.md) · [ICD-10-CM](plugins/icd10/README.md) · [LOINC](plugins/loinc/README.md) · [Orphanet](plugins/orphanet/README.md) |
| Scores and formulas (1) | [MDCalc](plugins/mdcalc/README.md) |
| Consumer health (1) | [MedlinePlus](plugins/medlineplus/README.md) |
| Genomic variants (1) | [ClinVar](plugins/clinvar/README.md) |
| Live literature search (2) | [Europe PMC](plugins/europepmc/README.md) · [PubMed](plugins/pubmed/README.md) |
| Point-of-care reference (1) | [UpToDate](plugins/uptodate/README.md) |

</details>

## Evolution engine

The [engine](engine/README.md) improves the plugin library while the agent’s harness stays fixed.
You can use the published plugins independently.

[![Figure 2. A task agent runs sessions. A proposer edits the plugins. Held-out tasks determine whether to keep the changes, and an outer proposer revises the strategy.](.github/assets/engine.png)](.github/assets/engine.png)

- **Steps 1–4** · The agent works on tasks with the current plugins. A proposer reviews the sessions and submits one change.
- **Steps 5–6** · After several changes, the engine compares the original and revised libraries on held-out tasks. It keeps the revision only if it passes the selection criteria. An outer proposer can update the strategy for the next cycle.

<details>
<summary>Test the engine without a cluster or model</summary>

On Linux with Git, Python 3.10+ and PyYAML, run the [two-cycle demo](engine/README.md#local-demo) from the repository root.

```sh
/usr/bin/python3 \
  engine/tests/unit_test.py \
  -v -k a_run_from
```

Look for `keeps B`, then `keeps A` and a final `OK`. The [full test suite](engine/README.md#tests) also checks file ownership and network isolation.

For a full run, follow the [host setup](engine/README.md#install) and [process guide](engine/README.md#create-a-process).
The repository includes the runtime and templates. Provide your own tasks and model configuration.
Keep `models.yml` and `processes/` local.

</details>

## Contributing

[**Contribution guide**](https://uni-medical.github.io/med-e1/?lang=en#contribute) · [Report a problem](https://uni-medical.github.io/med-e1/?lang=en#contribute.problem) · [Suggest a source](https://uni-medical.github.io/med-e1/?lang=en#contribute.source) · [Submit a PR](https://uni-medical.github.io/med-e1/?lang=en#contribute.structure)

<details>
<summary>Repository layout</summary>

| Path | Contents |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Plugin development, local tests and PR workflow |
| [plugins/](plugins/) | One `dsh` package per plugin, with its manifest and README |
| [catalog.json](catalog.json) | Plugin IDs, kinds, groups and paths |
| [engine/](engine/) | Engine code, runtime, templates and tests |
| [install.sh](install.sh) | Full-profile installer |
| [market/](market/) | Online guide, offline guide and plugin market index |
| [upload_blobs.py](upload_blobs.py) | Check and upload data packs |
| [NOTICE](NOTICE) | Credits and source terms |

</details>

<details>
<summary>Build the offline guide</summary>

[GitHub Pages](https://uni-medical.github.io/med-e1/) serves the bilingual guide and the [market index](https://uni-medical.github.io/med-e1/index.json) from `gh-pages`.
To build a portable guide from a committed checkout, run this from the repository root.

```sh
python3 -I market/build.py HEAD "$(mktemp -d)" --offline med-e1.html
```

Open `med-e1.html` in a browser. It includes the plugin documentation, examples and search index.
Download any required databases or server images separately.

</details>

## Citation

```bibtex
@misc{2026mede1,
      title={med-e1: Towards Building Action Infrastructure for Medical Agents by Recursive Self-Improvement},
      author={{MED-E1 Contributors}},
      howpublished={\url{https://github.com/uni-medical/med-e1}},
      year={2026},
}
```

```bibtex
@misc{xu2026mede1buildingactioninfrastructure,
      title={med-e1: Towards Building Action Infrastructure for Medical Agents by Recursive Self-Improvement},
      author={Huihui Xu and Lei Chen and Pengcheng Chen and Yirong Chen and Zhongxing Chen and Ziyang Chen and Ye Du and Qi Duan and Huachen Gao and Shujian Gao and Yun Gu and Xiaolong Hu and Jinhai Huang and Changkai Ji and Yuanfeng Ji and Mingyang Jiang and Jialu Li and Kexin Li and Tianbin Li and Wei Li and Xiaomeng Li and Buwen Liang and Cheng Liang and Wenjian Lin and Xinyao Liu and Sisuo Lyv and Chenglong Ma and Yuanpeng Nie and Rui Ning and Yifan Qi and Xiaoxiao Qin and Zhiwei Shang and Jie Shi and Shanshan Song and Bowen Tan and Cheng Tang and Wenhao Tang and Hongqiu Wang and Shujun Wang and Siqi Wang and Zheng Wang and Jinxuan Xiahou and Xiaobin Xu and Jiangtao Yan and Qiujuan Yan and Mei Yang and Guoli Zhao and Ziyan Huang and Junjun He and Yizhou Yu},
      year={2026},
      eprint={2612.35112},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2612.35112},
}
```

## Contact

[huihui.xu@connect.hku.hk](mailto:huihui.xu@connect.hku.hk)
