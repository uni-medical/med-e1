# ama-ethics

**AMA Code of Medical Ethics (American Medical Association)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Clinical criteria, professional standards, policy and ethics |
| Version | current edition, as of 2026-11-27 |
| Holds | 12 documents in 216 sections (0.5 million characters of text) |
| Document kinds | policy (12) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.ama-assn.org/delivering-care/ethics/code-medical-ethics-overview |

## Data

`ama-ethics.sqlite` (0.7 MB, sha256 `07fe29ebcffcb18e6541c03273422100ae87dcfd56eb214212aabee0910be6bf`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/07fe29ebcffcb18e6541c03273422100ae87dcfd56eb214212aabee0910be6bf.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ama-ethics'
```

This adds only `ama-ethics`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ama-ethics.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Copyright American Medical Association; the code as published at ama-assn.org |
| Rights holder | Use [www.ama-assn.org](https://www.ama-assn.org/delivering-care/ethics/code-medical-ethics-overview) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `ama-ethics`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
