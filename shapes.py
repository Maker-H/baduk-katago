"""직접 구성한 국소 문제 원형과 회전, 반사, 기보 매칭."""

import random
from dataclasses import dataclass
from functools import lru_cache

from sgfmill.boards import Board

from tactics import Point, Puzzle


@dataclass(frozen=True)
class Shape:
    rows: tuple[str, ...]
    line: tuple[Point, ...]
    target: Point
    task: str
    reason: str
    corner: bool = False


SHAPES = {
    "포석 날일자 굳힘": Shape(
        ("......", "......", "...B..", "......", "......", "......"),
        ((4, 2),),
        (2, 3),
        "표시된 소목에서 날일자로 귀를 굳히세요.",
        "소목에서 반대쪽 변의 3선으로 날일자 걸음을 두어 귀를 감쌉니다.",
        True,
    ),
    "끝내기 일선 젖힘": Shape(
        (".....", "BBWWW", "BBWWW", ".....", "....."),
        ((0, 2), (0, 3), (0, 1)),
        (1, 1),
        "표시된 흑돌에서 백의 밑으로 일선 젖힘을 두세요.",
        "백이 일선에서 막으면 흑은 끊기는 자리를 잇습니다. 이 수순으로 경계가 정해집니다.",
        True,
    ),
    "환격": Shape(
        ("W..B", "WWWB", "BBB.", "...."),
        ((0, 1), (0, 2), (0, 1)),
        (1, 1),
        "흑 한 점을 먹여친 뒤 표시한 백 무리를 되잡으세요.",
        "백이 흑 한 점을 따내면 그 자리가 백 전체의 마지막 활로가 됩니다.",
        True,
    ),
    "양단수": Shape(
        (".....", ".B.B.", ".W.W.", ".B.B.", "....."),
        ((2, 2), (2, 0), (2, 4)),
        (2, 1),
        "표시한 백돌과 같은 줄의 다른 백돌을 동시에 단수치세요.",
        "두 백돌의 공통 활로를 메우면 백은 한쪽만 구할 수 있습니다.",
    ),
    "장문": Shape(
        (".....", "..BB.", ".BW.B", ".B...", "..B.."),
        ((3, 3), (3, 2), (2, 3)),
        (2, 2),
        "첫 수에 단수하지 않고 표시한 백돌의 두 탈출로를 막으세요.",
        "두 탈출로 사이에 그물을 씌웁니다. 백이 어느 쪽으로 뻗어도 반대쪽 활로를 메워 잡습니다.",
    ),
    "연결": Shape(
        (".....", ".....", ".B.B.", "..W..", "....."),
        ((2, 2),),
        (2, 1),
        "표시된 흑돌과 옆의 흑돌을 한 수에 한 덩어리로 이으세요.",
        "두 흑돌이 공유하는 빈점을 차지하면 백이 사이를 끊을 수 없습니다.",
    ),
    "끊기": Shape(
        (".....", "..B..", ".W.W.", ".....", "....."),
        ((2, 2),),
        (2, 1),
        "흑돌에서 한 칸 뻗어 표시된 백돌과 옆 백돌 사이를 끊으세요.",
        "백의 한 칸 뜀 사이를 차지해 두 백돌의 직접 연결을 막습니다.",
    ),
    "단수 피하기": Shape(
        (".....", "..W..", ".WB..", "..W..", "....."),
        ((2, 3),),
        (2, 2),
        "단수에 몰린 흑돌을 살려 활로를 늘리세요.",
        "마지막 활로로 뻗으면 새로운 활로가 세 개 생깁니다.",
    ),
    "두 눈 만들기": Shape(
        ("BBBBB", "B...B", "BBBBB", ".....", "....."),
        ((1, 2),),
        (0, 2),
        "표시된 흑 무리 안에 독립된 두 눈을 만드세요.",
        "일자 세 칸의 가운데에 두면 양쪽에 한 집씩 남습니다.",
    ),
    "눈 없애기": Shape(
        ("WWWWW", "W...W", "WWWWW", ".....", "....."),
        ((1, 2),),
        (0, 2),
        "백의 일자 세 칸 안에 두어 두 눈을 만드는 급소를 빼앗으세요.",
        "가운데를 선점하면 백은 이 눈 모양을 둘로 나눌 수 없습니다.",
    ),
    "패 만들기": Shape(
        (".....", "..BW.", ".BW.W", "..BW.", "...W."),
        ((2, 3),),
        (2, 2),
        "표시된 백 한 점을 잡아 백이 즉시 되딸 수 없는 패를 만드세요.",
        "흑도 한 점, 남은 활로도 하나이므로 백의 즉시 되따기는 패 규칙에 걸립니다.",
    ),
}
DEPTHS = {
    "축": (3, 5, 7, 10, 15, 20),
    "단수": (1,),
    **{name: (len(shape.line),) for name, shape in SHAPES.items()},
}


@dataclass(frozen=True)
class Variant:
    rows: tuple[str, ...]
    line: tuple[Point, ...]
    target: Point
    corner: Point | None


@lru_cache
def variants(topic: str) -> tuple[Variant, ...]:
    shape = SHAPES[topic]
    n = len(shape.rows)
    results = set()
    for symmetry in range(8):

        def turn(point, symmetry=symmetry):
            r, c = point
            if symmetry & 1:
                r = n - 1 - r
            if symmetry & 2:
                c = n - 1 - c
            return (c, r) if symmetry & 4 else (r, c)

        grid = [list("." * n) for _ in range(n)]
        for r, row in enumerate(shape.rows):
            for c, cell in enumerate(row):
                i, j = turn((r, c))
                grid[i][j] = cell
        results.add(
            Variant(
                tuple("".join(row) for row in grid),
                tuple(map(turn, shape.line)),
                turn(shape.target),
                turn((0, 0)) if shape.corner else None,
            )
        )
    return tuple(results)


def origins(side: int, v: Variant):
    limit = side - len(v.rows)
    if limit < 0:
        return
    if v.corner is not None:
        yield tuple(limit if n else 0 for n in v.corner)
        return
    for r in range(1, limit):
        for c in range(1, limit):
            yield r, c


def generate_shape(rank: int, topic: str, depth: int) -> Puzzle:
    if depth not in DEPTHS[topic]:
        raise ValueError(f"{topic} 기본 문제의 읽기 깊이는 {DEPTHS[topic][0]}수입니다.")
    board = Board({10: 9, 5: 13, 1: 15}[rank])
    v = random.choice(variants(topic))
    r, c = random.choice(list(origins(board.side, v)))
    colours = {"B": [], "W": []}
    for i, row in enumerate(v.rows):
        for j, cell in enumerate(row):
            if cell in colours:
                colours[cell].append((r + i, c + j))
    outside = [
        p
        for p in board.board_points
        if not (r - 1 <= p[0] <= r + len(v.rows) and c - 1 <= p[1] <= c + len(v.rows))
    ]
    for p in random.sample(outside, min(len(outside), {10: 0, 5: 4, 1: 10}[rank])):
        random.choice(list(colours.values())).append(p)
    board.apply_setup(colours["B"], colours["W"], [])
    return Puzzle(
        board,
        (r + v.target[0], c + v.target[1]),
        [(r + i, c + j) for i, j in v.line],
        topic,
        rank,
        depth,
    )


@lru_cache
def masks(side: int):
    patterns = []
    for topic in SHAPES:
        for v in variants(topic):
            starts = sum(1 << (r * 20 + c) for r, c in origins(side, v))
            cells = sorted(
                (
                    (value, r * 20 + c)
                    for r, row in enumerate(v.rows)
                    for c, value in enumerate(row)
                ),
                key=lambda pair: pair[0] == ".",
            )
            patterns.append((topic, starts, cells, v.line[0]))
    return patterns


def matching_moves(board: Board, colour: str, ko: Point | None):
    """비트 이동으로 모든 평행 이동 위치를 동시에 대조한다."""
    occupancy = {"B": 0, "W": 0}
    for stone, (r, c) in board.list_occupied_points():
        occupancy["B" if stone == colour else "W"] |= 1 << (r * 20 + c)
    occupancy["."] = ~(occupancy["B"] | occupancy["W"])
    found = set()
    for topic, starts, cells, (dr, dc) in masks(board.side):
        for cell, shift in cells:
            starts &= occupancy[cell] >> shift
            if not starts:
                break
        while starts:
            bit = starts & -starts
            r, c = divmod(bit.bit_length() - 1, 20)
            point = r + dr, c + dc
            if point != ko:
                found.add((topic, point))
            starts ^= bit
    return sorted(found)
