"""Reference cases and starting policies for the scheduling experiments."""
from typing import NamedTuple

H, B, N = 32, 12, 11


class Model(NamedTuple):
    name: str
    arrival: tuple  # good forward, good reverse, poor forward, poor reverse (%)
    success: tuple  # same order
    g: int          # good to poor (%)
    r: int          # poor to good (%)
    attempts: str   # Table II attempt ceiling
    payload: str    # Table II payload ceiling in bytes
    heal: str       # earlier draft nominal completion in percent


# Reference cases in Table II of the robust revision.
CASES = (
    Model("Balanced", (38,38,16,16), (96,96,40,40), 12,35,"6","4187.4","99.921"),
    Model("Sparse", (13,13,5,5), (96,96,40,40), 12,35,"6","3076.455541","71.848"),
    Model("Asymmetric", (65,8,28,3), (96,93,40,30), 12,35,"6","4263.9","99.843"),
    Model("Long outages", (37,37,8,8), (96,96,10,10), 10,10,"6","3650","72.925"),
    Model("Reverse bottleneck", (48,24,17,9), (98,71,45,14), 14,30,"6","4576","90.762"),
    Model("Chatty", (73,73,40,40), (96,96,40,40), 12,35,"3.909","4553.5","99.992"),
)


def send_sparse(h, b, x, z, carrier):
    """Wait for the first ACK via ordinary traffic. Use progress-dependent slack."""
    remaining = N - x
    slack = h - remaining
    if x == 0:
        return carrier and slack >= 9  # only slots 1 through 13
    if carrier:
        return True
    threshold = 3 * remaining + 1 if z == 0 else 2
    return b > 0 and slack <= threshold


def send_reverse(h, b, x, z, carrier):
    """Give the last confirmation its own thresholds. Filter poor reverse links."""
    slack = h - (N - x)
    if x == 0 and slack < 10:
        return False
    phase = 0 if x < 5 else (1 if x < 10 else 2)
    if carrier:
        return not (z == 1 and phase == 1 and slack > 4)
    threshold = ((14, 15, 3), (0, -1, 1))[z][phase]
    return b > 0 and slack <= threshold


