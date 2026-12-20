"""Voice rows for the machines, built on the game's own recordings and mixer figures.

The recordings come from the official example mods pack (vendor/dt-mods-example, not in git).
build.py copies every WAV an item names from that pack into the mod folder. The figures here are
the example machines' own, so each of our machines sounds like the game machine nearest to it:

- crawler dozers: the game's crawler dozer
- crawler excavators: the game's excavator
- the dump truck: the game's flatbed truck engine, the articulated hauler's bed and jolts
- the scraper: the articulated hauler
- the grader: the large wheel loader's engine

A klonk needs a render script to play on its own; ours play only when another machine bangs the
bodies they name.
"""

TRACK_HITS = {
    "dozer": [f"track_hit_{i}.wav" for i in range(1, 25)],
    "excavator": [f"excavator_track_hit_{i}.wav" for i in range(1, 25)],
}

GROUND_FILTERS = {
    "asphalt_hz": 20000,
    "dirt_hz": 5000,
    "grass_hz": 4500,
    "gravel_hz": 8000,
    "mud_hz": 2500,
    "snow_hz": 3000,
    "asphalt_gain": 2.0,
    "gravel_gain": 1.4,
}

ENGINES = {
    "dozer": {
        "gain": 0.25,
        "load_lift": 0.45,
        "cylinders": 6,
        "samples": [
            {"file": "engine_dozer_1.wav", "rpm": 850},
            {"file": "engine_dozer_2.wav", "rpm": 966, "at_rpm": 1300},
            {"file": "engine_dozer_3.wav", "rpm": 982, "at_rpm": 1800},
            {"file": "engine_dozer_4.wav", "rpm": 1238},
        ],
        "sample_gain": 1.38,
        "sample_load_db": 3.0,
        "start": {"file": "dozer_start.wav", "gain": 1.6, "fade_s": 0.3},
    },
    "excavator": {
        "gain": 0.25,
        "load_lift": 0.45,
        "samples": [
            {"file": "engine_excavator_1.wav", "rpm": 1000},
            {"file": "engine_excavator_2.wav", "rpm": 1473, "at_rpm": 1500},
            {"file": "engine_excavator_3.wav", "rpm": 1745},
        ],
        "sample_gain": 1.57,
        "sample_load_db": 3.0,
        "start": {"file": "excavator_start.wav", "gain": 1.6, "fade_s": 0.5},
    },
    "hauler": {
        "gain": 0.179,
        "load_lift": 0.0,
        "cylinders": 6,
        "firing_order": [1, 5, 3, 6, 2, 4],
        "runners_m": [1.00, 0.76, 0.50, 0.48, 0.74, 0.98],
        "pipe_m": 1.9,
        "muffler_m": 0.9,
        "muffler_area": 7.0,
        "stack_m": 1.6,
        "packing_hz": 1000,
        "outlet_hz": 1000,
        "knock": 0.9,
        "block_modes_hz": [440, 780, 1260, 1950, 2950],
        "spool_s": 1.3,
        "wander": 0.010,
        "samples": [
            {"file": "engine_hauler_1.wav", "rpm": 644},
            {"file": "engine_hauler_2.wav", "rpm": 1512, "at_rpm": 1150},
            {"file": "engine_hauler_3.wav", "rpm": 1604, "at_rpm": 1400},
            {"file": "engine_hauler_4.wav", "rpm": 1909},
        ],
        "sample_gain": 1.11,
        "sample_load_db": 3.0,
        "sample_stretch": 1.3,
        "start": {"file": "hauler_start.wav", "gain": 1.28},
    },
    "loader": {
        "gain": 0.242,
        "load_lift": 0.55,
        "cylinders": 6,
        "firing_order": [1, 5, 3, 6, 2, 4],
        "runners_m": [0.70, 0.52, 0.34, 0.32, 0.50, 0.68],
        "pipe_m": 1.1,
        "muffler_m": 0.55,
        "muffler_area": 5.0,
        "stack_m": 0.9,
        "packing_hz": 1400,
        "outlet_hz": 1450,
        "block_modes_hz": [600, 1050, 1700, 2600, 3900],
        "turbo": 1.1,
        "spool_s": 0.7,
        "fan": 1.3,
        "samples": [
            {"file": "engine_medium_loader_1.wav", "rpm": 651},
            {"file": "engine_medium_loader_2.wav", "rpm": 747},
            {"file": "engine_medium_loader_3.wav", "rpm": 1125},
            {"file": "engine_medium_loader_4.wav", "rpm": 1834},
        ],
        "sample_gain": 0.71,
        "sample_load_db": 3.0,
        "start": {"file": "loader_start.wav", "gain": 1.0},
    },
    "truck": {
        # The flatbed's loops on a diesel's mixer: our dump truck has a six-cylinder diesel, not the
        # flatbed's petrol V8, so the synthesized engine under the loops is set as a diesel.
        "gain": 0.2,
        "load_lift": 0.2,
        "cylinders": 6,
        "firing_order": [1, 5, 3, 6, 2, 4],
        "pipe_m": 2.2,
        "muffler_m": 0.8,
        "stack_m": 1.4,
        "knock": 0.9,
        "turbo": 1.0,
        "samples": [
            {"file": "engine_truck_1.wav", "rpm": 833},
            {"file": "engine_truck_2.wav", "rpm": 992, "at_rpm": 878},
            {"file": "engine_truck_3.wav", "rpm": 1275, "at_rpm": 1198},
            {"file": "engine_truck_4.wav", "rpm": 1673, "at_rpm": 1648},
            {"file": "engine_truck_5.wav", "rpm": 1986, "at_rpm": 2002},
        ],
        "sample_gain": 0.53,
        "sample_load_db": 8.0,
        "sample_model": 1.0,
        "start": {"file": "truck_start.wav", "gain": 0.74, "fade_s": 0.5},
    },
}

# The game's flatbed truck's petrol V8 whole (examples/flatbed_truck/flatbed_truck.toml), for a
# big-block petrol truck.
ENGINES["v8"] = {
    "gain": 0.295,
    "cab_fan": 0.0,
    "load_lift": 0.0,
    "cylinders": 8,
    "strokes": 4,
    "ignition": "spark",
    "idle_charge": 0.25,
    "firing_order": [1, 8, 4, 3, 6, 5, 7, 2],
    "runners_m": [0.50, 0.70, 0.45, 0.65, 0.40, 0.60, 0.50, 0.70],
    "runner_loss_db": 10.0,
    "pipe_m": 2.2,
    "muffler_m": 0.6,
    "muffler_area": 6.0,
    "stack_m": 1.2,
    "packing_hz": 1100,
    "outlet_hz": 2000,
    "knock": 0.35,
    "block_modes_hz": [480, 860, 1350, 2050, 3100],
    "valves": 0.8,
    "turbo": 0.0,
    "fan": 0.8,
    "intake": 1.0,
    "intake_hz": 95,
    "wander": 0.02,
    "samples": [
        {"file": "engine_truck_1.wav", "rpm": 833},
        {"file": "engine_truck_2.wav", "rpm": 992, "at_rpm": 878},
        {"file": "engine_truck_3.wav", "rpm": 1275, "at_rpm": 1198},
        {"file": "engine_truck_4.wav", "rpm": 1673, "at_rpm": 1648},
        {"file": "engine_truck_5.wav", "rpm": 1986, "at_rpm": 2002},
        {"file": "engine_truck_6.wav", "rpm": 2204, "at_rpm": 2249},
        {"file": "engine_truck_7.wav", "rpm": 2372, "at_rpm": 2439},
        {"file": "engine_truck_8.wav", "rpm": 2868, "at_rpm": 3000},
    ],
    "sample_gain": 0.53,
    "sample_load_db": 8.0,
    "sample_model": 1.33,
    "start": {"file": "truck_start.wav", "gain": 0.74, "fade_s": 0.5},
}

KLONKS = {
    "dozer": [
        "dozer_klonk_1.wav",
        "dozer_klonk_2.wav",
        "dozer_klonk_3.wav",
        "dozer_klonk_7.wav",
        "dozer_klonk_5.wav",
        "dozer_klonk_6.wav",
        "dozer_klonk_4.wav",
    ],
    "excavator": [
        "excavator_klonk_3.wav",
        "excavator_klonk_8.wav",
        "excavator_klonk_7.wav",
        "excavator_klonk_1.wav",
        "excavator_klonk_6.wav",
        "excavator_klonk_2.wav",
        "excavator_klonk_4.wav",
        "excavator_klonk_on_hard.wav",
        "excavator_klonk_5.wav",
    ],
}

HORNS = {
    "horn_1": {"file": "horn_1.wav", "release_s": 5.23},
    "horn_2": {"file": "horn_2.wav", "release_s": 3.71},
}

TYRES = {
    "ground_gravel": "tyres_gravel.wav",
    "ground_gravel_gain": 0.6,
    "ground_speed": 3.0,
}


def engine_voice(kind, gain_scale=1.0):
    figures = ENGINES[kind]
    gain = figures["gain"]
    assert isinstance(gain, float)
    return {
        "name": "engine_voice",
        "engine": "engine",
        **figures,
        "gain": round(gain * gain_scale, 4),
    }


def pump_voice(whine=False):
    return {
        "pump": "pump",
        "whine": whine,
        "relief": {"file": "relief_valve_hiss.wav", "gain": 1.0, "pitch": 1.0},
    }


def horn(take="horn_2", pitch=0.95):
    # No control: the game's own Horn binding sounds it from the seat.
    return {**HORNS[take], "pitch": pitch}


def crawler(kind, bangs, gain_scale=1.0, horn_pitch=0.95):
    """A tracked machine: engine, pump relief, belts, the tool's klonk on bangs and the horn."""
    beds = {
        "dozer": [
            {"file": "track_bed_1.wav", "speed": 0.5},
            {"file": "track_bed_2.wav", "speed": 1.0},
            {"file": "track_bed_3.wav", "speed": 1.6},
            {"file": "track_bed_4.wav", "speed": 2.4},
        ],
        "excavator": [{"file": "excavator_track_bed_1.wav", "speed": 1.5}],
    }[kind]
    return {
        "engine_voice": [engine_voice(kind, gain_scale)],
        "pump_voice": [pump_voice()],
        "track_voice": [
            {
                "speeds": {"left": "drive.left_speed", "right": "drive.right_speed"},
                "hits": TRACK_HITS[kind],
                "beds": beds,
                "hit_gain": 1.0,
                "bed_gain": 2.0,
                "bed_stretch": 1.25,
                "full_speed": 1.5,
                "pick_spread": 0.35,
                "pitch_spread": 0.075,
                "level_spread_db": 2.0,
                **GROUND_FILTERS,
            }
        ],
        "klonk": [
            {
                "name": "klonk",
                "files": KLONKS[kind],
                "gain": 1.5,
                "pitch": 0.2,
                "spread": 0.35,
                "bangs": bangs,
                "bang_from": 0.2,
                "bang_hard": 1.5,
            }
        ],
        "horn": [horn("horn_2", horn_pitch)],
    }


def wheeled(kind, horn_take="horn_1", horn_pitch=0.95, park="dump_truck_hiss.wav", air=True):
    """A wheeled machine: engine, pump relief, driveline, tyres on gravel and the horn."""
    drive = {
        "park_brake": park,
        "park_brake_gain": 0.3,
        **TYRES,
    }
    if air:
        drive = {
            "driveline_whine": 0.006,
            "driveline_hiss": 0.1,
            "driveline_hz": 1050,
            "driveline_speed": 8.0,
            "driveline_hiss_hz": 410,
            "brake_hiss": "dump_truck_hiss.wav",
            "brake_hiss_gain": 0.3,
            "brake_hiss_from": 2.0,
            "brake_hiss_pitch": 0.2,
            **drive,
        }
    return {
        "engine_voice": [engine_voice(kind)],
        "pump_voice": [pump_voice()],
        "drive_voice": [drive],
        "horn": [horn(horn_take, horn_pitch)],
    }


def bed(container):
    """A tipping bed's klonks, lowering loop, steel floor and pours: the game's hauler's."""
    return {
        "container": container,
        "bed_down": ["haul_truck_hard_klonk_2.wav", "haul_truck_hard_klonk_1.wav", "bed_klonk.wav"],
        "bed_up": ["haul_truck_soft_klonk.wav"],
        "bed_down_gain": 0.4,
        "bed_from": 0.1,
        "bed_up_gain": 0.56,
        "hydraulic_lower": "hydraulic_lower.wav",
        "hydraulic_gain": 0.04,
        "plate_gain": 0.471,
        "plate_cover_m": 0.08,
        "land_full_kg_s": 150,
        "bed_sounds": {
            "sand": "sand_bed",
            "gravel": "rockmix_bed",
            "moraine": "rockmix_bed",
            "rusty_ore": "rockmix_bed",
            "blue_ore_2": "rockmix_bed",
            "rusty_ore_2": "rockmix_bed",
            "quartz_gravel": "rockmix_bed",
        },
        "klonk_pitch": 0.2,
        "bang_from": 0.2,
        "bang_hard": 1.5,
    }


def jolt(bodies):
    """A truck's klonks off its own bodies jolting, knocking and landing: the game's hauler's."""
    return {
        "bodies": bodies,
        "jolt_klonks": [
            "hauler_klonk_1.wav",
            "hauler_klonk_3.wav",
            "hauler_klonk_4.wav",
            "hauler_klonk_5.wav",
            "hauler_klonk_2.wav",
        ],
        "jolt_gain": 1.5,
        "jolt_from": 0.236,
        "jolt_hard": 0.5,
        "crash_from": 1.2,
        "crash_hard": 2.0,
        "crash_gain": 0.8,
        "land_from": 0.4,
        "land_hard": 1.0,
        "land_rattle_s": 0.12,
    }


def ram_voice(ram):
    """An arm's hydraulic loops while its joint rises and lowers: the game's wheel loader's boom."""
    return {
        "ram": ram,
        "hydraulic_raise": "hydraulic_raise.wav",
        "hydraulic_lower": "hydraulic_lower.wav",
        "hydraulic_gain": 0.04,
    }


def wav_names(row):
    """Every WAV name in an item dict, each once, in the order found."""
    seen = []

    def walk(v):
        if isinstance(v, str):
            if v.endswith(".wav") and v not in seen:
                seen.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(row)
    return seen
