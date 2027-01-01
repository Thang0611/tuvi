"""FR-58. The VietQR text and its picture, read back by a decoder that shares no code with them.

The tables below are copied from ISO/IEC 18004, not computed the way the encoder computes them.
"""

import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

import pytest

from src.application.vietqr import matrix, payload

# What vietqr.app, the picture service of the gateway, drew on 01/01/2027 for a made-up transfer:
# account 0000000001 at the bank 970436, 27000 dong, TVA2345ABCD.
DRAWN = (Path(__file__).parent / "qr/vietqr-app.txt").read_text(encoding="ascii").split()

# --- A decoder

# Annex C, table C.1: what stands for the level and the mask, in this order.
FORMATS = {
    bits: (level, mask)
    for level, row in {
        "L": "77c4 72f3 7daa 789d 662f 6318 6c41 6976",
        "M": "5412 5125 5e7c 5b4b 45f9 40ce 4f97 4aa0",
        "Q": "355f 3068 3f31 3a06 24b4 2183 2eda 2bed",
        "H": "1689 13be 1ce7 19d0 0762 0255 0d0c 083b",
    }.items()
    for mask, bits in enumerate(int(word, 16) for word in row.split())
}
# Annex D, table D.1.
VERSIONS = {0x07C94: 7, 0x085BC: 8, 0x09A99: 9, 0x0A4D3: 10}
# Table 9: error correction codewords of a block, then how many blocks hold how much data.
BLOCKS = {
    "1M": (10, [16]),
    "2M": (16, [28]),
    "3M": (26, [44]),
    "4M": (18, [32] * 2),
    "5M": (24, [43] * 2),
    "6M": (16, [27] * 4),
    "7M": (18, [31] * 4),
    "8M": (22, [38] * 2 + [39] * 2),
    "9M": (22, [36] * 3 + [37] * 2),
    "10M": (26, [43] * 4 + [44]),
    "4L": (20, [80]),
}
# Annex E, table E.1.
CENTRES = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34],
    7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46], 10: [6, 28, 50],
}  # fmt: skip
# Table 10, where i is the row and j the column.
MASKS: tuple[Callable[[int, int], bool], ...] = (
    lambda i, j: (i + j) % 2 == 0,
    lambda i, j: i % 2 == 0,
    lambda i, j: j % 3 == 0,
    lambda i, j: (i + j) % 3 == 0,
    lambda i, j: (i // 2 + j // 3) % 2 == 0,
    lambda i, j: (i * j) % 2 + (i * j) % 3 == 0,
    lambda i, j: ((i * j) % 2 + (i * j) % 3) % 2 == 0,
    lambda i, j: ((i * j) % 3 + (i + j) % 2) % 2 == 0,
)
LETTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"


def times(a: int, b: int) -> int:
    """In the field of 256 elements, one bit of b after the other."""
    product = 0
    while b:
        if b & 1:
            product ^= a
        a, b = a << 1, b >> 1
        if a & 256:
            a ^= 0b100011101
    return product


def syndromes(block: list[int], count: int) -> list[int]:
    """All zero when nothing in the block is wrong."""
    found, root = [], 1
    for _ in range(count):
        value = 0
        for word in block:
            value = times(value, root) ^ word
        found.append(value)
        root = times(root, 2)
    return found


def number(rows: Sequence[str], places: list[tuple[int, int]]) -> int:
    return int("".join(rows[i][j] for i, j in places), 2)


class Code(NamedTuple):
    text: str
    # Version and level, like 7M.
    kind: str
    mask: int
    # Where no data is, and of those the places that name the level and the mask.
    fixed: set[tuple[int, int]]
    named: tuple[list[tuple[int, int]], list[tuple[int, int]]]


def read(rows: Sequence[str]) -> Code:
    """Checks every module on the way, not only those a camera needs."""
    size = len(rows)
    assert all(re.fullmatch("[01]{%d}" % size, row) for row in rows)
    version, rest = divmod(size - 17, 4)
    assert rest == 0
    last = size - 1
    fixed: set[tuple[int, int]] = set()

    def expect(top: int, left: int, picture: list[str]) -> None:
        for i, line in enumerate(picture, top):
            for j, colour in enumerate(line, left):
                if 0 <= i < size and 0 <= j < size:
                    assert rows[i][j] == colour, (i, j)
                    fixed.add((i, j))

    eye = ["0" * 9, "011111110", "010000010", *["010111010"] * 3, "010000010", "011111110", "0" * 9]
    for top, left in ((-1, -1), (-1, last - 7), (last - 7, -1)):
        expect(top, left, eye)
    small = ["11111", "10001", "10101", "10001", "11111"]
    for i in CENTRES[version]:
        for j in CENTRES[version]:
            if (i, j) not in {(6, 6), (6, last - 6), (last - 6, 6)}:
                expect(i - 2, j - 2, small)
    for k in range(8, size - 8):
        expect(6, k, [str(1 - k % 2)])
        expect(k, 6, [str(1 - k % 2)])
    # The one that is always dark.
    expect(last - 7, 8, ["1"])

    # Figure 25: the most significant bit first, round the upper left eye and then along the others.
    first = [(8, j) for j in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)]
    second = [(last - k, 8) for k in range(7)] + [(8, last - k) for k in range(7, -1, -1)]
    assert number(rows, first) == number(rows, second)
    level, mask = FORMATS[number(rows, first)]
    fixed.update(first, second)
    if version >= 7:
        # Figure 26.
        lower = [(last - 8 - k % 3, 5 - k // 3) for k in range(18)]
        upper = [(j, i) for i, j in lower]
        assert number(rows, lower) == number(rows, upper)
        assert VERSIONS[number(rows, lower)] == version
        fixed.update(lower, upper)

    # Two columns at a time from the right, up and down in turn, past the upright timing pattern.
    bits, column, upwards = "", last, True
    while column > 0:
        if column == 6:
            column -= 1
        for k in range(size):
            i = last - k if upwards else k
            for j in (column, column - 1):
                if (i, j) not in fixed:
                    bits += str(int(rows[i][j]) ^ MASKS[mask](i, j))
        column, upwards = column - 2, not upwards
    words = [int(bits[k : k + 8], 2) for k in range(0, len(bits) // 8 * 8, 8)]
    # What is left over is light.
    assert set(bits[len(words) * 8 :]) <= {"0"}

    extra, sizes = BLOCKS[f"{version}{level}"]
    assert len(words) == sum(sizes) + extra * len(sizes)
    stream = iter(words)
    blocks: list[list[int]] = [[] for _ in sizes]
    for k in range(max(sizes)):
        for block, held in zip(blocks, sizes, strict=True):
            if k < held:
                block.append(next(stream))
    ends: list[list[int]] = [[] for _ in sizes]
    for _ in range(extra):
        for end in ends:
            end.append(next(stream))
    for block, end in zip(blocks, ends, strict=True):
        assert syndromes(block + end, extra) == [0] * extra
    data = "".join(f"{word:08b}" for block in blocks for word in block)
    return Code(said(data, version), f"{version}{level}", mask, fixed, (first, second))


def said(data: str, version: int) -> str:
    text, at = "", 0

    def take(count: int) -> int:
        nonlocal at
        at += count
        return int(data[at - count : at].ljust(count, "0") or "0", 2)

    while mode := take(4):
        if mode == 0b0100:
            text += bytes(take(8) for _ in range(take(8 if version < 10 else 16))).decode("ascii")
        elif mode == 0b0010:
            left = take(9 if version < 10 else 11)
            while left > 1:
                pair, left = take(11), left - 2
                text += LETTERS[pair // 45] + LETTERS[pair % 45]
            if left:
                text += LETTERS[take(6)]
        else:
            assert mode == 0b0001
            left = take(10 if version < 10 else 12)
            while left:
                some = min(left, 3)
                text += str(take((0, 4, 7, 10)[some])).zfill(some)
                left -= some
    # Filled up as the standard says.
    while at % 8:
        assert take(1) == 0
    while at < len(data):
        assert take(8) == 0b11101100
        if at < len(data):
            assert take(8) == 0b00010001
    return text


# --- The text


def test_the_service_of_the_gateway_says_the_same() -> None:
    assert read(DRAWN).text == payload("970436", "0000000001", 27000, "TVA2345ABCD")


def parts(text: str) -> dict[str, str]:
    found = {}
    while text:
        name, size = text[:2], int(text[2:4])
        found[name], text = text[4 : 4 + size], text[4 + size :]
        assert len(found[name]) == size
    return found


def test_every_part_has_its_place_and_its_length() -> None:
    text = payload("970400", "QA0123456789ABCDEFG", 9_999_999_999_999, "tra tien 25 ky tu, du het")
    found = parts(text)
    assert [*found] == ["00", "01", "38", "53", "54", "58", "62", "63"]
    assert (found["00"], found["01"], found["53"], found["58"]) == ("01", "12", "704", "VN")
    bank = parts(found["38"])
    assert (bank["00"], bank["02"]) == ("A000000727", "QRIBFTTA")
    assert parts(bank["01"]) == {"00": "970400", "01": "QA0123456789ABCDEFG"}
    assert found["54"] == "9999999999999"
    assert parts(found["62"]) == {"08": "tra tien 25 ky tu, du het"}
    # The longest there is still fits a picture.
    assert read(matrix(text)).text == text


@pytest.mark.parametrize(
    ("bank", "account", "amount", "content"),
    [
        ("97040", "0000000001", 27000, "TVA2345ABCD"),
        ("97040x", "0000000001", 27000, "TVA2345ABCD"),
        ("٩٧٠٤٠٠", "0000000001", 27000, "TVA2345ABCD"),
        ("970400", "00001", 27000, "TVA2345ABCD"),
        ("970400", "0" * 20, 27000, "TVA2345ABCD"),
        ("970400", "0000-000001", 27000, "TVA2345ABCD"),
        ("970400", "0000000001\n", 27000, "TVA2345ABCD"),
        ("970400", "0000000001", 0, "TVA2345ABCD"),
        ("970400", "0000000001", -1, "TVA2345ABCD"),
        ("970400", "0000000001", 10**13, "TVA2345ABCD"),
        ("970400", "0000000001", 27000, ""),
        ("970400", "0000000001", 27000, "x" * 26),
        ("970400", "0000000001", 27000, "Trả tiền"),
        ("970400", "0000000001", 27000, "TVA2345ABCD\n"),
    ],
)
def test_what_a_bank_could_not_read_is_refused(
    bank: str, account: str, amount: int, content: str
) -> None:
    with pytest.raises(ValueError):
        payload(bank, account, amount, content)


# --- The picture

# Table 7: the most bytes each version holds at level M.
ROOM = {1: 14, 2: 26, 3: 42, 4: 62, 5: 84, 6: 106, 7: 122, 8: 152, 9: 180, 10: 213}


@pytest.mark.parametrize("version", ROOM)
def test_every_size_reads_back_in_the_smallest_picture(version: int) -> None:
    least = ROOM.get(version - 1, 0) + 1
    for size in {least, least + 1, ROOM[version] - 1, ROOM[version]}:
        text = "".join(chr(33 + (size + 7 * k) % 94) for k in range(size))
        code = read(matrix(text))
        assert (code.text, code.kind) == (text, f"{version}M")


def test_a_text_that_fits_no_picture_is_refused() -> None:
    for wrong in ("x" * 214, "Đ"):
        with pytest.raises(ValueError):
            matrix(wrong)


def lost(rows: Sequence[str]) -> int:
    """Table 11: the points a picture loses for what may confuse a camera."""
    size, points = len(rows), 0
    for lines in (rows, ["".join(column) for column in zip(*rows, strict=True)]):
        for line in lines:
            points += sum(len(run[0]) - 2 for run in re.finditer("0{5,}|1{5,}", line))
            # The margin round the picture is light too.
            wide = f"0000{line}0000"
            for k in range(len(wide) - 10):
                points += 40 * (wide[k : k + 11] in ("00001011101", "10111010000"))
    for i in range(size - 1):
        for j in range(size - 1):
            points += 3 * (
                len({rows[i][j], rows[i][j + 1], rows[i + 1][j], rows[i + 1][j + 1]}) == 1
            )
    dark = sum(line.count("1") for line in rows) * 100 / size**2
    return points + 10 * int(abs(dark - 50) / 5)


def other(rows: Sequence[str], code: Code, mask: int) -> list[str]:
    """The same picture under another mask."""
    size = len(rows)
    new = [
        [
            int(rows[i][j])
            ^ ((i, j) not in code.fixed and MASKS[code.mask](i, j) != MASKS[mask](i, j))
            for j in range(size)
        ]
        for i in range(size)
    ]
    (bits,) = [bits for bits, name in FORMATS.items() if name == ("M", mask)]
    for places in code.named:
        for (i, j), bit in zip(places, f"{bits:015b}", strict=True):
            new[i][j] = int(bit)
    return ["".join(map(str, line)) for line in new]


def test_the_mask_is_the_one_that_loses_the_fewest_points() -> None:
    chosen = set()
    for k in range(24):
        text = payload("970400", "0000000001", 9000 + 1000 * k, f"TVA2345ABC{k % 8 + 2}")
        # Half of them cut short, for smaller pictures.
        rows = matrix(text[: 5 * k] if k % 2 else text)
        code = read(rows)
        others = {mask: other(rows, code, mask) for mask in range(8)}
        assert others[code.mask] == [*rows]
        points = {mask: lost(drawn) for mask, drawn in others.items()}
        assert points[code.mask] == min(points.values()), points
        chosen.add(code.mask)
    # Otherwise this said nothing.
    assert len(chosen) > 2


def test_a_picture_is_drawn_once() -> None:
    assert matrix("TVA2345ABCD") is matrix("TVA2345ABCD")
