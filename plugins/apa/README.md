# apa

**American Psychiatric Association (APA) practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 7 current guidelines (2015-2025), as of 2026-11-30; the 9-guideline legacy collection (1992-2010) is not indexed because APA marks it as no longer assured to be current |
| Holds | 40 documents in 1,662 sections (1.5 million characters of text) |
| Document kinds | guideline (40) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://psychiatryonline.org/books/guidelines |

## Data

`apa.sqlite` (2.2 MB, sha256 `7edb1cbbbedfd1bf736e1b004c989a836038b4428075167c48195c7084beb8b7`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/7edb1cbbbedfd1bf736e1b004c989a836038b4428075167c48195c7084beb8b7.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/apa'
```

This adds only `apa`. Check [Dependencies](https://uni-medical.github.io/med-e1/#apa.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Psychiatric Association Publishing |
| Rights holder | Use [psychiatryonline.org](https://psychiatryonline.org/books/guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `apa`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
