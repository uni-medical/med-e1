# orphanet

**Orphanet / Orphadata Science (rare diseases)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Terminologies, ontologies and code sets |
| Version | 2026-06-23 |
| Holds | 11,645 documents in 50,972 sections (9.0 million characters of text) |
| Document kinds | disease (11,645) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.orphadata.com/data/xml/ |

## Data

`orphanet.sqlite` (19.0 MB, sha256 `6e95b41359a4df637fd194e34562297e7b497bfcf098e8d55f6c41159d117494`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/6e95b41359a4df637fd194e34562297e7b497bfcf098e8d55f6c41159d117494.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/orphanet'
```

This adds only `orphanet`. Check [Dependencies](https://uni-medical.github.io/med-e1/#orphanet.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | CC BY 4.0 (attribution: Orphanet, https://www.orpha.net) |
| Rights holder | Use [www.orphadata.com](https://www.orphadata.com/data/xml/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `orphanet`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
