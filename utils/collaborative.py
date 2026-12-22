# utils/collaborative.py
# Collaborative Filtering using ALS (Implicit library).
# Recommends books based on similar users' reading patterns.

import pandas as pd
import numpy as np
import scipy.sparse as sparse
import joblib
import os
import sys

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR   = os.path.join(BASE_DIR, 'data')
MODELS_DIR = os.path.join(BASE_DIR, 'models')


# ══════════════════════════════════════════════════════
# STEP 1 — LOAD CLEAN RATINGS
# ══════════════════════════════════════════════════════

def load_ratings_for_cf():
    """
    Load clean ratings data for collaborative filtering.
    We use ratings_clean.csv which has:
    - Only explicit ratings (1–10)
    - Users with min 10 ratings
    - Books with min 10 ratings
    """
    print("📂 Loading clean ratings for collaborative filtering...")

    ratings = pd.read_csv(
        os.path.join(DATA_DIR, 'ratings_clean.csv'),
        low_memory=False
    )

    print(f"   ✅ Loaded {len(ratings):,} ratings")
    print(f"   👥 Unique users : {ratings['user_id'].nunique():,}")
    print(f"   📚 Unique books : {ratings['isbn'].nunique():,}")

    return ratings


# ══════════════════════════════════════════════════════
# STEP 2 — ENCODE USER AND BOOK IDs
# ══════════════════════════════════════════════════════

def encode_ids(ratings):
    """
    Convert user_id and isbn strings into integer indices.

    Why? Sparse matrix rows/columns need integer indices.
    user_id values like 276725 won't work as row numbers
    directly — we map them to 0, 1, 2, 3...

    Returns:
        ratings   : dataframe with new user_idx and book_idx columns
        user_enc  : dict {user_id → user_idx}
        user_dec  : dict {user_idx → user_id}
        book_enc  : dict {isbn → book_idx}
        book_dec  : dict {book_idx → isbn}
    """
    print("\n🔢 Encoding user and book IDs...")

    # Get unique users and books
    unique_users = ratings['user_id'].unique()
    unique_books = ratings['isbn'].unique()

    # Create encoding maps
    user_enc = {uid: idx for idx, uid in enumerate(unique_users)}
    user_dec = {idx: uid for uid, idx in user_enc.items()}
    book_enc = {isbn: idx for idx, isbn in enumerate(unique_books)}
    book_dec = {idx: isbn for isbn, idx in book_enc.items()}

    # Add encoded columns to ratings
    ratings = ratings.copy()
    ratings['user_idx'] = ratings['user_id'].map(user_enc)
    ratings['book_idx'] = ratings['isbn'].map(book_enc)

    n_users = len(unique_users)
    n_books = len(unique_books)

    print(f"   ✅ Encoding complete")
    print(f"   👥 Total users : {n_users:,}")
    print(f"   📚 Total books : {n_books:,}")
    print(f"   🔢 Matrix size : {n_users:,} × {n_books:,}")

    return ratings, user_enc, user_dec, book_enc, book_dec


# ══════════════════════════════════════════════════════
# STEP 3 — BUILD SPARSE USER-BOOK MATRIX
# ══════════════════════════════════════════════════════

def build_sparse_matrix(ratings, user_enc, book_enc):
    """
    Build a sparse user-book interaction matrix.

    Matrix format: CSR (Compressed Sparse Row)
    - Efficient for row slicing (getting one user's ratings)
    - Standard format for collaborative filtering

    Shape: (n_users × n_books)
    Values: rating scores (1.0 – 10.0)

    Sparsity example:
    If 50,000 users × 30,000 books = 1.5B cells
    But only 285,000 ratings exist
    → 99.98% of cells are zero (very sparse!)
    """
    print("\n🔨 Building sparse user-book matrix...")

    n_users = len(user_enc)
    n_books = len(book_enc)

    # Build COO matrix then convert to CSR
    # COO = (values, (row_indices, col_indices))
    sparse_matrix = sparse.csr_matrix(
        (
            ratings['rating'].astype(np.float32),   # Values
            (ratings['user_idx'], ratings['book_idx'])  # Coordinates
        ),
        shape=(n_users, n_books)
    )

    # Sparsity calculation
    total_cells    = n_users * n_books
    filled_cells   = sparse_matrix.nnz
    sparsity       = (1 - filled_cells / total_cells) * 100

    print(f"   ✅ Sparse matrix built!")
    print(f"   📐 Shape    : {sparse_matrix.shape}")
    print(f"   💾 Non-zero : {filled_cells:,} ratings stored")
    print(f"   🕳️  Sparsity : {sparsity:.2f}% empty")
    print(f"   💡 Memory   : {sparse_matrix.data.nbytes / (1024*1024):.1f} MB")
    print(f"      (vs ~{total_cells * 4 / (1024**3):.0f} GB dense)")

    return sparse_matrix


# ══════════════════════════════════════════════════════
# STEP 4 — ANALYSE MATRIX STATISTICS
# ══════════════════════════════════════════════════════

def analyse_matrix(sparse_matrix, ratings):
    """
    Print useful statistics about the user-book matrix.
    These insights guide our model hyperparameter choices.
    """
    print("\n📊 User-Book Matrix Analysis:")
    print("─" * 45)

    # Ratings per user
    user_counts = ratings['user_idx'].value_counts()
    print(f"   Ratings per user:")
    print(f"     Min    : {user_counts.min()}")
    print(f"     Max    : {user_counts.max():,}")
    print(f"     Mean   : {user_counts.mean():.1f}")
    print(f"     Median : {user_counts.median():.0f}")

    # Ratings per book
    book_counts = ratings['book_idx'].value_counts()
    print(f"\n   Ratings per book:")
    print(f"     Min    : {book_counts.min()}")
    print(f"     Max    : {book_counts.max():,}")
    print(f"     Mean   : {book_counts.mean():.1f}")
    print(f"     Median : {book_counts.median():.0f}")

    # Rating value distribution
    print(f"\n   Rating distribution:")
    print(f"     Min rating : {ratings['rating'].min()}")
    print(f"     Max rating : {ratings['rating'].max()}")
    print(f"     Mean rating: {ratings['rating'].mean():.2f}")

    # Power users (top 5 most active)
    top_users = user_counts.head(5)
    print(f"\n   Top 5 most active users:")
    for uid, count in top_users.items():
        print(f"     User idx {uid:>6} → {count:>5} ratings")

    print("─" * 45)


# ══════════════════════════════════════════════════════
# STEP 5 — SAVE MATRIX AND ENCODINGS
# ══════════════════════════════════════════════════════

def save_cf_matrix(sparse_matrix, ratings,
                   user_enc, user_dec, book_enc, book_dec):
    """
    Save the sparse matrix and all encoding dictionaries.
    These are loaded in Checkpoint 9 to train the ALS model.
    """
    print("\n💾 Saving collaborative filtering matrix...")
    os.makedirs(MODELS_DIR, exist_ok=True)

    # Save sparse matrix in npz format (efficient for sparse data)
    sparse.save_npz(
        os.path.join(MODELS_DIR, 'user_book_matrix.npz'),
        sparse_matrix
    )

    # Save encoding dictionaries
    joblib.dump(user_enc, os.path.join(MODELS_DIR, 'user_enc.pkl'))
    joblib.dump(user_dec, os.path.join(MODELS_DIR, 'user_dec.pkl'))
    joblib.dump(book_enc, os.path.join(MODELS_DIR, 'book_enc.pkl'))
    joblib.dump(book_dec, os.path.join(MODELS_DIR, 'book_dec.pkl'))

    # Save encoded ratings (needed for training)
    ratings.to_csv(
        os.path.join(DATA_DIR, 'ratings_encoded.csv'), index=False
    )

    print("   ✅ Saved files:")
    saved = {
        'user_book_matrix.npz' : MODELS_DIR,
        'user_enc.pkl'         : MODELS_DIR,
        'user_dec.pkl'         : MODELS_DIR,
        'book_enc.pkl'         : MODELS_DIR,
        'book_dec.pkl'         : MODELS_DIR,
    }
    for fname, folder in saved.items():
        fpath = os.path.join(folder, fname)
        size  = os.path.getsize(fpath) / (1024*1024)
        print(f"      {fname:<30} ({size:.2f} MB)")


# ══════════════════════════════════════════════════════
# FULL PIPELINE
# ══════════════════════════════════════════════════════

def build_cf_matrix():
    """Run the complete matrix building pipeline."""

    print("\n" + "="*50)
    print("   🔨 BUILDING COLLABORATIVE FILTERING MATRIX")
    print("="*50)

    ratings = load_ratings_for_cf()

    ratings, user_enc, user_dec, book_enc, book_dec = encode_ids(ratings)

    sparse_matrix = build_sparse_matrix(ratings, user_enc, book_enc)

    analyse_matrix(sparse_matrix, ratings)

    save_cf_matrix(
        sparse_matrix, ratings,
        user_enc, user_dec, book_enc, book_dec
    )

    print("\n" + "="*50)
    print("   ✅ CF MATRIX BUILT & SAVED SUCCESSFULLY")
    print("="*50)

    return sparse_matrix, ratings, user_enc, user_dec, book_enc, book_dec


if __name__ == '__main__':
    build_cf_matrix()

# ══════════════════════════════════════════════════════
# STEP 6 — LOAD SAVED MATRIX
# ══════════════════════════════════════════════════════

def load_cf_matrix():
    """
    Load the saved sparse matrix and encodings from disk.
    Returns None values if files don't exist.
    """
    print("📂 Loading collaborative filtering matrix...")

    required = [
        'user_book_matrix.npz',
        'user_enc.pkl',
        'user_dec.pkl',
        'book_enc.pkl',
        'book_dec.pkl',
    ]

    for fname in required:
        fpath = os.path.join(MODELS_DIR, fname)
        if not os.path.exists(fpath):
            print(f"   ❌ Missing: {fname}")
            print("   Run build_cf_matrix() first!")
            return None, None, None, None, None

    sparse_matrix = sparse.load_npz(
        os.path.join(MODELS_DIR, 'user_book_matrix.npz')
    )
    user_enc = joblib.load(os.path.join(MODELS_DIR, 'user_enc.pkl'))
    user_dec = joblib.load(os.path.join(MODELS_DIR, 'user_dec.pkl'))
    book_enc = joblib.load(os.path.join(MODELS_DIR, 'book_enc.pkl'))
    book_dec = joblib.load(os.path.join(MODELS_DIR, 'book_dec.pkl'))

    print(f"   ✅ Matrix loaded: {sparse_matrix.shape}")
    return sparse_matrix, user_enc, user_dec, book_enc, book_dec


# ══════════════════════════════════════════════════════
# STEP 7 — TRAIN ALS MODEL
# ══════════════════════════════════════════════════════

def train_als_model(sparse_matrix, factors=50, regularization=0.01,
                    iterations=20, alpha=1.0):
    """
    Train the Implicit ALS model on the user-book matrix.

    The Implicit library expects:
    - Input matrix in shape (users × items)
    - Confidence values (not raw ratings)

    We convert ratings → confidence using: confidence = 1 + alpha * rating

    Args:
        sparse_matrix  : User-book CSR matrix
        factors        : Number of latent dimensions (default: 50)
        regularization : L2 penalty to prevent overfitting (default: 0.01)
        iterations     : Number of training epochs (default: 20)
        alpha          : Confidence scaling factor (default: 1.0)

    Returns:
        model : Trained implicit.als.AlternatingLeastSquares model
    """
    from implicit.als import AlternatingLeastSquares

    print("\n🧠 Training ALS Model...")
    print(f"   Factors        : {factors}")
    print(f"   Regularization : {regularization}")
    print(f"   Iterations     : {iterations}")
    print(f"   Alpha          : {alpha}")

    # ── Convert ratings to confidence ──────────────
    # Implicit library uses confidence-weighted matrix
    # Confidence = 1 + alpha * rating
    # Higher ratings → higher confidence
    confidence_matrix = sparse_matrix.copy()
    confidence_matrix.data = 1.0 + alpha * confidence_matrix.data

    print(f"\n   Training on {confidence_matrix.nnz:,} interactions...")
    print(f"   This may take 1–3 minutes...\n")

    # ── Initialize and train model ─────────────────
    model = AlternatingLeastSquares(
        factors=factors,
        regularization=regularization,
        iterations=iterations,
        calculate_training_loss=True,
        random_state=42
    )

    # Implicit expects items × users, so transpose
    model.fit(confidence_matrix.T)

    print(f"\n   ✅ Model trained successfully!")
    print(f"   User factors shape: {model.user_factors.shape}")
    print(f"   Item factors shape: {model.item_factors.shape}")

    return model


# ══════════════════════════════════════════════════════
# STEP 8 — GET RECOMMENDATIONS FOR A USER
# ══════════════════════════════════════════════════════

def get_user_recommendations(user_id, model, sparse_matrix,
                              user_enc, book_dec, books_df,
                              top_n=10, filter_already_rated=True):
    """
    Get personalized book recommendations for a specific user.

    Algorithm:
    1. Encode the user_id → user_idx
    2. Get the user's row from the sparse matrix
    3. Ask the model for top_n recommendations
    4. Decode book indices back to ISBNs
    5. Look up book metadata from books dataframe
    6. Filter out books the user already rated (optional)

    Args:
        user_id     : Original user ID from dataset
        model       : Trained ALS model
        sparse_matrix : User-book interaction matrix
        user_enc    : user_id → user_idx mapping
        book_dec    : book_idx → isbn mapping
        books_df    : Books dataframe with metadata
        top_n       : Number of recommendations to return
        filter_already_rated : Whether to exclude books user already rated

    Returns:
        List of dicts with book info + prediction score
    """

    # ── Check if user exists ───────────────────────
    if user_id not in user_enc:
        print(f"   ❌ User {user_id} not found in training data")
        return []

    user_idx = user_enc[user_id]

    # ── Get user's rating vector ───────────────────
    user_items = sparse_matrix[user_idx]

    # ── Get recommendations from model ─────────────
    # recommend() returns (item_ids, scores)
    # N=top_n*2 to have buffer after filtering
    ids, scores = model.recommend(
        userid=user_idx,
        user_items=user_items,
        N=top_n * 2,
        filter_already_liked_items=filter_already_rated
    )

    # ── Build results list ─────────────────────────
    recommendations = []
    for book_idx, score in zip(ids, scores):
        isbn = book_dec.get(book_idx)
        if not isbn:
            continue

        # Look up book details
        book_row = books_df[books_df['isbn'] == isbn]
        if book_row.empty:
            continue

        book_data = book_row.iloc[0]
        recommendations.append({
            'isbn'      : isbn,
            'title'     : book_data['title'],
            'author'    : book_data['author'],
            'year'      : int(book_data['year']),
            'publisher' : book_data['publisher'],
            'image_url' : book_data.get('image_m', ''),
            'score'     : round(float(score), 4),
        })

        if len(recommendations) >= top_n:
            break

    return recommendations


# ══════════════════════════════════════════════════════
# STEP 9 — GET SIMILAR USERS
# ══════════════════════════════════════════════════════

def get_similar_users(user_id, model, user_enc, user_dec, top_n=10):
    """
    Find users with similar taste to the given user.

    Uses cosine similarity between user latent factors.

    Args:
        user_id  : User ID to find similar users for
        model    : Trained ALS model
        user_enc : user_id → user_idx mapping
        user_dec : user_idx → user_id mapping
        top_n    : Number of similar users to return

    Returns:
        List of tuples: [(user_id, similarity_score), ...]
    """
    if user_id not in user_enc:
        print(f"   ❌ User {user_id} not found")
        return []

    user_idx = user_enc[user_id]

    # similar_users() returns (user_ids, scores)
    ids, scores = model.similar_users(user_idx, N=top_n + 1)

    # Filter out the query user itself (similarity = 1.0)
    similar = []
    for uid, score in zip(ids, scores):
        if uid == user_idx:
            continue
        similar.append((user_dec[uid], float(score)))

    return similar[:top_n]


# ══════════════════════════════════════════════════════
# STEP 10 — GET SIMILAR BOOKS (CF-based)
# ══════════════════════════════════════════════════════

def get_similar_books_cf(isbn, model, book_enc, book_dec,
                         books_df, top_n=10):
    """
    Find books similar to a given book using collaborative filtering.

    This is different from content-based similarity:
    - Content-based: "Books with similar titles/authors"
    - CF-based: "Books liked by similar users"

    Args:
        isbn     : ISBN of query book
        model    : Trained ALS model
        book_enc : isbn → book_idx mapping
        book_dec : book_idx → isbn mapping
        books_df : Books dataframe
        top_n    : Number of similar books to return

    Returns:
        List of dicts with book info + similarity score
    """
    if isbn not in book_enc:
        print(f"   ❌ ISBN '{isbn}' not in training data")
        return []

    book_idx = book_enc[isbn]

    # similar_items() returns (item_ids, scores)
    ids, scores = model.similar_items(book_idx, N=top_n + 1)

    recommendations = []
    for bid, score in zip(ids, scores):
        if bid == book_idx:  # Skip the query book itself
            continue

        similar_isbn = book_dec.get(bid)
        if not similar_isbn:
            continue

        book_row = books_df[books_df['isbn'] == similar_isbn]
        if book_row.empty:
            continue

        book_data = book_row.iloc[0]
        recommendations.append({
            'isbn'      : similar_isbn,
            'title'     : book_data['title'],
            'author'    : book_data['author'],
            'year'      : int(book_data['year']),
            'publisher' : book_data['publisher'],
            'image_url' : book_data.get('image_m', ''),
            'score'     : round(float(score), 4),
        })

        if len(recommendations) >= top_n:
            break

    return recommendations


# ══════════════════════════════════════════════════════
# STEP 11 — SAVE TRAINED MODEL
# ══════════════════════════════════════════════════════

def save_als_model(model):
    """Save the trained ALS model to disk."""
    print("\n💾 Saving ALS model...")
    os.makedirs(MODELS_DIR, exist_ok=True)

    model_path = os.path.join(MODELS_DIR, 'als_model.pkl')
    joblib.dump(model, model_path)

    size = os.path.getsize(model_path) / (1024*1024)
    print(f"   ✅ Model saved → als_model.pkl ({size:.1f} MB)")


# ══════════════════════════════════════════════════════
# FULL TRAINING PIPELINE
# ══════════════════════════════════════════════════════

def train_collaborative_model(factors=50, regularization=0.01,
                               iterations=20):
    """Run the complete collaborative filtering training pipeline."""

    print("\n" + "="*50)
    print("   🧠 TRAINING COLLABORATIVE FILTERING MODEL")
    print("="*50)

    # Load matrix
    (sparse_matrix, user_enc, user_dec,
     book_enc, book_dec) = load_cf_matrix()

    if sparse_matrix is None:
        print("❌ Matrix not found — run build_cf_matrix() first!")
        return None

    # Train model
    model = train_als_model(
        sparse_matrix,
        factors=factors,
        regularization=regularization,
        iterations=iterations
    )

    # Save model
    save_als_model(model)

    print("\n" + "="*50)
    print("   ✅ COLLABORATIVE MODEL TRAINED & SAVED")
    print("="*50)

    return model, sparse_matrix, user_enc, user_dec, book_enc, book_dec


if __name__ == '__main__':
    train_collaborative_model()