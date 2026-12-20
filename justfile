# Dirt Town machine mods: build, review and install.
# The game reads mods from its profile folder; set DT_MODS to install somewhere else.

blender := "/Applications/Blender.app/Contents/MacOS/Blender"
dt_mods := env_var_or_default("DT_MODS", "")

# Build every machine (or the named generators) into mods/.
build *names:
    uv run python tools/vehicles/build.py {{names}}

# Lint, check formatting and type-check the generators.
check:
    uv run ruff check
    uv run ruff format --check
    uv run ty check

# Apply ruff fixes and formatting.
fmt:
    uv run ruff check --fix
    uv run ruff format

# Render a review sheet of one item: just render dtv_dozer_large
render item:
    {{blender}} --background --factory-startup --python tools/vehicles/render.py -- tools/vehicles/out/{{item}}/{{item}}.glb tools/vehicles/out/{{item}}/sheet.png

# Copy the built mods into the game's profile mods folder (each Steam profile's, or DT_MODS).
install: build
    #!/usr/bin/env bash
    set -euo pipefail
    if [ -n "{{dt_mods}}" ]; then dests=("{{dt_mods}}"); else dests=("$HOME/Library/Application Support/Dirt Town"/*/mods); fi
    for d in "${dests[@]}"; do
        for m in mods/*/; do rsync -a --delete "$m" "$d/$(basename "$m")/"; done
        echo "installed into $d"
    done

# Remove every dtv_* mod from the game's profile mods folder (each Steam profile's, or DT_MODS).
uninstall:
    #!/usr/bin/env bash
    set -euo pipefail
    shopt -s nullglob
    if [ -n "{{dt_mods}}" ]; then dests=("{{dt_mods}}"); else dests=("$HOME/Library/Application Support/Dirt Town"/*/mods); fi
    for d in "${dests[@]}"; do
        for m in "$d"/dtv_*/; do rm -rf "$m"; echo "removed $m"; done
    done

# Show what the newest game log says about mods.
log:
    #!/usr/bin/env bash
    f=$(ls -t "$HOME/Library/Application Support/Dirt Town"/*/log/run.*.log | head -1)
    echo "$f"; rg "mod: " "$f"
