# Decky Any Frame Gen

**OptiScaler, MAKO and HelixSR in one Steam Deck plugin.** Pick what each game uses, see what is installed and up to date, and go back to the original game any time.

![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-35bd6d?style=flat-square) ![Platform: SteamOS](https://img.shields.io/badge/platform-SteamOS-35bd6d?style=flat-square) ![Status: early version](https://img.shields.io/badge/status-early_version-ffc766?style=flat-square)

<p align="center">
  <img src="docs/full-screen.png" width="640" alt="Full screen: the upscaler and frame generation choices for one game" />
</p>

> [!NOTE]
> This is an early version. It has automated tests and was tried with the real OptiScaler, HelixSR and MAKO packages, but not yet on many real games. This is an independent community project. It is not an official release of Decky Loader, OptiScaler, MAKO or HelixSR.

## Highlights

- **One setup per game.** Choose an upscaler and a frame generator. The plugin downloads what is missing, puts the files in the right folder and fills in Steam's launch options.
- **Everything can be undone.** The game's own files are kept next to the new ones. *Restore original* puts back the files and your launch options, and a change that fails halfway is undone by itself.
- **Clear signs.** Installed, not installed, in use, waiting to be applied, not possible in this game and why.
- **Easy updates.** Each tool shows *up to date* or *update available*. One tap updates the tool and the closed games that use it.
- **Two views.** A small panel to use while playing, and a full screen with every option. L1 and R1 change tabs.
- **More than Steam's own games.** Emulator games from EmuDeck, RecompLauncher and other non-Steam games are listed too, and can use MAKO.
- **Knows the games.** A built-in list of over 600 games says what works and what to turn on inside each one. For the rest, the plugin reads the game's files and decides from those. "Set it up for me" picks and applies the best setup.
- **One press from the library.** A game's Options menu in Steam has *Set it up for me and play*: the best setup goes in and the game starts.
- **Tells you if it worked.** A notice when a game starts says which tools are really running. If one is not, the game's page offers the next thing to try as a button.
- **Updates itself.** When a new version is out, the plugin shows it, downloads and checks it, and Decky asks before installing.
- **MAKO's own panel, built in.** Unchanged, with all of its controls.

<p align="center">
  <img src="docs/small-panel.png" width="520" alt="The small panel in the Quick Access menu" />
  <br />
  <img src="docs/tools.png" width="520" alt="The Tools tab, with versions and updates" />
</p>

## The tools

| Tool | What it does | Which games | How it gets here |
| --- | --- | --- | --- |
| [OptiScaler](https://github.com/optiscaler/OptiScaler) | Swaps the game's upscaler for FSR or XeSS | Windows games with DLSS, FSR 3.1 or XeSS | Downloaded from its releases, 55 MB |
| [MAKO](https://github.com/eugeniosegala/MAKO) | Adds frames from outside the game | Almost any game | Comes with the plugin |
| [HelixSR](https://github.com/lonewolf0622/HelixSR) | FSR 4 upscaling on GPUs that don't have it | Inside OptiScaler, or on its own in games with FSR 3.1 | Downloaded from its releases, 295 MB |

**What works together**

| | MAKO | No frame generation |
| --- | --- | --- |
| Game's own upscaler | Yes | Original game |
| OptiScaler | Yes | Yes |
| OptiScaler + HelixSR | Yes | Yes |
| HelixSR on its own | Yes | Yes |

HelixSR runs inside OptiScaler or on its own, never both in one game. The plugin only offers combinations that fit.

## Emulators, recomps and other launchers

These games can use MAKO. OptiScaler and HelixSR stay limited to games installed through Steam.

| Where the game comes from | How it is found | How MAKO gets in |
| --- | --- | --- |
| [EmuDeck](https://github.com/dragoonDorise/EmuDeck) | Games added with Steam ROM Manager | The game's launch options in Steam. A Flatpak emulator is also prepared as a whole, so MAKO loads in everything it runs |
| [RecompLauncher](https://github.com/elripalda/RecompLauncher) | The launcher itself, added to Steam | The launcher's launch options in Steam, for every game opened from it. Its Flatpak version can't start MAKO |
| Heroic and Lutris | Games added to Steam | Set inside the launcher. The plugin shows where |
| Other non-Steam games | Steam's list | The game's launch options in Steam |

MAKO needs Vulkan, so choose it in the emulator's or game's graphics settings. This part was tested on a pretend Deck, not yet with every emulator.

## How it decides

1. **The list.** `known_games.json` comes from the [OptiScaler wiki](https://github.com/optiscaler/OptiScaler/wiki/Compatibility-List) and [OptiPatcher](https://github.com/optiscaler/OptiPatcher): which upscalers work, which file name to load as, and which launch argument a game needs.
2. **The files.** It finds the real program, the engine, the upscalers that come with the game and which system files the program loads.
3. **OptiPatcher.** For games it has a fix for, it is downloaded and added by itself.
4. **After playing.** OptiScaler's log and MAKO's live status say whether they ran. If OptiScaler never loaded, the plugin offers to load it another way. If the game turned its upscaler off, it can start an Unreal Engine game with DLSS held on. If that is not enough, it can reset the game's own options and keeps a copy.

This was tested on a pretend Deck. OptiScaler's log is read as version 0.9.4 writes it.

## Install

1. Install [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader) if you don't have it.
2. In Decky's settings, turn on **Developer mode**.
3. Under **Developer**, choose **Install Plugin from ZIP File** and pick `any-frame-gen.zip` from this repository's releases. If there is no release yet, [build it](#develop).
4. If you have the separate MAKO Decky plugin, remove it. Both would control the same files.

### Already using another plugin?

Games set up by Decky Framegen, Multi-Frame Gen or HelixSR's installer keep working. The plugin lists them under **Tools > Other plugins**.

1. Press **Take over**. The other plugin's files leave, the originals it kept come back, and the same kind of setup goes in from here with fresh settings. If a step fails, the game goes back to how it was.
2. When no game uses the old plugin any more, **Remove** opens Decky's own question to uninstall it.

Its own frame generation goes too; choose MAKO instead. Mods added by hand can't be taken over, because their original files can't be told apart: remove them, then use *Verify integrity of game files* in Steam. Decky Framegen doesn't keep a game's own XeSS files; when that may matter, the plugin says so.

## Use

1. Close the game and open **Any Frame Gen** in the Quick Access menu.
2. Choose the game, then its **Upscaler** and **Frame generation**.
3. Press **Download and apply**, and wait for *All set*.
4. Open the game and choose DLSS in its graphics settings, or FSR if there is no DLSS. For HelixSR on its own, choose AMD FSR.
5. Adjust MAKO in its tab while you play. OptiScaler changes show up after the game restarts.

### From the library

Highlight a game, press the Options button and choose **Set it up for me and play**. The plugin puts in the best setup, downloads what is missing and starts the game. A notice says what to turn on inside it. If you never chose a back button for OptiScaler's menu, R4 is set for it (beta). A game that already has a setup shows **Any Frame Gen** there instead, which opens its page.

This entry was tested on a pretend Deck only. If your Steam builds its menu another way, the entry doesn't appear and everything else works as before.

### OptiScaler's own menu

While the game is open, press **Open OptiScaler's menu** under This game. In the menu, hold the Steam button to use the right trackpad as a mouse.

**Beta:** a back button can open it too, in every game with OptiScaler. Choose it under OptiScaler > **Menu**. The plugin reads the button from the Deck's controller; the layout stays as it is.

By hand, for one game: the menu opens with the Insert key. With the game open, press the Steam button, go to **Controller settings** > **Edit layout**, turn on **Enable back grip buttons**, pick a button and give it the keyboard key **Insert**.

### If something goes wrong

| Problem | Try |
| --- | --- |
| The game doesn't start | OptiScaler > **Loading** > **Load as**, pick the next name, then apply again |
| The tool doesn't seem to run | Turn on **FPS overlay** under OptiScaler > **Picture**. In full screen, check **Program folder** if the game shows one |
| *A game update replaced files* | **Apply again** |
| You want everything as it was | **Restore original** |

### Good to know

- OptiScaler or HelixSR that something else put in a game blocks both there until the game is taken over or cleaned.
- Games with anti-cheat are blocked for OptiScaler and HelixSR, because changed files can get an account banned.
- Only games installed through Steam are listed.
- HelixSR's DLSS mode is not included. It has to be built on the Deck with NVIDIA's files.
- A new MAKO version arrives with a new version of this plugin.
- Before uninstalling the plugin, use **Tools > Remove** on each tool, so every game gets its files and launch options back.

## Develop

Needs Node 20 or newer, Python 3.10 or newer, git and curl.

```sh
npm install
npm run preview        # http://localhost:8088, in ordinary Chrome with DevTools
npm test               # backend and screen rules
npm run test:screens   # drives the running preview (npm i --no-save playwright)
npm run demo           # out/demo.html, clickable screens with sample data
npm run package        # out/any-frame-gen.zip
```

The preview runs the plugin's real bundle and real Python backend on a pretend Deck in a temporary folder. Its downloads are small stand-ins; `npm run preview -- --real` uses the real ones.

To test the real packages too: `AFG_PACKAGES=<folder with Optiscaler_*.7z and HelixSR-*.zip> npm run test:backend`.

### Where things are

```
main.py                    Decky's entry point, one line per operation
py_modules/afg/
  operations/              what the user can do; each answers with a Result
  tools/base.py            the contract every tool follows
  tools/<tool>/            one folder per tool
  known.py                 the list of games, rebuilt with scripts/known-games.py
  launchers/               where games come from: one class per launcher
  infrastructure/          GitHub, Steam library, launch options, archives
src/                       screens (React); model.ts holds the rules, state.ts the actions
preview/                   the pretend Steam and Deck
upstream.json              the MAKO version that is built in
```

**A new tool** is a folder in `tools/` with a class that says what it downloads, which games it fits and which files it needs, plus one line in `tools/__init__.py`. Backup, restore, updates and the screens come with it; add its icon in `src/ui/parts.tsx`.

**A new MAKO version**: change `version`, `tag` and `commit` in `upstream.json`, delete `.work`, run the tests.

## Credits

- [Eugenio Segala and contributors](https://github.com/eugeniosegala/MAKO) for MAKO, its panel and its renderer
- [The OptiScaler team](https://github.com/optiscaler/OptiScaler)
- [lonewolf0622](https://github.com/lonewolf0622/HelixSR) for HelixSR
- [Multi-Frame Gen](https://github.com/MWGIH/DeckyMultiFrameGen), which inspired this plugin, and [Decky LSFG-VK](https://github.com/xXJSONDeruloXx/decky-lsfg-vk), a reference for its tabs
- [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader)

**AI disclosure:** The code was written with AI (Claude), under my direction. The architecture, code patterns, flexible structure for new integrations, feature planning, design direction and testing on a real Steam Deck are mine. OptiScaler, MAKO and HelixSR are made by their own authors; this plugin installs and manages them.

## Licence

Free and open source under GPL-3.0-or-later. MAKO's frame generation model has its own non-commercial licence. See [NOTICE.md](NOTICE.md).
