# aaos

**AAOS (American Academy of Orthopaedic Surgeons) clinical practice guidelines and appropriate use criteria**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 30 clinical practice guidelines (22 AAOS, 8 endorsed) and 23 appropriate use criteria (22 AAOS, 1 endorsed), as of 2026-12-03 |
| Holds | 53 documents in 10,621 sections (8.4 million characters of text) |
| Document kinds | guideline (53) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.orthoguidelines.org/ ; https://www.aaos.org/quality/ |

## Data

`aaos.sqlite` (11.8 MB, sha256 `39a611ebe452363c44c9a8e1ad9336cc78880b2b2932d698f7859988904a7c28`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/39a611ebe452363c44c9a8e1ad9336cc78880b2b2932d698f7859988904a7c28.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aaos'
```

This adds only `aaos`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aaos.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Academy of Orthopaedic Surgeons, or the endorsing society for the endorsed documents; the AAOS-hosted PDFs are free to read on aaos.org and orthoguidelines.org |
| Rights holder | Use [www.orthoguidelines.org](https://www.orthoguidelines.org/) or [www.aaos.org](https://www.aaos.org/quality/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aaos`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
