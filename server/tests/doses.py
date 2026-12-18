"""A dose-response experiment, as a request sends it."""

ETHANOL = "CHEBI:16236"
SHIELD, DAY_5 = "ZFS:0000019", "ZFS:0000037"
EDEMA = {"phenotype_term_id": {"term_uri": "ZP:0105827"}, "prevalence": 0.4}

CONTROL = -1


def age(value: float, unit: str) -> dict[str, object]:
    return {"numeric_value": value, "unit": unit}


def dosed(concentration: float) -> dict[str, object]:
    """A group dosed twice in a row, observed before the first dose and at
    the end, and compared against the untreated group each time."""
    stressor = {
        "chemical_id": ETHANOL,
        "concentration": {"numeric_value": concentration, "unit": "mg/L"},
    }
    return {
        "exposures": [
            {
                "stressors": [stressor],
                "exposure_start_time": age(6, "hour"),
                "exposure_start_stage": SHIELD,
                "exposure_end_time": age(1, "day"),
            },
            {
                "stressors": [stressor],
                "exposure_start_time": age(24, "hour"),
                "exposure_end_time": age(5, "day"),
                "exposure_end_stage": DAY_5,
            },
        ],
        "observations": [
            {"time": age(4, "hour"), "controls": [CONTROL]},
            {"time": age(5, "day"), "stage": DAY_5, "phenotypes": [EDEMA], "controls": [CONTROL]},
        ],
    }


def untreated() -> dict[str, object]:
    """The control: no exposure, and an observation with nothing to report."""
    return {
        "id": CONTROL,
        "control_type": "negative_control",
        "exposures": [],
        "observations": [{"time": age(5, "day"), "stage": DAY_5}],
    }


def dose_response(doses: int) -> dict[str, object]:
    """An unnamed experiment of a group at each dose and, after them, the
    untreated group they all name."""
    return {"treatment_groups": [*(dosed(10.0 * (n + 1)) for n in range(doses)), untreated()]}
