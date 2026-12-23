# About this build

This documentation was built on **2026-12-23 16:39 UTC** from commit 806e208 on branch main, for **jy 0.1.24** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.1.24) is behind the latest release on PyPI (0.1.25): `pip install jy` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 806e208ba8af3453e46787fbf63c60a5d01fe4b3 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/i2mint/jy             |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | i2mint/jy                                                                     |
| Run          | 51383983944                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 806e208ba8af3453e46787fbf63c60a5d01fe4b3 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.29  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                                         |
|---------------|-----------------------------------------|
| theme         | auto (Sphinx theme pydata_sphinx_theme) |
| accent        | #536000                                 |
| api_generator | autosummary                             |
| ignore        | tests/, scrap/, examples/               |
| agent_outputs | true                                    |
| aggregates    | md                                      |
| ai_artifacts  | true                                    |

## Package on PyPI

Latest release: 0.1.25, newer than the documented version (0.1.24).

## Reproduce

```bash
git clone https://github.com/i2mint/jy && cd jy
git checkout 806e208ba8af3453e46787fbf63c60a5d01fe4b3
pip install "epythet==0.2.29"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).
