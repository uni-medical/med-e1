# acog

**American College of Obstetricians and Gynecologists (ACOG) clinical guidance**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 338 current documents, 2006-2026, as of 2026-11-29 |
| Holds | 338 documents in 5,146 sections (8.7 million characters of text) |
| Document kinds | guideline (338) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.acog.org/clinical/guidance |

## Data

`acog.sqlite` (12.0 MB, sha256 `24b6bbb821eb807faccbd1a35c1bd7a8d2ed82004ac7984a2b4a8bb1e6d766b1`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/24b6bbb821eb807faccbd1a35c1bd7a8d2ed82004ac7984a2b4a8bb1e6d766b1.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/acog'
```

This adds only `acog`. Check [Dependencies](https://uni-medical.github.io/med-e1/#acog.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American College of Obstetricians and Gynecologists and the publishing journals |
| Rights holder | Use [www.acog.org](https://www.acog.org/clinical/guidance) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `acog`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
