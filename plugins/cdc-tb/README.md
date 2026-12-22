# cdc-tb

**CDC tuberculosis guidelines (MMWR and CDC web pages)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | library as of 2026-11-27 |
| Holds | 19 documents in 1,628 sections (1.6 million characters of text) |
| Document kinds | guideline (19) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.cdc.gov/tb/hcp/guidelines/index.html |

## Data

`cdc-tb.sqlite` (2.5 MB, sha256 `b588397dbaced03a9034d5da93cf0deb9bc89d15579f7ad203e2d107d010a86c`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/b588397dbaced03a9034d5da93cf0deb9bc89d15579f7ad203e2d107d010a86c.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/cdc-tb'
```

This adds only `cdc-tb`. Check [Dependencies](https://uni-medical.github.io/med-e1/#cdc-tb.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. Government work (public domain); CDC asks for attribution |
| Rights holder | Use [www.cdc.gov](https://www.cdc.gov/tb/hcp/guidelines/index.html) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `cdc-tb`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
