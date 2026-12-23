# CareerConnect

A Flask-based internship and job portal with student/employer accounts, opportunity listings, applications, and TF-IDF content-based recommendations.

## Run locally (Windows PowerShell)

1. Open this folder in VS Code.
2. Create and activate a virtual environment:

   ```powershell
   python -m venv venv
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. (Optional) Copy `.env.example` to `.env` and set a secure `SECRET_KEY`.
   The app uses a local SQLite database by default, so no MySQL setup is needed to start.
5. Run:

   ```powershell
   python app.py
   ```

6. Open http://127.0.0.1:5000

The app creates its tables and inserts five sample opportunities automatically on first run.

## Use MySQL locally

Set `DATABASE_URL` in `.env`, for example:

`DATABASE_URL=mysql+pymysql://root:your_password@localhost/careerconnect_db`

Use your own MySQL password. Never commit `.env` to GitHub.

## Features

- Student and employer registration/login with hashed passwords
- Student profile with skills and education
- Browse/search/filter opportunities
- Employer job posting and application status updates
- Student application tracking
- TF-IDF + cosine-similarity job recommendations

## Deployment

Use a persistent managed database for production. Set `DATABASE_URL` and `SECRET_KEY` as Render environment variables. SQLite on a Render ephemeral filesystem is not suitable for persistent production data.
