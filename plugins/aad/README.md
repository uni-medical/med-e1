# aad

**AAD (American Academy of Dermatology) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 22 current guidelines, 2016-2026, as of 2026-12-06; the 2016 acne guideline is superseded by the 2024 edition of the same title and is not indexed |
| Holds | 22 documents in 1,933 sections (1.9 million characters of text) |
| Document kinds | guideline (22) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.aad.org/member/clinical-quality/guidelines |

## Data

`aad.sqlite` (2.8 MB, sha256 `f3a8dd0065f024b51e57645c47067389ac646e282c7e03f52068c38287b252b3`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/f3a8dd0065f024b51e57645c47067389ac646e282c7e03f52068c38287b252b3.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aad'
```

This adds only `aad`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aad.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Academy of Dermatology and Elsevier (Journal of the American Academy of Dermatology) |
| Rights holder | Use [www.aad.org](https://www.aad.org/member/clinical-quality/guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aad`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
