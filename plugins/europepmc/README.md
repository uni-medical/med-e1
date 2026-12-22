# europepmc

**Europe PMC**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Biomedical literature (live) |
| Version | live (Europe PMC REST API) |
| Holds | queried at call time: the second literature source and open full texts |
| Reached through | `pubmed_search` |
| Needs | `medref`, and the tools above |
| Source | https://europepmc.org |

## Data

Download the Hugging Face blobs for the included plugins from [`statpearls`](../statpearls/README.md#data).
See [data setup](../../README.md#data) for download locations and access.

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/europepmc'
```

This adds only `europepmc`. Check [Dependencies](https://uni-medical.github.io/med-e1/#europepmc.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | each record's and article's own terms |
| Rights holder | Use [europepmc.org](https://europepmc.org) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `europepmc`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
