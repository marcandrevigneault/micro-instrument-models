# Models and their licences

| File | Learned from | Licence |
|---|---|---|
| `violin.ltm`, `viola.ltm`, `cello.ltm` | TinySOL, by Carmine-Emanuele Cella, Daniele Ghisi, Vincent Lostanlen, Fabien Lévy, Joshua Fineberg and Yan Maresz (Ircam), https://doi.org/10.5281/zenodo.3685367 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): keep this credit |
| `banjo.ltm` | [Kay 5-String Banjo](https://github.com/sfzinstruments/FlameStudios.Kay5StringBanjo), Copyright 2008 Gary Campion (Flame Studios), cleaned up and converted to SFZ by S. Christian Collins | **GPL-3.0-or-later**, full text in `banjo.LICENSE.txt` |
| all others | CC0 recordings listed in the [main README](../README.md) | recordings are public domain |

Every model is a modified form of its recordings, made on 2026-12-27: each note was reduced to tables of levels and motions by the scripts in `../train`. To rebuild one, get the recordings from the links above and run those scripts. No model uses another's data, and the engine loads each as a separate file.
