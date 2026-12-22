# idsa

**IDSA clinical practice guidelines (Infectious Diseases Society of America)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | library as of 2026-11-26 |
| Holds | 127 documents in 16,412 sections (17.6 million characters of text) |
| Document kinds | guideline (127) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.idsociety.org/practice-guideline/practice-guidelines/ |

## Data

`idsa.sqlite` (26.4 MB, sha256 `0baeb4121607296eaf46daf9481c54a3e976151089e7869012aec22279b5f5f9`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/0baeb4121607296eaf46daf9481c54a3e976151089e7869012aec22279b5f5f9.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/idsa'
```

This adds only `idsa`. Check [Dependencies](https://uni-medical.github.io/med-e1/#idsa.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright IDSA; guidelines published in Clinical Infectious Diseases or on idsociety.org, each under its own terms |
| Rights holder | Use [www.idsociety.org](https://www.idsociety.org/practice-guideline/practice-guidelines/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `idsa`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
