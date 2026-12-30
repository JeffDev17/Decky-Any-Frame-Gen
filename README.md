# Decky Any Frame Gen

Frame generation and upscaling tools for the Steam Deck in one [Decky](https://decky.xyz) plugin. Pick what each game uses, see what is installed and up to date, and go back to the original game any time.

| Tool | What it does |
| --- | --- |
| OptiScaler | Swaps the game's upscaler for FSR or XeSS |
| MAKO | Adds frames from outside the game. Its own panel is built in |
| HelixSR | FSR 4 upscaling, inside OptiScaler or on its own in games with FSR 3.1 |

**Early version.** It has automated tests, but it has not been tried on many games yet. Games with anti-cheat are blocked for tools that change files. Only games installed through Steam are listed.

## Install

1. In Decky's settings, turn on **Developer mode**.
2. Under **Developer**, choose **Install plugin from ZIP file** and pick `any-frame-gen.zip`.
3. If you have the separate MAKO plugin, remove it: both would control the same files.

Before uninstalling the plugin, use **Tools > Remove** for each tool, so every game gets its files and launch options back.

## Develop

Needs Node 20 or newer, Python 3.10 or newer, git and curl.

```sh
npm install
npm run preview        # http://localhost:8088, in ordinary Chrome with DevTools
npm test               # backend and screen rules
npm run test:screens   # drives the running preview (npm i --no-save playwright)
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
  infrastructure/          GitHub, Steam library, launch options, archives
src/                       screens (React); model.ts holds the rules, state.ts the actions
preview/                   the pretend Steam and Deck
upstream.json              the MAKO version that is built in
```

**A new tool** is a folder in `tools/` with a class that says what it downloads, which games it fits and which files it needs, plus one line in `tools/__init__.py`. Backup, restore, updates and the screens come with it; add its icon in `src/ui/parts.tsx`.

**A new MAKO version**: change `version`, `tag` and `commit` in `upstream.json`, delete `.work`, run the tests.

## Licence

GPL-3.0-or-later. See [NOTICE.md](NOTICE.md) for the projects this builds on.
