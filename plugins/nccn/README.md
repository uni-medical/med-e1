# nccn

**NCCN Clinical Practice Guidelines in Oncology (National Comprehensive Cancer Network)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | each guideline its own version, as of 2026-11-24 |
| Holds | 154 documents in 24,948 sections (26.0 million characters of text) |
| Document kinds | guideline (92), pathway (62) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.nccn.org/guidelines/category_1 |

## Data

`nccn.sqlite` (34.9 MB, sha256 `50ec0fa9c783f55ffcc08705d5caa8a5ced9a2f1ce82b232fe3180edf78e8386`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/50ec0fa9c783f55ffcc08705d5caa8a5ced9a2f1ce82b232fe3180edf78e8386.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/nccn'
```

This adds only `nccn`. Check [Dependencies](https://uni-medical.github.io/med-e1/#nccn.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright NCCN |
| Rights holder | Use [www.nccn.org](https://www.nccn.org/guidelines/category_1) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `nccn`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
