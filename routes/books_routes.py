# routes/books_routes.py - Make sure this is at the top

from flask import Blueprint, render_template, request, jsonify, current_app
from flask_login import login_required, current_user
from extensions import db
from models import Rating

# Blueprint with no prefix - routes are called with full path
books_bp = Blueprint('books', __name__)

# ── MAIN DASHBOARD ─────────────────────────────────
@books_bp.route('/books')
@login_required
def books_dashboard():
    """Main books dashboard page after login."""
    models = current_app.model_manager.get_models()
    from utils.hybrid import get_trending_books
    trending = get_trending_books(models, top_n=15)
    
    return render_template('books/books.html',
                          title='Books Dashboard',
                          trending_books=trending)


# ── BOOK DETAILS ───────────────────────────────────
@books_bp.route('/books/detail/<isbn>')
@login_required
def book_detail(isbn):
    """Book details page with recommendations."""
    models = current_app.model_manager.get_models()
    
    book_row = models['books'][models['books']['isbn'] == isbn]
    if book_row.empty:
        return render_template('error.html', error='Book not found'), 404
    
    book = book_row.iloc[0].to_dict()
    
    for key, val in book.items():
        if hasattr(val, 'item'):
            book[key] = val.item()
    
    from utils.hybrid import get_hybrid_similar_books
    try:
        similar = get_hybrid_similar_books(isbn, models, top_n=6)
    except:
        similar = []
    
    return render_template('books/book_details.html',
                          title='Book Details',
                          book=book,
                          isbn=isbn,
                          similar_books=similar)


# ── RATING API ─────────────────────────────────────
@books_bp.route('/books/api/rate', methods=['POST'])
@login_required
def api_rate_book():
    """Save book rating to database."""
    
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400
        
        isbn = data.get('isbn', '').strip()
        rating = data.get('rating', 0)
        review = data.get('review', '').strip()

        print(f"📝 Rating Request: ISBN={isbn}, Rating={rating}, User={current_user.id}")

        if not isbn:
            return jsonify({'success': False, 'message': 'ISBN is required'}), 400

        if not rating:
            return jsonify({'success': False, 'message': 'Rating is required'}), 400

        try:
            rating = int(rating)
        except:
            return jsonify({'success': False, 'message': 'Invalid rating value'}), 400
        
        if rating < 1 or rating > 5:
            return jsonify({'success': False, 'message': 'Rating must be between 1 and 5'}), 400

        existing_rating = Rating.query.filter_by(
            user_id=current_user.id,
            book_isbn=isbn
        ).first()

        if existing_rating:
            existing_rating.rating = rating
            print(f"✏️  Updated rating for ISBN {isbn}")
        else:
            new_rating = Rating(
                user_id=current_user.id,
                book_isbn=isbn,
                rating=rating
            )
            db.session.add(new_rating)
            print(f"✅ Created new rating for ISBN {isbn}")

        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Book rated {rating} stars!',
            'rating': rating
        }), 200

    except Exception as e:
        db.session.rollback()
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False, 
            'message': f'Server error: {str(e)}'
        }), 500


# ── CATEGORY API ───────────────────────────────────
@books_bp.route('/books/api/category/<category>')
@login_required
def api_category(category):
    """Get books by category/genre."""
    models = current_app.model_manager.get_models()
    books = models['books']
    
    category_authors = {
        'fantasy': ['J.R.R. Tolkien', 'Brandon Sanderson', 'Patrick Rothfuss', 'N.K. Jemisin'],
        'horror': ['Stephen King', 'H.P. Lovecraft', 'Stephen Graham Jones', 'Paul Tremblay'],
        'romance': ['Nicholas Sparks', 'Nora Roberts', 'Jane Austen', 'Danielle Steel'],
        'scifi': ['Isaac Asimov', 'Philip K. Dick', 'Arthur C. Clarke', 'Ray Bradbury'],
        'mystery': ['Agatha Christie', 'Dan Brown', 'Louise Penny', 'Gillian Flynn'],
        'adventure': ['Jules Verne', 'Jack London', 'Ernest Hemingway', 'Robert Louis Stevenson'],
    }
    
    if category not in category_authors:
        return jsonify({'error': 'Unknown category', 'books': []}), 200
    
    authors = category_authors[category]
    filtered = books[books['author'].isin(authors)].head(20)
    
    results = filtered[[
        'isbn', 'title', 'author', 'year', 'publisher'
    ]].to_dict('records')
    
    return jsonify({
        'category': category,
        'count': len(results),
        'books': results
    })


# ── SEARCH API ─────────────────────────────────────
@books_bp.route('/books/api/search')
@login_required
def api_search():
    """Search books by query."""
    query = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 20))
    
    if not query:
        return jsonify({'error': 'Query required', 'books': []}), 200
    
    models = current_app.model_manager.get_models()
    from utils.content_based import search_books
    
    results = search_books(query, models['books'], top_n=limit)
    
    return jsonify({
        'query': query,
        'count': len(results),
        'books': results
    })


# Add these routes to routes/books_routes.py

@books_bp.route('/api/google-search/<query>')
@login_required
def api_google_search(query):
    """
    Search Google Books API directly from frontend.
    Useful for finding new books not in our database.
    
    Args:
        query: Search query
    
    Returns:
        JSON with search results from Google Books
    """
    
    from utils.google_books_fetcher import GoogleBooksFetcher
    from os import getenv
    
    api_key = getenv('GOOGLE_BOOKS_API_KEY')
    
    if not api_key:
        return jsonify({
            'error': 'API key not configured',
            'books': []
        }), 500
    
    try:
        fetcher = GoogleBooksFetcher(api_key)
        results = fetcher.search_books(query, max_results=20)
        fetcher.close()
        
        return jsonify({
            'query': query,
            'count': len(results),
            'books': results
        }), 200
    
    except Exception as e:
        return jsonify({
            'error': str(e),
            'books': []
        }), 500


@books_bp.route('/api/google-book-by-isbn/<isbn>')
@login_required
def api_google_book_by_isbn(isbn):
    """
    Get specific book from Google Books API by ISBN.
    
    Args:
        isbn: Book ISBN
    
    Returns:
        JSON with book details
    """
    
    from utils.google_books_fetcher import GoogleBooksFetcher
    from os import getenv
    
    api_key = getenv('GOOGLE_BOOKS_API_KEY')
    
    if not api_key:
        return jsonify({
            'error': 'API key not configured'
        }), 500
    
    try:
        fetcher = GoogleBooksFetcher(api_key)
        book = fetcher.search_by_isbn(isbn)
        fetcher.close()
        
        if book:
            return jsonify(book), 200
        else:
            return jsonify({
                'error': f'Book with ISBN {isbn} not found'
            }), 404
    
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@books_bp.route('/api/google-author/<author>')
@login_required
def api_google_author(author):
    """
    Search books by author on Google Books.
    
    Args:
        author: Author name
    
    Returns:
        JSON with books by author
    """
    
    from utils.google_books_fetcher import GoogleBooksFetcher
    from os import getenv
    
    api_key = getenv('GOOGLE_BOOKS_API_KEY')
    
    if not api_key:
        return jsonify({
            'error': 'API key not configured',
            'books': []
        }), 500
    
    try:
        fetcher = GoogleBooksFetcher(api_key)
        results = fetcher.search_by_author(author, max_results=20)
        fetcher.close()
        
        return jsonify({
            'author': author,
            'count': len(results),
            'books': results
        }), 200
    
    except Exception as e:
        return jsonify({
            'error': str(e),
            'books': []
        }), 500