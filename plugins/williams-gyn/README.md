# williams-gyn

**Williams Gynecology, 4th edition (McGraw Hill)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 4th edition, 2020 |
| Holds | 47 documents in 2,537 sections (4.9 million characters of text) |
| Document kinds | textbook (47) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://accessmedicine.mhmedical.com/book.aspx?bookid=3024 |

## Data

`williams-gyn.sqlite` (6.4 MB, sha256 `ff44c81fc572e6c1f9577d56d164387dcfedd76697089e9d561da64c2de83b26`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/ff44c81fc572e6c1f9577d56d164387dcfedd76697089e9d561da64c2de83b26.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/williams-gyn'
```

This adds only `williams-gyn`. Check [Dependencies](https://uni-medical.github.io/med-e1/#williams-gyn.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright McGraw Hill (2020) |
| Rights holder | Use [accessmedicine.mhmedical.com](https://accessmedicine.mhmedical.com/book.aspx?bookid=3024) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `williams-gyn`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
