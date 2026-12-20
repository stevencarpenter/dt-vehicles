"""A small TOML writer for the generated item, rig and manifest files.

A document is a dict. Plain values become keys; a dict becomes a [table] (its dict values
[table.sub]); a list of dicts under a key in ARRAYS becomes [[key]] rows; any other dict or list
inside a value is written inline.
"""

import json

ARRAYS = {
    "item",
    "requires",
    "body",
    "joint",
    "plane",
    "seat",
    "passenger_seat",
    "engine",
    "control",
    "filter",
    "pump",
    "ram",
    "steer",
    "roll_spring",
    "track_pair",
    "axle",
    "bogie",
    "hydrostatic_drive",
    "wheel_drive",
    "road_drive",
    "grade_hold",
    "hitch",
    "container",
    "tailgate",
    "recovery",
    "lamp",
    "tell_tale",
    "hose",
    "key_fob",
    "driver",
    "screen",
    "light_bar",
    "engine_voice",
    "pump_voice",
    "track_voice",
    "klonk",
    "horn",
    "bed_voice",
    "jolt_voice",
    "drive_voice",
    "ram_voice",
    # rig file rows
    "track",
    "wheel",
    "cylinder",
    "rocker_link",
    "road_wheel",
    "rigid_axle",
    "beam",
    "pinned_ram",
    "telescope",
    "posed",
    "driveshaft",
    "tp_linkage",
    "chain",
    "hull",
}


def value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        r = round(v, 6)
        if r == int(r) and abs(r) < 1e15:
            return f"{int(r)}.0"
        return repr(r)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {value(x)}" for k, x in v.items()) + " }"
    raise TypeError(f"cannot write {v!r}")


def _is_rows(k, v):
    return k in ARRAYS and isinstance(v, list) and v and all(isinstance(x, dict) for x in v)


def _table(lines, prefix, d):
    plain = [
        (k, v)
        for k, v in d.items()
        if not isinstance(v, dict) and not _is_rows(k, v) and not k.startswith("#")
    ]
    for k, v in plain:
        lines.append(f"{k} = {value(v)}")
    for k, v in d.items():
        if isinstance(v, dict):
            lines.append("")
            lines.append(f"[{prefix}{k}]")
            _table(lines, f"{prefix}{k}.", v)


def dumps(doc, header=""):
    lines = [f"# {line}" if line else "#" for line in header.splitlines()] if header else []
    if lines:
        lines.append("")
    top = [(k, v) for k, v in doc.items() if not isinstance(v, dict) and not _is_rows(k, v)]
    for k, v in top:
        lines.append(f"{k} = {value(v)}")
    for k, v in doc.items():
        if isinstance(v, dict):
            lines.append("")
            lines.append(f"[{k}]")
            _table(lines, f"{k}.", v)
        elif _is_rows(k, v):
            for row in v:
                lines.append("")
                note = row.get("#")
                if note:
                    lines.extend(f"# {line}" for line in note.splitlines())
                lines.append(f"[[{k}]]")
                for rk, rv in row.items():
                    if rk != "#":
                        lines.append(f"{rk} = {value(rv)}")
    return "\n".join(lines).strip() + "\n"
