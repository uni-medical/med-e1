# ada

**American Diabetes Association (ADA) Standards of Care in Diabetes, American Thyroid Association (ATA) and American Association of Clinical Endocrinology (AACE) guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | ADA Standards of Care 2026; ATA 2014-2026; AACE 2019-2026; as of 2026-11-30 |
| Holds | 39 documents in 7,034 sections (7.2 million characters of text) |
| Document kinds | guideline (39) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://diabetesjournals.org/care/issue/49/Supplement_1 |

## Data

`ada.sqlite` (11.5 MB, sha256 `737ad4c6378b95a805f698d48b71a3e9559aad4c4f70e70b5605982a0965ecbb`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/737ad4c6378b95a805f698d48b71a3e9559aad4c4f70e70b5605982a0965ecbb.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ada'
```

This adds only `ada`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ada.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | ADA Standards of Care are published openly by Diabetes Care; ATA and AACE guidelines: publisher copyright |
| Rights holder | Use [diabetesjournals.org](https://diabetesjournals.org/care/issue/49/Supplement_1) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `ada`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
