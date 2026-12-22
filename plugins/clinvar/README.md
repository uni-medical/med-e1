# clinvar

**ClinVar, NCBI**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Genomic variant archive |
| Version | variant_summary release as of 2026-11-23 |
| Holds | 4,643,848 germline variant records |
| Reached through | `clinvar_lookup` |
| Needs | `medref`, and the tools above |
| Source | https://www.ncbi.nlm.nih.gov/clinvar/ |

## Data

`clinvar.sqlite` (879.8 MB, sha256 `e1da6f77e53f9c3bc3be3e0f8521765f0ab585d606a39996fc92c6f5f1a9c403`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/e1da6f77e53f9c3bc3be3e0f8521765f0ab585d606a39996fc92c6f5f1a9c403.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/clinvar'
```

This adds only `clinvar`. Check [Dependencies](https://uni-medical.github.io/med-e1/#clinvar.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | public domain (U.S. Government work, NCBI/NLM) |
| Rights holder | Use [www.ncbi.nlm.nih.gov](https://www.ncbi.nlm.nih.gov/clinvar/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `clinvar`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
