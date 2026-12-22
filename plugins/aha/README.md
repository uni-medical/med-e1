# aha

**American Heart Association (AHA) guidelines and scientific statements**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 135 documents |
| Holds | 135 documents in 22,553 sections (21.5 million characters of text) |
| Document kinds | guideline (135) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://professional.heart.org/en/guidelines-and-statements |

## Data

`aha.sqlite` (36.4 MB, sha256 `37baddd229725476c828e12d4bfa4c4a8803e4bf9c68525fae80b456265c4ef9`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/37baddd229725476c828e12d4bfa4c4a8803e4bf9c68525fae80b456265c4ef9.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/aha'
```

This adds only `aha`. Check [Dependencies](https://uni-medical.github.io/med-e1/#aha.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Heart Association (Circulation, Stroke and other AHA journals); each article under its own terms |
| Rights holder | Use [professional.heart.org](https://professional.heart.org/en/guidelines-and-statements) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `aha`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
