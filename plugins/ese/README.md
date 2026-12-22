# ese

**European Society of Endocrinology (ESE) clinical practice guideline on hyponatraemia**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | ESE/ERBP hyponatraemia guideline, 2014 |
| Holds | 1 documents in 187 sections (0.2 million characters of text) |
| Document kinds | guideline (1) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://doi.org/10.1530/EJE-13-1020 |

## Data

`ese.sqlite` (0.3 MB, sha256 `bad8275461f1497870040fae0abbcdf6e0ae63a85351976ebfae9cc5fd617f60`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/bad8275461f1497870040fae0abbcdf6e0ae63a85351976ebfae9cc5fd617f60.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ese'
```

This adds only `ese`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ese.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright European Society of Endocrinology (Eur J Endocrinol 2014;170(3):G1-G47) |
| Rights holder | Use [doi.org](https://doi.org/10.1530/EJE-13-1020) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `ese`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
