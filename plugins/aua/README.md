# aua

**American Urological Association (AUA) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | guidelines as of 2026-11-27 |
| Holds | 87 documents in 5,760 sections (5.9 million characters of text) |
| Document kinds | guideline (87) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.auanet.org/guidelines-and-quality/guidelines |

## Data

`aua.sqlite` (8.2 MB, sha256 `c73fbf08550041d8a5dde662b24981f5b05dc1b0de155bcf5ac450dfabd4b6f9`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/c73fbf08550041d8a5dde662b24981f5b05dc1b0de155bcf5ac450dfabd4b6f9.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aua'
```

This adds only `aua`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aua.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Urological Association; guideline PDFs and web pages as published |
| Rights holder | Use [www.auanet.org](https://www.auanet.org/guidelines-and-quality/guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aua`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
