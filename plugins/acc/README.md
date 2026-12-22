# acc

**ACC/AHA clinical practice guidelines 2022-2026 (American College of Cardiology)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 13 guidelines, 2022-2026 |
| Holds | 13 documents in 5,735 sections (5.1 million characters of text) |
| Document kinds | guideline (13) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.acc.org/guidelines |

## Data

`acc.sqlite` (6.8 MB, sha256 `77d4ad44ee3cef93563d1e70b64d470a305a1a68a63efb946fa505745bd54e17`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/77d4ad44ee3cef93563d1e70b64d470a305a1a68a63efb946fa505745bd54e17.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/acc'
```

This adds only `acc`. Check [Dependencies](https://uni-medical.github.io/med-e1/#acc.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American College of Cardiology Foundation and American Heart Association |
| Rights holder | Use [www.acc.org](https://www.acc.org/guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `acc`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
