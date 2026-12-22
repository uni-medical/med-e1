# neligan

**Plastic Surgery, 5th edition (Neligan, Elsevier), six volumes**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 5th edition, 2024, 271 chapters indexed; the 8 short editor perspectives are not |
| Holds | 271 documents in 8,747 sections (15.2 million characters of text) |
| Document kinds | textbook (271) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C20200011059 |

## Data

`neligan.sqlite` (20.2 MB, sha256 `4312358e56e9448fa651037c06be1aef85a13b146c570a82c40b0bcc717f0211`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/4312358e56e9448fa651037c06be1aef85a13b146c570a82c40b0bcc717f0211.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/neligan'
```

This adds only `neligan`. Check [Dependencies](https://uni-medical.github.io/med-e1/#neligan.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Elsevier (2024) |
| Rights holder | Use [www.clinicalkey.com](https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C20200011059) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `neligan`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
