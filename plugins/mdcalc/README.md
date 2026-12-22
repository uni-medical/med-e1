# mdcalc

**MDCalc clinical calculators and diagnostic criteria (MDCalc)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Calculators and scores |
| Version | MDCalc snapshot 2026-11-26 |
| Holds | 882 documents in 4,753 sections (3.4 million characters of text) |
| Document kinds | calculator (791), criteria (91) |
| Reached through | `search_medical_references`, `get_reference`, `medical_calculator` |
| Needs | `medref`, and the tools above |
| Source | https://www.mdcalc.com/ |

## Data

`mdcalc.sqlite` (5.9 MB, sha256 `7a11cb7a646cae4dfa41af35dc7d849b38b221340e2ec84cead5116fbed7c55d`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/7a11cb7a646cae4dfa41af35dc7d849b38b221340e2ec84cead5116fbed7c55d.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/mdcalc'
```

This adds only `mdcalc`. Check [Dependencies](https://uni-medical.github.io/med-e1/#mdcalc.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | MDCalc terms of use |
| Rights holder | Use [www.mdcalc.com](https://www.mdcalc.com/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `mdcalc`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
