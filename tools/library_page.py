"""Build the static catalog without touching any reader or chapter content.

All importers share this renderer. The library supplies the order and titles within each section;
manifests supply the existing first-chapter links for multi-volume readers.
"""
from html import escape
import json
from pathlib import Path
import re

from link_previews import apply as add_preview, library_summary

ROOT = Path(__file__).resolve().parents[1]
AUTHOR_IDS = {'Gene Wolfe': 'wolfe-title', 'Cixin Liu': 'liu-title',
              'Dan Simmons': 'simmons-title'}


def story_index(stories):
    """Mirror the importer’s article-free sort without reordering the library."""
    previous = None
    for story in stories:
        title = story['title']
        initial = re.sub(r'^(?:The |An? )', '', title)[:1].upper()
        marker = ' data-first' if initial != previous else ''
        yield (f'<li data-initial="{escape(initial)}"{marker}>'
               f'<a href="{escape(story["id"])}/">{escape(title)}</a></li>')
        previous = initial


def render_library(root=ROOT, library=None):
    if library is None:
        library = json.loads((root / 'library.json').read_text())
    authors = list(dict.fromkeys(book['author'] for book in library))
    groups = []
    story_groups = []
    for author in authors:
        books = [book for book in library if book['author'] == author]
        heading_id = AUTHOR_IDS.get(author, '-'.join(author.lower().split()) + '-title')
        rows = []
        for book in books:
            if book.get('kind') == 'story':
                continue
            slug = book['id']
            manifest = json.loads((root / slug / 'manifest.json').read_text())
            volumes = [volume for volume in book['volumes'] if volume['chapters']]
            row = (f'<article class="book-entry">\n'
                   f'<h3><a href="{escape(slug)}/">{escape(book["title"])}</a></h3>')
            if len(volumes) > 1:
                row += '\n<ol class="volumes">'
                for volume in volumes:
                    first = next(chapter for chapter in manifest['chapters']
                                 if chapter['volume'] == volume['id'])
                    row += (f'\n<li><a href="{escape(slug)}/#{escape(first["id"])}">'
                            f'{escape(volume["title"])}</a></li>')
                row += '\n</ol>'
            rows.append(row + '\n</article>')
        stories = [book for book in books if book.get('kind') == 'story']
        if stories:
            stories_id = 'stories-title' if author == 'Gene Wolfe' else heading_id + '-stories'
            story_groups.append(
                f'<section class="author-group short-stories" aria-labelledby="{stories_id}">\n'
                f'<div class="story-heading"><h2 id="{stories_id}" class="author-heading">'
                f'Short stories <span>{escape(author)}</span></h2>\n'
                f'<input type="search" aria-label="Find a story by {escape(author)}" placeholder="Find a story" hidden>\n'
                '<p role="status"></p></div>\n<ul class="story-list">\n' +
                '\n'.join(story_index(stories)) + '\n</ul>\n</section>')
        if rows:
            groups.append(f'<section class="author-group" aria-labelledby="{heading_id}">\n'
                          f'<h2 id="{heading_id}" class="author-heading" tabindex="-1">{escape(author)}</h2>\n'
                          '<div class="author-books">\n' + '\n'.join(rows) + '\n</div>\n</section>')
    page = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive">
<title>Readers</title>
<script src="assets/theme/theme.js?v=theme-20260930-header-home"></script>
<link rel="stylesheet" href="assets/theme/base.css?v=theme-20261009-reading-folio">
<link rel="stylesheet" href="assets/library.css?v=library-20261226-volumes">
<link rel="icon" href="assets/theme/favicons/readers.png">
<script defer src="assets/retire-offline.js"></script>
<script defer src="assets/library.js?v=library-20261225-index"></script>
</head>
<body class="library-page">
<a class="skip-link" href="#catalog">Skip to books</a>
<header class="site-header site-header--identity library-header">
<div class="site-brand">
<img class="site-mark" src="assets/theme/marks/readers.png" width="32" height="32" alt="">
<h1 class="site-title">Readers</h1>
</div>
<span class="site-utility-pair"><a class="site-home" href="https://jehlp.net/" aria-label="Home — jehlp.net" title="Home — jehlp.net"><span aria-hidden="true">✳</span></a><button class="theme-toggle" data-theme-toggle aria-label="Change theme"></button></span>
</header>
<main class="library" id="catalog" tabindex="-1">
''' + '\n'.join(groups + story_groups) + '''
</main>
</body>
</html>
'''
    return add_preview(page, *library_summary(library))


def build_library(root=ROOT, library=None):
    (root / 'index.html').write_text(render_library(root, library))


if __name__ == '__main__':
    build_library()
