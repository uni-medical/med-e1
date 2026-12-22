# langman

**Langman's Medical Embryology, 15th edition (Wolters Kluwer)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 15th edition, 2024 |
| Holds | 22 documents in 439 sections (1.2 million characters of text) |
| Document kinds | textbook (22) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://lwwhealthlibrary.com/book.aspx?bookid=3221 |

## Data

`langman.sqlite` (1.5 MB, sha256 `b3240d4cbec9859500f99d35c584e589f7cdb1674220d05b4cf58bfda6945ff3`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/b3240d4cbec9859500f99d35c584e589f7cdb1674220d05b4cf58bfda6945ff3.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/langman'
```

This adds only `langman`. Check [Dependencies](https://uni-medical.github.io/med-e1/#langman.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Wolters Kluwer (2024) |
| Rights holder | Use [lwwhealthlibrary.com](https://lwwhealthlibrary.com/book.aspx?bookid=3221) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `langman`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
