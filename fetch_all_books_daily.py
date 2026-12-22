# fetch_all_books_daily.py
# FIXED - Use Open Library (FREE, UNLIMITED) + Firebase

import os
import sys
from dotenv import load_dotenv
import requests
import json
from datetime import datetime

load_dotenv()

# Initialize Firebase
import firebase_admin
from firebase_admin import db as firebase_db, credentials

if not os.path.exists('firebase-key.json'):
    print("❌ firebase-key.json not found!")
    sys.exit(1)

firebase_url = os.getenv('FIREBASE_DATABASE_URL')
if not firebase_url:
    print("❌ FIREBASE_DATABASE_URL not set")
    sys.exit(1)

try:
    cred = credentials.Certificate('firebase-key.json')
    firebase_admin.initialize_app(cred, {'databaseURL': firebase_url})
    print("✅ Firebase initialized")
except:
    pass

from app import app, db as flask_db
from models import Book


class OpenLibraryFetcher:
    """Fetch from Open Library (FREE, UNLIMITED)."""
    
    def __init__(self):
        self.books_saved = 0
        self.books_skipped = 0
        self.seen_isbns = set()
    
    def fetch_from_open_library(self, subject: str, limit: int = 100):
        """
        Fetch books from Open Library by subject.
        FREE and UNLIMITED - no API key needed!
        """
        try:
            subject_slug = subject.replace(' ', '_').lower()
            url = f"https://openlibrary.org/subjects/{subject_slug}.json"
            params = {'limit': min(limit, 1000)}
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            books = []
            
            if 'works' in data:
                for work in data['works'][:limit]:
                    isbn = work.get('key', '').replace('/works/', '')
                    
                    if not isbn or isbn in self.seen_isbns:
                        self.books_skipped += 1
                        continue
                    
                    self.seen_isbns.add(isbn)
                    
                    authors = work.get('authors', [])
                    author = authors[0]['name'] if authors else 'Unknown'
                    
                    cover_id = work.get('cover_id')
                    image_url = None
                    if cover_id:
                        image_url = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"
                    
                    book = {
                        'isbn': isbn,
                        'title': work.get('title', 'Unknown'),
                        'author': author,
                        'publisher': 'Unknown',
                        'year': work.get('first_publish_year'),
                        'image_url': image_url,
                        'description': work.get('description', ''),
                        'category': subject,
                        'language': 'en',
                        'average_rating': work.get('ratings_average', 0),
                        'ratings_count': work.get('ratings_count', 0),
                        'fetched_at': datetime.utcnow().isoformat(),
                        'last_updated': datetime.utcnow().isoformat(),
                        'source': 'openlibrary'
                    }
                    
                    # Save to Firebase
                    self._save_to_firebase(isbn, book)
                    self.books_saved += 1
                    books.append(book)
            
            return len(books)
        
        except Exception as e:
            print(f"   ⚠️  Error: {e}")
            return 0
    
    def _save_to_firebase(self, isbn: str, book: dict):
        """Save to Firebase."""
        try:
            ref = firebase_db.reference(f'books/{isbn}')
            ref.set(book)
        except:
            pass
    
    def fetch_all_subjects(self):
        """Fetch from all subjects."""
        
        subjects = [
            'fiction', 'non-fiction', 'mystery', 'romance', 'science fiction',
            'fantasy', 'horror', 'thriller', 'adventure', 'young adult',
            'children', 'biography', 'history', 'poetry', 'drama',
            'self-help', 'business', 'technology', 'cooking', 'travel',
            'art', 'music', 'sports', 'education', 'religion',
            'science', 'mathematics', 'philosophy', 'psychology', 'sociology',
            'economics', 'politics', 'law', 'medicine', 'nursing',
            'engineering', 'architecture', 'design', 'photography', 'film',
            'literature', 'classic', 'contemporary', 'magical realism', 'historical fiction'
        ]
        
        print("\n" + "="*80)
        print("   📚 OPEN LIBRARY FETCHER (FREE & UNLIMITED)")
        print("="*80)
        print(f"\n🔍 Subjects: {len(subjects)}")
        print(f"📄 Books per subject: 100")
        print(f"📊 Expected books: ~{len(subjects) * 100:,}")
        print("\n" + "-"*80)
        
        for idx, subject in enumerate(subjects, 1):
            print(f"\n[{idx}/{len(subjects)}] {subject.upper()}")
            count = self.fetch_from_open_library(subject, limit=100)
            print(f"   ✅ Added {count} books")
        
        print(f"\n✅ Fetch complete!")
        print(f"   Total saved: {self.books_saved:,}")
        print(f"   Skipped: {self.books_skipped:,}")


def load_firebase_to_local_db():
    """Load Firebase books to local database."""
    
    print("\n" + "="*80)
    print("   📥 LOADING FIREBASE → LOCAL DATABASE")
    print("="*80)
    
    try:
        ref = firebase_db.reference('books')
        books_data = ref.get()
        
        if not books_data:
            print("❌ No books in Firebase")
            return 0
        
        print(f"\n📂 Found {len(books_data):,} books in Firebase")
        
        with app.app_context():
            added = 0
            updated = 0
            
            for idx, (isbn, book_data) in enumerate(books_data.items()):
                try:
                    existing = Book.query.filter_by(isbn=isbn).first()
                    
                    if existing:
                        existing.title = book_data.get('title', existing.title)
                        existing.author = book_data.get('author', existing.author)
                        existing.average_rating = float(book_data.get('average_rating', 0)) or 0
                        existing.ratings_count = int(book_data.get('ratings_count', 0)) or 0
                        updated += 1
                    else:
                        book = Book(
                            isbn=isbn,
                            title=book_data.get('title', ''),
                            author=book_data.get('author', ''),
                            year=int(book_data['year']) if book_data.get('year') else None,
                            publisher=book_data.get('publisher', ''),
                            image_url=book_data.get('image_url'),
                            description=book_data.get('description', ''),
                            category=book_data.get('category', 'General'),
                            language=book_data.get('language', 'en'),
                            page_count=book_data.get('page_count', 0),
                            average_rating=float(book_data.get('average_rating', 0)) or 0,
                            ratings_count=int(book_data.get('ratings_count', 0)) or 0
                        )
                        
                        flask_db.session.add(book)
                        added += 1
                    
                    if (idx + 1) % 500 == 0:
                        flask_db.session.commit()
                        print(f"   ✅ Processed {idx + 1:,} books")
                
                except Exception as e:
                    continue
            
            flask_db.session.commit()
        
        print(f"\n✅ Loading complete!")
        print(f"   New books added: {added:,}")
        print(f"   Existing updated: {updated:,}")
        
        with app.app_context():
            total = Book.query.count()
            print(f"   Total in local DB: {total:,}")
        
        return added + updated
    
    except Exception as e:
        print(f"❌ Error: {e}")
        return 0


def main():
    """Main execution."""
    
    print("\n" + "="*80)
    print("   🚀 BOOKAI - COMPLETE BOOK FETCHER")
    print("="*80)
    
    # Fetch from Open Library
    print("\n📍 STEP 1: Fetching from Open Library (FREE, UNLIMITED)...")
    fetcher = OpenLibraryFetcher()
    fetcher.fetch_all_subjects()
    
    # Load to database
    print("\n📍 STEP 2: Loading to local database...")
    loaded = load_firebase_to_local_db()
    
    # Summary
    print("\n" + "="*80)
    print("   ✅ COMPLETE!")
    print("="*80)
    print(f"\n📚 Books fetched and stored:")
    print(f"   Source: Open Library (FREE, UNLIMITED) ✅")
    print(f"   Firebase: Cloud storage active ✅")
    print(f"   Local DB: {loaded:,} books loaded ✅")
    print(f"   Cost: $0.00 forever ✅")


if __name__ == '__main__':
    main()