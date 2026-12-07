from collections import Counter

from sgfmill import sgf
from sgfmill.boards import Board
from sgfmill.common import opponent_of

from life import LIFE, recognise_life
from shapes import DEPTHS, matching_moves
from tactics import group, read_capture


def inspect_record(data: bytes, mode: str, player: str) -> tuple[str, int, str]:
    game = sgf.Sgf_game.from_bytes(data)
    size = game.get_size()
    if not 5 <= size <= 19:
        raise ValueError("5줄부터 19줄까지의 기보를 지원합니다.")
    board = Board(size)
    seen = Counter()
    missed = Counter()
    ko = None
    for index, node in enumerate(game.get_main_sequence()):
        if index > 650:
            raise ValueError("650수 이하의 기보를 사용해 주세요.")
        if node.has_setup_stones():
            if not board.apply_setup(*node.get_setup_stones()):
                raise ValueError("초기 배치에 활로가 없는 돌이 있습니다.")
            ko = None
        colour, move = node.get_move()
        example = mode == "example"
        if example or colour == player:
            attacker = colour or (node.get("PL") if node.has_property("PL") else player)
            by_topic = {}
            for name, answer in matching_moves(board, attacker, ko):
                by_topic.setdefault(name, set()).add(answer)
            visited = set()
            for _, point in board.list_occupied_points():
                if point in visited:
                    continue
                stones, liberties = group(board, point)
                visited.update(stones)
                found = recognise_life(board, point, stones, liberties, attacker, ko)
                if found:
                    name, answer = found
                    if example and (move is None or move == answer):
                        return name, 1, f"예시에서 {name} 급소를 확인했습니다."
                    by_topic.setdefault(name, set()).add(answer)
            for name, answers in by_topic.items():
                if example and (move is None or move in answers):
                    return (
                        name,
                        1 if name in LIFE else DEPTHS[name][0],
                        f"예시에서 {name} 모양을 찾아 같은 주제로 출제했습니다.",
                    )
                if name.startswith("포석"):
                    continue
                seen[name] += 1
                if move not in answers:
                    missed[name] += 1
            groups = set()
            for point in board.board_points:
                if point in groups or board.get(*point) != opponent_of(attacker):
                    continue
                stones, liberties = group(board, point)
                groups.update(stones)
                if len(liberties) > 2:
                    continue
                line = read_capture(board, point, 15, ko=ko)
                if not line:
                    continue
                topic = "단수" if len(line) == 1 else "축"
                if example:
                    if move is not None and move != line[0]:
                        continue
                    return (
                        topic,
                        len(line),
                        f"예시 국면에서 {len(line)}수 포획 수순을 찾아 같은 주제로 새 배치를 만들었습니다.",
                    )
                seen[topic] += 1
                if move not in liberties or move == ko:
                    missed[topic] += 1
                elif move != line[0]:
                    trial = board.copy()
                    next_ko = trial.play(*move, attacker)
                    if (
                        trial.get(*move) is None
                        or read_capture(trial, point, 14, False, next_ko) is None
                    ):
                        missed[topic] += 1
        if colour:
            if move == ko and ko is not None:
                raise ValueError("패 규칙에 맞지 않는 기보입니다.")
            ko = board.play(*move, colour) if move is not None else None
    if not missed:
        raise ValueError("이 기보에서 지원하는 주제의 연습 기회를 찾지 못했습니다.")
    topic = max(missed, key=lambda t: (missed[t] / seen[t], missed[t]))
    return (
        topic,
        5 if topic == "축" else 1 if topic in LIFE else DEPTHS[topic][0],
        (
            f"내 돌의 {topic} 기회 {seen[topic]}회 중 {missed[topic]}회에 해당 전술을 선택하지 않았습니다. "
            "전판에서 손을 빼는 편이 좋았던 장면도 포함합니다."
        ),
    )
