# acr-ac

**ACR Appropriateness Criteria (American College of Radiology)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | snapshot 2026-11-27 |
| Holds | 280 documents in 2,610 sections (2.7 million characters of text) |
| Document kinds | guideline (280) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://acsearch.acr.org/list |

## Data

`acr-ac.sqlite` (4.5 MB, sha256 `b77c3c149ecb0c95c369e9984184bb327995d75bfc65e83d28b39eb1c2c4dd08`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/b77c3c149ecb0c95c369e9984184bb327995d75bfc65e83d28b39eb1c2c4dd08.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/acr-ac'
```

This adds only `acr-ac`. Check [Dependencies](https://uni-medical.github.io/med-e1/#acr-ac.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American College of Radiology; the ACR website terms allow internal non-commercial use by ACR members; cite the ACR topic and variant |
| Rights holder | Use [acsearch.acr.org](https://acsearch.acr.org/list) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `acr-ac`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
