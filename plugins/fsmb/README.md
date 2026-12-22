# fsmb

**FSMB Public Policy Compendium and adopted policy documents (Federation of State Medical Boards)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Clinical criteria, professional standards, policy and ethics |
| Version | Public Policy Compendium 2026-27 and its linked policies |
| Holds | 33 documents in 1,283 sections (1.3 million characters of text) |
| Document kinds | policy (33) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.fsmb.org/advocacy/fsmb-policies/ |

## Data

`fsmb.sqlite` (1.9 MB, sha256 `ee06e741435cd5919c1642b3c714950b77373f43706dbe48c40742670998011b`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/ee06e741435cd5919c1642b3c714950b77373f43706dbe48c40742670998011b.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/fsmb'
```

This adds only `fsmb`. Check [Dependencies](https://uni-medical.github.io/med-e1/#fsmb.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright Federation of State Medical Boards |
| Rights holder | Use [www.fsmb.org](https://www.fsmb.org/advocacy/fsmb-policies/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `fsmb`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
