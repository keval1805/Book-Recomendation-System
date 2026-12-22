# utils/content_based.py
# Content-Based Filtering using TF-IDF + Cosine Similarity.
# Recommends books similar to a given book based on metadata.

import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import joblib
import os
import sys

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR   = os.path.join(BASE_DIR, 'data')
MODELS_DIR = os.path.join(BASE_DIR, 'models')


# ══════════════════════════════════════════════════════
# STEP 1 — LOAD & PREPARE DATA
# ══════════════════════════════════════════════════════

def load_books_for_cbf():
    """
    Load clean books data and prepare it for content-based filtering.
    We only need the books dataframe here — no ratings needed.
    """
    print("📂 Loading clean books for content-based filtering...")

    books = pd.read_csv(
        os.path.join(DATA_DIR, 'books_clean.csv'),
        low_memory=False
    )

    print(f"   ✅ Loaded {len(books):,} books")
    return books


# ══════════════════════════════════════════════════════
# STEP 2 — BUILD COMBINED TEXT FEATURES
# ══════════════════════════════════════════════════════

def build_text_features(books):
    """
    Combine title + author + publisher into one text string per book.
    This single string becomes the 'document' for TF-IDF.

    Example output for one book:
    'Harry Potter and the Sorcerers Stone J. K. Rowling Scholastic'

    Why combine all fields?
    - Title alone misses author signals
    - Author alone misses title signals
    - Combined gives richer representation
    """
    print("\n🔨 Building combined text features...")

    # Fill any remaining nulls before combining
    books['title']     = books['title'].fillna('').str.lower().str.strip()
    books['author']    = books['author'].fillna('').str.lower().str.strip()
    books['publisher'] = books['publisher'].fillna('').str.lower().str.strip()

    # Combine: title (weighted ×2 for importance) + author + publisher
    # Repeating title twice gives it more influence in TF-IDF
    books['text_features'] = (
        books['title']     + ' ' +
        books['title']     + ' ' +   # Title repeated for extra weight
        books['author']    + ' ' +
        books['publisher']
    )

    # Drop books with empty features
    books = books[books['text_features'].str.strip() != '']
    books = books.reset_index(drop=True)

    print(f"   ✅ Text features built for {len(books):,} books")
    print(f"   📝 Example feature string:")
    print(f"      '{books['text_features'].iloc[0][:80]}...'")

    return books


# ══════════════════════════════════════════════════════
# STEP 3 — APPLY TF-IDF VECTORIZER
# ══════════════════════════════════════════════════════

def build_tfidf_matrix(books):
    """
    Apply TF-IDF vectorizer to the combined text features.

    Parameters explained:
    - analyzer='word'     : analyse word-by-word (not characters)
    - ngram_range=(1,2)   : use single words AND 2-word phrases
                            e.g. 'harry potter' is one feature
    - min_df=2            : ignore words appearing in < 2 books
                            (removes typos and ultra-rare terms)
    - max_features=15000  : keep only top 15,000 features
                            (controls matrix size and memory)
    - stop_words='english': remove common words (the, a, is, etc.)
    - strip_accents='unicode': normalise accented characters
    - sublinear_tf=True   : apply log normalization to term frequency
                            (prevents very common words dominating)
    """
    print("\n🧮 Applying TF-IDF Vectorizer...")
    print("   (This may take 30–60 seconds for 270k books...)")

    tfidf = TfidfVectorizer(
        analyzer       = 'word',
        ngram_range    = (1, 2),
        min_df         = 2,
        max_features   = 15000,
        stop_words     = 'english',
        strip_accents  = 'unicode',
        sublinear_tf   = True
    )

    # Fit and transform: converts text → numeric matrix
    # Shape: (num_books × num_features) e.g. (270148, 15000)
    tfidf_matrix = tfidf.fit_transform(books['text_features'])

    print(f"   ✅ TF-IDF matrix built!")
    print(f"   📐 Matrix shape : {tfidf_matrix.shape}")
    print(f"      → {tfidf_matrix.shape[0]:,} books × "
          f"{tfidf_matrix.shape[1]:,} features")
    print(f"   💾 Matrix size  : "
          f"{tfidf_matrix.data.nbytes / (1024*1024):.1f} MB (sparse)")
    print(f"   🔤 Vocabulary sample: "
          f"{list(tfidf.vocabulary_.keys())[:8]}")

    return tfidf, tfidf_matrix


# ══════════════════════════════════════════════════════
# STEP 4 — BUILD BOOK INDEX LOOKUP
# ══════════════════════════════════════════════════════

def build_book_index(books):
    """
    Create fast lookup dictionaries:
    - isbn_to_idx : ISBN  → row index in TF-IDF matrix
    - idx_to_isbn : index → ISBN
    - title_to_isbn: title (lowercase) → ISBN (for search)

    These let us find a book's vector instantly by ISBN or title.
    """
    print("\n📇 Building book index lookup tables...")

    isbn_to_idx  = {isbn: idx for idx, isbn in enumerate(books['isbn'])}
    idx_to_isbn  = {idx: isbn for idx, isbn in enumerate(books['isbn'])}

    # Title → ISBN lookup (for search by title)
    title_to_isbn = {}
    for _, row in books.iterrows():
        key = row['title'].lower().strip()
        title_to_isbn[key] = row['isbn']

    print(f"   ✅ Index built for {len(isbn_to_idx):,} books")

    return isbn_to_idx, idx_to_isbn, title_to_isbn


# ══════════════════════════════════════════════════════
# STEP 5 — SAVE MODELS
# ══════════════════════════════════════════════════════

def save_cbf_models(tfidf, tfidf_matrix, books,
                    isbn_to_idx, idx_to_isbn, title_to_isbn):
    """
    Save all content-based filtering components to disk.
    These are loaded by Flask routes — no retraining needed.
    """
    print("\n💾 Saving content-based filtering models...")
    os.makedirs(MODELS_DIR, exist_ok=True)

    joblib.dump(tfidf,
        os.path.join(MODELS_DIR, 'tfidf_vectorizer.pkl'))

    joblib.dump(tfidf_matrix,
        os.path.join(MODELS_DIR, 'tfidf_matrix.pkl'))

    joblib.dump(isbn_to_idx,
        os.path.join(MODELS_DIR, 'isbn_to_idx.pkl'))

    joblib.dump(idx_to_isbn,
        os.path.join(MODELS_DIR, 'idx_to_isbn.pkl'))

    joblib.dump(title_to_isbn,
        os.path.join(MODELS_DIR, 'title_to_isbn.pkl'))

    # Save the books dataframe used for CBF
    books.to_csv(
        os.path.join(DATA_DIR, 'books_cbf.csv'), index=False
    )

    print("   ✅ Saved:")
    saved_files = [
        'tfidf_vectorizer.pkl',
        'tfidf_matrix.pkl',
        'isbn_to_idx.pkl',
        'idx_to_isbn.pkl',
        'title_to_isbn.pkl',
    ]
    for fname in saved_files:
        fpath = os.path.join(MODELS_DIR, fname)
        size  = os.path.getsize(fpath) / (1024*1024)
        print(f"      {fname:<30} ({size:.1f} MB)")


# ══════════════════════════════════════════════════════
# FULL PIPELINE
# ══════════════════════════════════════════════════════

def build_content_based_model():
    """Run the complete CBF pipeline end to end."""

    print("\n" + "="*50)
    print("   🔨 BUILDING CONTENT-BASED FILTERING MODEL")
    print("="*50)

    books                              = load_books_for_cbf()
    books                              = build_text_features(books)
    tfidf, tfidf_matrix                = build_tfidf_matrix(books)
    isbn_to_idx, idx_to_isbn, title_to_isbn = build_book_index(books)

    save_cbf_models(tfidf, tfidf_matrix, books,
                    isbn_to_idx, idx_to_isbn, title_to_isbn)

    print("\n" + "="*50)
    print("   ✅ CONTENT-BASED MODEL BUILT & SAVED")
    print("="*50)

    return (tfidf, tfidf_matrix, books,
            isbn_to_idx, idx_to_isbn, title_to_isbn)


if __name__ == '__main__':
    build_content_based_model()

# ══════════════════════════════════════════════════════
# STEP 6 — LOAD SAVED MODELS
# ══════════════════════════════════════════════════════

def _resolve_books_path():
    """Find the best available books dataset path (uncompressed or gzipped)."""
    for fname in ('books_cbf.csv', 'books_clean.csv', 'books_clean.csv.gz'):
        candidate = os.path.join(DATA_DIR, fname)
        if os.path.exists(candidate):
            return candidate
    return None


def load_cbf_models(books_df=None):
    """
    Load all saved CBF models from disk.
    Called by Flask routes — avoids retraining every request.
    Returns None values if models don't exist yet.
    """
    print("📂 Loading content-based filtering models...")

    required = [
        'tfidf_vectorizer.pkl',
        'tfidf_matrix.pkl',
        'isbn_to_idx.pkl',
        'idx_to_isbn.pkl',
        'title_to_isbn.pkl',
    ]

    # Check all files exist before loading
    for fname in required:
        fpath = os.path.join(MODELS_DIR, fname)
        if not os.path.exists(fpath):
            print(f"   ❌ Missing: {fname}")
            print("   Run build_content_based_model() first!")
            return None, None, None, None, None, None

    tfidf         = joblib.load(os.path.join(MODELS_DIR,
                                'tfidf_vectorizer.pkl'))
    tfidf_matrix  = joblib.load(os.path.join(MODELS_DIR,
                                'tfidf_matrix.pkl'))
    isbn_to_idx   = joblib.load(os.path.join(MODELS_DIR,
                                'isbn_to_idx.pkl'))
    idx_to_isbn   = joblib.load(os.path.join(MODELS_DIR,
                                'idx_to_isbn.pkl'))
    title_to_isbn = joblib.load(os.path.join(MODELS_DIR,
                                'title_to_isbn.pkl'))

    # Reuse an already-loaded dataframe when provided to avoid duplicate RAM/disk I/O
    if books_df is not None:
        books = books_df
    else:
        books_path = _resolve_books_path()
        if not books_path:
            print("   ❌ Missing books dataset (books_clean.csv / books_clean.csv.gz)")
            return None, None, None, None, None, None
        books = pd.read_csv(books_path, low_memory=False)

    print(f"   ✅ Models loaded — {len(isbn_to_idx):,} books indexed")
    return tfidf, tfidf_matrix, books, isbn_to_idx, idx_to_isbn, title_to_isbn


# ══════════════════════════════════════════════════════
# STEP 7 — GET RECOMMENDATIONS BY ISBN
# ══════════════════════════════════════════════════════

def get_similar_books_by_isbn(isbn, tfidf_matrix, books,
                               isbn_to_idx, idx_to_isbn,
                               top_n=10):
    """
    Given a book's ISBN, return top_n most similar books.

    Algorithm:
    1. Look up the book's row index in the TF-IDF matrix
    2. Compute cosine similarity between that row and ALL other rows
    3. Sort by similarity score descending
    4. Return top_n results (excluding the input book itself)

    Args:
        isbn         : ISBN of the query book
        tfidf_matrix : Sparse TF-IDF matrix (books × features)
        books        : Books dataframe
        isbn_to_idx  : ISBN → matrix row index
        idx_to_isbn  : matrix row index → ISBN
        top_n        : Number of recommendations to return

    Returns:
        List of dicts with book info + similarity score
    """

    # ── Check ISBN exists ──────────────────────────
    if isbn not in isbn_to_idx:
        print(f"   ❌ ISBN '{isbn}' not found in index")
        return []

    # ── Get the book's vector ──────────────────────
    book_idx    = isbn_to_idx[isbn]
    book_vector = tfidf_matrix[book_idx]  # Shape: (1, num_features)

    # ── Compute similarity with ALL books ──────────
    # Returns array of shape (1, num_books)
    sim_scores = cosine_similarity(book_vector, tfidf_matrix).flatten()

    # ── Sort by score descending ───────────────────
    # argsort gives ascending, so we reverse with [::-1]
    sorted_indices = np.argsort(sim_scores)[::-1]

    # ── Build results list ─────────────────────────
    recommendations = []
    for idx in sorted_indices:
        # Skip the query book itself (similarity = 1.0)
        if idx == book_idx:
            continue

        candidate_isbn = idx_to_isbn[idx]

        # Get book details from dataframe
        book_row = books[books['isbn'] == candidate_isbn]
        if book_row.empty:
            continue

        book_data = book_row.iloc[0]
        recommendations.append({
            'isbn'      : candidate_isbn,
            'title'     : book_data['title'],
            'author'    : book_data['author'],
            'year'      : int(book_data['year']),
            'publisher' : book_data['publisher'],
            'image_url' : book_data.get('image_m', ''),
            'score'     : round(float(sim_scores[idx]), 4),
        })

        if len(recommendations) >= top_n:
            break

    return recommendations


# ══════════════════════════════════════════════════════
# STEP 8 — GET RECOMMENDATIONS BY TITLE
# ══════════════════════════════════════════════════════

def get_similar_books_by_title(title, tfidf_matrix, books,
                                isbn_to_idx, idx_to_isbn,
                                title_to_isbn, top_n=10):
    """
    Given a book title string, return similar books.
    Handles partial/fuzzy title matching.

    Args:
        title : Title string to search for

    Returns:
        Tuple: (query_book_info, list of recommendations)
    """
    title_lower = title.lower().strip()

    # ── Exact title match ──────────────────────────
    if title_lower in title_to_isbn:
        isbn = title_to_isbn[title_lower]
        query_book = books[books['isbn'] == isbn].iloc[0].to_dict()
        recs = get_similar_books_by_isbn(
            isbn, tfidf_matrix, books,
            isbn_to_idx, idx_to_isbn, top_n
        )
        return query_book, recs

    # ── Partial title match (contains search) ──────
    matches = books[
        books['title'].str.lower().str.contains(title_lower, na=False)
    ]

    if matches.empty:
        print(f"   ❌ No book found with title containing '{title}'")
        return None, []

    # Take the first match
    best_match  = matches.iloc[0]
    isbn        = best_match['isbn']
    query_book  = best_match.to_dict()

    print(f"   📖 Matched: '{best_match['title']}'")

    recs = get_similar_books_by_isbn(
        isbn, tfidf_matrix, books,
        isbn_to_idx, idx_to_isbn, top_n
    )
    return query_book, recs


# ══════════════════════════════════════════════════════
# STEP 9 — SEARCH BOOKS (for search bar)
# ══════════════════════════════════════════════════════

def search_books(query, books, top_n=20):
    """
    Search books by title or author — used by the search bar.
    Returns matching books sorted by relevance.

    This is a simple string match search.
    In Phase 7 we connect this to the Flask /search route.
    """
    query_lower = query.lower().strip()

    if not query_lower:
        return []

    # Search in title and author columns
    title_mask  = books['title'].str.lower().str.contains(
                      query_lower, na=False)
    author_mask = books['author'].str.lower().str.contains(
                      query_lower, na=False)

    results = books[title_mask | author_mask].copy()

    # Sort: exact title matches first, then partial
    results['exact_match'] = results['title'].str.lower() == query_lower
    results = results.sort_values('exact_match', ascending=False)

    # Return as list of dicts
    return results.head(top_n)[[
        'isbn', 'title', 'author', 'year', 'publisher', 'image_m'
    ]].to_dict('records')


# ══════════════════════════════════════════════════════
# STEP 10 — PRINT RECOMMENDATIONS (helper for testing)
# ══════════════════════════════════════════════════════

def print_recommendations(query_book, recommendations):
    """Pretty-print recommendations to terminal."""

    if query_book:
        print(f"\n{'='*55}")
        print(f"  📖 Query Book:")
        print(f"     Title  : {str(query_book.get('title',''))[:50]}")
        print(f"     Author : {query_book.get('author','')}")
        print(f"     ISBN   : {query_book.get('isbn','')}")
        print(f"{'='*55}")

    if not recommendations:
        print("  ❌ No recommendations found.")
        return

    print(f"\n  🎯 Top {len(recommendations)} Similar Books:\n")
    for i, book in enumerate(recommendations, 1):
        print(f"  {i:>2}. [{book['score']:.4f}] "
              f"{book['title'][:45]:<45}")
        print(f"       by {book['author']}")
    print()