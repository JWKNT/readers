"""Catalog generation/navigation contracts; rendered QA is recorded separately."""
from html.parser import HTMLParser
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

from library_page import ROOT, build_library, render_library


class Catalog(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links, self.ids, self.styles = [], [], []
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        self.tags.append((tag, attrs))
        if 'id' in attrs:
            self.ids.append(attrs['id'])
        if tag == 'a':
            self.links.append(attrs['href'])
        if tag == 'link' and attrs.get('rel') == 'stylesheet':
            self.styles.append(attrs['href'])


class LibraryPage(unittest.TestCase):
    def setUp(self):
        self.library = json.loads((ROOT / 'library.json').read_text())
        self.page = render_library()
        self.catalog = Catalog(self.page)

    def test_committed_page_is_reproducible(self):
        self.assertEqual(self.page, (ROOT / 'index.html').read_text())
        self.assertEqual(self.page, render_library())

    def test_every_book_and_story_is_linked_once(self):
        for book in self.library:
            self.assertEqual(1, self.catalog.links.count(book['id'] + '/'), book['id'])
        self.assertEqual(73, sum(book.get('kind') == 'story' for book in self.library))
        volume_counts = [sum(bool(volume['chapters']) for volume in book['volumes'])
                         for book in self.library if book.get('kind') != 'story']
        series_lists = [tag for tag, attrs in self.catalog.tags if attrs.get('class') == 'volumes']
        self.assertEqual(series_lists, ['ol' for count in volume_counts if count > 1])
        volume_links = sum(count for count in volume_counts if count > 1)
        self.assertEqual(len(self.library) + volume_links,
                         sum(not urlsplit(link).scheme and not link.startswith('#') for link in self.catalog.links))

    def test_every_author_precedes_the_short_story_index(self):
        stories = self.page.index('id="stories-title"')
        for author in ('wolfe', 'liu', 'simmons'):
            self.assertLess(self.page.index(f'id="{author}-title"'), stories)
        self.assertIn('Short stories <span>Gene Wolfe</span>', self.page)
        self.assertIn('placeholder="Find a story" hidden', self.page)
        rows = [attrs for tag, attrs in self.catalog.tags if tag == 'li' and 'data-initial' in attrs]
        self.assertEqual(73, len(rows))
        previous = None
        for row in rows:
            initial = row['data-initial']
            self.assertEqual('data-first' in row, initial != previous)
            previous = initial
        self.assertIn('data-initial="C" data-first><a href="', self.page)
        self.assertRegex(self.page, r'data-initial="B"><a [^>]+>The Boy Who Hooked the Sun<')

    def test_every_catalog_link_resolves(self):
        self.assertEqual(len(self.catalog.ids), len(set(self.catalog.ids)))
        for link in self.catalog.links:
            url = urlsplit(link)
            if url.scheme:
                self.assertEqual('https://jehlp.net/', link)
                continue
            if not url.path:
                self.assertIn(url.fragment, self.catalog.ids)
            else:
                self.assertTrue((ROOT / url.path / 'index.html').is_file(), link)
                if url.fragment:
                    manifest = json.loads((ROOT / url.path / 'manifest.json').read_text())
                    self.assertIn(url.fragment, [chapter['id'] for chapter in manifest['chapters']])

    def test_volume_start_addresses_are_preserved(self):
        expected = {
            'book-of-the-new-sun': ['shadow-01', 'claw-01', 'sword-01', 'citadel-01', 'urth-01'],
            'book-of-the-long-sun': ['nightside-01', 'lake-01', 'calde-01', 'exodus-01'],
            'book-of-the-short-sun': ['blue-prelude', 'green-prelude', 'return-prelude'],
            'remembrance-of-earths-past': ['three-body-problem-section-06', 'dark-forest-section-05', 'deaths-end-section-07'],
            'hyperion': ['hyperion-prologue', 'fall-epigraph'],
        }
        for slug, chapters in expected.items():
            for chapter in chapters:
                self.assertIn(slug + '/#' + chapter, self.catalog.links)

    def test_independent_masthead_and_no_javascript_catalog(self):
        headings = [(tag, attrs) for tag, attrs in self.catalog.tags if tag == 'h1']
        self.assertEqual(1, len(headings))
        self.assertNotIn('sr-only', headings[0][1].get('class', ''))
        self.assertNotIn('/', self.catalog.links)
        self.assertNotIn('author-nav', self.page)
        self.assertFalse(any(tag == 'a' and attrs.get('class') == 'site-title' for tag, attrs in self.catalog.tags))
        self.assertIn(('main', {'class': 'library', 'id': 'catalog', 'tabindex': '-1'}), self.catalog.tags)
        mark = next(attrs for tag, attrs in self.catalog.tags if tag == 'img')
        self.assertEqual('', mark['alt'])
        self.assertEqual(('32', '32'), (mark['width'], mark['height']))
        self.assertTrue((ROOT / mark['src']).is_file())
        buttons = [attrs for tag, attrs in self.catalog.tags if tag == 'button']
        self.assertEqual(1, len(buttons))
        self.assertIn('data-theme-toggle', buttons[0])

    def test_landing_styles_do_not_load_book_typography(self):
        self.assertEqual(['assets/theme/base.css?v=theme-20261009-reading-folio',
                          'assets/library.css?v=library-20261226-volumes'], self.catalog.styles)
        for page in ROOT.glob('*/index.html'):
            self.assertNotIn('assets/library.css', page.read_text(), str(page))

    def test_importers_use_the_shared_catalog_renderer(self):
        import import_wolfe_fiction
        import series_readers
        with patch('library_page.build_library') as build:
            import_wolfe_fiction.library_page(self.library)
            build.assert_called_once_with(import_wolfe_fiction.ROOT, self.library)
        with patch('library_page.build_library') as build:
            series_readers.library_page()
            build.assert_called_once_with(series_readers.ROOT)

    def test_mobile_catalog_leaves_utility_placement_to_the_shared_frame(self):
        css = (ROOT / 'assets/library.css').read_text()
        mobile = css.split('@media (max-width: 48rem) {', 1)[1].split('@media (max-width: 34rem)', 1)[0]
        self.assertNotIn('author-nav', css)
        self.assertNotIn('grid-column', mobile)
        self.assertNotIn('.library-header > .site-utility-pair', css)
        self.assertNotIn('order: 3', mobile)

    def test_vendored_header_reserves_a_stable_absolute_utility_slot(self):
        css = (ROOT / 'assets/theme/base.css').read_text()
        self.assertIn('scrollbar-gutter: stable', css)
        self.assertIn('--site-frame-page: 74rem', css)
        self.assertIn('--site-frame-width:', css)
        self.assertIn('.site-header .site-utility-pair { position: absolute; top: var(--site-frame-top); right: 0;', css)
        self.assertIn('padding: var(--site-frame-top) var(--site-utility-clearance) 1rem 0;', css)
        self.assertIn('@media (max-width: 60rem)', css)
        self.assertIn('@media (max-width: 38rem)', css)
        self.assertNotIn('.site-header nav > .site-utility-pair, .site-header nav > .theme-toggle { margin-left: auto; }', css)


if __name__ == '__main__':
    unittest.main()
