# acg

**ACG (American College of Gastroenterology) and AASLD (American Association for the Study of Liver Diseases) clinical guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | ACG 64 and AASLD 39 documents, 2009-2026, as of 2026-11-30 |
| Holds | 103 documents in 10,098 sections (10.0 million characters of text) |
| Document kinds | guideline (103) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://gi.org/guidelines/ ; https://www.aasld.org/practice-guidelines |

## Data

`acg.sqlite` (14.8 MB, sha256 `85e308c53395c5e0acc406c58e69805eefc43539cf7a1506a77584e550ed27b2`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/85e308c53395c5e0acc406c58e69805eefc43539cf7a1506a77584e550ed27b2.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/acg'
```

This adds only `acg`. Check [Dependencies](https://uni-medical.github.io/med-e1/#acg.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Publisher copyright (each document's own terms; three are CC BY-NC-ND 4.0), as published in Am J Gastroenterol, Hepatology and Liver Transplantation |
| Rights holder | Use [gi.org](https://gi.org/guidelines/) or [www.aasld.org](https://www.aasld.org/practice-guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `acg`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
