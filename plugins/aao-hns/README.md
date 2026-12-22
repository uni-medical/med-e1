# aao-hns

**AAO-HNS (American Academy of Otolaryngology-Head and Neck Surgery) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 22 current guidelines, 2013-2026, as of 2026-12-06 |
| Holds | 22 documents in 3,844 sections (3.8 million characters of text) |
| Document kinds | guideline (22) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.entnet.org/quality-practice/quality-products/clinical-practice-guidelines/ |

## Data

`aao-hns.sqlite` (5.3 MB, sha256 `92399b3d5c0c2025b73f6f180c6e59581f1e117e981b0f6fe6f3305026488144`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/92399b3d5c0c2025b73f6f180c6e59581f1e117e981b0f6fe6f3305026488144.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aao-hns'
```

This adds only `aao-hns`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aao-hns.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Academy of Otolaryngology-Head and Neck Surgery and the publishing journals (Otolaryngology-Head and Neck Surgery, Wiley) |
| Rights holder | Use [www.entnet.org](https://www.entnet.org/quality-practice/quality-products/clinical-practice-guidelines/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aao-hns`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
