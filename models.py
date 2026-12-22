# models.py
# Database models for BookAI

from extensions import db
from flask_login import UserMixin
from datetime import datetime


class User(UserMixin, db.Model):
    """User model for authentication."""
    
    __tablename__ = 'users'
    __table_args__ = {'extend_existing': True}

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email         = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship to ratings
    ratings = db.relationship('Rating', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f'<User {self.username}>'


class Book(db.Model):
    """Book information."""
    
    __tablename__ = 'books'
    __table_args__ = {'extend_existing': True}

    id          = db.Column(db.Integer, primary_key=True)
    isbn        = db.Column(db.String(20), unique=True, nullable=False, index=True)
    title       = db.Column(db.String(300), nullable=False)
    author      = db.Column(db.String(200))
    year        = db.Column(db.Integer)
    publisher   = db.Column(db.String(200))
    image_url   = db.Column(db.String(500))
    
    # Google Books / Hybrid fields
    description = db.Column(db.Text)
    category    = db.Column(db.String(100))
    language    = db.Column(db.String(10))
    page_count  = db.Column(db.Integer)
    average_rating = db.Column(db.Float, default=0)
    ratings_count = db.Column(db.Integer, default=0)
    price       = db.Column(db.Float)
    currency    = db.Column(db.String(10))
    free_ebook  = db.Column(db.Boolean, default=False)
    preview_link = db.Column(db.String(500))
    info_link   = db.Column(db.String(500))
    available_for_sale = db.Column(db.String(50))
    
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    # NO relationship to Rating - Rating has FK to Book instead
    # This is the correct way!

    def __repr__(self):
        return f'<Book {self.title}>'


class Rating(db.Model):
    """User ratings for books."""
    
    __tablename__ = 'ratings'
    __table_args__ = {'extend_existing': True}

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    book_isbn  = db.Column(db.String(20), nullable=False, index=True)
    # Note: book_isbn is just a reference to book ISBN, not a foreign key
    # This allows hybrid books without strict FK constraint
    
    rating     = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # user relationship already defined in User model

    def __repr__(self):
        return f'<Rating user={self.user_id} book={self.book_isbn}>'