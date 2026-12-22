# routes/auth.py
# Authentication routes for login and register

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db, bcrypt
from models import User, Rating
from functools import wraps
from datetime import datetime  # Add this line

auth = Blueprint('auth', __name__)


# ══════════════════════════════════════════════════════
# REGISTER ROUTE
# ══════════════════════════════════════════════════════

@auth.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page."""
    
    # If already logged in, redirect to books
    if current_user.is_authenticated:
        return redirect(url_for('books.books_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # ── Validation ─────────────────────────────
        if not username or not email or not password:
            flash('All fields are required!', 'danger')
            return redirect(url_for('auth.register'))

        if len(username) < 3:
            flash('Username must be at least 3 characters!', 'danger')
            return redirect(url_for('auth.register'))

        if len(password) < 6:
            flash('Password must be at least 6 characters!', 'danger')
            return redirect(url_for('auth.register'))

        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('auth.register'))

        # ── Check if user exists ───────────────────
        if User.query.filter_by(username=username).first():
            flash('Username already taken!', 'warning')
            return redirect(url_for('auth.register'))

        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'warning')
            return redirect(url_for('auth.register'))

        # ── Create new user ────────────────────────
        try:
            hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
            
            new_user = User(
                username=username,
                email=email,
                password_hash=hashed_password
            )

            db.session.add(new_user)
            db.session.commit()

            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('auth.login'))

        except Exception as e:
            db.session.rollback()
            print(f"Registration error: {e}")
            flash('Error creating account. Please try again.', 'danger')
            return redirect(url_for('auth.register'))

    return render_template('auth/register.html', title='Register')


# ══════════════════════════════════════════════════════
# LOGIN ROUTE
# ══════════════════════════════════════════════════════

@auth.route('/login', methods=['GET', 'POST'])
def login():
    """User login page."""
    
    # If already logged in, redirect to books
    if current_user.is_authenticated:
        return redirect(url_for('books.books_dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)

        # ── Validation ─────────────────────────────
        if not email or not password:
            flash('Email and password are required!', 'danger')
            return redirect(url_for('auth.login'))

        # ── Check user ─────────────────────────────
        user = User.query.filter_by(email=email).first()

        if not user or not bcrypt.check_password_hash(user.password_hash, password):
            flash('Invalid email or password!', 'danger')
            return redirect(url_for('auth.login'))

        # ── Login user ─────────────────────────────
        login_user(user, remember=remember)
        
        # Redirect to next page or books dashboard
        next_page = request.args.get('next')
        allowed_hosts = [
            request.host,
            'localhost',
            '127.0.0.1',
            'localhost:5000',
            '127.0.0.1:5000',
        ]
        if not next_page or not url_has_allowed_host_and_scheme(next_page, allowed_hosts=allowed_hosts):
            next_page = url_for('books.books_dashboard')

        flash(f'Welcome back, {user.username}!', 'success')
        return redirect(next_page)

    return render_template('auth/login.html', title='Login')


# ══════════════════════════════════════════════════════
# LOGOUT ROUTE
# ══════════════════════════════════════════════════════

@auth.route('/logout')
def logout():
    """Logout user."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('pages.index'))


# ══════════════════════════════════════════════════════
# PROFILE ROUTE
# ══════════════════════════════════════════════════════
@auth.route('/profile')
def profile():
    """User profile page."""
    
    if not current_user.is_authenticated:
        flash('Please log in first!', 'warning')
        return redirect(url_for('auth.login'))
    
    user = current_user
    
    # Get user's ratings
    ratings = Rating.query.filter_by(user_id=user.id).all()
    
    # Calculate average rating
    if ratings:
        avg_rating = sum(r.rating for r in ratings) / len(ratings)
    else:
        avg_rating = 0
    
    return render_template('auth/profile.html',
                          title='My Profile',
                          user=user,
                          ratings=ratings,
                          total_ratings=len(ratings),
                          avg_rating=round(avg_rating, 1),
                          now=datetime.now())


# ── Helper function ────────────────────────────────
def url_has_allowed_host_and_scheme(url, allowed_hosts=None):
    """Check if URL is safe for redirect."""
    from urllib.parse import urlparse
    if allowed_hosts is None:
        allowed_hosts = ['localhost', '127.0.0.1', 'localhost:5000', '127.0.0.1:5000']
    
    parsed = urlparse(url)
    return parsed.scheme in ('', 'http', 'https') and (
        not parsed.netloc or parsed.netloc in allowed_hosts
    )