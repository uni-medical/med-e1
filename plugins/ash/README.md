# ash

**ASH (American Society of Hematology) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 27 current guidelines, 2018-2026, as of 2026-11-30 |
| Holds | 27 documents in 4,045 sections (4.2 million characters of text) |
| Document kinds | guideline (27) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.hematology.org/guidelines |

## Data

`ash.sqlite` (6.2 MB, sha256 `69aaf37bfee4fd3c9de9ef825b33c153ecef38bf45d3c8564f06056528d95d02`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/69aaf37bfee4fd3c9de9ef825b33c153ecef38bf45d3c8564f06056528d95d02.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ash'
```

This adds only `ash`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ash.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Society of Hematology and the publishing journals (Blood Advances, open-access full texts) |
| Rights holder | Use [www.hematology.org](https://www.hematology.org/guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `ash`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
