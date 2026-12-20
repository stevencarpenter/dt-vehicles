# Dirt Town machine mods

Seven construction machines for Dirt Town, built as native mods (mod format 2: TOML items, a packed
`.mesh` model and a rig file each). A Python generator in `tools/vehicles/` writes every file in
`mods/`. Edit the generator, not the generated files.

| Mod folder | Machine | Size class |
|---|---|---|
| `mods/dtv_dump_truck` | Tandem dump truck, 6x4, steel body with a hoist and a chain-opened tailgate | 18 yd3 body |
| `mods/dtv_dozer_large` | Large crawler dozer, semi-U blade with tilt and pitch, single-shank ripper | 38 t |
| `mods/dtv_dozer_small` | Small crawler dozer, six-way blade (lift, angle, tilt) | 8 t |
| `mods/dtv_excavator_large` | Crawler excavator, 6.5 m boom, 3.2 m stick | 36 t |
| `mods/dtv_excavator_mini` | Mini excavator, rubber tracks, backfill blade, zero tail swing | 5.5 t |
| `mods/dtv_motor_grader` | Motor grader, articulated, drawbar, circle and side-shift moldboard | 12 ft moldboard |
| `mods/dtv_scraper` | Wheel tractor-scraper, bowl, apron and ejector | 15 m3 heaped |

Each generator's docstring lists the published figures it uses (masses, power, dimensions, speeds)
and what is inference.

## Build and install

1. Run `just build` to write `mods/`. It needs [uv](https://docs.astral.sh/uv/), which installs Python and the dev tools.
2. Run `just install` to copy the mods into each Dirt Town profile's `mods` folder.
3. Start the game, then run `just log` to see which mods loaded or why one was refused.

`just check` runs ruff and ty; `just fmt` applies ruff fixes and formatting.

`just uninstall` removes every `dtv_*` mod from the same folders.

## Back up and restore saves

Back up your saves before you change the game's Steam branch, for example to the staging beta. Steam Cloud uploads the saves of the new branch and replaces the cloud copies, so keep a local archive.

1. Quit Dirt Town. Both recipes stop if the game is running.
2. Run `just backup`. It writes one archive for each Steam profile folder to `~/Documents/dirt-town-backups/dirt-town-<profile>-<date>.tgz`. The archive holds `saves/`, the game's own `backup/` saves, `player/`, `settings.machine.toml`, `mods/` and `log/`.

To restore:

1. Quit Dirt Town.
2. Run `just restore ~/Documents/dirt-town-backups/dirt-town-<profile>-<date>.tgz`. It renames the current profile folder to `<profile>.before-restore-<date>` and extracts the archive. It deletes nothing.
3. If Steam reports a cloud conflict at the next start, choose the local files.

`DT_BACKUPS` sets the archive folder. `DT_HOME` sets the game's data folder, which is `~/Library/Application Support/Dirt Town` by default.

`just render <item_id>` draws a four-view review sheet with Blender into
`tools/vehicles/out/<item_id>/sheet.png`.

To share a mod, use the game's Mods page, which uploads a mod folder to the Steam Workshop.

## Limits

- The installed game build is older than the published modding guide. The items use only the keys
  that build accepts, so these features are absent: an endless excavator slew (the house swings
  175 degrees each way), the quick coupler, the bucket rocker and link, and the ram swing brake.
- The machines have no sounds.
- The scraper's bowl is not a game container, so its load is not counted or sold.
- Every crawler uses the game's hydrostatic drive, so the large dozer's powershift is modelled as
  three speed ranges.
- Driving, digging and scraper loading have been checked only by load tests, not in play.
