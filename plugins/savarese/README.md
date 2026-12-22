# savarese

**Savarese, OMT Review: A Comprehensive Review in Osteopathic Medicine**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | e-book edition |
| Holds | 36 documents in 707 sections (0.5 million characters of text) |
| Document kinds | textbook (36) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.omtreview.net/ |

## Data

`savarese.sqlite` (0.7 MB, sha256 `80ed165fa5f32cfeb3954d1411c90f623e19589ed942b99ac9b83d61a4201801`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/80ed165fa5f32cfeb3954d1411c90f623e19589ed942b99ac9b83d61a4201801.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/savarese'
```

This adds only `savarese`. Check [Dependencies](https://uni-medical.github.io/med-e1/#savarese.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright the publisher |
| Rights holder | Use [www.omtreview.net](https://www.omtreview.net/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `savarese`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
