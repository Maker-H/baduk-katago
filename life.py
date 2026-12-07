"""두 눈을 가진 외벽 안의 독립된 국소 사활을 읽는다."""

import random
from dataclasses import dataclass

from sgfmill.boards import Board
from sgfmill.common import opponent_of

from tactics import Point, Puzzle, group, neighbours

LIFE = ("사활 살리기", "사활 잡기")


@dataclass(frozen=True)
class Reading:
    outcome: str
    moves: tuple = ()


def play(board: Board, move, colour: str, ko=None):
    if move is None:
        return board, None
    if move == ko or board.get(*move):
        return None
    after = board.copy()
    next_ko = after.play(*move, colour)
    return (after, next_ko) if after.get(*move) else None


def read_life(
    board: Board,
    target: Point,
    inside: set,
    turn: str,
    ko=None,
    remaining=9,
    passed=False,
) -> Reading:
    defender = board.get(*target)
    if defender is None:
        return Reading("잡힘")
    stones, liberties = group(board, target)
    eyes = [p for p in liberties if all(q in stones for q in neighbours(board, p))]
    if len(eyes) >= 2:
        return Reading("두 눈")
    if remaining == 0:
        return Reading("미확정")
    desired = "두 눈" if turn == defender else "잡힘"
    replies = []
    for move in [*sorted(inside), None]:
        position = play(board, move, turn, ko)
        if position is None:
            continue
        after, next_ko = position
        if passed and move is None:
            response = Reading("미확정")
        else:
            response = read_life(
                after,
                target,
                inside,
                opponent_of(turn),
                next_ko,
                remaining - 1,
                move is None,
            )
        replies.append(Reading(response.outcome, (move, *response.moves)))
    wins = [reply for reply in replies if reply.outcome == desired]
    if wins:
        return min(wins, key=lambda reply: len(reply.moves))
    if any(reply.outcome == "미확정" for reply in replies):
        return Reading("미확정")
    return max(replies, key=lambda reply: len(reply.moves))


def generate_life(rank: int, topic: str, depth: int) -> Puzzle:
    if depth != 1:
        raise ValueError("이 사활 기본형은 첫 수에 급소를 찾는 1수 문제입니다.")
    board = Board({10: 11, 5: 13, 1: 15}[rank])
    r, c = (random.randrange(1, board.side - 8) for _ in range(2))
    centre = (r + 4, c + 4)
    directions = random.sample([(1, 0), (-1, 0), (0, 1), (0, -1)], 2)
    inside = {centre, *[(centre[0] + i, centre[1] + j) for i, j in directions]}
    block = {(r + i, c + j) for i in range(2, 7) for j in range(2, 7)}
    wall = (
        {(r + i, c + j) for i in range(9) for j in range(9)}
        - block
        - {(r + 1, c + 1), (r + 7, c + 7)}
    )
    defending = block - inside
    target = random.choice(sorted(defending))
    black, white = (defending, wall) if topic == LIFE[0] else (wall, defending)
    if not board.apply_setup(black, white, []):
        raise ValueError("사활 배치가 성립하지 않습니다.")
    goal = "두 눈" if topic == LIFE[0] else "잡힘"
    lines = []
    for first in [*sorted(inside), None]:
        after, ko = play(board, first, "b")
        reading = read_life(after, target, inside, "w", ko, passed=first is None)
        if reading.outcome == "미확정":
            raise ValueError("생사를 확정할 수 없는 배치입니다.")
        if reading.outcome == goal:
            lines.append([first, *reading.moves])
    if len(lines) != 1 or lines[0][0] is None:
        raise ValueError("첫 수의 정답이 유일하지 않습니다.")
    return Puzzle(board, target, lines[0], topic, rank, depth)


def recognise_life(
    board: Board, target: Point, stones: set, inside: set, turn: str, ko
):
    """바깥쪽 두 눈이 보장된 세 칸 눈 모양만 기보에서 판정한다."""
    if len(inside) != 3:
        return None
    for point in inside:
        if any(q not in stones and q not in inside for q in neighbours(board, point)):
            return None
    boundary = {q for p in stones for q in neighbours(board, p)} - stones - inside
    if not boundary:
        return None
    wall, freedoms = group(board, next(iter(boundary)))
    if (
        not boundary <= wall
        or sum(all(q in wall for q in neighbours(board, p)) for p in freedoms) < 2
    ):
        return None
    topic = LIFE[0] if board.get(*target) == turn else LIFE[1]
    goal = "두 눈" if topic == LIFE[0] else "잡힘"
    answers = []
    for first in [*inside, None]:
        position = play(board, first, turn, ko)
        if not position:
            continue
        after, next_ko = position
        result = read_life(
            after, target, inside, opponent_of(turn), next_ko, passed=first is None
        )
        if result.outcome == "미확정":
            return None
        if result.outcome == goal:
            answers.append(first)
    return (topic, answers[0]) if len(answers) == 1 and answers[0] is not None else None
