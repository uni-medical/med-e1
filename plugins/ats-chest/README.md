# ats-chest

**ATS (American Thoracic Society) and CHEST (American College of Chest Physicians) pulmonary clinical practice guidelines**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Guideline libraries of professional societies and public agencies |
| Version | 78 full-text guidelines (31 ATS, 46 CHEST, 1 joint ATS/CHEST), 2011-2026, as of 2026-12-04 |
| Holds | 78 documents in 6,606 sections (6.3 million characters of text) |
| Document kinds | guideline (78) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://www.thoracic.org/statements/ ; https://www.chestnet.org/guidelines-and-topic-collections |

## Data

`ats-chest.sqlite` (9.2 MB, sha256 `3563c0ee001c0217ba230f264481145022f529b1f1ea962113a5bdee4eaa8583`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/3563c0ee001c0217ba230f264481145022f529b1f1ea962113a5bdee4eaa8583.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/ats-chest'
```

This adds only `ats-chest`. Check [Dependencies](https://uni-medical.github.io/med-e1/#ats-chest.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | Publisher copyright: American Thoracic Society, American College of Chest Physicians and their journals (some guidelines open access); each document keeps its own terms and citation |
| Rights holder | Use [www.thoracic.org](https://www.thoracic.org/statements/) or [www.chestnet.org](https://www.chestnet.org/guidelines-and-topic-collections) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `ats-chest`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
