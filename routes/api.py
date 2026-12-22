# routes/api.py
# Updated to use model manager

from flask import Blueprint, request, jsonify, current_app
import pandas as pd
import os

api = Blueprint('api', __name__, url_prefix='/api')

# ── Get models from app context ────────────────────
def get_models():
    """Retrieve models from app model manager."""
    return current_app.model_manager.get_models()


# ══════════════════════════════════════════════════════
# HEALTH CHECK - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/health', methods=['GET'])
def api_health():
    """API health check with detailed model status."""
    health = current_app.model_manager.health_check()

    return jsonify({
        'status': 'ok' if health['status'] != 'not_loaded' else 'degraded',
        'models_status': health['status'],
        'models_loaded': health['models_loaded'],
        'books_indexed': health['books_indexed'],
        'errors': health['errors'] if health['errors'] else []
    })


# ══════════════════════════════════════════════════════
# SEARCH BOOKS - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/search', methods=['GET'])
def api_search():
    """Search books by title or author."""
    query = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 20))

    if not query:
        return jsonify({'error': 'Query parameter "q" is required'}), 400

    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    from utils.content_based import search_books

    results = search_books(query, models['books'], top_n=limit)

    return jsonify({
        'query': query,
        'count': len(results),
        'results': results
    })


# ══════════════════════════════════════════════════════
# GET BOOK DETAILS - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/book/<isbn>', methods=['GET'])
def api_book_detail(isbn):
    """Get details for a specific book by ISBN."""
    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    book_row = models['books'][models['books']['isbn'] == isbn]

    if book_row.empty:
        return jsonify({'error': f'Book with ISBN {isbn} not found'}), 404

    book_data = book_row.iloc[0].to_dict()

    for key, val in book_data.items():
        if hasattr(val, 'item'):
            book_data[key] = val.item()

    return jsonify(book_data)


# ══════════════════════════════════════════════════════
# SIMILAR BOOKS - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/similar/<isbn>', methods=['GET'])
def api_similar_books(isbn):
    """Get books similar to the given ISBN using hybrid recommendation."""
    top_n = int(request.args.get('n', 10))

    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    from utils.hybrid import get_hybrid_similar_books

    if isbn not in models.get('isbn_to_idx', {}):
        return jsonify({'error': f'ISBN {isbn} not found'}), 404

    recommendations = get_hybrid_similar_books(
        isbn, models, top_n=top_n,
        content_weight=0.3, cf_weight=0.7
    )

    return jsonify({
        'isbn': isbn,
        'count': len(recommendations),
        'recommendations': recommendations
    })


# ══════════════════════════════════════════════════════
# USER RECOMMENDATIONS - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/recommendations/<int:user_id>', methods=['GET'])
def api_user_recommendations(user_id):
    """Get personalized recommendations for a user."""
    top_n = int(request.args.get('n', 10))

    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    from utils.hybrid import get_hybrid_user_recommendations

    recommendations = get_hybrid_user_recommendations(
        user_id, models, top_n=top_n
    )

    return jsonify({
        'user_id': user_id,
        'count': len(recommendations),
        'recommendations': recommendations
    })


# ══════════════════════════════════════════════════════
# TRENDING BOOKS - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/trending', methods=['GET'])
def api_trending():
    """Get trending books (most rated)."""
    top_n = int(request.args.get('n', 12))

    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    from utils.hybrid import get_trending_books

    trending = get_trending_books(models, top_n=top_n)

    return jsonify({
        'count': len(trending),
        'trending': trending
    })


# ══════════════════════════════════════════════════════
# CHATBOT - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/chatbot', methods=['POST'])
def api_chatbot():
    """AI chatbot endpoint for book recommendations."""
    models = get_models()
    if not models.get('chatbot'):
        return jsonify({'error': 'Chatbot not available'}), 500

    data = request.get_json()
    message = data.get('message', '').strip()

    if not message:
        return jsonify({'error': 'Message is required'}), 400

    try:
        response = models['chatbot'].respond(message)
        return jsonify(response)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ══════════════════════════════════════════════════════
# MOOD RECOMMENDATIONS - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/mood/<mood>', methods=['GET'])
def api_mood_recommendations(mood):
    """Get book recommendations for a specific mood."""
    top_n = int(request.args.get('n', 10))

    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    from utils.ai_features import get_mood_recommendations

    try:
        recommendations, description = get_mood_recommendations(
            mood, models['books'], top_n=top_n, ratings_df=models.get('ratings')
        )
        return jsonify({
            'mood': mood,
            'description': description,
            'count': len(recommendations),
            'recommendations': recommendations
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ══════════════════════════════════════════════════════
# ENHANCED SEARCH - UPDATED
# ══════════════════════════════════════════════════════

@api.route('/search-enhanced', methods=['GET'])
def api_search_enhanced():
    """Smart search that detects mood, genre, and intent."""
    query = request.args.get('q', '').strip()

    if not query:
        return jsonify({'error': 'Query is required'}), 400

    models = get_models()
    if models.get('status') == 'not_loaded':
        return jsonify({'error': 'Models not loaded'}), 500

    from utils.ai_features import enhanced_search

    try:
        result = enhanced_search(query, models['books'])
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500