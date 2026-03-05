# Personal Knowledge Vault

Web app for capturing personal notes with tags, search, and basic organization

## Features
- User registration and login with hashed passwords
- Create, edit, delete notes
- Tag notes with comma-separated tags
- Search by title or content
- Filter by tag, important, or archived

## Tech Stack
- Python
- Flask
- SQLite
- Jinja templates + CSS

## Getting Started

### Prerequisites
- Python 3.10+ (recommended)

### Setup
1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install flask
```

### Run
```bash
python app.py
```

The app starts on `http://127.0.0.1:5000`.

## Configuration
- `VAULT_SECRET_KEY`: Flask session secret key. Defaults to `dev-secret-change-me`.

Example (PowerShell):
```powershell
$env:VAULT_SECRET_KEY = "replace-me";
python app.py
```

## Data Storage
- SQLite database: `db/vault.db`
- Tables: `users`, `notes`, `tags`, `note_tags`

## Usage Notes
- Tags are comma-separated and normalized to lowercase.
- The notes list supports search (`q`), tag (`tag`), important (`important=1`), and archived (`archived=1`) filters.

## Project Structure
- `app.py`: Flask app and routes
- `db_setup.py`: SQLite schema setup
- `templates/`: Jinja templates
- `static/style.css`: Styling

