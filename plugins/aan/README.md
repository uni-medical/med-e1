# aan

**American Academy of Neurology (AAN) clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 67 guideline entries, as of 2026-11-27 |
| Holds | 145 documents in 5,622 sections (4.6 million characters of text) |
| Document kinds | guideline (145) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.aan.com/practice/guidelines |

## Data

`aan.sqlite` (7.7 MB, sha256 `5632345e2bf78c120948979be7951a1014732138c222dc77b687bbe2bd3f24a6`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/5632345e2bf78c120948979be7951a1014732138c222dc77b687bbe2bd3f24a6.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aan'
```

This adds only `aan`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aan.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright AAN / Wolters Kluwer |
| Rights holder | Use [www.aan.com](https://www.aan.com/practice/guidelines) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aan`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
