# loinc

**LOINC (Logical Observation Identifiers Names and Codes), Regenstrief Institute**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Terminologies, ontologies and code sets |
| Version | release 2.83 |
| Holds | 112,405 laboratory terms |
| Reached through | `loinc_lookup` |
| Needs | `medref`, and the tools above |
| Source | https://loinc.org |

## Data

`loinc.sqlite` (154.1 MB, sha256 `34f568a2f65539ab671433a499977494ef30c56b53f6e5a9900dc5b4ef75dba9`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/34f568a2f65539ab671433a499977494ef30c56b53f6e5a9900dc5b4ef75dba9.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/loinc'
```

This adds only `loinc`. Check [Dependencies](https://uni-medical.github.io/med-e1/#loinc.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | LOINC licence 5.8 (Regenstrief Institute): free of charge with a LOINC account, attribution required, redistribution restricted |
| Rights holder | Use [loinc.org](https://loinc.org) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `loinc`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
