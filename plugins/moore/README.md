# moore

**Moore's Clinically Oriented Anatomy, 10th edition (Wolters Kluwer)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 10th edition, 2027 |
| Holds | 11 documents in 1,001 sections (3.7 million characters of text) |
| Document kinds | textbook (11) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://lwwhealthlibrary.com/book.aspx?bookid=3480 |

## Data

`moore.sqlite` (4.4 MB, sha256 `c61460ee315bae9d5f7241b196abe9ec9011a2c762e6f865efbdde642adf0c37`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/c61460ee315bae9d5f7241b196abe9ec9011a2c762e6f865efbdde642adf0c37.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/moore'
```

This adds only `moore`. Check [Dependencies](https://uni-medical.github.io/med-e1/#moore.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Wolters Kluwer (2027) |
| Rights holder | Use [lwwhealthlibrary.com](https://lwwhealthlibrary.com/book.aspx?bookid=3480) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `moore`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
