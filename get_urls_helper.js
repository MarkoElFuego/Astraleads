// get_urls_helper.js
// ==================
// Run this in your browser console (F12 → Console) while on a Dezeen sitemap page.
//
// STEP 1: Open the latest Dezeen sitemap in your browser:
//   https://www.dezeen.com/post-sitemap.xml
//   (if that's blank, try: https://www.dezeen.com/post-sitemap62.xml)
//   (increment/decrement the number until you find a page with URLs)
//
// STEP 2: Open browser console: press F12, click "Console" tab
//
// STEP 3: Paste this entire block and press Enter:

(function() {
  // Works on both /post-sitemap.xml (index) and /post-sitemapN.xml (article list)
  var locs = Array.from(document.querySelectorAll('loc'));
  
  if (locs.length === 0) {
    console.error('No <loc> elements found. Are you on the right page?');
    return;
  }

  var urls = locs
    .map(function(el) { return el.textContent.trim(); })
    // Keep only article URLs (have /YYYY/MM/DD/ pattern)
    .filter(function(u) { return /\/\d{4}\/\d{2}\/\d{2}\//.test(u); });

  if (urls.length === 0) {
    // On the main sitemap index — get sub-sitemap URLs instead
    urls = locs.map(function(el) { return el.textContent.trim(); });
    console.log('Found ' + urls.length + ' sub-sitemap URLs (not article URLs).');
    console.log('Open one of these sitemaps and run this script again.');
    copy(urls.join('\n'));
    return;
  }

  copy(urls.join('\n'));
  console.log('✅ Copied ' + urls.length + ' article URLs to clipboard!');
  console.log('Save to urls.txt, then run:');
  console.log('  python scraper.py --urls-file urls.txt --days 30');
})();
