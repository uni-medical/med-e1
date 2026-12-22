# pathologyoutlines

**PathologyOutlines.com textbook chapters**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 6,117 current topic pages (the archived old-topic pages are not indexed), as of 2026-11-27 |
| Holds | 6,117 documents in 103,750 sections (53.1 million characters of text) |
| Document kinds | textbook (6,117) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.pathologyoutlines.com/ |

## Data

`pathologyoutlines.sqlite` (77.1 MB, sha256 `b08a775fb1a20e743f155a9022cfa4146316f769e5aa9a534d4ca168f94e0de8`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/b08a775fb1a20e743f155a9022cfa4146316f769e5aa9a534d4ca168f94e0de8.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/pathologyoutlines'
```

This adds only `pathologyoutlines`. Check [Dependencies](https://uni-medical.github.io/med-e1/#pathologyoutlines.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright PathologyOutlines.com |
| Rights holder | Use [www.pathologyoutlines.com](https://www.pathologyoutlines.com/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `pathologyoutlines`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
