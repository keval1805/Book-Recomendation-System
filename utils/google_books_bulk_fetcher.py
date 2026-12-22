# utils/google_books_bulk_fetcher.py
# Advanced bulk fetching from Google Books API

import requests
import pandas as pd
import os
import time
import json
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from dotenv import load_dotenv
import sqlite3

load_dotenv()

API_KEY = os.getenv('GOOGLE_BOOKS_API_KEY')
GOOGLE_BOOKS_API_URL = 'https://www.googleapis.com/books/v1/volumes'


class GoogleBooksBulkFetcher:
    """
    Advanced bulk fetcher for Google Books API.
    Handles:
    - Multiple search strategies (author, keyword, category)
    - Rate limiting and retry logic
    - Data deduplication
    - Progress tracking
    - Error handling and recovery
    """

    def __init__(self, api_key: str, cache_file: str = 'data/books_cache.json'):
        """
        Initialize bulk fetcher.
        
        Args:
            api_key: Google Books API key
            cache_file: File to cache fetched books
        """
        self.api_key = api_key
        self.base_url = GOOGLE_BOOKS_API_URL
        self.session = requests.Session()
        self.cache_file = cache_file
        self.fetched_isbns = set()  # Track fetched ISBN to avoid duplicates
        self.failed_queries = []
        self.request_count = 0
        self.start_time = None
        
        # Load cache if exists
        self._load_cache()

    def _load_cache(self):
        """Load previously fetched ISBNs from cache."""
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, 'r') as f:
                    data = json.load(f)
                    self.fetched_isbns = set(data.get('fetched_isbns', []))
                    print(f"✅ Loaded cache: {len(self.fetched_isbns)} books cached")
            except Exception as e:
                print(f"⚠️  Error loading cache: {e}")

    def _save_cache(self):
        """Save fetched ISBNs to cache."""
        try:
            data = {
                'fetched_isbns': list(self.fetched_isbns),
                'timestamp': datetime.now().isoformat()
            }
            os.makedirs('data', exist_ok=True)
            with open(self.cache_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            print(f"⚠️  Error saving cache: {e}")

    def fetch_books_bulk(self, 
                        categories: Dict[str, List[str]], 
                        books_per_category: int = 500) -> pd.DataFrame:
        """
        Fetch books from multiple categories with different search strategies.
        
        Args:
            categories: Dict of category names and search terms
            books_per_category: Target number of books per category
        
        Returns:
            DataFrame with all fetched books
        """
        
        all_books = []
        
        for category, search_terms in categories.items():
            print(f"\n{'='*60}")
            print(f"📚 Fetching {category}")
            print(f"{'='*60}")
            
            category_books = []
            
            for term in search_terms:
                if len(category_books) >= books_per_category:
                    break
                
                # Search with pagination
                for start_index in range(0, books_per_category, 40):
                    if len(category_books) >= books_per_category:
                        break
                    
                    books = self._search_with_pagination(
                        query=term,
                        start_index=start_index,
                        max_results=40
                    )
                    
                    # Remove duplicates
                    new_books = [b for b in books 
                               if b['isbn'] not in self.fetched_isbns]
                    
                    category_books.extend(new_books)
                    
                    # Update cache
                    for book in new_books:
                        self.fetched_isbns.add(book['isbn'])
                    
                    print(f"   {term}: {len(category_books)} books")
            
            all_books.extend(category_books[:books_per_category])
            self._save_cache()
        
        return pd.DataFrame(all_books)

    def _search_with_pagination(self, 
                               query: str, 
                               start_index: int = 0,
                               max_results: int = 40) -> List[Dict]:
        """
        Search with pagination support.
        
        Args:
            query: Search query
            start_index: Start index for pagination
            max_results: Max results per page
        
        Returns:
            List of books
        """
        
        try:
            params = {
                'q': query,
                'startIndex': start_index,
                'maxResults': max_results,
                'key': self.api_key,
                'fields': 'items(volumeInfo,saleInfo,accessInfo)'
            }
            
            response = self.session.get(
                self.base_url, 
                params=params, 
                timeout=10
            )
            response.raise_for_status()
            
            data = response.json()
            books = []
            
            if 'items' in data:
                for item in data['items']:
                    book = self._extract_book_info(item)
                    if book and book['isbn'] not in self.fetched_isbns:
                        books.append(book)
            
            self._handle_rate_limiting()
            return books
            
        except requests.exceptions.RequestException as e:
            print(f"❌ Search error for '{query}': {e}")
            self.failed_queries.append(query)
            return []

    def _extract_book_info(self, item: Dict) -> Optional[Dict]:
        """
        Extract book information from API response.
        
        Args:
            item: Item from API response
        
        Returns:
            Clean book dictionary
        """
        
        try:
            volume_info = item.get('volumeInfo', {})
            sale_info = item.get('saleInfo', {})
            access_info = item.get('accessInfo', {})

            # Extract ISBN (critical)
            isbn = None
            identifiers = volume_info.get('industryIdentifiers', [])
            for identifier in identifiers:
                if identifier.get('type') == 'ISBN_13':
                    isbn = identifier.get('identifier')
                    break
                elif identifier.get('type') == 'ISBN_10' and not isbn:
                    isbn = identifier.get('identifier')

            if not isbn:
                return None

            # Extract basic info
            title = volume_info.get('title', '')
            authors = volume_info.get('authors', [])
            author = ', '.join(authors) if authors else 'Unknown'
            
            if not title or title == 'Unknown':
                return None

            publisher = volume_info.get('publisher', 'Unknown')
            published_date = volume_info.get('publishedDate', '')
            year = None
            
            if published_date:
                try:
                    year = int(published_date[:4])
                except:
                    year = None

            # Extract additional info
            description = volume_info.get('description', '')[:300]
            page_count = volume_info.get('pageCount', 0)
            categories = volume_info.get('categories', [])
            category = categories[0] if categories else 'General'
            language = volume_info.get('language', 'en')

            # Image URL
            image_url = None
            image_links = volume_info.get('imageLinks', {})
            if image_links:
                image_url = image_links.get('thumbnail') or \
                           image_links.get('smallThumbnail')

            if not image_url:
                return None  # Skip books without images

            # Rating info
            average_rating = volume_info.get('averageRating', 0)
            ratings_count = volume_info.get('ratingsCount', 0)

            # Price info
            list_price = sale_info.get('listPrice', {})
            price = list_price.get('amount', 0)
            currency = list_price.get('currencyCode', 'USD')

            # Availability
            available_for_sale = sale_info.get('saleability', 'NOT_FOR_SALE')
            free_ebook = access_info.get('pdf', {}).get('isAvailable', False)

            # Links
            preview_link = volume_info.get('previewLink', '')
            info_link = volume_info.get('infoLink', '')

            return {
                'isbn': isbn,
                'title': title,
                'author': author,
                'publisher': publisher,
                'year': year,
                'description': description,
                'category': category,
                'language': language,
                'page_count': page_count,
                'image_url': image_url,
                'average_rating': average_rating,
                'ratings_count': ratings_count,
                'price': price,
                'currency': currency,
                'available_for_sale': available_for_sale,
                'free_ebook': free_ebook,
                'preview_link': preview_link,
                'info_link': info_link,
                'fetched_at': datetime.now().isoformat()
            }

        except Exception as e:
            return None

    def _handle_rate_limiting(self):
        """Handle API rate limiting."""
        self.request_count += 1
        
        if self.request_count % 50 == 0:
            print(f"⏳ Rate limiting... ({self.request_count} requests made)")
            time.sleep(1)  # 1 second pause every 50 requests
        else:
            time.sleep(0.1)  # 100ms between each request

    def save_to_csv(self, df: pd.DataFrame, filename: str = 'books_bulk.csv') -> str:
        """Save to CSV."""
        os.makedirs('data', exist_ok=True)
        filepath = f'data/{filename}'
        df.to_csv(filepath, index=False)
        print(f"✅ Saved {len(df)} books to {filepath}")
        return filepath

    def close(self):
        """Close session."""
        self.session.close()