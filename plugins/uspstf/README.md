# uspstf

**U.S. Preventive Services Task Force (USPSTF) recommendations**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | data updated 11/18/2026 12:11:26 EST |
| Holds | 142 documents in 401 sections (0.1 million characters of text) |
| Document kinds | guideline (142) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.uspreventiveservicestaskforce.org/uspstf/ |

## Data

`uspstf.sqlite` (0.3 MB, sha256 `21c9c098c2dd56e617e0f76d29c36c6794d7c41334036de576d09da1af6932e2`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/21c9c098c2dd56e617e0f76d29c36c6794d7c41334036de576d09da1af6932e2.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/uspstf'
```

This adds only `uspstf`. Check [Dependencies](https://uni-medical.github.io/med-e1/#uspstf.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. Government work; quote the recommendation and cite USPSTF |
| Rights holder | Use [www.uspreventiveservicestaskforce.org](https://www.uspreventiveservicestaskforce.org/uspstf/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `uspstf`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
