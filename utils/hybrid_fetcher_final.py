# utils/hybrid_fetcher_final.py
# Hybrid fetcher: Open Library (FREE) + Google Books (optional)

import requests
import pandas as pd
import os
from typing import List, Dict
from dotenv import load_dotenv
import time

load_dotenv()

GOOGLE_API_KEY = os.getenv('GOOGLE_BOOKS_API_KEY', '')


class HybridFetcher:
    """
    Hybrid fetcher using:
    1. Open Library (FREE, unlimited, no API key needed)
    2. Google Books (optional enrichment, within free tier)
    """
    
    def __init__(self):
        self.books = []
        self.google_requests = 0
        self.google_limit = 900  # Conservative limit
    
    # ============ STRATEGY 1: Open Library (PRIMARY) ============
    
    def fetch_from_open_library(self, subject: str, limit: int = 100) -> List[Dict]:
        """
        Fetch books from Open Library (FREE, unlimited).
        
        Args:
            subject: Book subject (e.g., 'fantasy', 'science-fiction')
            limit: Books to fetch per subject
        
        Returns:
            List of books
        """
        
        print(f"   📚 Open Library: {subject}")
        
        try:
            # Format subject for Open Library
            subject_slug = subject.replace(' ', '_').lower()
            
            url = f"https://openlibrary.org/subjects/{subject_slug}.json"
            params = {
                'limit': min(limit, 1000),
                'offset': 0
            }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            books = []
            
            if 'works' in data:
                for work in data['works'][:limit]:
                    book = self._parse_open_library_work(work, subject)
                    if book:
                        books.append(book)
            
            print(f"      ✅ Found {len(books)} books")
            return books
        
        except Exception as e:
            print(f"      ⚠️  Error: {e}")
            return []
    
    def _parse_open_library_work(self, work: Dict, category: str) -> Dict:
        """Parse Open Library work data."""
        
        try:
            authors = work.get('authors', [])
            author = authors[0]['name'] if authors else 'Unknown'
            
            # Get cover image
            cover_id = work.get('cover_id')
            image_url = None
            if cover_id:
                image_url = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg"
            
            return {
                'isbn': work.get('key', '').replace('/works/', ''),
                'title': work.get('title', 'Unknown'),
                'author': author,
                'publisher': 'Unknown',
                'year': work.get('first_publish_year'),
                'image_url': image_url,
                'description': work.get('description', ''),
                'category': category,
                'language': 'en',
                'average_rating': work.get('ratings_average', 0),
                'ratings_count': work.get('ratings_count', 0),
                'source': 'openlibrary'
            }
        
        except Exception as e:
            return None
    
    # ============ STRATEGY 2: Google Books (OPTIONAL ENRICHMENT) ============
    
    def enrich_with_google_books(self, books_df: pd.DataFrame) -> pd.DataFrame:
        """
        Optionally enrich books with Google Books data (ratings, descriptions).
        Only uses Google API if key exists and within quota.
        
        Args:
            books_df: DataFrame from Open Library
        
        Returns:
            Enriched DataFrame
        """
        
        if not GOOGLE_API_KEY:
            print("   ⚠️  No Google API key - skipping enrichment")
            return books_df
        
        print("\n   🔄 Enriching with Google Books data (optional)...")
        
        enriched_count = 0
        
        for idx, row in books_df.iterrows():
            if self.google_requests >= self.google_limit:
                print(f"      (Quota reached - processed {enriched_count} enrichments)")
                break
            
            # Only enrich if missing good data
            if pd.isna(row['average_rating']) or row['average_rating'] == 0:
                google_book = self._search_google_books(row['title'], row['author'])
                
                if google_book:
                    # Update with better Google data
                    books_df.at[idx, 'average_rating'] = google_book.get('average_rating', 0)
                    books_df.at[idx, 'ratings_count'] = google_book.get('ratings_count', 0)
                    books_df.at[idx, 'description'] = google_book.get('description', '')
                    books_df.at[idx, 'source'] = 'hybrid'
                    enriched_count += 1
            
            if (idx + 1) % 50 == 0:
                print(f"      {idx + 1}/{len(books_df)} processed...")
        
        print(f"      ✅ Enriched {enriched_count} books")
        return books_df
    
    def _search_google_books(self, title: str, author: str) -> Dict:
        """Search Google Books for enrichment data."""
        
        try:
            query = f"{title} {author}"
            
            params = {
                'q': query,
                'maxResults': 1,
                'key': GOOGLE_API_KEY,
                'fields': 'items(volumeInfo)'
            }
            
            response = requests.get(
                'https://www.googleapis.com/books/v1/volumes',
                params=params,
                timeout=5
            )
            
            if response.status_code == 403:
                # Stop trying if we get 403
                self.google_limit = 0
                return None
            
            if response.status_code == 200:
                self.google_requests += 1
                data = response.json()
                
                if 'items' in data and len(data['items']) > 0:
                    volume_info = data['items'][0].get('volumeInfo', {})
                    
                    return {
                        'average_rating': volume_info.get('averageRating', 0),
                        'ratings_count': volume_info.get('ratingsCount', 0),
                        'description': volume_info.get('description', '')
                    }
            
            return None
        
        except Exception as e:
            return None
    
    # ============ MAIN WORKFLOW ============
    
    def fetch_all_hybrid(self, categories: List[str], books_per_category: int = 100) -> pd.DataFrame:
        """
        Fetch from Open Library + optional Google Books enrichment.
        
        Args:
            categories: List of categories to fetch
            books_per_category: Books per category
        
        Returns:
            Combined DataFrame
        """
        
        all_books = []
        seen_titles = set()
        
        print("\n" + "="*70)
        print("   📚 HYBRID BOOK FETCHER (Open Library + Google Books)")
        print("="*70)
        
        # PHASE 1: Fetch from Open Library (FREE, unlimited)
        print("\n🔄 PHASE 1: Fetching from Open Library (FREE)")
        print("-" * 70)
        
        for category in categories:
            print(f"\n{category.upper()}")
            
            books = self.fetch_from_open_library(
                subject=category,
                limit=books_per_category
            )
            
            for book in books:
                title_lower = book['title'].lower()
                if title_lower not in seen_titles:
                    all_books.append(book)
                    seen_titles.add(title_lower)
        
        df = pd.DataFrame(all_books)
        
        print(f"\n✅ Phase 1 Complete!")
        print(f"   Books from Open Library: {len(df):,}")
        
        # PHASE 2: Optional Google Books enrichment
        if GOOGLE_API_KEY:
            print("\n🔄 PHASE 2: Enriching with Google Books (optional)")
            print("-" * 70)
            
            df = self.enrich_with_google_books(df)
        else:
            print("\n⚠️  No Google API key - using Open Library data only")
            print("   (This is perfectly fine! Open Library has good data)")
        
        return df
    
    def get_stats(self) -> Dict:
        """Get fetcher statistics."""
        return {
            'google_requests_used': self.google_requests,
            'google_requests_available': max(0, self.google_limit - self.google_requests)
        }