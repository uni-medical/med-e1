# cdc-sti

**CDC Sexually Transmitted Infections Treatment Guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | full 2021 MMWR report and the CDC web pages as of 2026-11-28 |
| Holds | 63 documents in 1,218 sections (1.5 million characters of text) |
| Document kinds | guideline (63) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.cdc.gov/std/treatment-guidelines/ |

## Data

`cdc-sti.sqlite` (2.1 MB, sha256 `701a47ec787349c28482f819918c727ef0159b06afbad7cb75152d35b26b31f8`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/701a47ec787349c28482f819918c727ef0159b06afbad7cb75152d35b26b31f8.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/cdc-sti'
```

This adds only `cdc-sti`. Check [Dependencies](https://uni-medical.github.io/med-e1/#cdc-sti.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. Government work (public domain); CDC/MMWR attribution requested |
| Rights holder | Use [www.cdc.gov](https://www.cdc.gov/std/treatment-guidelines/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `cdc-sti`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
