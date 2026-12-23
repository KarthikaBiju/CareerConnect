import os
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_bcrypt import Bcrypt
from flask_login import (
    LoginManager, UserMixin, current_user, login_required, login_user, logout_user
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-only-change-this-secret")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///careerconnect.db"
)
# Render and some providers use postgres://; SQLAlchemy expects postgresql://.
if app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgres://"):
    app.config["SQLALCHEMY_DATABASE_URI"] = app.config["SQLALCHEMY_DATABASE_URI"].replace(
        "postgres://", "postgresql://", 1
    )
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")
    skills = db.Column(db.String(600), default="")
    education = db.Column(db.String(200), default="")
    company = db.Column(db.String(150), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)


class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    company_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    skills_required = db.Column(db.String(600), default="")
    location = db.Column(db.String(120), default="Remote")
    job_type = db.Column(db.String(40), default="Internship")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    employer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)


class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)
    status = db.Column(db.String(40), default="Submitted")
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    student = db.relationship("User", backref="applications")
    job = db.relationship("Job", backref="applications")
    __table_args__ = (db.UniqueConstraint("student_id", "job_id", name="unique_student_job"),)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def role_required(role):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role != role:
                flash("You don't have permission to access that page.", "warning")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.context_processor
def inject_year():
    return {"current_year": datetime.now().year}


@app.route("/")
def home():
    latest_jobs = Job.query.order_by(Job.created_at.desc()).limit(3).all()
    return render_template("index.html", latest_jobs=latest_jobs)


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if role not in ("student", "employer"):
            role = "student"
        if not name or not email or len(password) < 8:
            flash("Enter your name and email, and use a password of at least 8 characters.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists. Please log in.", "warning")
        else:
            user = User(name=name, email=email, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your CareerConnect account is ready!", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=True)
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "employer":
        my_jobs = Job.query.filter_by(employer_id=current_user.id).order_by(Job.created_at.desc()).all()
        return render_template("employer_dashboard.html", my_jobs=my_jobs)
    applications = Application.query.filter_by(student_id=current_user.id).order_by(
        Application.applied_at.desc()
    ).all()
    recommendations = recommend_jobs(current_user)
    return render_template(
        "student_dashboard.html", applications=applications, recommendations=recommendations
    )


@app.route("/profile", methods=["GET", "POST"])
@role_required("student")
def profile():
    if request.method == "POST":
        current_user.skills = request.form.get("skills", "").strip()
        current_user.education = request.form.get("education", "").strip()
        db.session.commit()
        flash("Your profile has been updated. Recommendations will use your skills.", "success")
        return redirect(url_for("dashboard"))
    return render_template("profile.html")


@app.route("/jobs")
def jobs():
    search = request.args.get("q", "").strip()
    location = request.args.get("location", "").strip()
    job_type = request.args.get("type", "").strip()
    query = Job.query
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(
            Job.title.ilike(pattern), Job.company_name.ilike(pattern),
            Job.skills_required.ilike(pattern), Job.description.ilike(pattern)
        ))
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
    if job_type:
        query = query.filter(Job.job_type == job_type)
    all_jobs = query.order_by(Job.created_at.desc()).all()
    return render_template("jobs.html", jobs=all_jobs, search=search, location=location, job_type=job_type)


@app.route("/jobs/<int:job_id>")
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    applied = False
    if current_user.is_authenticated and current_user.role == "student":
        applied = Application.query.filter_by(student_id=current_user.id, job_id=job.id).first() is not None
    return render_template("job_detail.html", job=job, applied=applied)


@app.route("/jobs/<int:job_id>/apply", methods=["POST"])
@role_required("student")
def apply(job_id):
    job = Job.query.get_or_404(job_id)
    existing = Application.query.filter_by(student_id=current_user.id, job_id=job.id).first()
    if existing:
        flash("You have already applied for this opportunity.", "info")
    else:
        db.session.add(Application(student_id=current_user.id, job_id=job.id))
        db.session.commit()
        flash("Application submitted successfully!", "success")
    return redirect(url_for("job_detail", job_id=job.id))


@app.route("/post-job", methods=["GET", "POST"])
@role_required("employer")
def post_job():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        if not title or not description:
            flash("Job title and description are required.", "danger")
        else:
            job = Job(
                title=title,
                company_name=current_user.company or current_user.name,
                description=description,
                skills_required=request.form.get("skills_required", "").strip(),
                location=request.form.get("location", "Remote").strip(),
                job_type=request.form.get("job_type", "Internship"),
                employer_id=current_user.id,
            )
            db.session.add(job)
            db.session.commit()
            flash("Your opportunity has been published.", "success")
            return redirect(url_for("dashboard"))
    return render_template("post_job.html")


@app.route("/applications/<int:application_id>/status", methods=["POST"])
@role_required("employer")
def update_application(application_id):
    application = Application.query.get_or_404(application_id)
    if application.job.employer_id != current_user.id:
        flash("You cannot update this application.", "danger")
    else:
        status = request.form.get("status")
        if status in ("Under review", "Shortlisted", "Rejected", "Accepted"):
            application.status = status
            db.session.commit()
            flash("Application status updated.", "success")
    return redirect(url_for("dashboard"))


def recommend_jobs(user, limit=5):
    """Recommend jobs by matching profile keywords with job details.

    This lightweight content-based matcher avoids compiled ML dependencies,
    so the application can run on Python versions without scikit-learn wheels.
    """
    import re

    jobs_list = Job.query.order_by(Job.created_at.desc()).all()
    if not jobs_list:
        return []

    profile_text = " ".join(filter(None, [user.skills, user.education])).lower()
    profile_words = set(re.findall(r"[a-z0-9+#.]+", profile_text))
    stop_words = {"and", "the", "for", "with", "from", "in", "of", "to", "a", "an"}
    profile_words -= stop_words
    if not profile_words:
        return jobs_list[:limit]

    ranked = []
    for job in jobs_list:
        job_text = " ".join(filter(None, [
            job.title, job.description, job.skills_required, job.job_type
        ])).lower()
        job_words = set(re.findall(r"[a-z0-9+#.]+", job_text)) - stop_words
        matched = profile_words.intersection(job_words)
        score = len(matched) / max(len(profile_words), 1)
        ranked.append((job, score))

    ranked.sort(key=lambda item: item[1], reverse=True)
    matches = [job for job, score in ranked if score > 0]
    return matches[:limit] if matches else jobs_list[:limit]


@app.route("/health")
def health():
    return {"status": "ok", "app": "CareerConnect"}


def seed_jobs():
    if Job.query.count() > 0:
        return
    samples = [
        ("Python Developer Intern", "NexaTech", "Work with a product team to build Python APIs, automate workflows and write tests.", "Python, Flask, SQL, Git", "Remote", "Internship"),
        ("Data Analyst Intern", "InsightWorks", "Clean datasets, create dashboards and communicate insights using statistics and analytics.", "Python, SQL, Excel, Power BI, Statistics", "Coimbatore", "Internship"),
        ("Frontend Developer", "BrightPixel", "Build accessible responsive interfaces and collaborate with backend engineers.", "HTML, CSS, JavaScript, Bootstrap, React", "Bengaluru", "Full-time"),
        ("Machine Learning Intern", "ModelForge", "Prepare data and experiment with classification, model evaluation and feature engineering.", "Python, Scikit-learn, Pandas, Machine Learning", "Hybrid", "Internship"),
        ("Cybersecurity Analyst Trainee", "SecureGrid", "Assist with network monitoring, traffic analysis and security incident investigation.", "Networking, Python, Linux, Cybersecurity", "Chennai", "Full-time"),
    ]
    for title, company, description, skills, location, kind in samples:
        db.session.add(Job(
            title=title, company_name=company, description=description,
            skills_required=skills, location=location, job_type=kind
        ))
    db.session.commit()


with app.app_context():
    db.create_all()
    seed_jobs()


if __name__ == "__main__":
    app.run(debug=True)
