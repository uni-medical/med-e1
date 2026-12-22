# criteria

**Published clinical criteria and definitions (AGS Beers 2023, STOPP/START v3, NEWS2, Sepsis-3, Surviving Sepsis Campaign 2026, Duke-ISCVID 2023, Jones 2015, Berlin 2012, Fourth Universal Definition of MI, WHO Essential Medicines List)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Clinical criteria, professional standards, policy and ethics |
| Version | as of 2026-12-06; the Surviving Sepsis guideline in its 2026 edition; each document its own publication year |
| Holds | 10 documents in 1,120 sections (1.1 million characters of text) |
| Document kinds | standard (9), guideline (1) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |

## Data

`criteria.sqlite` (1.5 MB, sha256 `162bd7935531bdf8dea416f06226d54e2c31a9c3ffe407555dec26de6c7f912b`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/162bd7935531bdf8dea416f06226d54e2c31a9c3ffe407555dec26de6c7f912b.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/criteria'
```

This adds only `criteria`. Check [Dependencies](https://uni-medical.github.io/med-e1/#criteria.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Each document's own publication terms |
| Rights holder | Check the terms of each publication and contact its rights holder for permission. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `criteria`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
