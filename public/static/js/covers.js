/* static/js/covers.js
 * Makes every book cover show something, everywhere.
 * Chain: original image -> Open Library cover (by ISBN) -> generated cover.
 * Also handles blank 1x1 placeholder images and cards added later by JS.
 */
(function () {
  'use strict';

  var OPEN_LIBRARY = 'https://covers.openlibrary.org/b/isbn/';
  var FAIL_KEY = 'bookai_cover_fail_v1';
  var MAX_FAIL_CACHE = 3000;

  var SELECTOR = [
    'img.book-cover', 'img[data-isbn]',
    'img[src*="amazon.com"]', 'img[src*="media-amazon"]',
    'img[src*="openlibrary.org"]', 'img[src*="books.google"]',
    'img[src*="googleusercontent"]'
  ].join(',');

  // ISBNs we already know have no Open Library cover (saves repeat requests)
  var failed = {};
  try { failed = JSON.parse(localStorage.getItem(FAIL_KEY) || '{}'); } catch (e) { failed = {}; }

  function rememberFail(isbn) {
    if (!isbn) return;
    failed[isbn] = 1;
    try {
      var keys = Object.keys(failed);
      if (keys.length > MAX_FAIL_CACHE) { failed = {}; failed[isbn] = 1; }
      localStorage.setItem(FAIL_KEY, JSON.stringify(failed));
    } catch (e) { /* storage unavailable - fine */ }
  }

  function isbnOf(img) {
    var explicit = img.getAttribute('data-isbn');
    if (explicit) return explicit.replace(/[^0-9Xx]/g, '').toUpperCase();
    var src = img.getAttribute('src') || '';
    var m = src.match(/\/P\/([0-9Xx]{10})\b/) || src.match(/\/isbn\/([0-9Xx]{10,13})-/);
    return m ? m[1].toUpperCase() : '';
  }

  function hash(str) {
    var h = 0;
    for (var i = 0; i < str.length; i++) { h = (h * 31 + str.charCodeAt(i)) | 0; }
    return Math.abs(h);
  }

  function esc(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function wrap(title) {
    var words = (title || 'Untitled').split(/\s+/), lines = [], line = '';
    words.forEach(function (w) {
      if ((line + ' ' + w).trim().length > 14) { if (line) lines.push(line); line = w; }
      else { line = (line + ' ' + w).trim(); }
    });
    if (line) lines.push(line);
    if (lines.length > 5) { lines = lines.slice(0, 5); lines[4] = lines[4].slice(0, 11) + '...'; }
    return lines;
  }

  function placeholder(title) {
    var palette = ['#162839', '#b4271d', '#4e6073', '#583500', '#36485b', '#610001', '#2c3e50'];
    var bg = palette[hash(title || '') % palette.length];
    var lines = wrap(title);
    var startY = 150 - (lines.length - 1) * 14;
    var text = lines.map(function (l, i) {
      return '<text x="100" y="' + (startY + i * 28) + '" text-anchor="middle" ' +
             'font-family="Georgia,serif" font-size="20" font-weight="700" fill="#fff">' + esc(l) + '</text>';
    }).join('');
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="300" viewBox="0 0 200 300">' +
      '<rect width="200" height="300" fill="' + bg + '"/>' +
      '<rect x="12" y="12" width="176" height="276" fill="none" stroke="#f39c12" stroke-width="2" opacity="0.8"/>' +
      text + '</svg>';
    return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }

  function nextSource(img) {
    var stage = parseInt(img.getAttribute('data-cover-stage') || '0', 10);
    var isbn = img.getAttribute('data-cover-isbn') || '';

    if (stage === 0 && isbn && !failed[isbn]) {
      img.setAttribute('data-cover-stage', '1');
      img.src = OPEN_LIBRARY + isbn + '-M.jpg?default=false';
      return;
    }
    if (stage === 1) { rememberFail(isbn); }
    img.setAttribute('data-cover-stage', '2');
    img.src = placeholder(img.getAttribute('alt') || '');
  }

  function isBlank(img) {
    return img.complete && img.naturalWidth <= 1;
  }

  function attach(img) {
    if (img.getAttribute('data-cover-bound')) return;
    img.setAttribute('data-cover-bound', '1');
    img.setAttribute('data-cover-isbn', isbnOf(img));

    // Old http:// links get blocked on https pages - upgrade them
    var cur = img.getAttribute('src') || '';
    if (/^http:\/\//i.test(cur)) { img.src = cur.replace(/^http:\/\//i, 'https://'); }

    img.addEventListener('error', function () {
      if (img.getAttribute('data-cover-stage') !== '2') nextSource(img);
    });
    img.addEventListener('load', function () {
      if (img.getAttribute('data-cover-stage') !== '2' && img.naturalWidth <= 1) nextSource(img);
    });

    if (!img.getAttribute('src') || isBlank(img)) nextSource(img);
  }

  function scan(root) {
    if (!root || !root.querySelectorAll) return;
    if (root.matches && root.matches(SELECTOR)) attach(root);
    var list = root.querySelectorAll(SELECTOR);
    for (var i = 0; i < list.length; i++) attach(list[i]);
  }

  function start() {
    scan(document);
    new MutationObserver(function (mutations) {
      mutations.forEach(function (m) {
        m.addedNodes.forEach(function (n) { if (n.nodeType === 1) scan(n); });
      });
    }).observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();

  window.BookCovers = { placeholder: placeholder };
})();
