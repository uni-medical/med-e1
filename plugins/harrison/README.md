# harrison

**Harrison's Principles of Internal Medicine, 22nd edition (McGraw Hill)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 22nd edition (2025) |
| Holds | 567 documents in 3,880 sections (26.2 million characters of text) |
| Document kinds | textbook (567) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://accessmedicine.mhmedical.com/book.aspx?bookid=3541 |

## Data

`harrison.sqlite` (29.7 MB, sha256 `62e4919363c3c91e1da634231cb0632dbeec1925c886f3ba5dd8706c365e098f`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/62e4919363c3c91e1da634231cb0632dbeec1925c886f3ba5dd8706c365e098f.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/harrison'
```

This adds only `harrison`. Check [Dependencies](https://uni-medical.github.io/med-e1/#harrison.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright McGraw Hill |
| Rights holder | Use [accessmedicine.mhmedical.com](https://accessmedicine.mhmedical.com/book.aspx?bookid=3541) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `harrison`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
