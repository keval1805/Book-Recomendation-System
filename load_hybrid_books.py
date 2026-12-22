# load_hybrid_books.py
# Load hybrid books to database

import os
import pandas as pd
from app import app, db
from models import Book

def load_books(csv_path='data/books_hybrid.csv'):
    """Load hybrid books into database."""
    
    if not os.path.exists(csv_path):
        print(f"❌ File not found: {csv_path}")
        return False
    
    print("\n" + "="*70)
    print("   💾 LOADING BOOKS TO DATABASE")
    print("="*70)
    
    df = pd.read_csv(csv_path)
    print(f"\n📂 Loaded {len(df):,} books from {csv_path}")
    
    with app.app_context():
        added = 0
        skipped = 0
        errors = 0
        
        for idx, row in df.iterrows():
            try:
                # Check if exists
                existing = Book.query.filter_by(
                    title=row['title'],
                    author=row['author']
                ).first()
                
                if existing:
                    skipped += 1
                    continue
                
                # Create book
                book = Book(
                    isbn=str(row.get('isbn', f'HYBRID-{idx}')),
                    title=row['title'],
                    author=row['author'],
                    year=int(row['year']) if pd.notna(row.get('year')) else None,
                    publisher=row.get('publisher', 'Unknown'),
                    image_url=row.get('image_url'),
                    description=row.get('description', ''),
                    category=row.get('category', 'General'),
                    language=row.get('language', 'en'),
                    average_rating=float(row.get('average_rating', 0)) or 0,
                    ratings_count=int(row.get('ratings_count', 0)) or 0
                )
                
                db.session.add(book)
                added += 1
                
                if added % 100 == 0:
                    db.session.commit()
                    print(f"   ✅ Added {added:,} books...")
            
            except Exception as e:
                errors += 1
                if errors <= 3:
                    print(f"   ⚠️  Error at row {idx}: {e}")
                continue
        
        db.session.commit()
    
    print(f"\n✅ Database loading complete!")
    print(f"   Added: {added:,}")
    print(f"   Skipped: {skipped:,}")
    print(f"   Errors: {errors:,}")
    
    # Verify
    with app.app_context():
        total = Book.query.count()
        print(f"   Total in DB: {total:,}")
    
    return True


if __name__ == '__main__':
    load_books()