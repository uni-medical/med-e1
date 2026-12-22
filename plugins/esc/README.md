# esc

**European Society of Cardiology (ESC) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 31 current guideline topics, 2002-2026, as of 2026-11-28 |
| Holds | 31 documents in 11,416 sections (10.8 million characters of text) |
| Document kinds | guideline (31) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.escardio.org/guidelines/clinical-practice-guidelines/all-esc-practice-guidelines/ |

## Data

`esc.sqlite` (14.8 MB, sha256 `5dc9a833cefdb13a1ea5d41a9cf6cf5430580501e1b717a923d9f86ada54a9f7`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/5dc9a833cefdb13a1ea5d41a9cf6cf5430580501e1b717a923d9f86ada54a9f7.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/esc'
```

This adds only `esc`. Check [Dependencies](https://uni-medical.github.io/med-e1/#esc.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright European Society of Cardiology / Oxford University Press (European Heart Journal) |
| Rights holder | Use [www.escardio.org](https://www.escardio.org/guidelines/clinical-practice-guidelines/all-esc-practice-guidelines/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `esc`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
