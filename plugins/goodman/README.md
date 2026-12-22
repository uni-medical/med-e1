# goodman

**Goodman & Gilman's The Pharmacological Basis of Therapeutics, 14th edition (McGraw Hill)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 14th edition, 2023 |
| Holds | 101 documents in 4,406 sections (9.1 million characters of text) |
| Document kinds | textbook (101) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://accessanesthesiology.mhmedical.com/book.aspx?bookid=3191 |

## Data

`goodman.sqlite` (11.8 MB, sha256 `4b40519797dfcf6b1e14fd556a535dbd0acc83099b648d99f913b7fddb57933d`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/4b40519797dfcf6b1e14fd556a535dbd0acc83099b648d99f913b7fddb57933d.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/goodman'
```

This adds only `goodman`. Check [Dependencies](https://uni-medical.github.io/med-e1/#goodman.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright McGraw Hill (2023) |
| Rights holder | Use [accessanesthesiology.mhmedical.com](https://accessanesthesiology.mhmedical.com/book.aspx?bookid=3191) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `goodman`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
