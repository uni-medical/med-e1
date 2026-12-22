# dailymed

**DailyMed FDA drug labels (U.S. National Library of Medicine)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Drug information |
| Version | October 2026 monthly update |
| Holds | 4,097 documents in 89,880 sections (95.8 million characters of text) |
| Document kinds | drug_label (4,097) |
| Reached through | `search_medical_references`, `get_reference`, `drug_profile` |
| Needs | `medref`, and the tools above |
| Source | https://dailymed.nlm.nih.gov/dailymed/ |

## Data

`dailymed.sqlite` (127.1 MB, sha256 `468b90971106dcb49a09cf8faf3398fb46c5526256f43dd6e58c02a60f6ca531`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/468b90971106dcb49a09cf8faf3398fb46c5526256f43dd6e58c02a60f6ca531.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/dailymed'
```

This adds only `dailymed`. Check [Dependencies](https://uni-medical.github.io/med-e1/#dailymed.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | ODC-ODbL (DailyMed data set); label content submitted by the labelers |
| Rights holder | Use [dailymed.nlm.nih.gov](https://dailymed.nlm.nih.gov/dailymed/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `dailymed`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
