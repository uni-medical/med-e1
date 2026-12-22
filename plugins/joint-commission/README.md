# joint-commission

**The Joint Commission National Patient Safety Goals and Sentinel Event Alerts**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Clinical criteria, professional standards, policy and ethics |
| Version | NPSG/NPG and SEA files as of 2026-11-27 |
| Holds | 47 documents in 931 sections (0.8 million characters of text) |
| Document kinds | guideline (47) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.jointcommission.org/standards/national-patient-safety-goals/ |

## Data

`joint-commission.sqlite` (1.3 MB, sha256 `c564b44e71802bdddf9ccf0b1caed118a03a26f5f0d19cc4a4bf66e6b7fca86a`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/c564b44e71802bdddf9ccf0b1caed118a03a26f5f0d19cc4a4bf66e6b7fca86a.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/joint-commission'
```

This adds only `joint-commission`. Check [Dependencies](https://uni-medical.github.io/med-e1/#joint-commission.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright The Joint Commission; published PDFs for accredited organizations |
| Rights holder | Use [www.jointcommission.org](https://www.jointcommission.org/standards/national-patient-safety-goals/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `joint-commission`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
