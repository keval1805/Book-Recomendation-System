# routes/pages.py
# HTML page rendering routes.

from flask import Blueprint, render_template, request, current_app

pages = Blueprint('pages', __name__)


@pages.route('/')
def index():
    """Homepage with trending books."""
    
    # Get trending books for homepage
    trending = []
    try:
        from utils.hybrid import get_trending_books
        models = current_app.model_manager.get_models()
        if models.get('status') != 'not_loaded':
            trending = get_trending_books(models, top_n=12)
    except Exception as e:
        print(f"Error loading trending books: {e}")
    
    return render_template('index.html', 
                          title='Home',
                          trending_books=trending)


@pages.route('/search')
def search():
    """Search results page."""
    query = request.args.get('q', '')
    return render_template('search.html', 
                          title='Search Books',
                          query=query)


@pages.route('/book/<isbn>')
def book_detail(isbn):
    """Individual book detail page."""
    book = None
    avg_rating = 0
    rating_count = 0
    try:
        models = current_app.model_manager.get_models()

        books_df = models.get('books')
        if books_df is not None:
            row = books_df[books_df['isbn'] == isbn]
            if not row.empty:
                book = row.iloc[0].to_dict()

        ratings_df = models.get('ratings')
        if ratings_df is not None:
            r = ratings_df[ratings_df['isbn'] == isbn]['rating']
            rating_count = int(len(r))
            if rating_count:
                # Book-Crossing ratings are 1-10, so halve for 5 stars
                avg_rating = round(float(r.mean()) / 2, 1)
    except Exception as e:
        print(f"Error loading book: {e}")

    return render_template('book_detail.html',
                           title='Book Detail',
                           book=book,
                           isbn=isbn,
                           avg_rating=avg_rating,
                           rating_count=rating_count)


@pages.route('/recommendations')
def recommendations():
    """
    Personalized recommendations page.
    For now, shows placeholder — will connect to user system in Phase 8.
    """
    return render_template('recommendations.html', 
                          title='My Recommendations')


@pages.route('/chatbot')
def chatbot_page():
    """AI Chatbot page."""
    return render_template('chatbot.html', title='AI Assistant')


@pages.route('/login')
def login():
    """Login page."""
    return render_template('auth/login.html', title='Login')


@pages.route('/register')
def register():
    """Register page."""
    return render_template('auth/register.html', title='Register')


@pages.route('/logout')
def logout():
    """Logout user."""
    from flask_login import logout_user
    logout_user()
    from flask import redirect, url_for
    return redirect(url_for('pages.index'))