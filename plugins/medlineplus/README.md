# medlineplus

**MedlinePlus health topics (U.S. National Library of Medicine)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Consumer health information |
| Version | 2026-11-21 |
| Holds | 2,033 documents in 7,515 sections (4.8 million characters of text) |
| Document kinds | topic (2,033) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://medlineplus.gov/xml.html |

## Data

`medlineplus.sqlite` (6.7 MB, sha256 `dada8b5e881c60f61dd52bef4083f1e766788a59acab58baeb1e9b7c34a6cb21`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/dada8b5e881c60f61dd52bef4083f1e766788a59acab58baeb1e9b7c34a6cb21.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/medlineplus'
```

This adds only `medlineplus`. Check [Dependencies](https://uni-medical.github.io/med-e1/#medlineplus.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Public domain (U.S. Government work, NLM; attribution requested) |
| Rights holder | Use [medlineplus.gov](https://medlineplus.gov/xml.html) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `medlineplus`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
