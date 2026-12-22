# dsm5

**Diagnostic and Statistical Manual of Mental Disorders, Fifth Edition, Text Revision (DSM-5-TR)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | DSM-5-TR (2022) |
| Holds | 1 documents in 2,893 sections (3.6 million characters of text) |
| Document kinds | textbook (1) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.psychiatry.org/psychiatrists/practice/dsm |

## Data

`dsm5.sqlite` (4.8 MB, sha256 `ec993c36a4cc383be693183fbb1a6ef325a347c6b3b096abaf6b10cf210a2fe2`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/ec993c36a4cc383be693183fbb1a6ef325a347c6b3b096abaf6b10cf210a2fe2.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/dsm5'
```

This adds only `dsm5`. Check [Dependencies](https://uni-medical.github.io/med-e1/#dsm5.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Psychiatric Association (2022) |
| Rights holder | Use [www.psychiatry.org](https://www.psychiatry.org/psychiatrists/practice/dsm) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `dsm5`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
