# rebuild_data.py
# Rebuilds the 3 deleted files the ML models need:
#   data/books_clean.csv, data/ratings_clean.csv, data/books_cbf.csv
# It does NOT retrain anything: your existing models/*.pkl files are kept,
# and the script verifies the rebuilt order matches them.
#
# BEFORE RUNNING: put Books.csv and Ratings.csv (Book-Crossing dataset) in data/
# Usage:  python rebuild_data.py            (uses ./data)
#         python rebuild_data.py some\dir   (custom data folder)

import os
import sys
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, 'data')
MODELS_DIR = os.path.join(BASE_DIR, 'models')


def clean_books(path):
    print("📚 Cleaning Books...")
    books = pd.read_csv(path, encoding='latin-1', on_bad_lines='skip',
                        low_memory=False)
    books = books.rename(columns={
        'ISBN': 'isbn', 'Book-Title': 'title', 'Book-Author': 'author',
        'Year-Of-Publication': 'year', 'Publisher': 'publisher',
        'Image-URL-M': 'image_m'})
    books = books.dropna(subset=['isbn', 'title', 'author'])
    books['year'] = pd.to_numeric(books['year'], errors='coerce')
    books['year'] = books['year'].where(
        (books['year'] >= 1800) & (books['year'] <= 2024), other=np.nan)
    books['publisher'] = books['publisher'].fillna('Unknown Publisher')
    books['author'] = books['author'].fillna('Unknown Author')
    books['year'] = books['year'].fillna(0).astype(int)
    books['image_m'] = books['image_m'].fillna('')
    for col in ('title', 'author', 'publisher'):
        books[col] = books[col].str.strip()
    books = books.drop_duplicates(subset=['isbn'], keep='first')
    books = books[['isbn', 'title', 'author', 'year', 'publisher', 'image_m']]
    print(f"   ✅ {len(books):,} books")
    return books


def clean_ratings(path):
    print("⭐ Cleaning Ratings...")
    r = pd.read_csv(path, encoding='latin-1', on_bad_lines='skip',
                    low_memory=False)
    r = r.rename(columns={'User-ID': 'user_id', 'ISBN': 'isbn',
                          'Book-Rating': 'rating'})
    r = r[r['rating'] > 0]
    r = r.drop_duplicates(subset=['user_id', 'isbn'], keep='first')
    uc = r['user_id'].value_counts()
    r = r[r['user_id'].isin(uc[uc >= 10].index)]
    bc = r['isbn'].value_counts()
    r = r[r['isbn'].isin(bc[bc >= 10].index)]
    print(f"   ✅ {len(r):,} ratings")
    return r


def build_cbf_books(books):
    """Same text-feature step used when the TF-IDF model was built."""
    print("🔨 Building books_cbf.csv...")
    b = books.copy()
    b['title'] = b['title'].fillna('').str.lower().str.strip()
    b['author'] = b['author'].fillna('').str.lower().str.strip()
    b['publisher'] = b['publisher'].fillna('').str.lower().str.strip()
    b['text_features'] = (b['title'] + ' ' + b['title'] + ' ' +
                          b['author'] + ' ' + b['publisher'])
    b = b[b['text_features'].str.strip() != ''].reset_index(drop=True)
    print(f"   ✅ {len(b):,} books")
    return b


def verify_against_models(cbf_books):
    """Rebuilt row order must match the saved TF-IDF matrix."""
    path = os.path.join(MODELS_DIR, 'idx_to_isbn.pkl')
    if not os.path.exists(path):
        print("   ⚠️  idx_to_isbn.pkl not found - skipping verification")
        return
    import joblib
    idx_to_isbn = joblib.load(path)
    rebuilt = list(cbf_books['isbn'])
    saved = [idx_to_isbn[i] for i in range(len(idx_to_isbn))]
    if rebuilt == saved:
        print("   ✅ VERIFIED: matches your saved TF-IDF model exactly")
    else:
        same = sum(1 for a, b in zip(rebuilt, saved) if a == b)
        print(f"   ❌ MISMATCH: rebuilt={len(rebuilt):,} saved={len(saved):,}, "
              f"{same:,} rows identical.")
        print("      Raw files differ from the original dataset version.")
        print("      Fix: rebuild the model with  python utils/content_based.py")


def main():
    bpath = os.path.join(DATA_DIR, 'Books.csv')
    rpath = os.path.join(DATA_DIR, 'Ratings.csv')
    for p in (bpath, rpath):
        if not os.path.exists(p):
            print(f"❌ Missing {p}\n   Download the Book-Crossing dataset "
                  "(Books.csv, Ratings.csv) into the data folder first.")
            sys.exit(1)

    books = clean_books(bpath)
    ratings = clean_ratings(rpath)
    cbf = build_cbf_books(books)

    books.to_csv(os.path.join(DATA_DIR, 'books_clean.csv'), index=False)
    ratings.to_csv(os.path.join(DATA_DIR, 'ratings_clean.csv'), index=False)
    cbf.to_csv(os.path.join(DATA_DIR, 'books_cbf.csv'), index=False)
    print("\n💾 Saved books_clean.csv, ratings_clean.csv, books_cbf.csv")

    verify_against_models(cbf)
    print("\n✅ Done. Now run: python app.py")


if __name__ == '__main__':
    main()
