# acr

**American College of Rheumatology (ACR) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | guidelines as of 2026-11-27 |
| Holds | 300 documents in 27,130 sections (23.3 million characters of text) |
| Document kinds | guideline (300) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://rheumatology.org/clinical-practice-guidelines |

## Data

`acr.sqlite` (32.7 MB, sha256 `78972b92e6b0a58992c6cf604932da61aa7db04326d59cf65c15b6d4535052ea`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/78972b92e6b0a58992c6cf604932da61aa7db04326d59cf65c15b6d4535052ea.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/acr'
```

This adds only `acr`. Check [Dependencies](https://uni-medical.github.io/med-e1/#acr.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American College of Rheumatology; guideline articles and appendices as published (Arthritis & Rheumatology, Arthritis Care & Research) |
| Rights holder | Use [rheumatology.org](https://rheumatology.org/clinical-practice-guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `acr`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
