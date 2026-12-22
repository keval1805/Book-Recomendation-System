# utils/model_manager.py
# Central model loading and caching system.
# Ensures all models load once on startup and are reused across requests.

import os
import joblib
import pandas as pd
import scipy.sparse as sparse
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, 'models')
DATA_DIR = os.path.join(BASE_DIR, 'data')


class ModelManager:
    """
    Singleton model manager — loads all ML models once.
    Prevents reloading on every request.
    """

    _instance = None
    _models = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ModelManager, cls).__new__(cls)
        return cls._instance

    def load_all_models(self, verbose=True):
        """Load all trained ML models from disk."""

        if self._models is not None:
            if verbose:
                print("✅ Models already loaded in memory")
            return self._models

        if verbose:
            print("\n🔄 Loading all ML models...")
            start = datetime.now()

        models = {
            'status': 'loading',
            'errors': []
        }

        # ── Books Dataframe (load once & reuse) ────
        try:
            books_path = os.path.join(DATA_DIR, 'books_clean.csv')
            if not os.path.exists(books_path):
                books_path = os.path.join(DATA_DIR, 'books_clean.csv.gz')
            models['books'] = pd.read_csv(books_path, low_memory=False)
            # Make sure every book has a cover URL (Open Library fallback by ISBN)
            _b = models['books']
            _b['image_m'] = _b['image_m'].fillna('').astype(str).str.strip()
            _b['image_m'] = _b['image_m'].str.replace(r'^http://', 'https://', regex=True)
            _blank = _b['image_m'] == ''
            _b.loc[_blank, 'image_m'] = (
                'https://covers.openlibrary.org/b/isbn/'
                + _b.loc[_blank, 'isbn'].astype(str) + '-M.jpg?default=false')
            if verbose:
                print(f"   ✅ Books dataframe loaded "
                      f"({len(models['books']):,} books)")
        except Exception as e:
            models['errors'].append(f"Books: {e}")
            if verbose:
                print(f"   ⚠️  Books failed: {e}")

        # ── Content-Based Models ───────────────────
        try:
            from utils.content_based import load_cbf_models
            (tfidf, tfidf_matrix, cbf_books,
             isbn_to_idx, idx_to_isbn, title_to_isbn) = load_cbf_models(
                books_df=models.get('books')
            )

            models['tfidf'] = tfidf
            models['tfidf_matrix'] = tfidf_matrix
            models['cbf_books'] = cbf_books
            models['isbn_to_idx'] = isbn_to_idx
            models['idx_to_isbn'] = idx_to_isbn
            models['title_to_isbn'] = title_to_isbn

            if verbose:
                print("   ✅ Content-based models loaded")
        except Exception as e:
            models['errors'].append(f"CBF: {e}")
            if verbose:
                print(f"   ⚠️  CBF failed: {e}")

        # ── Collaborative Models ───────────────────
        try:
            from utils.collaborative import load_cf_matrix
            (cf_matrix, user_enc, user_dec,
             book_enc, book_dec) = load_cf_matrix()

            models['cf_matrix'] = cf_matrix
            models['user_enc'] = user_enc
            models['user_dec'] = user_dec
            models['book_enc'] = book_enc
            models['book_dec'] = book_dec

            if verbose:
                print("   ✅ Collaborative matrix loaded")
        except Exception as e:
            models['errors'].append(f"CF Matrix: {e}")
            if verbose:
                print(f"   ⚠️  CF Matrix failed: {e}")

        # ── ALS Model ──────────────────────────────
        try:
            als_path = os.path.join(MODELS_DIR, 'als_model.pkl')
            if os.path.exists(als_path):
                models['als_model'] = joblib.load(als_path)
                if verbose:
                    print("   ✅ ALS model loaded")
            else:
                models['errors'].append("ALS model not found")
                if verbose:
                    print("   ⚠️  ALS model not found")
        except Exception as e:
            models['errors'].append(f"ALS: {e}")
            if verbose:
                print(f"   ⚠️  ALS failed: {e}")

        # ── Ratings Dataframe ──────────────────────
        try:
            ratings_path = os.path.join(DATA_DIR, 'ratings_clean.csv')
            models['ratings'] = pd.read_csv(ratings_path, low_memory=False)
            if verbose:
                print(f"   ✅ Ratings loaded "
                      f"({len(models['ratings']):,} ratings)")
        except Exception as e:
            models['errors'].append(f"Ratings: {e}")
            if verbose:
                print(f"   ⚠️  Ratings failed: {e}")

        # ── Initialize Chatbot ─────────────────────
        try:
            if 'books' in models:
                from utils.ai_features import BookChatbot
                models['chatbot'] = BookChatbot(
                    models['books'],
                    ratings_df=models.get('ratings')
                )
                if verbose:
                    print("   ✅ Chatbot initialized")
        except Exception as e:
            models['errors'].append(f"Chatbot: {e}")
            if verbose:
                print(f"   ⚠️  Chatbot failed: {e}")

        # ── Set status ─────────────────────────────
        models['status'] = 'ready'
        if models['errors']:
            models['status'] = 'partial'

        elapsed = (datetime.now() - start).total_seconds()

        if verbose:
            print(f"\n{'='*50}")
            print(f"   📊 MODEL LOAD SUMMARY")
            print(f"{'='*50}")
            print(f"   Status       : {models['status'].upper()}")
            loaded_count = len([k for k in models.keys()
                                if k not in ['status', 'errors']])
            print(f"   Models loaded: {loaded_count}")
            print(f"   Load time    : {elapsed:.2f}s")
            if models['errors']:
                print(f"   Errors       : {len(models['errors'])}")
            print(f"{'='*50}\n")

        self._models = models
        return models

    def get_models(self):
        """Return cached models or load if not loaded."""
        if self._models is None:
            return self.load_all_models(verbose=False)
        return self._models

    def reload(self):
        """Force reload all models."""
        self._models = None
        return self.load_all_models(verbose=True)

    def health_check(self):
        """Return health status of all models."""
        if self._models is None:
            return {'status': 'not_loaded', 'models': 0}

        return {
            'status': self._models.get('status', 'unknown'),
            'models_loaded': len([k for k in self._models.keys()
                                if k not in ['status', 'errors']]),
            'books_indexed': len(self._models.get('books', [])),
            'errors': self._models.get('errors', [])
        }
