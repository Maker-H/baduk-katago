import random
from dataclasses import dataclass

from sgfmill.boards import Board
from sgfmill.common import opponent_of

Point = tuple[int, int]
COLUMNS = "ABCDEFGHJKLMNOPQRST"


def label(point: Point) -> str:
    row, col = point
    return f"{COLUMNS[col]}{row + 1}"


def neighbours(board: Board, point: Point):
    row, col = point
    for r, c in ((row + 1, col), (row - 1, col), (row, col + 1), (row, col - 1)):
        if 0 <= r < board.side and 0 <= c < board.side:
            yield r, c


def group(board: Board, target: Point) -> tuple[set, set]:
    colour = board.get(*target)
    stones, liberties = {target}, set()
    pending = [target]
    while pending:
        for point in neighbours(board, pending.pop()):
            neighbour = board.get(*point)
            if neighbour is None:
                liberties.add(point)
            elif neighbour == colour and point not in stones:
                stones.add(point)
                pending.append(point)
    return stones, liberties


def read_capture(board: Board, target: Point, remaining: int, attacking=True, ko=None):
    """연속 단수에 한해 공격은 최단, 수비는 최장 수순을 고른다."""
    defender = board.get(*target)
    if defender is None:
        return []
    if remaining == 0:
        return None
    stones, liberties = group(board, target)
    if len(liberties) > (2 if attacking else 1):
        return None
    attacker = opponent_of(defender)
    moves = set(liberties)
    if not attacking:
        checked = set()
        for stone in stones:
            for point in neighbours(board, stone):
                if board.get(*point) == attacker and point not in checked:
                    adjacent, escape = group(board, point)
                    checked.update(adjacent)
                    if len(escape) == 1:
                        moves.update(escape)
        # 손을 빼면 다음 단수에 잡힌다.
        lines = [[None, next(iter(liberties))]] if remaining >= 2 else []
    else:
        lines = []
    for move in sorted(moves):
        if move == ko:
            continue
        after = board.copy()
        next_ko = after.play(*move, attacker if attacking else defender)
        if after.get(*move) is None:
            continue
        continuation = read_capture(
            after, target, remaining - 1, not attacking, next_ko
        )
        if continuation is None:
            if not attacking:
                return None
        else:
            lines.append([move, *continuation])
    if not lines:
        return None
    return (min if attacking else max)(
        lines, key=lambda line: (len(line), None not in line)
    )


@dataclass
class Puzzle:
    board: Board
    target: Point
    line: list
    topic: str
    rank: int
    depth: int


def generate(rank: int, topic: str, depth: int) -> Puzzle:
    # 짝수 번째는 수비 차례이므로 그 응수 뒤 첫 공격수에서 포획한다.
    finish = depth if depth % 2 else depth + 1
    if topic == "단수" and depth != 1:
        raise ValueError("단수로 바로 잡기는 1수를 선택해 주세요.")
    if topic == "축" and depth < 2:
        raise ValueError("축은 2수 이상을 선택해 주세요.")
    steps = finish // 2
    side = max(9, (steps + 1) // 2 + 6, {1: 15, 5: 13, 10: 9}[rank])
    for _ in range(180):
        row = random.randint(2, side - 3 - (steps + 1) // 2)
        col = random.randint(2, side - 3 - steps // 2)
        target = row, col
        black = {(row - 1, col), (row, col - 1), (row + 1, col - 1)}
        end = row + (steps + 1) // 2, col + steps // 2
        dr, dc = random.choice([(1, 0), (0, 1)])
        black.add((end[0] + dr, end[1] + dc))
        white = {target}
        board = Board(side)
        for point in random.sample(board.board_points, {1: 14, 5: 6, 10: 1}[rank]):
            if (
                point not in black | white
                and max(abs(point[0] - row), abs(point[1] - col)) > 2
            ):
                random.choice((black, white)).add(point)
        flip_r, flip_c, swap = random.choices([False, True], k=3)

        def orient(point, flip_r=flip_r, flip_c=flip_c, swap=swap):
            r, c = point
            r = side - 1 - r if flip_r else r
            c = side - 1 - c if flip_c else c
            return (c, r) if swap else (r, c)

        if not board.apply_setup(
            [orient(p) for p in black], [orient(p) for p in white], []
        ):
            continue
        target = orient(target)
        line = read_capture(board, target, finish)
        if line and len(line) == finish and None not in line:
            return Puzzle(board, target, line, topic, rank, depth)
    raise ValueError("이 조건의 검증된 배치를 찾지 못했어요. 다시 출제해 주세요.")
