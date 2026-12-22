# aao-ppp

**AAO (American Academy of Ophthalmology) Preferred Practice Patterns**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 25 current Preferred Practice Patterns, 2021-2026, as of 2026-12-06 |
| Holds | 25 documents in 3,346 sections (3.2 million characters of text) |
| Document kinds | guideline (25) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.aao.org/preferred-practice-patterns |

## Data

`aao-ppp.sqlite` (4.6 MB, sha256 `c2632717f6ffc1fe820fcc8c294d4622fac13ec4c2ae9b69805e4a3157898ed4`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/c2632717f6ffc1fe820fcc8c294d4622fac13ec4c2ae9b69805e4a3157898ed4.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aao-ppp'
```

This adds only `aao-ppp`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aao-ppp.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Academy of Ophthalmology; the PPP PDFs are free to read on aao.org |
| Rights holder | Use [www.aao.org](https://www.aao.org/preferred-practice-patterns) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aao-ppp`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
