# medref

The reference service of [med-e1](../../README.md). It has no tool of its own: the nine medref tools and the source
plugins register with it, and it runs the service they need.

| | |
|---|---|
| Kind | service |
| Cordis service | `medref` |
| Needs | `python3` (3.10 or later, with SQLite FTS5, as in the standard builds) |
| Used by | the 9 tool plugins and the 74 source plugins of med-e1 |

## Install

The shared service runs in your DeepSeek Harness profile. Install it once in each [profile](../../README.md#install-one-plugin) that uses it. The example uses `web`.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medref'
```

## How it works

- **Source plugins** register their data: an index pack (one SQLite file per source, holding the source's documents
  and sections), or a lookup database (RxNorm, ClinVar, LOINC). A pack is used from beside its plugin when it is
  there, else from `$MEDREF_DATA/blobs/`, else it is fetched from the med-e1 dataset and checked against its
  sha256. Sources with live access code (PubMed, Europe PMC, openFDA) or a local file (the AACOM glossary)
  register their Python part.
- **Tool plugins** register their route (the Python part in each tool's `server/`) and use the client this plugin
  shares (`ctx.medref.client`).
- **The service**: when the registrations settle, medref merges the installed index packs into one full-text
  index (kept in `$MEDREF_DATA/index/`, one file per set of packs; with all 67 index packs it is the published
  index, row for row), writes the plan of Python parts and starts `python3 server/server.py` on a free local port.
  `server/core.py` holds the index search, the document reader, the source catalogue and the HTTP server; the
  plugins' parts run in its namespace.

A first start merges the index (about half a minute with every pack installed); later starts reuse it.

## Configuration

| Variable | Meaning |
|---|---|
| `MEDREF_URL` | use a medref service that is already running there; medref then starts nothing |
| `MEDREF_PYTHON` | the Python to run the service with (default `python3`) |
| `MEDREF_DATA` | data directory (default `$DSH_HOME/med-e1`, else `~/.dsh/med-e1`): `blobs/`, `index/`, `run/medref.log` |
| `HF_TOKEN` | access to the med-e1 dataset, for fetching packs |
| `MEDREF_DATASET`, `HF_ENDPOINT` | the dataset (default `med-e/med-e1`) and the hub (default `https://huggingface.co`) |
| `NCBI_API_KEY`, `OPENFDA_API_KEY` | optional keys of the live services (higher rate limits) |
| `MEDREF_RAW` | optional directory holding the AACOM glossary PDF (`aacom-osteopathic-glossary/`) |

## Without dsh

For a direct test, clone the [repository](../../README.md) and run a single request from its root with `--request`. The service prints the result and exits without opening a port. This [CURB-65 example](../medical-calculator/README.md#curb-65-with-a-pending-lab-result) uses a fictional case and needs no data packs.

```sh
python3 plugins/medref/server/standalone.py . --request /calculate \
  '{"formula":"curb65","inputs":{
    "age_years":72, "confusion":0, "respiratory_rate":32,
    "systolic_bp":112, "diastolic_bp":68
  }}'
```

In `results`, `curb65_score` is 2 and `score_is_lower_bound` is true. The missing urea value leaves a range of **2–3**. Add `"bun_mg_dl":28` to `inputs` to get a complete score of **3**. See [the formula and input units](../medical-calculator/formulas/curb65/README.md).

To keep the service running, first put any required packs in the checkout's `blobs/`. Use port
8001 if the UpToDate server is on port 8000.

```sh
python3 plugins/medref/server/standalone.py . --port 8001
```

or in a container (Python with the three libraries the AACOM glossary needs):

```sh
docker build -t medref plugins/medref
docker run -p 127.0.0.1:8001:8000 -v "$PWD":/med-e1 -v medref-data:/data medref
```

Point dsh at it with `MEDREF_URL=http://127.0.0.1:8001`.

## Data

For indexed documents, download the Hugging Face blob linked on each selected source page,
for example [`medlineplus`](../medlineplus/README.md#data).
See [data setup](../../README.md#data) for download locations and access.
