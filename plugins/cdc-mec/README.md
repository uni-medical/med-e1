# cdc-mec

**CDC U.S. Medical Eligibility Criteria / Selected Practice Recommendations 2024**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 2024 edition |
| Holds | 26 documents in 952 sections (1.1 million characters of text) |
| Document kinds | guideline (26) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.cdc.gov/contraception/hcp/usmec/index.html |

## Data

`cdc-mec.sqlite` (1.5 MB, sha256 `0b974624d93345cd623bcdd921dfd8c20b6404915bf32320f9764813d0b13ed2`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/0b974624d93345cd623bcdd921dfd8c20b6404915bf32320f9764813d0b13ed2.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/cdc-mec'
```

This adds only `cdc-mec`. Check [Dependencies](https://uni-medical.github.io/med-e1/#cdc-mec.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. Government work (public domain); CDC asks for attribution |
| Rights holder | Use [www.cdc.gov](https://www.cdc.gov/contraception/hcp/usmec/index.html) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `cdc-mec`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
