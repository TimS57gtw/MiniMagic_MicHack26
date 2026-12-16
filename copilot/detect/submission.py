"""The detector of the official table: the tip alarm, and track T's network for the reconstruction after the scan.

    conda run -n microhack python -m copilot.official.scoring copilot.detect.submission:SubmissionDetector val 0.8742963088588617

The alarm is `TipEventDetector` unchanged. `finalize` splits the scan at the alarm line and asks the network for the tip of each
block after it (`copilot.learned.tip_map.block_estimate`); the radius and the eroded surface follow from that. Needs torch (CPU).
"""
from copilot.detect.tip_event import TipEventDetector


def _network(trace, retrace, split: int, pixel_size_nm: float) -> dict:
    from copilot.detect.segment_tip import reconstruct
    from copilot.learned.tip_map import block_estimate
    return reconstruct(trace, retrace, split, pixel_size_nm, block_estimate)


class SubmissionDetector(TipEventDetector):
    """`TipEventDetector` with the default model and level, reconstruction by the network."""

    def __init__(self, scan_info: dict) -> None:
        super().__init__(scan_info, reconstruct=_network)
