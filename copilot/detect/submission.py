"""The detector of the official table: the tip alarm, and track T's network for the reconstruction after the scan.

    conda run -n microhack python -m copilot.detect.submission                    # official val at the model's own level
    conda run -n microhack python -m copilot.official.scoring copilot.detect.submission:SubmissionDetector val   # organisers' convention

The alarm is `TipEventDetector` unchanged. `finalize` splits the scan at the alarm line and asks the network for the tip of each
block after it (`copilot.learned.tip_map.block_estimate`); the radius and the eroded surface follow from that. Needs torch (CPU).

Two things to know when reading the radius and the surface: the network looks at 128 lines, so its estimate for the first block after
the alarm also sees up to 127 lines from before it; and a false alarm on an undamaged scan gives the network's tip for the rest of
that scan, not the nominal 2 nm. Scans without an alarm keep the nominal tip.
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


if __name__ == "__main__":
    from copilot.detect.tip_event import TAU
    from copilot.official.scoring import score, summary

    # 5 workers: the network uses 4 threads in each
    print(summary(score("copilot.detect.submission:SubmissionDetector", "val", tau=TAU, workers=5)))
