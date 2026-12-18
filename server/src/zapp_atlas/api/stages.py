"""What the schema cannot say about when an exposure started and ended.

An exposure does not end before it started. That is a rule about two slots,
which LinkML has no way to state, so it is checked here once both are stored.
It is checked of the two ages and of the two stages separately: an exposure
may give either pair without the other.

Ages are compared in minutes. A month is counted as 30 days and a year as 365,
so an age in months can be set beside one in days.

Unlike the rest of ``api`` this names slots, since the rule is about these
four in particular.
"""

from fractions import Fraction

from sqlalchemy.orm import Session

from zapp_atlas.api.errors import SchemaRuleViolation
from zapp_atlas.schema.models import DevelopmentalTimeUnitEnum as Unit
from zapp_atlas.schema.sqla import DevelopmentalTime, ExposureEvent
from zapp_atlas.zfin import Zfin

MINUTES = {
    Unit.minute: 1,
    Unit.hour: 60,
    Unit.day: 24 * 60,
    Unit.week: 7 * 24 * 60,
    Unit.month: 30 * 24 * 60,
    Unit.year: 365 * 24 * 60,
}


def minutes(age: DevelopmentalTime) -> Fraction:
    """An age in minutes, exactly as it was written: 0.1 days is 144 minutes."""
    return Fraction(repr(age.numeric_value)) * MINUTES[Unit(age.unit)]


def check_order(session: Session, exposure: ExposureEvent) -> None:
    _check_times(exposure)
    _check_stages(session.info["zfin"], exposure)


def _check_times(exposure: ExposureEvent) -> None:
    start, end = exposure.exposure_start_time, exposure.exposure_end_time
    if start is None or end is None:
        return
    if minutes(end) < minutes(start):
        raise SchemaRuleViolation(
            f"ExposureEvent: exposure_end_time ({end.numeric_value:g} {end.unit}) is before "
            f"exposure_start_time ({start.numeric_value:g} {start.unit}).",
            ("exposure_end_time",),
        )


def _check_stages(zfin: Zfin, exposure: ExposureEvent) -> None:
    if exposure.exposure_start_stage is None or exposure.exposure_end_stage is None:
        return
    start = zfin.stage(exposure.exposure_start_stage)
    end = zfin.stage(exposure.exposure_end_stage)
    if end.start_hours < start.start_hours:
        raise SchemaRuleViolation(
            f"ExposureEvent: exposure_end_stage ({end.name}) is before "
            f"exposure_start_stage ({start.name}).",
            ("exposure_end_stage",),
        )
