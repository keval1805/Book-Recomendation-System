# utils/ai_features.py
# AI-powered features: chatbot and mood-based recommendations.

import pandas as pd
import numpy as np
import os
import sys
import re
from collections import Counter

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')


# ══════════════════════════════════════════════════════
# MOOD MAPPING
# ══════════════════════════════════════════════════════

MOOD_KEYWORDS = {
    'happy': {
        'keywords': ['happy', 'excited', 'joyful', 'cheerful', 'fun', 'laugh',
                     'comedy', 'hilarious', 'funny'],
        'description': 'Feel-good and uplifting',
        'recommended_authors': ['Janet Evanovich', 'Sophie Kinsella', 'Terry Pratchett']
    },
    'sad': {
        'keywords': ['sad', 'depressed', 'lonely', 'heartbreak', 'loss', 'grief',
                     'melancholy', 'tearful'],
        'description': 'Emotional and cathartic',
        'recommended_authors': ['Jojo Moyes', 'Khaled Hosseini', 'John Grisham']
    },
    'anxious': {
        'keywords': ['anxious', 'worried', 'stressed', 'tense', 'nervous', 'scared',
                     'fear', 'thriller'],
        'description': 'Gripping page-turners',
        'recommended_authors': ['Stephen King', 'Lee Child', 'Paula Hawkins']
    },
    'relaxed': {
        'keywords': ['relaxed', 'calm', 'peaceful', 'cozy', 'comfort', 'escape',
                     'fantasy', 'comfort read'],
        'description': 'Immersive and escapist',
        'recommended_authors': ['J.R.R. Tolkien', 'Brandon Sanderson', 'Neil Gaiman']
    },
    'curious': {
        'keywords': ['curious', 'learning', 'mystery', 'discover', 'science',
                     'mystery', 'puzzle', 'detective'],
        'description': 'Thought-provoking and intriguing',
        'recommended_authors': ['Agatha Christie', 'Dan Brown', 'Sherlock Holmes']
    },
    'adventurous': {
        'keywords': ['adventure', 'action', 'explore', 'travel', 'epic', 'quest',
                     'journey', 'expedition'],
        'description': 'Epic and thrilling',
        'recommended_authors': ['J.K. Rowling', 'Rick Riordan', 'George R.R. Martin']
    }
}


# ══════════════════════════════════════════════════════
# DETECT MOOD FROM TEXT
# ══════════════════════════════════════════════════════

def detect_mood(text):
    """
    Detect mood from user input text.
    
    Returns:
        tuple: (mood_name, confidence_score)
    """
    text_lower = text.lower()

    # Count keyword matches for each mood
    mood_scores = {}

    for mood, data in MOOD_KEYWORDS.items():
        matches = sum(1 for keyword in data['keywords']
                     if keyword in text_lower)
        mood_scores[mood] = matches

    # Get highest scoring mood
    if not any(mood_scores.values()):
        return 'curious', 0.3  # Default to curious

    best_mood = max(mood_scores, key=mood_scores.get)
    max_score = mood_scores[best_mood]
    confidence = min(max_score / 3.0, 1.0)  # Normalize to 0-1

    return best_mood, confidence


# ══════════════════════════════════════════════════════
# GET MOOD-BASED RECOMMENDATIONS
# ══════════════════════════════════════════════════════

def get_mood_recommendations(mood, books_df, top_n=10, ratings_df=None):
    """
    Get book recommendations based on detected mood.
    
    Args:
        mood      : Mood name (e.g., 'happy', 'sad')
        books_df  : Books dataframe
        top_n     : Number of recommendations
        ratings_df: Optional cached ratings dataframe
    
    Returns:
        List of book recommendations matching the mood
    """

    if mood not in MOOD_KEYWORDS:
        mood = 'curious'

    mood_data = MOOD_KEYWORDS[mood]

    # Filter books by matching author recommendations
    recommended_books = books_df[
        books_df['author'].isin(mood_data['recommended_authors'])
    ]

    if len(recommended_books) < top_n:
        # If not enough, just return popular books
        ratings = ratings_df if ratings_df is not None else pd.read_csv(
            os.path.join(DATA_DIR, 'ratings_clean.csv'),
            low_memory=False
        )
        popular_isbns = (
            ratings.groupby('isbn')
                   .size()
                   .nlargest(top_n)
                   .index
        )
        recommended_books = books_df[books_df['isbn'].isin(popular_isbns)]

    results = recommended_books.head(top_n)[[
        'isbn', 'title', 'author', 'year', 'publisher', 'image_m'
    ]].to_dict('records')

    return results, mood_data['description']


# ══════════════════════════════════════════════════════
# SIMPLE CHATBOT
# ══════════════════════════════════════════════════════

class BookChatbot:
    """Simple rule-based chatbot for book recommendations."""

    def __init__(self, books_df, ratings_df=None):
        self.books = books_df
        self.ratings = ratings_df
        self.conversation_history = []

    def respond(self, user_message):
        """
        Generate a chatbot response to user message.
        
        Args:
            user_message : User's text input
        
        Returns:
            Dict with: {
                'response': chatbot reply text,
                'mood': detected mood,
                'recommendations': list of books,
                'confidence': how confident the bot is
            }
        """

        self.conversation_history.append({
            'role': 'user',
            'content': user_message
        })

        # Detect mood
        mood, confidence = detect_mood(user_message)

        # Generate response
        mood_data = MOOD_KEYWORDS[mood]

        if confidence > 0.5:
            response = f"I sense you're feeling {mood}. "
            response += f"I'd recommend {mood_data['description']} books. "
            response += "Here are some suggestions:"
        else:
            response = "I'd be happy to recommend some books for you! "
            response += "Here are some great reads:"

        # Get recommendations
        recommendations, _ = get_mood_recommendations(
            mood, self.books, top_n=5, ratings_df=self.ratings
        )

        self.conversation_history.append({
            'role': 'assistant',
            'content': response
        })

        return {
            'response': response,
            'mood': mood,
            'confidence': confidence,
            'recommendations': recommendations,
            'mood_description': mood_data['description']
        }

    def get_history(self):
        """Return conversation history."""
        return self.conversation_history

    def reset(self):
        """Clear conversation history."""
        self.conversation_history = []


# ══════════════════════════════════════════════════════
# SEARCH-ENHANCED RESPONSES
# ══════════════════════════════════════════════════════

def enhanced_search(query, books_df):
    """
    Enhanced search that combines keyword search with recommendations.
    
    Detects if user is asking for:
    - Genre recommendations ("give me thriller")
    - Author recommendations ("books like Stephen King")
    - Mood-based ("I feel sad")
    
    Returns:
        Dict with search results and recommendations
    """

    query_lower = query.lower()

    # Check for genre keywords
    genres = {
        'thriller': ['Stephen King', 'Lee Child', 'Paula Hawkins'],
        'mystery': ['Agatha Christie', 'Dan Brown', 'Louise Penny'],
        'fantasy': ['J.R.R. Tolkien', 'Brandon Sanderson', 'Patrick Rothfuss'],
        'romance': ['Nicholas Sparks', 'Nora Roberts', 'Jane Austen'],
        'sci-fi': ['Isaac Asimov', 'Philip K. Dick', 'Arthur C. Clarke'],
        'comedy': ['Terry Pratchett', 'Douglas Adams', 'Christopher Moore'],
    }

    # Check if query matches a genre
    for genre, authors in genres.items():
        if genre in query_lower:
            results = books_df[
                books_df['author'].isin(authors)
            ].head(10)[[
                'isbn', 'title', 'author', 'year', 'publisher', 'image_m'
            ]].to_dict('records')

            return {
                'type': 'genre',
                'genre': genre,
                'results': results,
                'message': f"Popular {genre} books:"
            }

    # Check if user is asking about mood
    mood, confidence = detect_mood(query)
    if confidence > 0.3:
        recs, mood_desc = get_mood_recommendations(mood, books_df, top_n=10)
        return {
            'type': 'mood',
            'mood': mood,
            'confidence': confidence,
            'results': recs,
            'message': f"{mood_desc} books for you:"
        }

    # Fall back to regular search
    results = books_df[
        (books_df['title'].str.lower().str.contains(query_lower, na=False)) |
        (books_df['author'].str.lower().str.contains(query_lower, na=False))
    ].head(10)[[
        'isbn', 'title', 'author', 'year', 'publisher', 'image_m'
    ]].to_dict('records')

    return {
        'type': 'search',
        'query': query,
        'results': results,
        'message': f"Search results for '{query}':"
    }


if __name__ == '__main__':
    # Quick test
    books = pd.read_csv(os.path.join(DATA_DIR, 'books_clean.csv'),
                       low_memory=False)

    bot = BookChatbot(books)

    # Test 1: Mood detection
    print("\n🤖 Testing Chatbot:")
    response = bot.respond("I'm feeling really sad and need something emotional")
    print(f"User: I'm feeling really sad...")
    print(f"Bot: {response['response']}")
    print(f"Detected mood: {response['mood']} (confidence: {response['confidence']:.2f})")

    # Test 2: Enhanced search
    print("\n🔍 Enhanced Search:")
    result = enhanced_search("give me a thriller", books)
    print(f"Query: 'give me a thriller'")
    print(f"Type: {result['type']}")
    print(f"Message: {result['message']}")
    if result['results']:
        print(f"Top result: {result['results'][0]['title']}")

