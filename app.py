import json
import os
import re
import secrets
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, abort, g, redirect, render_template, request, url_for
from sgfmill.boards import Board
from waitress import serve

from engine import analyse
from life import LIFE, generate_life, play, read_life
from records import inspect_record
from replay import build_frames, refutation
from shapes import DEPTHS as SHAPE_DEPTHS
from shapes import SHAPES, generate_shape
from tactics import COLUMNS, Puzzle, generate, group, label, read_capture

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024
DEPTHS = (1, 3, 5, 7, 10, 15, 20)
RANKS = (10, 5, 1)
TOPIC_DEPTHS = {**SHAPE_DEPTHS, **{topic: (1,) for topic in LIFE}}
TOPICS = ("사활", *SHAPE_DEPTHS)
DATA = Path(__file__).resolve().parent / ".runtime"
DATA.mkdir(exist_ok=True)
DATABASE = DATA / "practice.sqlite3"


def database():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE, timeout=10)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_database(error):
    if "db" in g:
        g.db.close()


with sqlite3.connect(DATABASE) as db:
    db.execute("""CREATE TABLE IF NOT EXISTS puzzles (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL, data TEXT NOT NULL,
        note TEXT NOT NULL, topic TEXT NOT NULL, first_correct INTEGER,
        due TEXT, engine TEXT DEFAULT '')""")
    db.execute("CREATE INDEX IF NOT EXISTS owner_due ON puzzles(owner, due)")


@app.before_request
def identify():
    cookie = request.cookies.get("dojo", "")
    g.owner = cookie if re.fullmatch("[0-9a-f]{48}", cookie) else secrets.token_hex(24)


@app.after_request
def save_identity(response):
    if request.cookies.get("dojo") != g.owner:
        response.set_cookie(
            "dojo", g.owner, httponly=True, samesite="Lax", max_age=31536000
        )
    response.headers["Cache-Control"] = "no-store"
    return response


def home(error="", status=200):
    history = (
        database()
        .execute(
            """SELECT topic, COUNT(*) AS total,
        SUM(1-first_correct) AS misses FROM puzzles WHERE owner=? AND first_correct IS NOT NULL
        GROUP BY topic ORDER BY 1.0*SUM(1-first_correct)/COUNT(*) DESC""",
            (g.owner,),
        )
        .fetchall()
    )
    due = (
        database()
        .execute(
            "SELECT id FROM puzzles WHERE owner=? AND due<=? ORDER BY due LIMIT 1",
            (g.owner, date.today().isoformat()),
        )
        .fetchone()
    )
    return render_template(
        "home.html",
        ranks=RANKS,
        depths=DEPTHS,
        topics=TOPICS,
        topic_depths=TOPIC_DEPTHS,
        history=history,
        due=due,
        error=error,
    ), status


@app.get("/")
def index():
    return home()


def conditions(form):
    rank = int(form["rank"])
    depth = int(form["depth"])
    topic = form["topic"]
    life_goal = form.get("life_goal", "살리기")
    if topic == "사활":
        topic = f"사활 {life_goal}"
    prompt = form.get("prompt", "").strip()
    if prompt:
        grade = re.search(r"(\d+)\s*급", prompt)
        horizon = re.search(r"(\d+)\s*수", prompt)
        keywords = {
            "포석 날일자 굳힘": ("포석", "날일자", "굳힘"),
            "끝내기 일선 젖힘": ("끝내기", "일선 젖힘"),
            "두 눈 만들기": ("두 눈", "살리기"),
            "눈 없애기": ("눈 없애기", "급소 치중"),
            "환격": ("환격", "되떨이"),
            "단수 피하기": ("단수 피하기", "단수 탈출"),
        }
        matches = [
            name
            for name in TOPICS
            if name in prompt or any(word in prompt for word in keywords.get(name, ()))
        ]
        if "사활" in prompt:
            goal = (
                "잡기"
                if any(word in prompt for word in ("잡기", "잡는", "죽이", "죽는"))
                else "살리기"
                if "살" in prompt
                else life_goal
            )
            matches = [f"사활 {goal}"]
        subjects = [
            name
            for name in matches
            if not any(name != other and name in other for other in matches)
        ]
        if not (grade or horizon or subjects) or len(subjects) > 1:
            raise ValueError(
                "요청에서 한 가지 주제, 기력 또는 읽기 깊이를 지정해 주세요."
            )
        rank = int(grade[1]) if grade else rank
        depth = int(horizon[1]) if horizon else depth
        topic = subjects[0] if subjects else topic
        if subjects and not horizon and depth not in TOPIC_DEPTHS[topic]:
            depth = TOPIC_DEPTHS[topic][0]
    if rank not in RANKS or topic not in TOPIC_DEPTHS or depth not in DEPTHS:
        raise ValueError("선택 목록에 있는 기력, 주제, 읽기 깊이를 사용해 주세요.")
    return rank, topic, depth


@app.post("/generate")
def create():
    try:
        rank, topic, depth = conditions(request.form)
        note = ""
        mode = request.form.get("mode", "select")
        if mode in ("example", "record"):
            upload = request.files.get("sgf")
            if not upload or not upload.filename:
                raise ValueError("SGF 파일을 선택해 주세요.")
            player = request.form.get("player", "b")
            if player not in ("b", "w"):
                raise ValueError("내 돌 색을 선택해 주세요.")
            try:
                topic, example_depth, note = inspect_record(upload.read(), mode, player)
            except (IndexError, TypeError, KeyError, RecursionError) as exc:
                raise ValueError("SGF 본선과 초기 배치를 읽을 수 없습니다.") from exc
            if len(TOPIC_DEPTHS[topic]) == 1:
                depth = TOPIC_DEPTHS[topic][0]
            elif mode == "example" or depth not in TOPIC_DEPTHS[topic]:
                depth = min(TOPIC_DEPTHS[topic], key=lambda n: abs(n - example_depth))
        factory = (
            generate_life
            if topic in LIFE
            else generate_shape
            if topic in SHAPES
            else generate
        )
        puzzle = factory(rank, topic, depth)
    except ValueError as exc:
        return home(str(exc) or "입력한 기보 또는 조건을 확인해 주세요.", 400)
    payload = {
        "side": puzzle.board.side,
        "stones": puzzle.board.list_occupied_points(),
        "target": puzzle.target,
        "line": puzzle.line,
        "rank": rank,
        "topic": topic,
        "depth": depth,
    }
    engine_note = ""
    if (DATA / "model.bin.gz").exists() or os.environ.get("KATAGO_MODEL"):
        try:
            engine_note = analyse(puzzle)
        except ValueError as exc:
            app.logger.warning("KataGo analysis unavailable", exc_info=exc)
    key = secrets.token_hex(12)
    db = database()
    db.execute(
        "INSERT INTO puzzles(id,owner,data,note,topic,engine) VALUES(?,?,?,?,?,?)",
        (key, g.owner, json.dumps(payload), note, topic, engine_note),
    )
    db.commit()
    return redirect(url_for("practice", key=key), code=303)


def grade_capture(board, target, line, point):
    trial = board.copy()
    ko = trial.play(*point, "b")
    result = (
        read_capture(trial, target, len(line) - 1, False, ko)
        if trial.get(*point)
        else None
    )
    correct = result is not None
    if correct:
        line = [point, *result]
    return correct, line


@app.route("/p/<key>", methods=["GET", "POST"])
def practice(key):
    db = database()
    row = db.execute(
        "SELECT * FROM puzzles WHERE id=? AND owner=?", (key, g.owner)
    ).fetchone()
    if row is None:
        abort(404)
    data = json.loads(row["data"])
    board = Board(data["side"])
    stones = {tuple(point): colour for colour, point in data["stones"]}
    board.apply_setup(
        [p for p in stones if stones[p] == "b"],
        [p for p in stones if stones[p] == "w"],
        [],
    )
    target = tuple(data["target"])
    line = [tuple(p) if p is not None else None for p in data["line"]]
    explanation = ""
    reveal = False
    frames = []
    failure = ""
    engine_note = row["engine"]
    if request.method == "POST":
        if request.form.get("action") == "engine":
            try:
                engine_note = engine_note or analyse(
                    Puzzle(
                        board, target, line, data["topic"], data["rank"], data["depth"]
                    )
                )
                db.execute("UPDATE puzzles SET engine=? WHERE id=?", (engine_note, key))
            except ValueError as exc:
                explanation = str(exc)
            reveal = True
        else:
            try:
                point = tuple(map(int, request.form["move"].split(",")))
                if point not in board.board_points or point in stones:
                    abort(400)
                if play(board, point, "b") is None:
                    return render_template("illegal.html", key=key), 400
                if data["topic"] in LIFE:
                    inside = group(board, target)[1]
                    after, ko = play(board, point, "b")
                    reading = read_life(after, target, inside, "w", ko)
                    correct = reading.outcome == (
                        "두 눈" if data["topic"] == LIFE[0] else "잡힘"
                    )
                    if reading.outcome == "미확정":
                        abort(422)
                    moves = [point, *reading.moves]
                    if correct:
                        line = moves
                    else:
                        failure = (
                            "백이 안쪽 급소를 차지해 흑의 두 눈을 막고 목표 흑돌을 잡습니다."
                            if data["topic"] == LIFE[0]
                            else "백이 급소에 이어 독립된 두 눈을 확보합니다. 흑은 백을 잡을 수 없습니다."
                        )
                        frames = build_frames(board, moves)
                elif data["topic"] in SHAPES:
                    correct = point == line[0]
                else:
                    correct, line = grade_capture(board, target, line, point)
            except (ValueError, KeyError):
                abort(400)
            if not correct and not frames:
                moves, failure = refutation(board, target, line, point, data["topic"])
                frames = build_frames(board, moves)
            reveal = correct
            explanation = "정답입니다." if correct else "오답입니다."
            due = date.today() + timedelta(days=3 if correct else 1)
            db.execute(
                """UPDATE puzzles SET first_correct=COALESCE(first_correct,?), due=?
                          WHERE id=?""",
                (int(correct), due.isoformat(), key),
            )
        db.commit()
    if reveal:
        frames = build_frames(board, line)
    analysis_frames = []
    if reveal and engine_note:
        _, separator, variation = engine_note.partition(" / 예상 진행 ")
        if separator:
            try:
                moves = [
                    None
                    if move.lower() == "pass"
                    else (int(move[1:]) - 1, COLUMNS.index(move[0]))
                    for move in variation.split(" → ")
                ]
                analysis_frames = build_frames(board, moves)
            except (ValueError, IndexError):
                app.logger.warning("Invalid cached KataGo variation")
    return render_template(
        "puzzle.html",
        analysis_frames=analysis_frames,
        frames=frames,
        failure=failure,
        life=data["topic"] in LIFE,
        data=data,
        shape=SHAPES.get(data["topic"]),
        target=target,
        stones=stones,
        columns=COLUMNS,
        label=label,
        line=line,
        explanation=explanation,
        reveal=reveal,
        note=row["note"],
        engine_note=engine_note,
        key=key,
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"바둑 연습실 http://127.0.0.1:{port}", flush=True)
    serve(app, host="127.0.0.1", port=port)
