# foundations-omt

**Foundations of Osteopathic Medicine, 4th edition (Seffinger, AOA/Wolters Kluwer)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Textbooks and reference works |
| Version | 4th edition, 2018 |
| Holds | 271 documents in 7,738 sections (7.0 million characters of text) |
| Document kinds | textbook (271) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.wolterskluwer.com/en/solutions/ovid/foundations-of-osteopathic-medicine-9781496368324 |

## Data

`foundations-omt.sqlite` (9.6 MB, sha256 `5c8f5b40918af2343079351a3d015378146a959bedb6d2ec5d101440ff9cfe31`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/5c8f5b40918af2343079351a3d015378146a959bedb6d2ec5d101440ff9cfe31.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/foundations-omt'
```

This adds only `foundations-omt`. Check [Dependencies](https://uni-medical.github.io/med-e1/#foundations-omt.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Wolters Kluwer (2018) |
| Rights holder | Use [www.wolterskluwer.com](https://www.wolterskluwer.com/en/solutions/ovid/foundations-of-osteopathic-medicine-9781496368324) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `foundations-omt`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
