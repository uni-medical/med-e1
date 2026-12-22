# statpearls

**StatPearls [Internet] (StatPearls Publishing; NCBI Bookshelf)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | NCBI LitArch release NBK430685, 2026 |
| Holds | 9,654 documents in 107,801 sections (211.1 million characters of text) |
| Document kinds | textbook (9,654) |
| Reached through | `search_medical_references`, `get_reference`, `pubmed_search` |
| Needs | `medref`, and the tools above |
| Source | https://www.ncbi.nlm.nih.gov/books/NBK430685/ |

## Data

`statpearls.sqlite` (271.2 MB, sha256 `17b67846b7c0f167a8524d1c47cedd92c37ab286bf3fe213d50d08d75d245476`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/17b67846b7c0f167a8524d1c47cedd92c37ab286bf3fe213d50d08d75d245476.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/statpearls'
```

This adds only `statpearls`. Check [Dependencies](https://uni-medical.github.io/med-e1/#statpearls.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | each chapter's own statement (most CC BY-NC-ND 4.0, internal non-commercial use; the NCBI Bookshelf edition states CC BY 4.0); the chapter statement is returned |
| Rights holder | Use [www.ncbi.nlm.nih.gov](https://www.ncbi.nlm.nih.gov/books/NBK430685/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `statpearls`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
