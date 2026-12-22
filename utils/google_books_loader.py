# utils/google_books_loader.py
# Load Google Books API data and process it

import pandas as pd
import os
from .google_books_fetcher import GoogleBooksFetcher
from dotenv import load_dotenv

load_dotenv()


class GoogleBooksDataLoader:
    """
    Load and manage book data from Google Books API.
    """

    def __init__(self, api_key: str = None):
        """
        Initialize loader.
        
        Args:
            api_key: Google Books API key
        """
        self.api_key = api_key or os.getenv('GOOGLE_BOOKS_API_KEY')
        self.fetcher = GoogleBooksFetcher(self.api_key)
        self.books_df = None

    def fetch_all_books(self, num_categories: int = 5) -> pd.DataFrame:
        """
        Fetch books from multiple categories.
        
        Args:
            num_categories: Number of categories to fetch
        
        Returns:
            DataFrame with all books
        """
        categories = [
            'Fantasy',
            'Science Fiction',
            'Mystery',
            'Romance',
            'Horror'
        ][:num_categories]

        print(f"\n🔄 Fetching books from {len(categories)} categories...")
        all_books = self.fetcher.fetch_popular_books(categories)

        print(f"\n📊 Total books fetched: {len(all_books)}")

        # Convert to DataFrame
        self.books_df = pd.DataFrame(all_books)

        return self.books_df

    def fetch_by_search(self, query: str, max_results: int = 100) -> pd.DataFrame:
        """
        Fetch books by search query.
        
        Args:
            query: Search query
            max_results: Maximum results to fetch
        
        Returns:
            DataFrame with search results
        """
        print(f"\n🔍 Searching for: {query}")

        all_books = []
        
        # Fetch multiple pages
        for i in range(0, max_results, 40):
            books = self.fetcher.search_books(query, max_results=40)
            all_books.extend(books)
            
            if len(all_books) >= max_results:
                break

        self.books_df = pd.DataFrame(all_books[:max_results])
        print(f"✅ Found {len(self.books_df)} books")

        return self.books_df

    def clean_data(self) -> pd.DataFrame:
        """
        Clean and validate book data.
        
        Returns:
            Cleaned DataFrame
        """
        if self.books_df is None or self.books_df.empty:
            print("❌ No data to clean")
            return None

        print("\n🧹 Cleaning data...")

        # Remove duplicates by ISBN
        self.books_df = self.books_df.drop_duplicates(subset=['isbn'])
        print(f"   Removed duplicates: {len(self.books_df)} books remain")

        # Remove rows with missing critical fields
        self.books_df = self.books_df.dropna(subset=['title', 'author', 'isbn'])
        print(f"   Removed incomplete records: {len(self.books_df)} books remain")

        # Remove books without images
        self.books_df = self.books_df[self.books_df['image_url'].notna()]
        print(f"   Removed books without images: {len(self.books_df)} books remain")

        # Filter by year (keep books from 1950 onwards)
        self.books_df = self.books_df[(self.books_df['year'] >= 1950) | 
                                     (self.books_df['year'].isna())]
        print(f"   Filtered by year: {len(self.books_df)} books remain")

        print(f"✅ Data cleaning complete: {len(self.books_df)} books")

        return self.books_df

    def save_books(self, format: str = 'csv') -> str:
        """
        Save books to file.
        
        Args:
            format: 'csv' or 'json'
        
        Returns:
            Filepath
        """
        if self.books_df is None or self.books_df.empty:
            print("❌ No data to save")
            return None

        if format == 'csv':
            return self.fetcher.save_to_csv(
                self.books_df.to_dict('records'),
                'books_google.csv'
            )
        elif format == 'json':
            return self.fetcher.save_to_json(
                self.books_df.to_dict('records'),
                'books_google.json'
            )

        return None

    def load_from_file(self, filepath: str) -> pd.DataFrame:
        """
        Load books from saved file.
        
        Args:
            filepath: Path to CSV or JSON file
        
        Returns:
            DataFrame
        """
        try:
            if filepath.endswith('.csv'):
                self.books_df = pd.read_csv(filepath)
            elif filepath.endswith('.json'):
                self.books_df = pd.read_json(filepath)
            
            print(f"✅ Loaded {len(self.books_df)} books from {filepath}")
            return self.books_df

        except Exception as e:
            print(f"❌ Error loading file: {e}")
            return None

    def get_books_by_category(self, category: str) -> pd.DataFrame:
        """
        Get books by category.
        
        Args:
            category: Category name
        
        Returns:
            Filtered DataFrame
        """
        if self.books_df is None:
            return None

        filtered = self.books_df[
            self.books_df['category'].str.lower() == category.lower()
        ]

        return filtered

    def get_sample(self, n: int = 10) -> pd.DataFrame:
        """
        Get sample of books.
        
        Args:
            n: Number of samples
        
        Returns:
            Sample DataFrame
        """
        if self.books_df is None:
            return None

        return self.books_df.head(n)

    def get_statistics(self) -> dict:
        """
        Get statistics about loaded books.
        
        Returns:
            Statistics dictionary
        """
        if self.books_df is None or self.books_df.empty:
            return {}

        return {
            'total_books': len(self.books_df),
            'unique_authors': self.books_df['author'].nunique(),
            'unique_publishers': self.books_df['publisher'].nunique(),
            'unique_categories': self.books_df['category'].nunique(),
            'year_range': f"{self.books_df['year'].min()} - {self.books_df['year'].max()}",
            'avg_rating': self.books_df['average_rating'].mean(),
            'books_with_images': self.books_df['image_url'].notna().sum(),
            'books_free': self.books_df['free_ebook'].sum()
        }