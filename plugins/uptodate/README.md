# uptodate

UpToDate, the point-of-care clinical reference, as an MCP server: one of the 75 sources of [med-e1](../../README.md)
and the source of six of its tools.

| | |
|---|---|
| Kind | source (point-of-care clinical reference) and MCP server |
| Tools | 6, named `mcp__utd__*` |
| Needs | an UpToDate MCP server you have access to (not part of this repository) |

## Tools

| Tool | What it does |
|---|---|
| `mcp__utd__utd_calculator` | Search, describe, or run a UpToDate medical calculator. |
| `mcp__utd__utd_check_interactions` | Check pairwise drug interactions from UpToDate/Lexicomp monographs. |
| `mcp__utd__utd_drug` | Read a UpToDate/Lexicomp drug monograph by section. |
| `mcp__utd__utd_read` | Read UpToDate body text as Markdown: a topic outline, a section, or a graphic. |
| `mcp__utd__utd_renal_dose` | Select the renal dosing band(s) for a patient, verbatim from the monograph. |
| `mcp__utd__utd_search` | Search UpToDate topics (clinical reviews, drug monographs, guideline links, calculators, patient information) and optionally graphics (tables/algorithms). |

## Setup

This plugin is the connection: a `@deepseek-ai/dsh-mcp-client` row with the server name `utd`. The server and its
content are not distributed here; UpToDate content requires a licence from its publisher (Wolters Kluwer). Point
the plugin at your server:

```sh
export UPTODATE_MCP_URL=http://127.0.0.1:8000/mcp
```

`server/` holds what the server runs at start: `launch.py` (starts it with corrected tool signatures, section maps
and calculator handling), `mcp_launch.py`, `mcp_instructions.py` (the server's instructions to the model) and
`run_service.sh`.

## Data

**Existing MCP server.** Set `UPTODATE_MCP_URL` as shown above. No download is needed.

**Internal deployment only.** The [UpToDate MCP Docker image on Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/1389ac1d689ea364da0dd2075ded337547f409938e8e048133380f11fc3009cc.tar.zst)
(3.33 GB) contains the offline snapshot. It is restricted to the subscribing institution's environment.
Do not redistribute it. Access to the dataset alone does not grant content rights.

Authorized operators can run `hf auth login` and download the archive from the checkout root.
Verify the SHA-256 against the filename before loading the image. Keep the archive separate from medref's SQLite packs.

```sh
hf download med-e/med-e1 --repo-type dataset blobs/1389ac1d689ea364da0dd2075ded337547f409938e8e048133380f11fc3009cc.tar.zst --local-dir .
```

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/uptodate'
```

## License

| Scope | Terms and access |
|---|---|
| Source content | UpToDate content is the publisher's, under its own licence. |
| Rights holder | Request content access from the publisher. A separately configured MCP server is required. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `uptodate`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
