// ════════════════════════════════════════════════════════════
// BOOKS DASHBOARD JAVASCRIPT
// Category loading, scrolling, and interactions
// ════════════════════════════════════════════════════════════

const CATEGORIES = [
    { id: 'fantasy', name: 'Fantasy' },
    { id: 'scifi', name: 'Science Fiction' },
    { id: 'mystery', name: 'Mystery & Thriller' },
    { id: 'romance', name: 'Romance' },
    { id: 'horror', name: 'Horror' },
    { id: 'adventure', name: 'Adventure' }
];

// Load all categories on startup
async function loadAllCategories() {
    console.log('📚 Loading all categories...');
    for (const cat of CATEGORIES) {
        await loadCategory(cat.id);
    }
}

// Load books for specific category
async function loadCategory(categoryId) {
    const container = document.getElementById(`books-${categoryId}`);
    if (!container) return;

    try {
        const response = await fetch(`/books/api/category/${categoryId}`);
        const data = await response.json();

        container.innerHTML = '';

        if (!data.books || data.books.length === 0) {
            container.innerHTML = '<p style="color: #9ca3af; padding: 2rem;">No books found</p>';
            return;
        }

        let html = '';
        data.books.forEach(book => {
            html += `
                <div class="book-card" onclick="viewBook('${book.isbn}')">
                    <div class="book-card-img">
                        <i class="bi bi-book"></i>
                    </div>
                    <h6 class="book-card-title" title="${book.title}">
                        ${book.title.substring(0, 40)}
                    </h6>
                    <p class="book-card-author">${book.author.substring(0, 25)}</p>
                </div>
            `;
        });

        container.innerHTML = html;
    } catch (err) {
        console.error(`Error loading ${categoryId}:`, err);
        container.innerHTML = '<p style="color: #ef4444;">Failed to load books</p>';
    }
}

// Scroll category left/right
function scrollCategory(categoryId, direction) {
    const container = document.getElementById(`books-${categoryId}`);
    if (!container) return;

    const scrollAmount = 350;
    container.scrollBy({
        left: direction * scrollAmount,
        behavior: 'smooth'
    });
}

// View book details
function viewBook(isbn) {
    window.location.href = `/books/detail/${isbn}`;
}

// Auto-scroll trending carousel
function setupAutoScroll() {
    const carousel = document.getElementById('trendingCarousel');
    if (!carousel) return;

    setInterval(() => {
        if (carousel.scrollLeft + carousel.clientWidth >= carousel.scrollWidth - 10) {
            carousel.scrollTo({ left: 0, behavior: 'smooth' });
        } else {
            carousel.scrollBy({ left: 300, behavior: 'smooth' });
        }
    }, 5000);
}

// Search books
function searchBooks() {
    const query = document.getElementById('searchInput').value.trim();
    if (!query) return;

    window.location.href = `/books/search?q=${encodeURIComponent(query)}`;
}

// Allow Enter key in search
document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                searchBooks();
            }
        });
    }
});