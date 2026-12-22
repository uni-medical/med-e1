# hpo

**Human Phenotype Ontology (The Jackson Laboratory / Monarch Initiative)**, one of the 75 sources of [med-e1](../../README.md).

| | |
|---|---|
| Type | Terminologies, ontologies and code sets |
| Version | 2026-09-01 |
| Holds | 19,893 documents in 50,905 sections (4.0 million characters of text) |
| Document kinds | phenotype (19,893) |
| Reached through | `search_medical_references`, `get_reference` |
| Needs | `medref`, and the tools above |
| Source | https://hpo.jax.org/ |

## Data

`hpo.sqlite` (12.0 MB, sha256 `a9df0eb58cd0d38f7ec6f7adbe7f8541bdaf85709549bd13b5c792103a21cb00`).

Check the source terms below before downloading this pack.
[Download the blob from Hugging Face](https://huggingface.co/datasets/med-e/med-e1/resolve/main/blobs/a9df0eb58cd0d38f7ec6f7adbe7f8541bdaf85709549bd13b5c792103a21cb00.sqlite)
and keep its hash filename in `$MEDREF_DATA/blobs/` (default `~/.dsh/med-e1/blobs/`).
For the standalone server, use the checkout's `blobs/` directory. See [data setup](../../README.md#data).

## Install

Use the [DeepSeek Harness plugin market](../../README.md#quick-start) or run this command in a terminal. Replace `web` with [your profile](../../README.md#install-one-plugin) if needed.

```sh
dsh plugin --profile web add 'github:uni-medical/med-e1#main&path:/plugins/hpo'
```

This adds only `hpo`. Check [Dependencies](https://uni-medical.github.io/med-e1/#hpo.dependencies) for the services and tools it uses.

## License

| Scope | Terms and access |
|---|---|
| Source content | HPO licence (https://hpo.jax.org/app/license) |
| Rights holder | Use [hpo.jax.org](https://hpo.jax.org/) to check the applicable terms and request permission from the rights holder. |
| Project access | [Open an issue](https://github.com/uni-medical/med-e1/issues/new) to ask the maintainers about access to `hpo`. State your intended use. Omit patient data and credentials. |

Installing the plugin or opening an issue does not grant content rights.
