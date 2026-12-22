# williams-hem

**Williams Hematology, 11th edition (McGraw Hill)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 11th edition, 2027 |
| Holds | 143 documents in 5,422 sections (12.5 million characters of text) |
| Document kinds | textbook (143) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://accessmedicine.mhmedical.com/book.aspx?bookid=3615 |

## Data

`williams-hem.sqlite` (16.1 MB, sha256 `b37e6599b277be3c1cc9db44fb9f1a014f675f9f9b4855256188a84a0a1828b3`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/b37e6599b277be3c1cc9db44fb9f1a014f675f9f9b4855256188a84a0a1828b3.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/williams-hem'
```

This adds only `williams-hem`. Check [Dependencies](https://uni-medical.github.io/med-e1/#williams-hem.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright McGraw Hill (2027) |
| Rights holder | Use [accessmedicine.mhmedical.com](https://accessmedicine.mhmedical.com/book.aspx?bookid=3615) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `williams-hem`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
