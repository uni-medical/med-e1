# campbell-ortho

**Campbell's Operative Orthopaedics, 14th edition (Elsevier)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 14th edition, 2027 |
| Holds | 95 documents in 9,043 sections (14.6 million characters of text) |
| Document kinds | textbook (95) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C20190004315 |

## Data

`campbell-ortho.sqlite` (19.2 MB, sha256 `7c83ba684d83e9be409e5c6db67310af22e0f6e8b87b7504ea2620613a7ec5ec`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/7c83ba684d83e9be409e5c6db67310af22e0f6e8b87b7504ea2620613a7ec5ec.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/campbell-ortho'
```

This adds only `campbell-ortho`. Check [Dependencies](https://uni-medical.github.io/med-e1/#campbell-ortho.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Elsevier (2027) |
| Rights holder | Use [www.clinicalkey.com](https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C20190004315) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `campbell-ortho`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
