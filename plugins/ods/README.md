# ods

**NIH Office of Dietary Supplements (ODS), Dietary Supplement Fact Sheets**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Drug information |
| Version | fact sheets as of 2026-12-04, each with its own Updated date |
| Holds | 82 documents in 748 sections (1.9 million characters of text) |
| Document kinds | fact_sheet (82) |
| Reached through | `search_medical_references`, `get_reference`, `drug_profile` |
| Needs | `medref`, and the tools above |
| Source | https://ods.od.nih.gov/factsheets/list-all/ |

## Data

`ods.sqlite` (2.3 MB, sha256 `0beeb9089e1a3d8ac32c6ba6c737b401de7b3fb439ad3438282075a5b2bd0e3f`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/0beeb9089e1a3d8ac32c6ba6c737b401de7b3fb439ad3438282075a5b2bd0e3f.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ods'
```

This adds only `ods`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ods.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. Government work (public domain); NIH Office of Dietary Supplements |
| Rights holder | Use [ods.od.nih.gov](https://ods.od.nih.gov/factsheets/list-all/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `ods`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
