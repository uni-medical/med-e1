# jawetz

**Jawetz, Melnick & Adelberg's Medical Microbiology, 29th edition (McGraw Hill)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 29th edition, 2026 |
| Holds | 48 documents in 1,989 sections (3.3 million characters of text) |
| Document kinds | textbook (48) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://accessmedicine.mhmedical.com/book.aspx?bookid=3642 |

## Data

`jawetz.sqlite` (4.4 MB, sha256 `967484ee450ecd9462f59a29fb29ea1ffab33b23abd552c4dae51ee41a7c6a9e`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/967484ee450ecd9462f59a29fb29ea1ffab33b23abd552c4dae51ee41a7c6a9e.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/jawetz'
```

This adds only `jawetz`. Check [Dependencies](https://uni-medical.github.io/med-e1/#jawetz.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright McGraw Hill (2026) |
| Rights holder | Use [accessmedicine.mhmedical.com](https://accessmedicine.mhmedical.com/book.aspx?bookid=3642) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `jawetz`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
