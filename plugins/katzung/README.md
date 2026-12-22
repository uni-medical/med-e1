# katzung

**Katzung's Basic & Clinical Pharmacology, 16th edition (McGraw Hill)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 16th edition, 2024 |
| Holds | 71 documents in 2,253 sections (5.7 million characters of text) |
| Document kinds | textbook (71) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://accessworldmed.mhmedical.com/book.aspx?bookid=3420 |

## Data

`katzung.sqlite` (7.2 MB, sha256 `2bb21514a23adcf525a118c594139e80fe90e5e9d6530a46c87ee793c94fad6c`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/2bb21514a23adcf525a118c594139e80fe90e5e9d6530a46c87ee793c94fad6c.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/katzung'
```

This adds only `katzung`. Check [Dependencies](https://uni-medical.github.io/med-e1/#katzung.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright McGraw Hill (2024) |
| Rights holder | Use [accessworldmed.mhmedical.com](https://accessworldmed.mhmedical.com/book.aspx?bookid=3420) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `katzung`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
