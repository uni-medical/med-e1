# rxnorm

**RxNorm, U.S. National Library of Medicine**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Drug information |
| Version | full monthly release of 2026-11-02 |
| Holds | 165,170 drug names of 99,726 concepts |
| Reached through | `drug_profile` |
| Needs | `medref`, and the tools above |
| Source | https://www.nlm.nih.gov/research/umls/rxnorm/ |

## Data

`rxnorm.sqlite` (54.7 MB, sha256 `ee901e864918e93ce27a55789a69178fe640d99045f0d052560f21da4017b4de`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/ee901e864918e93ce27a55789a69178fe640d99045f0d052560f21da4017b4de.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/rxnorm'
```

This adds only `rxnorm`. Check [Dependencies](https://uni-medical.github.io/med-e1/#rxnorm.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | U.S. National Library of Medicine; UMLS licence terms |
| Rights holder | Use [www.nlm.nih.gov](https://www.nlm.nih.gov/research/umls/rxnorm/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `rxnorm`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
