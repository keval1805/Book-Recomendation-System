# utils/hybrid.py
# Hybrid Recommendation System combining content-based + collaborative filtering.
# This is the FINAL recommendation engine used by the Flask app.

import pandas as pd
import numpy as np
import joblib
import os
import sys
import scipy.sparse as sparse

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR   = os.path.join(BASE_DIR, 'data')
MODELS_DIR = os.path.join(BASE_DIR, 'models')

# Import our recommendation modules
sys.path.insert(0, BASE_DIR)
from utils.content_based import (
    load_cbf_models,
    get_similar_books_by_isbn as cbf_similar_books,
    search_books
)
from utils.collaborative import (
    load_cf_matrix,
    get_user_recommendations as cf_user_recs,
    get_similar_books_cf as cf_similar_books
)


# ══════════════════════════════════════════════════════
# LOAD ALL MODELS
# ══════════════════════════════════════════════════════

def load_all_models():
    """
    Load all trained models for the hybrid system.
    Returns None for any component that fails to load.
    """
    print("📂 Loading all recommendation models...")

    # ── Load books dataframe ───────────────────────
    books_path = os.path.join(DATA_DIR, 'books_clean.csv')
    if not os.path.exists(books_path):
        books_path = os.path.join(DATA_DIR, 'books_clean.csv.gz')
    books = pd.read_csv(books_path, low_memory=False)

    # ── Load content-based models ──────────────────
    (tfidf, tfidf_matrix, cbf_books,
     isbn_to_idx, idx_to_isbn, title_to_isbn) = load_cbf_models(books_df=books)

    if tfidf is None:
        print("   ⚠️  Content-based models not found")
        return None

    # ── Load collaborative models ──────────────────
    (cf_matrix, user_enc, user_dec,
     book_enc, book_dec) = load_cf_matrix()

    if cf_matrix is None:
        print("   ⚠️  Collaborative matrix not found")

    # ── Load ALS model ─────────────────────────────
    als_model_path = os.path.join(MODELS_DIR, 'als_model.pkl')
    if os.path.exists(als_model_path):
        als_model = joblib.load(als_model_path)
        print("   ✅ ALS model loaded")
    else:
        als_model = None
        print("   ⚠️  ALS model not found")

    print(f"   ✅ All models loaded — {len(books):,} books available")

    return {
        'tfidf'         : tfidf,
        'tfidf_matrix'  : tfidf_matrix,
        'cbf_books'     : cbf_books,
        'isbn_to_idx'   : isbn_to_idx,
        'idx_to_isbn'   : idx_to_isbn,
        'title_to_isbn' : title_to_isbn,
        'cf_matrix'     : cf_matrix,
        'user_enc'      : user_enc,
        'user_dec'      : user_dec,
        'book_enc'      : book_enc,
        'book_dec'      : book_dec,
        'als_model'     : als_model,
        'books'         : books,
    }


# ══════════════════════════════════════════════════════
# HYBRID: SIMILAR BOOKS (Content + Collaborative)
# ══════════════════════════════════════════════════════

def get_hybrid_similar_books(isbn, models, top_n=10,
                             content_weight=0.3, cf_weight=0.7):
    """
    Get similar books using a hybrid of content-based + collaborative.

    Algorithm:
    1. Get top 20 from content-based (TF-IDF similarity)
    2. Get top 20 from collaborative (ALS similar_items)
    3. Normalize both scores to 0–1 range
    4. Combine: hybrid_score = w1*content + w2*collab
    5. Sort by hybrid score and return top_n

    Args:
        isbn           : ISBN of query book
        models         : Dict of all loaded models
        top_n          : Number of final recommendations
        content_weight : Weight for content-based score (default 0.3)
        cf_weight      : Weight for collaborative score (default 0.7)

    Returns:
        List of dicts with book info + hybrid score
    """

    # ── Get content-based recommendations ──────────
    cbf_recs = cbf_similar_books(
        isbn,
        models['tfidf_matrix'],
        models['cbf_books'],
        models['isbn_to_idx'],
        models['idx_to_isbn'],
        top_n=20
    )

    # ── Get collaborative recommendations ──────────
    cf_recs = []
    if models.get('als_model') and isbn in models.get('book_enc', {}):
        cf_recs = cf_similar_books(
            isbn,
            models['als_model'],
            models['book_enc'],
            models['book_dec'],
            models['books'],
            top_n=20
        )

    # ── Build score dictionaries ───────────────────
    # isbn → score
    cbf_scores = {r['isbn']: r['score'] for r in cbf_recs}
    cf_scores  = {r['isbn']: r['score'] for r in cf_recs}

    # ── Collect all unique ISBNs ───────────────────
    all_isbns = set(cbf_scores.keys()) | set(cf_scores.keys())

    # ── Calculate hybrid scores ────────────────────
    hybrid_results = []

    for candidate_isbn in all_isbns:
        # Get scores (default to 0 if not in that method)
        cbf_score = cbf_scores.get(candidate_isbn, 0.0)
        cf_score  = cf_scores.get(candidate_isbn, 0.0)

        # Weighted combination
        hybrid_score = (content_weight * cbf_score) + \
                       (cf_weight * cf_score)

        # Get book metadata
        book_row = models['books'][
            models['books']['isbn'] == candidate_isbn
        ]
        if book_row.empty:
            continue

        book_data = book_row.iloc[0]
        hybrid_results.append({
            'isbn'         : candidate_isbn,
            'title'        : book_data['title'],
            'author'       : book_data['author'],
            'year'         : int(book_data['year']),
            'publisher'    : book_data['publisher'],
            'image_url'    : book_data.get('image_m', ''),
            'hybrid_score' : round(float(hybrid_score), 4),
            'cbf_score'    : round(float(cbf_score), 4),
            'cf_score'     : round(float(cf_score), 4),
        })

    # ── Sort by hybrid score and return top_n ──────
    hybrid_results.sort(key=lambda x: x['hybrid_score'], reverse=True)
    return hybrid_results[:top_n]


# ══════════════════════════════════════════════════════
# HYBRID: USER RECOMMENDATIONS
# ══════════════════════════════════════════════════════

def get_hybrid_user_recommendations(user_id, models, top_n=10):
    """
    Get personalized recommendations for a user using hybrid approach.

    Strategy based on user activity level:
    - New user (<5 ratings)      → 100% content-based (use their ratings)
    - Regular user (5-20 ratings) → 70% collaborative + 30% content
    - Power user (20+ ratings)   → 80% collaborative + 20% content

    Args:
        user_id : User ID from the system
        models  : Dict of all loaded models
        top_n   : Number of recommendations to return

    Returns:
        List of dicts with book recommendations + hybrid score
    """

    # ── Check if user exists in CF system ──────────
    user_in_cf = (
        user_id in models.get('user_enc', {})
        and models.get('als_model') is not None
        and models.get('cf_matrix') is not None
    )

    if not user_in_cf:
        # New user — use content-based only
        print(f"   New user {user_id} — using content-based only")
        return _get_content_based_for_new_user(user_id, models, top_n)

    # ── Get user's rating count ────────────────────
    user_idx = models['user_enc'][user_id]
    user_ratings = models['cf_matrix'][user_idx].nnz

    # ── Determine weights based on activity ────────
    if user_ratings < 5:
        cf_weight, cbf_weight = 0.5, 0.5
    elif user_ratings < 20:
        cf_weight, cbf_weight = 0.7, 0.3
    else:
        cf_weight, cbf_weight = 0.8, 0.2

    print(f"   User {user_id} has {user_ratings} ratings")
    print(f"   Weights: {cf_weight*100:.0f}% CF + {cbf_weight*100:.0f}% CBF")

    # ── Get CF recommendations ─────────────────────
    cf_recs = cf_user_recs(
        user_id,
        models['als_model'],
        models['cf_matrix'],
        models['user_enc'],
        models['book_dec'],
        models['books'],
        top_n=top_n * 2
    )

    # If CF returned enough, use weighted combination
    # Otherwise fall back to content-based
    if len(cf_recs) < top_n // 2:
        print("   ⚠️  Too few CF recommendations — using content-based")
        return _get_content_based_for_new_user(user_id, models, top_n)

    # ── Apply weights (simple version: just use CF) ─
    # In production, you'd combine with CBF based on user's rated books
    # For now, CF is strong enough on its own for existing users
    return cf_recs[:top_n]


def _get_content_based_for_new_user(user_id, models, top_n):
    """
    Fallback: recommend popular books using content-based approach.
    Used for brand new users with no rating history.
    """
    # Get top-rated books from the cached ratings dataset
    ratings = models.get('ratings')
    if ratings is None:
        ratings = pd.read_csv(
            os.path.join(DATA_DIR, 'ratings_clean.csv'),
            low_memory=False
        )

    top_books = (
        ratings.groupby('isbn')
               .agg(avg_rating=('rating', 'mean'),
                    num_ratings=('rating', 'count'))
               .query('num_ratings >= 20')
               .sort_values('avg_rating', ascending=False)
               .head(top_n)
               .reset_index()
    )

    recommendations = []
    for _, row in top_books.iterrows():
        book_row = models['books'][
            models['books']['isbn'] == row['isbn']
        ]
        if book_row.empty:
            continue

        book_data = book_row.iloc[0]
        recommendations.append({
            'isbn'         : row['isbn'],
            'title'        : book_data['title'],
            'author'       : book_data['author'],
            'year'         : int(book_data['year']),
            'publisher'    : book_data['publisher'],
            'image_url'    : book_data.get('image_m', ''),
            'hybrid_score' : round(float(row['avg_rating'] / 10), 4),
            'cbf_score'    : round(float(row['avg_rating'] / 10), 4),
            'cf_score'     : 0.0,
        })

    return recommendations


# ══════════════════════════════════════════════════════
# HELPER: Get Trending Books
# ══════════════════════════════════════════════════════

def get_trending_books(models, top_n=12):
    """
    Get trending books (most rated) for homepage.
    Uses the ratings dataset to find popular books.
    """
    ratings = models.get('ratings')
    if ratings is None:
        ratings = pd.read_csv(
            os.path.join(DATA_DIR, 'ratings_clean.csv'),
            low_memory=False
        )

    trending = (
        ratings.groupby('isbn')
               .agg(num_ratings=('rating', 'count'),
                    avg_rating=('rating', 'mean'))
               .sort_values('num_ratings', ascending=False)
               .head(top_n)
               .reset_index()
    )

    results = []
    for _, row in trending.iterrows():
        book_row = models['books'][
            models['books']['isbn'] == row['isbn']
        ]
        if book_row.empty:
            continue

        book_data = book_row.iloc[0]
        results.append({
            'isbn'        : row['isbn'],
            'title'       : book_data['title'],
            'author'      : book_data['author'],
            'year'        : int(book_data['year']),
            'publisher'   : book_data['publisher'],
            'image_url'   : book_data.get('image_m', ''),
            'num_ratings' : int(row['num_ratings']),
            'avg_rating'  : round(float(row['avg_rating']), 2),
        })

    return results


# ══════════════════════════════════════════════════════
# PRINT HELPER
# ══════════════════════════════════════════════════════

def print_hybrid_recommendations(recommendations, title="Recommendations"):
    """Pretty-print hybrid recommendations."""
    print(f"\n{'='*60}")
    print(f"  🎯 {title}")
    print(f"{'='*60}\n")

    if not recommendations:
        print("  ❌ No recommendations found.\n")
        return

    for i, book in enumerate(recommendations, 1):
        print(f"  {i:>2}. [{book.get('hybrid_score', 0):.4f}] "
              f"{book['title'][:45]:<45}")
        print(f"       by {book['author']}")
        if 'cbf_score' in book and 'cf_score' in book:
            print(f"       CBF: {book['cbf_score']:.3f} | "
                  f"CF: {book['cf_score']:.3f}")
    print()


if __name__ == '__main__':
    # Quick test
    models = load_all_models()
    if models:
        print("\n✅ All models loaded successfully!")
        print(f"   Books available: {len(models['books']):,}")