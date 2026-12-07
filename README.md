# Rosterly — Sports Team & Player Tracker

An individual Python project for a focused operational problem: **coaches need one dependable place to keep team rosters current and find players quickly**. Rosterly manages teams and player profiles, prevents duplicate jersey numbers, supports roster search and filters, and highlights players whose email profile is incomplete.

## Design thinking

- **Empathize:** A coach often receives roster changes through scattered messages and needs to check names, numbers, and status before training or a match.
- **Define:** Team and player details become stale, hard to find, and easy to duplicate.
- **Ideate:** Keep teams and players in a searchable roster; give each player an active/inactive status and required identity fields; show roster totals and missing emails.
- **Prototype:** A dashboard plus focused create/edit forms, backed by relational tables.
- **Test:** Run the included tests for create/search, duplicate-number validation, and email validation.

## Features

- Create, edit, and delete teams.
- Create, edit, and delete player records; move players between teams.
- Search by player, team, or jersey number; filter by team and status.
- Dashboard counts for teams, players, active players, and profiles missing email.
- Validation for required fields, email, join date, status, position, and jersey number.
- SQLite relational storage with foreign keys, team/player relationship, unique team names, and per-team jersey uniqueness.
- Responsive web interface and friendly database-error handling.

## Data model

```text
teams (1) ───────────< players (many)
 id PK                   id PK
 name UNIQUE             team_id FK → teams.id (ON DELETE CASCADE)
 sport                   first_name, last_name
 season                  jersey_number (0–99)
                         position, email, phone
                         status, joined_on
                         UNIQUE(team_id, jersey_number)
```

Deleting a team removes its players. Jersey numbers may repeat across different teams, but not within one team.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). The SQLite database is created automatically as `sports_tracker.db`. To store it elsewhere, set `SPORTS_TRACKER_DB`. Set `SECRET_KEY` to a private random value before deployment. The built-in Flask server is for local demonstration; use a production WSGI server for deployment.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests use a temporary SQLite database and do not touch your local roster.

## Example demo

1. Create a team named **Falcons**, sport **Football**, season **2026**.
2. Add Maya Shah as #7, Forward, Active.
3. Add another player with #7 to see the duplicate-number validation.
4. Search for “Maya”, or filter the roster by team/status.
5. Edit Maya’s status, then check the dashboard totals.
6. Add a player without an email to see the profile-completion count.

## Git and GitHub

```bash
git init
git add app.py templates static tests requirements.txt README.md .gitignore
git commit -m "Build sports team and player tracker"
# Create an empty GitHub repository, then:
git remote add origin https://github.com/<your-username>/sports-team-player-tracker.git
git branch -M main
git push -u origin main
```

Suggested follow-up commits: `Add relational team and player models`, `Build roster search and filters`, `Add validation and tests`, `Polish dashboard interface`.

## Concepts demonstrated

Python functions and modules, Flask routes and HTTP methods, OOP-style application factory, lists/dictionaries and SQLite row collections, SQL schema and CRUD queries, input validation, exceptions and transactions, unit tests, Git/GitHub workflow, and project documentation.
