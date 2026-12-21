# Dirt Town machine mods: build, review and install.
# The game reads mods from its profile folder; set DT_MODS to install somewhere else.

blender := "/Applications/Blender.app/Contents/MacOS/Blender"
dt_mods := env_var_or_default("DT_MODS", "")
dt_home := env_var_or_default("DT_HOME", env_var("HOME") / "Library/Application Support/Dirt Town")
dt_backups := env_var_or_default("DT_BACKUPS", env_var("HOME") / "Documents/dirt-town-backups")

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

# Render review pictures of one built item: just look dtv_dozer_large ["dx,dy,dz[,zoom][@x,y,z,span]" ...]
look item *views:
    {{blender}} --background --factory-startup --python tools/vehicles/blender/look.py -- {{item}} tools/vehicles/out/{{item}}/look.png {{views}}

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

# Archive each Steam profile folder (saves, settings, mods, logs) into DT_BACKUPS. Quit the game first.
backup:
    #!/usr/bin/env bash
    set -euo pipefail
    if pgrep -x "Dirt Town" >/dev/null; then echo "Dirt Town is running: quit it first" >&2; exit 1; fi
    mkdir -p "{{dt_backups}}"
    cd "{{dt_home}}"
    stamp=$(date +%Y%m%d-%H%M%S)
    for p in */; do
        p=${p%/}
        [[ $p =~ ^[0-9]+$ ]] || continue
        out="{{dt_backups}}/dirt-town-$p-$stamp.tgz"
        tar -czf "$out" "$p"
        echo "$out: $(tar -tzf "$out" | rg -c '\.save$') save files, $(du -h "$out" | cut -f1)"
    done

# Restore a profile from a backup archive; the current profile folder is renamed, not deleted. Quit the game first.
restore archive:
    #!/usr/bin/env bash
    set -euo pipefail
    if pgrep -x "Dirt Town" >/dev/null; then echo "Dirt Town is running: quit it first" >&2; exit 1; fi
    archive=$(cd "$(dirname "{{archive}}")" && pwd)/$(basename "{{archive}}")
    p=$(tar -tzf "$archive" | head -1 | cut -d/ -f1)
    if [ -z "$p" ] || tar -tzf "$archive" | rg -qv "^$p(/|$)"; then echo "$archive: not one profile folder" >&2; exit 1; fi
    cd "{{dt_home}}"
    if [ -e "$p" ]; then
        aside="$p.before-restore-$(date +%Y%m%d-%H%M%S)"
        mv "$p" "$aside"
        echo "moved the current profile to {{dt_home}}/$aside"
    fi
    tar -xzf "$archive"
    echo "restored {{dt_home}}/$p from $archive"
    echo "If Steam reports a cloud conflict at the next start, choose the local files."

# Show what the newest game log says about mods.
log:
    #!/usr/bin/env bash
    f=$(ls -t "$HOME/Library/Application Support/Dirt Town"/*/log/run.*.log | head -1)
    echo "$f"; rg "mod: " "$f"

# Download the third-party International R190 model the wrecker's cab and hood are cut from
# (3D Warehouse, "1952 International R190 Snowplow" by Coyote56, General Model License).
# It stays in the git-ignored vendor/ folder: the licence does not allow passing it on unchanged.
fetch-cab:
    mkdir -p vendor/ih_r190
    curl -fL -o vendor/ih_r190/r190_snowplow.glb "https://3dwarehouse.sketchup.com/warehouse/v1.0/entities/5eb786cd45b1ca84bee0687d7024d6e9/binaries/glb?download=true"
