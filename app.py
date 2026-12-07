"""Sports Team & Player Tracker — a small Flask/SQLite roster manager."""

from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for
from waitress import serve

BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("SPORTS_TRACKER_DB", BASE_DIR / "sports_tracker.db"))
POSITIONS = ("Goalkeeper", "Defender", "Midfielder", "Forward", "Other")


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key"), DATABASE=str(DATABASE))
    if test_config:
        app.config.update(test_config)

    def get_db() -> sqlite3.Connection:
        db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @contextmanager
    def db_session():
        db = get_db()
        try:
            yield db
            db.commit()
        except sqlite3.Error:
            db.rollback()
            raise
        finally:
            db.close()

    def init_db() -> None:
        with db_session() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    sport TEXT NOT NULL,
                    season TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS players (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    jersey_number INTEGER NOT NULL CHECK (jersey_number BETWEEN 0 AND 99),
                    position TEXT NOT NULL,
                    email TEXT,
                    phone TEXT,
                    status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active', 'Inactive')),
                    joined_on TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(team_id, jersey_number)
                );
            """)

    def validate_team(form) -> tuple[dict, list[str]]:
        values = {key: form.get(key, "").strip() for key in ("name", "sport", "season")}
        errors = []
        if not values["name"]:
            errors.append("Team name is required.")
        if len(values["name"]) > 60:
            errors.append("Team name must be 60 characters or fewer.")
        if not values["sport"]:
            errors.append("Sport is required.")
        if not values["season"]:
            errors.append("Season is required.")
        return values, errors

    def validate_player(form) -> tuple[dict, list[str]]:
        values = {key: form.get(key, "").strip() for key in ("first_name", "last_name", "position", "email", "phone", "status", "joined_on")}
        errors = []
        if not values["first_name"] or not values["last_name"]:
            errors.append("Player first and last name are required.")
        if values["position"] not in POSITIONS:
            errors.append("Choose a valid position.")
        if values["status"] not in ("Active", "Inactive"):
            errors.append("Choose a valid player status.")
        try:
            number = int(form.get("jersey_number", ""))
            if not 0 <= number <= 99:
                raise ValueError
            values["jersey_number"] = number
        except ValueError:
            errors.append("Jersey number must be a whole number from 0 to 99.")
        if values["email"] and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", values["email"]):
            errors.append("Enter a valid email address.")
        try:
            joined = date.fromisoformat(values["joined_on"])
            if joined > date.today():
                errors.append("Join date cannot be in the future.")
        except ValueError:
            errors.append("Enter a valid join date.")
        return values, errors

    def list_teams():
        with db_session() as db:
            return db.execute("SELECT * FROM teams ORDER BY name").fetchall()

    @app.get("/")
    def dashboard():
        query = request.args.get("q", "").strip()
        team_filter = request.args.get("team", "").strip()
        status_filter = request.args.get("status", "").strip()
        where, params = [], []
        if query:
            like = f"%{query}%"
            where.append("(p.first_name LIKE ? OR p.last_name LIKE ? OR t.name LIKE ? OR CAST(p.jersey_number AS TEXT) LIKE ?)")
            params.extend([like, like, like, like])
        if team_filter.isdigit():
            where.append("p.team_id = ?")
            params.append(int(team_filter))
        if status_filter in ("Active", "Inactive"):
            where.append("p.status = ?")
            params.append(status_filter)
        clause = " WHERE " + " AND ".join(where) if where else ""
        with db_session() as db:
            totals = db.execute("""SELECT (SELECT COUNT(*) FROM teams) AS teams,
                (SELECT COUNT(*) FROM players) AS players,
                (SELECT COUNT(*) FROM players WHERE status='Active') AS active,
                (SELECT COUNT(*) FROM players WHERE email IS NULL OR email='') AS missing_email""").fetchone()
            players = db.execute("""SELECT p.*, t.name AS team_name FROM players p
                JOIN teams t ON t.id=p.team_id""" + clause + " ORDER BY t.name, p.last_name, p.first_name", params).fetchall()
        return render_template("dashboard.html", players=players, teams=list_teams(), totals=totals,
                               query=query, team_filter=team_filter, status_filter=status_filter)

    @app.route("/teams/new", methods=["GET", "POST"])
    def new_team():
        values = {"name": "", "sport": "", "season": ""}
        errors = []
        if request.method == "POST":
            values, errors = validate_team(request.form)
            if not errors:
                try:
                    with db_session() as db:
                        db.execute("INSERT INTO teams(name,sport,season) VALUES(?,?,?)", (values["name"], values["sport"], values["season"]))
                    flash("Team created.", "success")
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError:
                    errors.append("A team with that name already exists.")
        return render_template("team_form.html", values=values, errors=errors, title="Create team")

    @app.route("/teams/<int:team_id>/edit", methods=["GET", "POST"])
    def edit_team(team_id):
        with db_session() as db:
            team = db.execute("SELECT * FROM teams WHERE id=?", (team_id,)).fetchone()
        if not team:
            flash("Team not found.", "error")
            return redirect(url_for("dashboard"))
        values, errors = dict(team), []
        if request.method == "POST":
            values, errors = validate_team(request.form)
            if not errors:
                try:
                    with db_session() as db:
                        db.execute("UPDATE teams SET name=?,sport=?,season=? WHERE id=?", (values["name"], values["sport"], values["season"], team_id))
                    flash("Team updated.", "success")
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError:
                    errors.append("A team with that name already exists.")
        return render_template("team_form.html", values=values, errors=errors, title="Edit team")

    @app.post("/teams/<int:team_id>/delete")
    def delete_team(team_id):
        with db_session() as db:
            db.execute("DELETE FROM teams WHERE id=?", (team_id,))
        flash("Team and its roster deleted.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/players/new", methods=["GET", "POST"])
    def new_player():
        teams = list_teams()
        values = {"team_id": request.args.get("team", ""), "first_name": "", "last_name": "", "jersey_number": "", "position": "", "email": "", "phone": "", "status": "Active", "joined_on": date.today().isoformat()}
        errors = []
        if request.method == "POST":
            values, errors = validate_player(request.form)
            values["team_id"] = request.form.get("team_id", "")
            if not values["team_id"].isdigit() or not any(str(t["id"]) == values["team_id"] for t in teams):
                errors.append("Choose a valid team.")
            if not errors:
                try:
                    with db_session() as db:
                        db.execute("""INSERT INTO players(team_id,first_name,last_name,jersey_number,position,email,phone,status,joined_on)
                            VALUES(?,?,?,?,?,?,?,?,?)""", (int(values["team_id"]), values["first_name"], values["last_name"], values["jersey_number"], values["position"], values["email"] or None, values["phone"] or None, values["status"], values["joined_on"]))
                    flash("Player added to the roster.", "success")
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError as exc:
                    errors.append("That jersey number is already used on this team." if "players.team_id, players.jersey_number" in str(exc) else "The player could not be saved. Check the team and try again.")
        if not teams:
            flash("Create a team before adding players.", "error")
            return redirect(url_for("new_team"))
        return render_template("player_form.html", values=values, errors=errors, teams=teams, positions=POSITIONS, title="Add player")

    @app.route("/players/<int:player_id>/edit", methods=["GET", "POST"])
    def edit_player(player_id):
        teams = list_teams()
        with db_session() as db:
            player = db.execute("SELECT * FROM players WHERE id=?", (player_id,)).fetchone()
        if not player:
            flash("Player not found.", "error")
            return redirect(url_for("dashboard"))
        values, errors = dict(player), []
        if request.method == "POST":
            values, errors = validate_player(request.form)
            values["team_id"] = request.form.get("team_id", "")
            if not values["team_id"].isdigit() or not any(str(t["id"]) == values["team_id"] for t in teams):
                errors.append("Choose a valid team.")
            if not errors:
                try:
                    with db_session() as db:
                        db.execute("""UPDATE players SET team_id=?,first_name=?,last_name=?,jersey_number=?,position=?,email=?,phone=?,status=?,joined_on=? WHERE id=?""",
                                   (int(values["team_id"]), values["first_name"], values["last_name"], values["jersey_number"], values["position"], values["email"] or None, values["phone"] or None, values["status"], values["joined_on"], player_id))
                    flash("Player record updated.", "success")
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError as exc:
                    errors.append("That jersey number is already used on this team." if "players.team_id, players.jersey_number" in str(exc) else "The player could not be saved. Check the team and try again.")
        return render_template("player_form.html", values=values, errors=errors, teams=teams, positions=POSITIONS, title="Edit player")

    @app.post("/players/<int:player_id>/delete")
    def delete_player(player_id):
        with db_session() as db:
            db.execute("DELETE FROM players WHERE id=?", (player_id,))
        flash("Player removed from the roster.", "success")
        return redirect(url_for("dashboard"))

    with app.app_context():
        init_db()
    return app


app = create_app()

if __name__ == "__main__":
    print("Rosterly is starting at http://127.0.0.1:5000", flush=True)
    serve(app, host="127.0.0.1", port=5000)
