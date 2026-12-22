# aap

**American Academy of Pediatrics (AAP) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | guidelines as of 2026-11-27 |
| Holds | 20 documents in 2,312 sections (2.0 million characters of text) |
| Document kinds | guideline (20) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://publications.aap.org/pediatrics |

## Data

`aap.sqlite` (2.8 MB, sha256 `91516784109150c3e3c7f4a2b7f9b6117368da91213431e071f3b83c8cabe03a`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/91516784109150c3e3c7f4a2b7f9b6117368da91213431e071f3b83c8cabe03a.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aap'
```

This adds only `aap`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aap.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Academy of Pediatrics (Pediatrics) |
| Rights holder | Use [publications.aap.org](https://publications.aap.org/pediatrics) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aap`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
