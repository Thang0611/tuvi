"""Công cụ của kho tri thức. Chạy trên máy của chủ dự án, không nằm trong API hay worker.

    tools/knowledge.py build HO_SO.toml GOI.json     dựng gói từ sách và hồ sơ nguồn
    tools/knowledge.py check GOI.json                kiểm gói, in lý do nếu bị từ chối
    tools/knowledge.py audit GOI.json                câu không gặp ở lá số thử nào, thường do in lỗi
    tools/knowledge.py judge DE.json GOI.json RA.json      máy xét đề của bộ chấm độc lập
    tools/knowledge.py score RA.json DAP_AN.json...        chấm theo một hay nhiều người đọc

Mã thoát 0 khi đạt, 1 khi gói bị từ chối. Không ghi đè tệp đã có.
"""

import argparse
import json
import random
import re
import sys
import tomllib
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.domain.knowledge.build import build  # noqa: E402
from src.domain.knowledge.conditions import Context, Truth, evaluate  # noqa: E402
from src.domain.knowledge.evidence import Library  # noqa: E402
from src.domain.knowledge.facts import Facts  # noqa: E402
from src.domain.knowledge.pack import verify  # noqa: E402
from src.domain.tuvi_engine import Basis, cast  # noqa: E402

Cell = tuple[str, int]
Labels = dict[Cell, str]
LABELS = ("dung", "sai", "khong_ro", "khong_dieu_kien")


def _load(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _save(path: str, value: Any) -> None:
    with Path(path).open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=1)


def _facts(basis: Mapping[str, Any]) -> Facts:
    seat = Basis(
        basis["lunar_year"], basis["month"], basis["day"], basis["hour"], basis["sex"] == "male"
    )
    return Facts(cast(seat, seat.lunar_year, calendar_version="bo-cham"))


# --- Packs


def library_of(pack: Mapping[str, Any]) -> Library:
    source = pack["source"]
    return Library([source], [unit | {"source": source["id"]} for unit in pack["units"]])


def never_met(pack: Mapping[str, Any], charts: int, seed: int = 1) -> list[dict[str, Any]]:
    """Statements that no random chart matches or leaves open."""
    rnd, library = random.Random(seed), library_of(pack)
    places = sorted({here for unit in pack["units"] for here in unit["scope"]})
    met: set[str] = set()
    for _ in range(charts):
        facts = _facts(
            {
                "lunar_year": rnd.randint(1930, 2030),
                "month": rnd.randint(1, 12),
                "day": rnd.randint(1, 30),
                "hour": rnd.randint(0, 11),
                "sex": rnd.choice(["male", "female"]),
            }
        )
        for evidence in library.chart(facts, places).values():
            met |= {item.unit["id"] for item in (*evidence.matched, *evidence.unknown)}
    return [unit for unit in pack["units"] if unit["when"] and unit["id"] not in met]


# --- The independent benchmark


def _words(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"^[-•+]\s*", "", text.strip())).strip()


def locate(passage: Mapping[str, Any], units: Iterable[Mapping[str, Any]]) -> Any:
    """The statement a benchmark passage opens with. The passage was cut without this reader."""
    text = _words(passage["text"])
    head = {_words(part) for part in passage["path"][:1]}
    found = [
        unit
        for unit in units
        if (text.startswith(_words(unit["quote"])) or _words(unit["quote"]).startswith(text))
        and head <= {_words(part) for part in unit["path"]}
    ]
    here = [unit for unit in found if unit["pages"][0] <= passage["page"] <= unit["pages"][1]]
    return max(here or found, key=lambda unit: len(unit["quote"]), default=None) or _nearly(
        text, passage["page"], units
    )


def _nearly(text: str, page: int, units: Iterable[Mapping[str, Any]]) -> Any:
    """The same sentence when the sheet cut one word off, or kept the end of a heading."""
    for unit in units:
        quote = _words(unit["quote"])
        longer, shorter = max(quote, text, key=len), min(quote, text, key=len)
        rest = longer.removesuffix(shorter)
        extra = 1 if longer is quote else 4
        if rest != longer and 0 < len(rest.split()) <= extra and abs(unit["pages"][0] - page) <= 1:
            return unit
    return None


def pairs(task: Mapping[str, Any]) -> set[Cell]:
    """Chart and passage pairs of a sheet: all of them, or those its sections name."""
    whole = {
        "charts": [chart["id"] for chart in task["charts"]],
        "passages": [passage["n"] for passage in task["passages"]],
    }
    return {
        (name, n)
        for part in task.get("sections", [whole])
        for name in part["charts"]
        for n in part["passages"]
    }


def judge(tasks: Mapping[str, Any], pack: Mapping[str, Any]) -> dict[str, Any]:
    """The verdict of the engine on every pair of passage and chart."""
    result: dict[str, Any] = {}
    for here, task in tasks.items():
        cells: list[dict[str, Any]] = []
        missing: list[int] = []
        asked = pairs(task)
        charts = [(item["id"], _facts(item["basis"])) for item in task["charts"]]
        for passage in task["passages"]:
            unit = locate(passage, pack["units"])
            if unit is None:
                missing.append(passage["n"])
                continue
            for name, facts in charts:
                if (name, passage["n"]) not in asked:
                    continue
                cell = {"chart": name, "n": passage["n"], "unit": unit["id"]}
                if unit["when"] is None:
                    cells.append(cell | {"truth": Truth.UNKNOWN.value, "reasons": ["doan_van"]})
                    continue
                place = here if here in unit["scope"] else unit["scope"][0]
                doubts = frozenset(
                    star
                    for item in pack["source"]["differences"]
                    if facts.stem in item.get("stems", [facts.stem])
                    and facts.year in item.get("years", [facts.year])
                    for star in item["stars"]
                )
                found = evaluate(unit["when"], Context(facts, place, doubts, unit["borrow"]))
                reasons = sorted({reason.code for reason in found.reasons})
                cells.append(cell | {"truth": found.truth.value, "reasons": reasons})
        result[here] = {"missing": missing, "cells": cells}
    return result


def read_labels(doc: Mapping[str, Any], task: Mapping[str, Any]) -> Labels:
    """One label for every cell. What the reader does not list is "sai", as the sheet says."""
    numbers = {passage["n"] for passage in task["passages"]}
    names = [chart["id"] for chart in task["charts"]]
    free = set(doc["khong_co_dieu_kien"])
    if set(doc["la_so"]) != set(names) or not free <= numbers:
        raise ValueError("Đáp án thiếu lá số hoặc có số đoạn lạ")
    asked = pairs(task)
    labels: Labels = {}
    for name in names:
        row, mine = doc["la_so"][name], {n for chart, n in asked if chart == name}
        right, open_ = set(row.get("dung", ())), {int(n) for n in row.get("khong_ro", {})}
        if not right | open_ <= mine or right & open_:
            raise ValueError(f"Đáp án của {name} có số đoạn lạ hoặc hai nhãn")
        for n in sorted(mine):
            labels[name, n] = (
                "khong_dieu_kien"
                if n in free
                else "dung"
                if n in right
                else "khong_ro"
                if n in open_
                else "sai"
            )
    return labels


def agreement(first: Labels, second: Labels) -> dict[str, Any]:
    """How often two readers say the same, also corrected for chance (Cohen's kappa)."""
    if first.keys() != second.keys():
        raise ValueError("Hai người không chấm cùng một đề")
    total = len(first)
    same = sum(first[cell] == second[cell] for cell in first)
    one, two = Counter(first.values()), Counter(second.values())
    chance = sum(one[label] * two[label] for label in LABELS) / total**2
    kappa = 1.0 if chance == 1 else (same / total - chance) / (1 - chance)
    return {
        "cells": total,
        "same": same,
        "kappa": round(kappa, 4),
        "pairs": {
            f"{a}/{b}": count
            for (a, b), count in Counter((first[c], second[c]) for c in first).most_common()
        },
    }


def disputed(first: Labels, second: Labels) -> list[Cell]:
    return sorted(cell for cell in first if first[cell] != second[cell])


def score(judged: Mapping[Cell, str], truth: Labels) -> dict[str, Any]:
    if not judged.keys() <= truth.keys():
        raise ValueError("Có cặp máy xét mà đáp án không có")
    table = {label: {item.value: 0 for item in Truth} for label in LABELS}
    for cell, verdict in judged.items():
        table[truth[cell]][verdict] += 1
    return {
        "match": sum(row["match"] for row in table.values()),
        "match_sai": table["sai"]["match"],
        "dung": sum(table["dung"].values()),
        "dung_match": table["dung"]["match"],
        "dung_not_match": table["dung"]["not_match"],
        "table": table,
    }


def _report(result: Mapping[str, Any]) -> str:
    def share(part: int, whole: int) -> str:
        return f"{part}/{whole} = {100 * part / whole:.2f}%" if whole else "không có"

    return (
        f"máy MATCH mà đáp án sai {share(result['match_sai'], result['match'])}; "
        f"đáp án đúng mà máy NOT_MATCH {share(result['dung_not_match'], result['dung'])}; "
        f"đáp án đúng mà máy MATCH {share(result['dung_match'], result['dung'])}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name, files in (
        ("build", ["profile", "out"]),
        ("check", ["pack"]),
        ("audit", ["pack"]),
        ("judge", ["tasks", "pack", "out"]),
        ("score", ["tasks", "judged"]),
    ):
        command = commands.add_parser(name)
        for file in files:
            command.add_argument(file)
        if name == "score":
            command.add_argument("answers", nargs="+", help="CHUONG=tệp đáp án")
        if name == "audit":
            command.add_argument("--charts", type=int, default=1000)
    args = parser.parse_args(argv)
    if args.command == "build":
        profile = tomllib.loads(Path(args.profile).read_text(encoding="utf-8"))
        folder = Path(args.profile).resolve().parent
        book = next(
            place
            for place in (
                folder / profile["source"]["text"],
                folder.parent / profile["source"]["text"],
            )
            if place.exists()
        )
        pack = build(book.read_text(encoding="utf-8"), profile)
        if problems := verify(pack):
            print("Từ chối:", *problems[:20], sep="\n  ")
            return 1
        _save(args.out, pack)
        kinds = Counter(unit["kind"] for unit in pack["units"])
        print(f"{len(pack['units'])} câu: {dict(kinds)}. Dòng sách: {len(pack['lines'])}.")
    elif args.command == "check":
        if problems := verify(_load(args.pack)):
            print("Từ chối:", *problems[:20], sep="\n  ")
            return 1
        print("Gói đạt bộ kiểm.")
    elif args.command == "audit":
        for unit in never_met(_load(args.pack), args.charts):
            print(f"- trang {unit['pages'][0]}: {unit['quote'][:160]}")
    elif args.command == "judge":
        judged = judge(_load(args.tasks), _load(args.pack))
        _save(args.out, judged)
        for here, part in judged.items():
            print(here, "đoạn không tìm thấy trong gói:", part["missing"])
    else:
        tasks, judged = _load(args.tasks), _load(args.judged)
        totals: Counter[str] = Counter()
        for item in args.answers:
            here, _, file = item.partition("=")
            truth = read_labels(_load(file), tasks[here])
            cells = {(c["chart"], c["n"]): c["truth"] for c in judged[here]["cells"]}
            result = score(cells, truth)
            totals.update({key: value for key, value in result.items() if key != "table"})
            print(here, Path(file).name, "|", _report(result))
        print("Cộng |", _report(totals))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
