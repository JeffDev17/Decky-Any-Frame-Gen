# Other people's work

**Any Frame Gen** is Copyright (C) 2026 JeffDev17, under the GNU General Public License, version 3 or later (see `LICENSE`).

| Project | Licence | How it is used |
| --- | --- | --- |
| [MAKO](https://github.com/eugeniosegala/MAKO), Eugenio Segala and contributors | GPL-3.0-or-later | Its Decky backend, panel and renderer are included. The source is unedited, at the version and commit in `upstream.json`. When its panel is bundled, `@decky/api` is replaced by `src/shims/mako-api.ts` so its calls reach its backend inside this plugin. Its notices are in `licenses/mako/` of the package. MAKO's frame generation model has its own non-commercial licence, described there. |
| [OptiScaler](https://github.com/optiscaler/OptiScaler) | GPL-3.0 | Not included. Downloaded from its releases when you install it. |
| [OptiPatcher](https://github.com/optiscaler/OptiPatcher) | MIT | Not included. Downloaded from its releases for the games it has a fix for. The names of those games' programs are in `known_games.json`. |
| [OptiScaler wiki](https://github.com/optiscaler/OptiScaler/wiki/Compatibility-List) | Written by its community | Facts from its list of games (name, upscalers, file name, launch argument) are in `known_games.json`, with links to its pages. |
| [HelixSR](https://github.com/lonewolf0622/HelixSR), lonewolf0622 | HelixSR Freeware License | Not included. Downloaded from its releases when you install it. |
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator), Copyright (c) 2009 Kazuhiko Arase | MIT | Included in the screens. Draws the QR code of a report. Its licence text is in `licenses/qrcode-generator.txt` of the package. |

This plugin was inspired by [Multi-Frame Gen](https://github.com/MWGIH/DeckyMultiFrameGen). It is not affiliated with any of these projects, Valve, AMD, Intel or NVIDIA.
