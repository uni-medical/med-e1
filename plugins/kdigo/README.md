# kdigo

**KDIGO clinical practice guidelines (Kidney Disease: Improving Global Outcomes)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | guidelines current 2026-11-24 |
| Holds | 91 documents in 9,592 sections (9.7 million characters of text) |
| Document kinds | guideline (91) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://kdigo.org/guidelines/ |

## Data

`kdigo.sqlite` (14.0 MB, sha256 `f0fc220ee3dcebd6e8204769cbd2df66ca195eb80288b46c5fb20d2f50addd41`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/f0fc220ee3dcebd6e8204769cbd2df66ca195eb80288b46c5fb20d2f50addd41.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/kdigo'
```

This adds only `kdigo`. Check [Dependencies](https://uni-medical.github.io/med-e1/#kdigo.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright KDIGO; guidelines distributed openly as PDFs for clinical use |
| Rights holder | Use [kdigo.org](https://kdigo.org/guidelines/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `kdigo`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
