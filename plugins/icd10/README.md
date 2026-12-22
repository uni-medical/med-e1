# icd10

**ICD-10-CM code descriptions (Centers for Medicare & Medicaid Services)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Terminologies, ontologies and code sets |
| Version | FY2027 |
| Holds | 1,921 documents in 98,403 sections (9.2 million characters of text) |
| Document kinds | code (1,921) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.cms.gov/medicare/coding-billing/icd-10-codes |

## Data

`icd10.sqlite` (24.1 MB, sha256 `5d8d015fb4e58ad1cd28ec604018dd4eb1d0ebcb845ab36569a23ef0e036142a`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/5d8d015fb4e58ad1cd28ec604018dd4eb1d0ebcb845ab36569a23ef0e036142a.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/icd10'
```

This adds only `icd10`. Check [Dependencies](https://uni-medical.github.io/med-e1/#icd10.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Public domain (U.S. Government work, CMS) |
| Rights holder | Use [www.cms.gov](https://www.cms.gov/medicare/coding-billing/icd-10-codes) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `icd10`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
