# gordis

**Gordis Epidemiology, 7th edition (Celentano & Szklo, Elsevier)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 7th edition, 2025 |
| Holds | 20 documents in 390 sections (1.4 million characters of text) |
| Document kinds | textbook (20) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C2020103101X |

## Data

`gordis.sqlite` (1.7 MB, sha256 `ab9f5da7095eeae397b238dd395cceb1318374f6424b2312a28d6f9346cde91e`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/ab9f5da7095eeae397b238dd395cceb1318374f6424b2312a28d6f9346cde91e.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/gordis'
```

This adds only `gordis`. Check [Dependencies](https://uni-medical.github.io/med-e1/#gordis.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Elsevier (2025) |
| Rights holder | Use [www.clinicalkey.com](https://www.clinicalkey.com/dura/browse/bookChapter/3-s2.0-C2020103101X) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `gordis`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
