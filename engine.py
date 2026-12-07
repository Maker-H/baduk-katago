import json
import os
import subprocess
from pathlib import Path

from tactics import Puzzle, label

ROOT = Path(__file__).resolve().parent


def analyse(puzzle: Puzzle) -> str:
    runtime = ROOT / ".runtime"
    command = [
        os.environ.get("KATAGO_BIN", str(runtime / "katago")),
        "analysis",
        "-config",
        str(ROOT / "analysis.cfg"),
        "-model",
        os.environ.get("KATAGO_MODEL", str(runtime / "model.bin.gz")),
    ]
    board = puzzle.board
    query = {
        "id": "review",
        "initialPlayer": "B",
        "rules": "chinese",
        "komi": 7.5,
        "boardXSize": board.side,
        "boardYSize": board.side,
        "moves": [],
        "initialStones": [
            [colour.upper(), label(point)]
            for colour, point in board.list_occupied_points()
        ],
    }
    try:
        result = subprocess.run(
            command,
            input=json.dumps(query) + "\n",
            text=True,
            capture_output=True,
            timeout=90,
            cwd=runtime,
            check=True,
        )
        answer = next(
            json.loads(line)
            for line in result.stdout.splitlines()
            if '"moveInfos"' in line
        )
        best = min(answer["moveInfos"], key=lambda item: item["order"])
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        StopIteration,
    ) as exc:
        raise ValueError(
            "KataGo 분석을 완료하지 못했습니다. 엔진과 모델 설정을 확인해 주세요."
        ) from exc
    return f"전판 추천 수 {best['move']} / 예상 진행 {' → '.join(best['pv'][: puzzle.depth])}"
