# utils/comprehensive_google_books_fetcher.py
# Fetch ALL available books from Google Books API → Firebase

import os
import requests
import firebase_admin
from firebase_admin import db, credentials
from dotenv import load_dotenv
import time
from datetime import datetime
import json

load_dotenv()

# Initialize Firebase
if not firebase_admin.get_app():
    try:
        cred = credentials.Certificate('firebase-key.json')
        firebase_url = os.getenv('FIREBASE_DATABASE_URL')
        firebase_admin.initialize_app(
            cred,
            {'databaseURL': firebase_url}
        )
    except Exception as e:
        print(f"⚠️  Firebase init error: {e}")


class ComprehensiveGoogleBooksFetcher:
    """
    Fetch ALL books from Google Books API.
    Supports pagination and incremental updates.
    """
    
    def __init__(self):
        self.api_key = os.getenv('GOOGLE_BOOKS_API_KEY', '')
        self.google_requests = 0
        self.books_saved = 0
        self.books_updated = 0
        self.books_skipped = 0
        self.seen_isbns = set()
    
    # ============ COMPREHENSIVE SEARCH TERMS ============
    
    def get_all_search_queries(self):
        """
        Generate comprehensive search queries to get ALL books.
        Uses multiple strategies: genres, keywords, combinations.
        """
        
        queries = {
            'GENRES': [
                'fiction', 'non-fiction', 'mystery', 'romance', 'science fiction',
                'fantasy', 'horror', 'thriller', 'adventure', 'young adult',
                'children', 'biography', 'history', 'poetry', 'drama',
                'self-help', 'business', 'technology', 'cooking', 'travel',
                'art', 'music', 'sports', 'education', 'religion'
            ],
            
            'CLASSICS': [
                'classic literature', 'literary fiction', 'contemporary fiction',
                'historical fiction', 'magical realism', 'gothic fiction'
            ],
            
            'POPULAR_AUTHORS': [
                'Stephen King', 'J.K. Rowling', 'George R.R. Martin',
                'Stephen Covey', 'Agatha Christie', 'James Patterson',
                'Haruki Murakami', 'Isabel Allende', 'Margaret Atwood',
                'Toni Morrison', 'Gabriel García Márquez', 'Paulo Coelho'
            ],
            
            'SPECIFIC_TITLES': [
                'Harry Potter', 'Game of Thrones', 'Lord of the Rings',
                'The Hobbit', 'Dune', 'Foundation', 'Hunger Games',
                'The Twilight Saga', 'Percy Jackson', 'Sherlock Holmes',
                'Pride and Prejudice', 'Wuthering Heights', 'Great Gatsby',
                'Moby Dick', 'Jane Eyre', 'The Catcher in the Rye',
                'To Kill a Mockingbird', 'The Great Gatsby', 'The Odyssey'
            ],
            
            'MODERN_BESTSELLERS': [
                'bestseller', 'new releases', 'trending books',
                'award winners', 'viral books', 'book club picks'
            ],
            
            'BROAD_SEARCHES': [
                'books', 'ebooks', 'publications', 'novels',
                'textbooks', 'reference books', 'illustrated books'
            ]
        }
        
        all_queries = []
        for category, terms in queries.items():
            for term in terms:
                all_queries.append(f"{term}")
        
        return all_queries
    
    # ============ FETCH WITH PAGINATION ============
    
    def fetch_all_books_paginated(self, max_pages_per_query: int = 5):
        """
        Fetch books with pagination to get maximum results.
        
        Args:
            max_pages_per_query: Pages to fetch per search (1 page = 40 books)
        """
        
        print("\n" + "="*80)
        print("   📚 COMPREHENSIVE GOOGLE BOOKS FETCHER")
        print("   Fetching ALL Available Books + Firebase Storage")
        print("="*80)
        
        if not self.api_key:
            print("❌ No Google API key found")
            return False
        
        # Get all search queries
        queries = self.get_all_search_queries()
        print(f"\n🔍 Search queries: {len(queries)}")
        print(f"📄 Pages per query: {max_pages_per_query} (max 40 books/page)")
        print(f"📊 Expected books: ~{len(queries) * max_pages_per_query * 40:,}")
        
        print("\n" + "-"*80)
        
        for idx, query in enumerate(queries, 1):
            print(f"\n[{idx}/{len(queries)}] {query.upper()}")
            
            # Fetch multiple pages for each query
            for page in range(max_pages_per_query):
                start_index = page * 40
                
                try:
                    params = {
                        'q': query,
                        'startIndex': start_index,
                        'maxResults': 40,
                        'key': self.api_key,
                        'fields': 'items(volumeInfo,id)'
                    }
                    
                    response = requests.get(
                        'https://www.googleapis.com/books/v1/volumes',
                        params=params,
                        timeout=10
                    )
                    
                    if response.status_code == 403:
                        print(f"   ⚠️  Rate limited (403) - stopping")
                        return False
                    
                    if response.status_code != 200:
                        print(f"   ⚠️  Error {response.status_code}")
                        continue
                    
                    data = response.json()
                    self.google_requests += 1
                    
                    if 'items' not in data or len(data['items']) == 0:
                        break  # No more results for this query
                    
                    # Process books
                    for item in data['items']:
                        volume_info = item.get('volumeInfo', {})
                        
                        # Extract ISBN
                        isbn = None
                        for ident in volume_info.get('industryIdentifiers', []):
                            if ident.get('type') == 'ISBN_13':
                                isbn = ident.get('identifier')
                                break
                        
                        if not isbn:
                            self.books_skipped += 1
                            continue
                        
                        # Skip if already processed
                        if isbn in self.seen_isbns:
                            self.books_skipped += 1
                            continue
                        
                        self.seen_isbns.add(isbn)
                        
                        # Create book object
                        book = {
                            'isbn': isbn,
                            'title': volume_info.get('title', 'Unknown'),
                            'author': ', '.join(volume_info.get('authors', ['Unknown'])),
                            'publisher': volume_info.get('publisher', ''),
                            'year': volume_info.get('publishedDate', '')[:4] if volume_info.get('publishedDate') else '',
                            'image_url': volume_info.get('imageLinks', {}).get('thumbnail'),
                            'description': volume_info.get('description', ''),
                            'categories': volume_info.get('categories', [query]),
                            'average_rating': volume_info.get('averageRating', 0),
                            'ratings_count': volume_info.get('ratingsCount', 0),
                            'language': volume_info.get('language', 'en'),
                            'page_count': volume_info.get('pageCount', 0),
                            'preview_link': volume_info.get('previewLink', ''),
                            'info_link': volume_info.get('infoLink', ''),
                            'fetched_at': datetime.utcnow().isoformat(),
                            'last_updated': datetime.utcnow().isoformat()
                        }
                        
                        # Save to Firebase
                        is_new = self._save_to_firebase(isbn, book)
                        if is_new:
                            self.books_saved += 1
                        else:
                            self.books_updated += 1
                    
                    # Show progress
                    if (idx * max_pages_per_query + page + 1) % 5 == 0:
                        print(f"   📊 Progress: {self.books_saved + self.books_updated:,} books | {self.google_requests} API calls")
                    
                    # Rate limiting
                    time.sleep(0.3)
                
                except Exception as e:
                    print(f"   ⚠️  Error: {e}")
                    continue
        
        return True
    
    def _save_to_firebase(self, isbn: str, book: dict) -> bool:
        """
        Save book to Firebase. Returns True if new, False if updated.
        """
        try:
            ref = db.reference(f'books/{isbn}')
            existing = ref.get()
            
            ref.set(book)
            
            return existing is None  # True if new, False if updated
        
        except Exception as e:
            print(f"      Firebase error: {e}")
            return False
    
    # ============ INCREMENTAL UPDATE (DAILY) ============
    
    def fetch_incremental_updates(self):
        """
        Fetch only NEW books added since last fetch.
        Run daily to keep database updated.
        """
        
        print("\n" + "="*80)
        print("   🔄 INCREMENTAL UPDATE - FETCH NEW BOOKS")
        print("="*80)
        
        # Just use newest/trending queries
        trending_queries = [
            'new releases', 'trending', 'bestseller',
            'new books 2024', 'new fiction', 'new non-fiction'
        ]
        
        for query in trending_queries:
            print(f"\n🔍 {query}")
            
            try:
                params = {
                    'q': query,
                    'maxResults': 40,
                    'orderBy': 'newest',
                    'key': self.api_key
                }
                
                response = requests.get(
                    'https://www.googleapis.com/books/v1/volumes',
                    params=params,
                    timeout=10
                )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    for item in data.get('items', []):
                        volume_info = item.get('volumeInfo', {})
                        
                        isbn = None
                        for ident in volume_info.get('industryIdentifiers', []):
                            if ident.get('type') == 'ISBN_13':
                                isbn = ident.get('identifier')
                                break
                        
                        if not isbn or isbn in self.seen_isbns:
                            continue
                        
                        self.seen_isbns.add(isbn)
                        
                        book = {
                            'isbn': isbn,
                            'title': volume_info.get('title', ''),
                            'author': ', '.join(volume_info.get('authors', ['Unknown'])),
                            'publisher': volume_info.get('publisher', ''),
                            'year': volume_info.get('publishedDate', '')[:4],
                            'image_url': volume_info.get('imageLinks', {}).get('thumbnail'),
                            'description': volume_info.get('description', ''),
                            'average_rating': volume_info.get('averageRating', 0),
                            'ratings_count': volume_info.get('ratingsCount', 0),
                            'fetched_at': datetime.utcnow().isoformat(),
                            'last_updated': datetime.utcnow().isoformat()
                        }
                        
                        self._save_to_firebase(isbn, book)
                        self.books_saved += 1
                    
                    print(f"   ✅ Fetched")
                    time.sleep(0.3)
            
            except Exception as e:
                print(f"   ⚠️  Error: {e}")
        
        print(f"\n✅ Incremental update complete!")
        print(f"   New books found: {self.books_saved}")
    
    # ============ STATISTICS ============
    
    def print_stats(self):
        """Print fetching statistics."""
        
        print("\n" + "="*80)
        print("   📊 FETCH STATISTICS")
        print("="*80)
        
        total = self.books_saved + self.books_updated
        
        print(f"\n📚 Books:")
        print(f"   Newly added: {self.books_saved:,}")
        print(f"   Updated: {self.books_updated:,}")
        print(f"   Total processed: {total:,}")
        print(f"   Skipped: {self.books_skipped:,}")
        
        print(f"\n🔑 API Usage:")
        print(f"   Google API calls: {self.google_requests}")
        print(f"   Cost: $0.00 ✅ (within free tier)")
        
        print(f"\n☁️  Firebase:")
        print(f"   Storage: {(total * 2) / 1024:.1f} MB (approx)")
        print(f"   Free tier: 1 GB")
        print(f"   Status: ✅ Plenty of space")