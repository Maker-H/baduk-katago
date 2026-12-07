from sgfmill.common import opponent_of

from life import play
from shapes import SHAPES
from tactics import group, neighbours, read_capture


def build_frames(board, moves):
    frames = []
    colour, ko = "b", None
    for move in [None, *moves]:
        if frames:
            position = play(board, move, colour, ko)
            if position is None:
                raise ValueError("재현할 수 없는 수순입니다.")
            previous = len(board.list_occupied_points())
            board, ko = position
            removed = (
                previous + int(move is not None) - len(board.list_occupied_points())
            )
            name = "흑" if colour == "b" else "백"
            caption = (
                f"{len(frames)}수 {name} {'착수' if move is not None else '손빼기'}"
            )
            if removed:
                caption += f", {removed}점 따냄"
            colour = opponent_of(colour)
        else:
            caption = "착수 전"
        frames.append(
            {"caption": caption, "last": move, "stones": board.list_occupied_points()}
        )
    return frames


def refutation(board, target, line, point, topic):
    after, ko = play(board, point, "b")
    moves = [point]
    if topic in SHAPES:
        vital = line[0]
        if play(after, vital, "w", ko):
            moves.append(vital)
            return (
                moves,
                "흑이 급소를 비워 두어 백이 먼저 차지했습니다.",
            )
        return (
            moves,
            f"이 첫 수로는 문제의 목표를 이루지 못합니다. {SHAPES[topic].reason}",
        )
    turn = "w"
    while len(moves) < len(line) or len(moves) == 1:
        stones, liberties = group(after, target)
        if turn == "b" and len(liberties) > 2:
            break
        candidates = set(liberties)
        if turn == "w":
            for stone in stones:
                for adjacent in neighbours(after, stone):
                    if after.get(*adjacent) == "b":
                        _, black_liberties = group(after, adjacent)
                        if len(black_liberties) == 1:
                            candidates.update(black_liberties)
        choices = []
        for reply in sorted(candidates):
            position = play(after, reply, turn, ko)
            if not position:
                continue
            trial, next_ko = position
            if trial.get(*target) is None:
                continue
            count = len(group(trial, target)[1])
            if (
                turn == "w"
                and read_capture(
                    trial, target, max(0, len(line) - len(moves) - 1), ko=next_ko
                )
                is not None
            ):
                continue
            choices.append((count, reply, trial, next_ko))
        if not choices:
            break
        _, reply, after, ko = (max if turn == "w" else min)(
            choices, key=lambda choice: choice[0]
        )
        moves.append(reply)
        turn = opponent_of(turn)
    count = len(group(after, target)[1])
    return moves, (
        f"백 무리의 활로가 {count}개로 늘어 축을 벗어났습니다."
        if count > 2
        else f"백 무리에 활로가 {count}개 남아 정해진 수 안에 잡히지 않았습니다."
    )
