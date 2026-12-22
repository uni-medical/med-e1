# openfda

**openFDA, U.S. Food and Drug Administration**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Drug information |
| Version | live (openFDA drug label and enforcement endpoints) |
| Holds | queried at call time: drug labels and enforcement reports; OPENFDA_API_KEY is optional |
| Reached through | `drug_profile`, `drug_recall` |
| Needs | `medref`, and the tools above |
| Source | https://open.fda.gov |

## Data

Download the Hugging Face blobs for the included plugins from [`dailymed`](../dailymed/README.md#data), [`drugbank`](../drugbank/README.md#data), [`ods`](../ods/README.md#data), [`rxnorm`](../rxnorm/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/openfda'
```

This adds only `openfda`. Check [Dependencies](https://uni-medical.github.io/med-e1/#openfda.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. Government work |
| Rights holder | Use [open.fda.gov](https://open.fda.gov) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `openfda`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
