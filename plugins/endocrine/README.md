# endocrine

**Endocrine Society clinical practice guidelines (JCEM)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 29 current guidelines, 2011-2026 |
| Holds | 29 documents in 3,523 sections (3.5 million characters of text) |
| Document kinds | guideline (29) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.endocrine.org/clinical-practice-guidelines |

## Data

`endocrine.sqlite` (4.8 MB, sha256 `6e31dea73b96cc83fdcf3101ca8f4ff344b356da91fa1f8e82c6dd28df3e8b08`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/6e31dea73b96cc83fdcf3101ca8f4ff344b356da91fa1f8e82c6dd28df3e8b08.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/endocrine'
```

This adds only `endocrine`. Check [Dependencies](https://uni-medical.github.io/med-e1/#endocrine.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Endocrine Society / Oxford University Press |
| Rights holder | Use [www.endocrine.org](https://www.endocrine.org/clinical-practice-guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `endocrine`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
