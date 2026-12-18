"""The reference data a save is checked against: term labels and ZFIN's records.

Both are read from the extdata bundle, and either may be missing from it.
"""

from pathlib import Path
from typing import TypedDict

from zapp_atlas.labels import Labels
from zapp_atlas.zfin import Zfin


class ReferenceData(TypedDict):
    labels: Labels
    zfin: Zfin


def open_reference_data(extdata_dir: Path) -> ReferenceData:
    return {"labels": Labels(extdata_dir / "labels.db"), "zfin": Zfin(extdata_dir / "zfin.db")}
