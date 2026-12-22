# drugbank

**DrugBank full database (DrugBank)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Drug information |
| Version | 5.1, exported 2026-03-05 |
| Holds | 19,842 documents in 100,758 sections (88.4 million characters of text) |
| Document kinds | drug (19,842) |
| Reached through | `search_medical_references`, `get_reference`, `drug_profile` |
| Needs | `medref`, and the tools above |
| Source | https://go.drugbank.com/releases/latest |

## Data

`drugbank.sqlite` (109.8 MB, sha256 `a10d94efe085f30cc8650a1fb209edee9ff2f6669f62190d92ea1ca38addd650`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/a10d94efe085f30cc8650a1fb209edee9ff2f6669f62190d92ea1ca38addd650.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/drugbank'
```

This adds only `drugbank`. Check [Dependencies](https://uni-medical.github.io/med-e1/#drugbank.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | CC BY-NC 4.0 academic licence (non-commercial use only) |
| Rights holder | Use [go.drugbank.com](https://go.drugbank.com/releases/latest) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `drugbank`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
