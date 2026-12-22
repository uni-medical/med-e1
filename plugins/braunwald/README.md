# braunwald

**Braunwald's Heart Disease: A Textbook of Cardiovascular Medicine, 13th edition (Elsevier)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 13th edition, 2026 |
| Holds | 99 documents in 5,401 sections (9.7 million characters of text) |
| Document kinds | textbook (99) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C2023101049X |

## Data

`braunwald.sqlite` (13.0 MB, sha256 `087a8249193a5f5ef5081b337c9045b1c2ffb7d76a258d99bc65fd2f83f586c3`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/087a8249193a5f5ef5081b337c9045b1c2ffb7d76a258d99bc65fd2f83f586c3.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/braunwald'
```

This adds only `braunwald`. Check [Dependencies](https://uni-medical.github.io/med-e1/#braunwald.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Elsevier (2026) |
| Rights holder | Use [www.clinicalkey.com](https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C2023101049X) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `braunwald`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
