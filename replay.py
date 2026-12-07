from sgfmill.common import opponent_of

from life import play
from shapes import SHAPES
from tactics import group, label, neighbours, read_capture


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
            caption = f"{len(frames)}수 {name} {label(move) if move is not None else '손빼기'}"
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
                f"이 수를 두면 백이 {label(vital)}을 먼저 차지할 수 있습니다. {SHAPES[topic].task}",
            )
        return (
            moves,
            f"흑이 {label(line[0])}에 먼저 두어야 다음 원리가 성립합니다. {SHAPES[topic].reason}",
        )
    stones, liberties = group(after, target)
    candidates = set(liberties)
    for stone in stones:
        for adjacent in neighbours(after, stone):
            if after.get(*adjacent) == "b":
                _, black_liberties = group(after, adjacent)
                if len(black_liberties) == 1:
                    candidates.update(black_liberties)
    escapes = []
    for reply in sorted(candidates):
        position = play(after, reply, "w", ko)
        if not position:
            continue
        next_board, next_ko = position
        if read_capture(next_board, target, max(0, len(line) - 2), ko=next_ko) is None:
            escapes.append((len(group(next_board, target)[1]), reply))
    if escapes:
        count, reply = max(escapes)
        return (
            [point, reply],
            f"백이 {label(reply)}에 응수하면 목표 돌의 활로가 {count}개입니다. 남은 수 안에 연속 단수로 잡을 수 없습니다.",
        )
    return moves, "흑의 첫 수로는 정해진 수 안에 포획을 강제할 수 없습니다."
