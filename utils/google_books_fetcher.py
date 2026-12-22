# utils/google_books_fetcher.py
# Fetch book data from Google Books API

import requests
import os
import pandas as pd
from dotenv import load_dotenv
import time
from typing import List, Dict, Optional
import json

# Load environment variables
load_dotenv()

API_KEY = os.getenv('GOOGLE_BOOKS_API_KEY')
GOOGLE_BOOKS_API_URL = 'https://www.googleapis.com/books/v1/volumes'

# Rate limiting
REQUEST_DELAY = 0.1  # seconds between requests
REQUESTS_PER_BATCH = 40  # requests before delay


class GoogleBooksFetcher:
    """
    Fetches book data from Google Books API.
    Handles rate limiting, error handling, and data processing.
    """

    def __init__(self, api_key: str):
        """
        Initialize fetcher with API key.
        
        Args:
            api_key: Google Books API key
        """
        self.api_key = api_key
        self.base_url = GOOGLE_BOOKS_API_URL
        self.session = requests.Session()
        self.request_count = 0
        self.books_data = []

    def search_books(self, query: str, max_results: int = 40) -> List[Dict]:
        """
        Search for books on Google Books.
        
        Args:
            query: Search query (title, author, keyword)
            max_results: Maximum results to return (1-40)
        
        Returns:
            List of book dictionaries
        """
        try:
            params = {
                'q': query,
                'maxResults': min(max_results, 40),
                'key': self.api_key,
                'fields': 'items(volumeInfo,saleInfo,accessInfo)'
            }

            print(f"🔍 Searching: {query}")
            response = self.session.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()
            books = []

            if 'items' in data:
                for item in data['items']:
                    book = self._extract_book_info(item)
                    if book:
                        books.append(book)

            print(f"   Found {len(books)} books")
            self._handle_rate_limiting()

            return books

        except requests.exceptions.RequestException as e:
            print(f"❌ Error searching: {e}")
            return []

    def search_by_author(self, author: str, max_results: int = 20) -> List[Dict]:
        """
        Search for books by author.
        
        Args:
            author: Author name
            max_results: Maximum results
        
        Returns:
            List of books by author
        """
        query = f'inauthor:{author}'
        return self.search_books(query, max_results)

    def search_by_title(self, title: str, max_results: int = 10) -> List[Dict]:
        """
        Search for books by title.
        
        Args:
            title: Book title
            max_results: Maximum results
        
        Returns:
            List of matching books
        """
        query = f'intitle:{title}'
        return self.search_books(query, max_results)

    def search_by_isbn(self, isbn: str) -> Optional[Dict]:
        """
        Search for book by ISBN (most accurate).
        
        Args:
            isbn: ISBN number
        
        Returns:
            Book dictionary or None
        """
        try:
            params = {
                'q': f'isbn:{isbn}',
                'key': self.api_key,
                'fields': 'items(volumeInfo,saleInfo,accessInfo)'
            }

            response = self.session.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()

            data = response.json()

            if 'items' in data and len(data['items']) > 0:
                book = self._extract_book_info(data['items'][0])
                self._handle_rate_limiting()
                return book

            return None

        except requests.exceptions.RequestException as e:
            print(f"❌ Error fetching ISBN {isbn}: {e}")
            return None

    def _extract_book_info(self, item: Dict) -> Optional[Dict]:
        """
        Extract relevant book information from API response.
        
        Args:
            item: Item from Google Books API response
        
        Returns:
            Cleaned book dictionary
        """
        try:
            volume_info = item.get('volumeInfo', {})
            sale_info = item.get('saleInfo', {})
            access_info = item.get('accessInfo', {})

            # Extract basic info
            title = volume_info.get('title', 'Unknown')
            authors = volume_info.get('authors', ['Unknown'])
            author = ', '.join(authors) if authors else 'Unknown'
            publisher = volume_info.get('publisher', 'Unknown')
            published_date = volume_info.get('publishedDate', '')
            year = int(published_date[:4]) if published_date else None

            # Extract ISBN
            isbn = None
            identifiers = volume_info.get('industryIdentifiers', [])
            for identifier in identifiers:
                if identifier.get('type') == 'ISBN_13':
                    isbn = identifier.get('identifier')
                    break
                elif identifier.get('type') == 'ISBN_10' and not isbn:
                    isbn = identifier.get('identifier')

            if not isbn:
                return None  # Skip books without ISBN

            # Extract other info
            description = volume_info.get('description', '')[:500]  # Limit to 500 chars
            page_count = volume_info.get('pageCount', 0)
            categories = volume_info.get('categories', [])
            category = categories[0] if categories else 'General'
            language = volume_info.get('language', 'en')

            # Extract image URL
            image_url = None
            image_links = volume_info.get('imageLinks', {})
            if image_links:
                image_url = image_links.get('thumbnail') or image_links.get('smallThumbnail')

            # Extract price info
            list_price = sale_info.get('listPrice', {})
            price = list_price.get('amount', 0)
            currency = list_price.get('currencyCode', 'USD')

            # Availability
            available_for_sale = sale_info.get('saleability', 'NOT_FOR_SALE')
            free_ebook = access_info.get('pdf', {}).get('isAvailable', False)

            # Get preview/info links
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
                'price': price,
                'currency': currency,
                'available_for_sale': available_for_sale,
                'free_ebook': free_ebook,
                'preview_link': preview_link,
                'info_link': info_link,
                'average_rating': volume_info.get('averageRating', 0),
                'ratings_count': volume_info.get('ratingsCount', 0)
            }

        except Exception as e:
            print(f"⚠️  Error extracting book info: {e}")
            return None

    def _handle_rate_limiting(self):
        """
        Handle API rate limiting.
        Google Books API allows ~100 requests per second.
        """
        self.request_count += 1

        if self.request_count % REQUESTS_PER_BATCH == 0:
            print(f"⏳ Rate limiting... ({self.request_count} requests)")
            time.sleep(REQUEST_DELAY * REQUESTS_PER_BATCH)

    def fetch_popular_books(self, categories: List[str] = None) -> List[Dict]:
        """
        Fetch popular books from various categories.
        
        Args:
            categories: List of categories to fetch (e.g., ['fantasy', 'mystery'])
        
        Returns:
            List of popular books
        """
        if categories is None:
            categories = [
                'Fantasy',
                'Science Fiction',
                'Mystery',
                'Romance',
                'Horror',
                'Adventure',
                'Thriller',
                'Historical Fiction',
                'Literary Fiction',
                'Non-Fiction'
            ]

        all_books = []

        for category in categories:
            print(f"\n📚 Fetching {category} books...")
            
            # Search for books in category
            books = self.search_books(
                query=f'subject:{category}',
                max_results=40
            )

            all_books.extend(books)
            print(f"   Total so far: {len(all_books)} books")

        return all_books

    def save_to_csv(self, books: List[Dict], filename: str = 'books_from_google.csv'):
        """
        Save fetched books to CSV file.
        
        Args:
            books: List of book dictionaries
            filename: Output CSV filename
        """
        try:
            df = pd.DataFrame(books)
            filepath = f'data/{filename}'
            
            # Create data directory if it doesn't exist
            os.makedirs('data', exist_ok=True)
            
            df.to_csv(filepath, index=False)
            print(f"\n✅ Saved {len(books)} books to {filepath}")
            
            return filepath

        except Exception as e:
            print(f"❌ Error saving to CSV: {e}")
            return None

    def save_to_json(self, books: List[Dict], filename: str = 'books_from_google.json'):
        """
        Save fetched books to JSON file.
        
        Args:
            books: List of book dictionaries
            filename: Output JSON filename
        """
        try:
            filepath = f'data/{filename}'
            
            # Create data directory if it doesn't exist
            os.makedirs('data', exist_ok=True)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(books, f, indent=2, ensure_ascii=False)
            
            print(f"\n✅ Saved {len(books)} books to {filepath}")
            
            return filepath

        except Exception as e:
            print(f"❌ Error saving to JSON: {e}")
            return None

    def close(self):
        """Close session."""
        self.session.close()