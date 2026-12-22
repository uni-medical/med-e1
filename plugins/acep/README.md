# acep

**ACEP (American College of Emergency Physicians) clinical policies**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 25 current evidence-based clinical policies, 2014-2026, as of 2026-12-06 |
| Holds | 25 documents in 1,867 sections (1.8 million characters of text) |
| Document kinds | policy (25) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.acep.org/patient-care/clinical-policies/ |

## Data

`acep.sqlite` (2.8 MB, sha256 `2687ca95b2b8a549214d3c691d60a7a22899e9effb0f7fd58120463f8e564a00`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/2687ca95b2b8a549214d3c691d60a7a22899e9effb0f7fd58120463f8e564a00.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/acep'
```

This adds only `acep`. Check [Dependencies](https://uni-medical.github.io/med-e1/#acep.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American College of Emergency Physicians, or the publishing journal (Annals of Emergency Medicine) for the two current versions |
| Rights holder | Use [www.acep.org](https://www.acep.org/patient-care/clinical-policies/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `acep`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
