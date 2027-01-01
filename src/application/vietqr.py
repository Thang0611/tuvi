"""FR-58. The VietQR text of one transfer, and its picture. Nothing here leaves the server.

The text follows the QR specification of NAPAS, which builds on EMVCo. The picture is a QR code of
ISO/IEC 18004 in byte mode at level M, versions 1 to 10: a transfer never needs more.
"""

import re
from binascii import crc_hqx
from collections.abc import Callable, Iterator
from functools import lru_cache
from itertools import pairwise

# --- The text


def payload(bin: str, account: str, amount: int, content: str) -> str:
    """What a banking app reads: to whom, how much and with which words."""
    if (
        not re.fullmatch("[0-9]{6}", bin)
        or not re.fullmatch("[0-9A-Z]{6,19}", account)
        or not 0 < amount < 10**13
        or not re.fullmatch("[ -~]{1,25}", content)
    ):
        raise ValueError("Invalid transfer")
    to = _part("00", bin) + _part("01", account)
    bank = _part("00", "A000000727") + _part("01", to) + _part("02", "QRIBFTTA")
    text = (
        _part("00", "01")
        # For one payment, not a sign that stays on the wall.
        + _part("01", "12")
        + _part("38", bank)
        # Dong.
        + _part("53", "704")
        + _part("54", str(amount))
        + _part("58", "VN")
        + _part("62", _part("08", content))
        + "6304"
    )
    return f"{text}{crc_hqx(text.encode('ascii'), 0xFFFF):04X}"


def _part(name: str, value: str) -> str:
    """Everything is ASCII, so a character is a byte."""
    return f"{name}{len(value):02}{value}"


# --- The picture

# For each version: error correction codewords in a block, and the number of blocks.
_BLOCKS = (
    (10, 1),
    (16, 1),
    (26, 1),
    (18, 2),
    (24, 2),
    (16, 4),
    (18, 4),
    (22, 4),
    (22, 5),
    (26, 5),
)
_WORDS = (26, 44, 70, 100, 134, 172, 196, 242, 292, 346)
# The middle of the small squares that keep a camera straight.
_CENTRES = (
    (),
    (6, 18),
    (6, 22),
    (6, 26),
    (6, 30),
    (6, 34),
    (6, 22, 38),
    (6, 24, 42),
    (6, 26, 46),
    (6, 28, 50),
)
_MASKS: tuple[Callable[[int, int], int], ...] = (
    lambda r, c: (r + c) % 2,
    lambda r, c: r % 2,
    lambda r, c: c % 3,
    lambda r, c: (r + c) % 3,
    lambda r, c: (r // 2 + c // 3) % 2,
    lambda r, c: r * c % 2 + r * c % 3,
    lambda r, c: (r * c % 2 + r * c % 3) % 2,
    lambda r, c: (r * c % 3 + (r + c) % 2) % 2,
)
# None where the data goes.
type _Grid = list[list[int | None]]


@lru_cache(maxsize=256)
def matrix(text: str) -> tuple[str, ...]:
    """The rows from the top, 1 for dark, without the light margin of four modules around them."""
    data = text.encode("ascii")
    for version, (extra, blocks) in enumerate(_BLOCKS, 1):
        room = _WORDS[version - 1] - extra * blocks
        # The mode takes half a byte, the length one byte or two, and half a byte ends the data.
        if len(data) + (2 if version < 10 else 3) <= room:
            break
    else:
        raise ValueError("Too long for a picture")
    words = _woven(_filled(data, version, room), extra, blocks)
    grid = _frame(version)
    free = list(_path(grid))
    # What is left over at the end of the path stays light.
    bits = "".join(f"{word:08b}" for word in words).ljust(len(free), "0")
    drawn = (_drawn(grid, free, bits, mask) for mask in range(8))
    return min(drawn, key=_lost)


def _filled(data: bytes, version: int, room: int) -> bytes:
    size = len(data).to_bytes(1 if version < 10 else 2)
    # Mode 0100 in front shifts everything by half a byte. The last half is the end mark 0000.
    words = bytes.fromhex(f"4{size.hex()}{data.hex()}0")
    return words + (b"\xec\x11" * room)[: room - len(words)]


def _woven(data: bytes, extra: int, blocks: int) -> list[int]:
    """Cut into blocks, the longer ones last, each with its correction, and sent in turns."""
    short, longer = divmod(len(data), blocks)
    parts, at = [], 0
    for index in range(blocks):
        size = short + (index >= blocks - longer)
        parts.append(data[at : at + size])
        at += size
    ends = [_correction(part, extra) for part in parts]
    words = [part[k] for k in range(short + 1) for part in parts if k < len(part)]
    return words + [end[k] for k in range(extra) for end in ends]


def _powers() -> tuple[list[int], list[int]]:
    power, log, value = [0] * 510, [0] * 256, 1
    for k in range(255):
        power[k] = power[k + 255] = value
        log[value] = k
        value = value << 1 ^ (0x11D if value & 128 else 0)
    return power, log


_POWER, _LOG = _powers()


def _times(a: int, b: int) -> int:
    return _POWER[_LOG[a] + _LOG[b]] if a and b else 0


def _correction(data: bytes, extra: int) -> list[int]:
    """Reed-Solomon: what remains of the data after division by the generator."""
    generator = [1]
    for k in range(extra):
        shifted = [*generator, 0]
        for place, value in enumerate(generator, 1):
            shifted[place] ^= _times(value, _POWER[k])
        generator = shifted
    rest = [0] * extra
    for word in data:
        factor = word ^ rest[0]
        rest = [
            value ^ _times(factor, step)
            for value, step in zip([*rest[1:], 0], generator[1:], strict=True)
        ]
    return rest


def _frame(version: int) -> _Grid:
    """All that is the same whatever the text says. The places of the mask are taken but empty."""
    size = 17 + 4 * version
    grid: _Grid = [[None] * size for _ in range(size)]
    for k in range(size):
        grid[6][k] = grid[k][6] = 1 - k % 2
    centres = _CENTRES[version - 1]
    for row in centres:
        for column in centres:
            if (row, column) not in {(6, 6), (6, size - 7), (size - 7, 6)}:
                _square(grid, row, column, 2)
    for row, column in ((3, 3), (3, size - 4), (size - 4, 3)):
        _square(grid, row, column, 4)
    for k in range(15):
        for row, column in _named(size, k):
            grid[row][column] = 0
    grid[size - 8][8] = 1
    if version >= 7:
        bits = version << 12 | _check(version, 12, 0x1F25)
        for k in range(18):
            near, far = k // 3, size - 11 + k % 3
            grid[near][far] = grid[far][near] = bits >> k & 1
    return grid


def _square(grid: _Grid, row: int, column: int, reach: int) -> None:
    """Rings round a dark middle, light ones second and fourth from the outside of a large one."""
    size = len(grid)
    light = {1} if reach == 2 else {2, 4}
    for r in range(max(row - reach, 0), min(row + reach + 1, size)):
        for c in range(max(column - reach, 0), min(column + reach + 1, size)):
            grid[r][c] = int(max(abs(r - row), abs(c - column)) not in light)


def _named(size: int, k: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """The two places of bit k of the word that names the level and the mask, 0 the last one."""
    if k < 8:
        return (k + (k > 5), 8), (8, size - 1 - k)
    return (8, 7 if k == 8 else 14 - k), (size - 15 + k, 8)


def _check(value: int, length: int, divisor: int) -> int:
    """The remainder of value, moved length bits up, divided without carrying."""
    rest = value
    for _ in range(length):
        rest = rest << 1 ^ (rest >> length - 1) * divisor
    return rest


def _path(grid: _Grid) -> Iterator[tuple[int, int]]:
    """Two columns at a time from the right, up and down in turn, past what is taken."""
    size = len(grid)
    for turn, right in enumerate((*range(size - 1, 6, -2), 5, 3, 1)):
        for k in range(size):
            row = k if turn % 2 else size - 1 - k
            for column in (right, right - 1):
                if grid[row][column] is None:
                    yield row, column


def _drawn(grid: _Grid, free: list[tuple[int, int]], bits: str, mask: int) -> tuple[str, ...]:
    new, hides = [*map(list, grid)], _MASKS[mask]
    for (row, column), bit in zip(free, bits, strict=True):
        new[row][column] = int(bit) ^ (not hides(row, column))
    # Level M is 00.
    name = (mask << 10 | _check(mask, 10, 0x537)) ^ 0x5412
    for k in range(15):
        for row, column in _named(len(grid), k):
            new[row][column] = name >> k & 1
    return tuple("".join(map(str, line)) for line in new)


def _lost(rows: tuple[str, ...]) -> int:
    """Points for what may confuse a camera, by the four rules of the standard. Fewest wins."""
    size, points = len(rows), 0
    for lines in (rows, ["".join(column) for column in zip(*rows, strict=True)]):
        for line in lines:
            # Five or more alike in a row.
            points += sum(len(run) - 2 for run in re.findall("0{5,}|1{5,}", line))
            # What looks like the eye of a picture. The margin is light as well.
            points += 40 * len(re.findall("(?=00001011101|10111010000)", f"0000{line}0000"))
    for upper, lower in pairwise(rows):
        pairs = zip(pairwise(upper), pairwise(lower), strict=True)
        points += 3 * sum(a == b == c == d for (a, b), (c, d) in pairs)
    dark = sum(line.count("1") for line in rows)
    return points + 10 * (abs(2 * dark - size**2) * 10 // size**2)
