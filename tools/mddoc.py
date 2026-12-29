#!/usr/bin/env python3
# minimal markdown to html for the per-board docs published next to the renders
#
# supports what the board docs use: headings, paragraphs, lists, tables, fenced
# code (mermaid blocks become diagrams), images, inline code, bold and links. links to
# .md files are rewritten to .html so docs cross-link on github pages too. a link into another board's
# docs/ or into the repo-level docs/ (written as a repo-relative path, so it also works on github) is
# pointed at that page's place on the site
#
# usage:
#   tools/mddoc.py <docs_dir> <out_dir> [title]

import html
import os
import re
import shutil
import sys


REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# repo path of the page being converted, set per page by build_docs
PAGE_SRC = None


def site_path(repo_rel):
    # where a repo markdown file (or an asset beside it) lands on the site, or None if it is not published
    parts = repo_rel.replace(os.sep, '/').split('/')
    if parts[0] == 'docs' and len(parts) >= 2:
        out = parts
    elif parts[0] == 'boards' and len(parts) >= 5 and parts[3] == 'docs':
        out = ['%s_%s' % (parts[1], parts[2]), 'docs'] + parts[4:]
    else:
        return None
    if out[-1].endswith('.md'):
        name = out[-1][:-3]
        if name == 'README' and not os.path.exists(os.path.join(REPO, os.path.dirname(repo_rel), 'index.md')):
            name = 'index'
        out[-1] = name + '.html'
    return '/'.join(out)


def resolve(href):
    # repo-relative link from the current page -> relative link on the site
    if PAGE_SRC is None or href.startswith('#') or href.startswith('/'):
        return None
    path, _, frag = href.partition('#')
    here = site_path(PAGE_SRC)
    there = site_path(os.path.normpath(os.path.join(os.path.dirname(PAGE_SRC), path)))
    if not here or not there:
        return None
    rel = os.path.relpath(there, os.path.dirname(here)).replace(os.sep, '/')
    return rel + ('#' + frag if frag else '')


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])', r'<em>\1</em>', s)
    # images before links so ![x](y) is not read as a link
    s = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1">', s)

    def link(m):
        href = m.group(2)
        if not re.match(r'[a-z]+:', href):
            href = resolve(href) or re.sub(r'\.md(#|$)', r'.html\1', href)
        return '<a href="%s">%s</a>' % (href, m.group(1))
    return re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, s)


def cells(row):
    return [c.strip() for c in row.strip().strip('|').split('|')]


def md_to_html(text):
    out = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith('```'):
            lang = ln[3:].strip()
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                body.append(lines[i])
                i += 1
            i += 1
            code = '\n'.join(body)
            if lang == 'mermaid':
                # mermaid reads the raw text, keep html-sensitive chars escaped
                out.append('<pre class="mermaid">%s</pre>' % html.escape(code, quote=False))
            else:
                out.append('<pre><code>%s</code></pre>' % html.escape(code, quote=False))
            continue
        m = re.match(r'(#{1,4})\s+(.*)', ln)
        if m:
            n = len(m.group(1))
            # github-style ids so page#heading links work on pages too
            slug = re.sub(r'[^\w\- ]', '', m.group(2).lower()).strip().replace(' ', '-')
            out.append('<h%d id="%s">%s</h%d>' % (n, slug, inline(m.group(2)), n))
            i += 1
            continue
        if ln.startswith('|') and i + 1 < len(lines) and re.match(r'\|?\s*:?-+', lines[i + 1]):
            head = cells(ln)
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append(cells(lines[i]))
                i += 1
            t = '<table><thead><tr>' + ''.join('<th>%s</th>' % inline(c) for c in head) + '</tr></thead><tbody>'
            for r in rows:
                t += '<tr>' + ''.join('<td>%s</td>' % inline(c) for c in r) + '</tr>'
            out.append(t + '</tbody></table>')
            continue
        if re.match(r'\s*(-|\d+\.)\s+', ln):
            ordered = bool(re.match(r'\s*\d+\.', ln))
            items = []
            while i < len(lines) and (re.match(r'\s*(-|\d+\.)\s+', lines[i]) or
                                      (lines[i].startswith('   ') and items)):
                if re.match(r'\s*(-|\d+\.)\s+', lines[i]):
                    items.append(re.sub(r'\s*(-|\d+\.)\s+', '', lines[i], count=1))
                else:
                    items[-1] += ' ' + lines[i].strip()
                i += 1
            tag = 'ol' if ordered else 'ul'
            out.append('<%s>%s</%s>' % (tag, ''.join('<li>%s</li>' % inline(x) for x in items), tag))
            continue
        if not ln.strip() or ln.lstrip().startswith('<!--'):
            i += 1
            continue
        para = [ln]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r'(#|\||```|\s*-\s|\s*\d+\.\s)', lines[i]):
            para.append(lines[i])
            i += 1
        out.append('<p>%s</p>' % inline(' '.join(p.strip() for p in para)))
    return '\n'.join(out)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{title}}</title>
<style>
  :root { color-scheme: light dark; }
  body { margin: 0; padding: 2rem 1.25rem 4rem; font: 16px/1.55 system-ui, sans-serif;
         background: #0d1117; color: #e6edf3; }
  @media (prefers-color-scheme: light) { body { background: #f6f8fa; color: #1f2328; } }
  main { max-width: 1000px; margin: 0 auto; }
  nav { max-width: 1000px; margin: 0 auto 1.5rem; font-size: .9rem; }
  a { color: #4493f8; text-decoration: none; }
  a:hover { text-decoration: underline; }
  h1 { font-size: 1.6rem; } h2 { font-size: 1.25rem; margin-top: 2rem; } h3 { font-size: 1.05rem; }
  table { border-collapse: collapse; margin: 1rem 0; font-size: .9rem; display: block; overflow-x: auto; }
  th, td { border: 1px solid #30363d; padding: .3rem .6rem; text-align: left; vertical-align: top; }
  @media (prefers-color-scheme: light) { th, td { border-color: #d0d7de; } }
  code { font-size: .85em; background: #8882; padding: .1em .3em; border-radius: 4px; }
  pre { overflow-x: auto; }
  pre.mermaid { background: transparent; text-align: center; }
  img { max-width: 100%; height: auto; background: #fff; border-radius: 6px; padding: 6px; }
</style>
</head>
<body>
<nav><a href="{{root}}index.html">all boards</a> / <a href="{{root}}docs/index.html">system</a> / <a href="index.html">{{board}}</a></nav>
<main>
{{body}}
</main>
<script type="module">
  import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.esm.min.mjs';
  const dark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  mermaid.initialize({ startOnLoad: true, theme: dark ? 'dark' : 'default' });
</script>
</body>
</html>
"""


def build_docs(docs_dir, out_dir, board, root='../../'):
    # root: relative path from the pages in out_dir to the site root
    global PAGE_SRC
    os.makedirs(out_dir, exist_ok=True)
    names = sorted(os.listdir(docs_dir))
    mds = [f for f in names if f.endswith('.md')]
    # the gallery card links to index.html: a README.md stands in for a missing index.md
    front = 'index.md' if 'index.md' in mds else 'README.md' if 'README.md' in mds else None
    pages = 0
    titles = []
    for f in names:
        src = os.path.join(docs_dir, f)
        if not f.endswith('.md'):
            # diagrams (drawio sources, exported svg) and other assets ship as-is
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(out_dir, f), dirs_exist_ok=True)
            else:
                shutil.copy2(src, os.path.join(out_dir, f))
            continue
        text = open(src, encoding='utf-8').read()
        m = re.search(r'^#\s+(.*)$', text, re.M)
        head = m.group(1) if m else f[:-3]
        PAGE_SRC = os.path.relpath(src, REPO)
        out_name = 'index.html' if f == front else f[:-3] + '.html'
        titles.append((out_name, head))
        page = (PAGE.replace('{{title}}', html.escape('%s - %s' % (board, head))).replace('{{board}}', html.escape(board))
                .replace('{{root}}', root).replace('{{body}}', md_to_html(text)))
        with open(os.path.join(out_dir, out_name), 'w', encoding='utf-8') as fh:
            fh.write(page)
        pages += 1
    PAGE_SRC = None
    if front is None and titles:
        # no front page written by hand: list what there is
        body = '<h1>%s</h1><ul>%s</ul>' % (html.escape(board), ''.join(
            '<li><a href="%s">%s</a></li>' % (n, html.escape(t)) for n, t in titles))
        page = (PAGE.replace('{{title}}', html.escape(board)).replace('{{board}}', html.escape(board))
                .replace('{{root}}', root).replace('{{body}}', body))
        with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as fh:
            fh.write(page)
        pages += 1
    return pages


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print('usage: tools/mddoc.py <docs_dir> <out_dir> [title]', file=sys.stderr)
        sys.exit(2)
    n = build_docs(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'board')
    print('mddoc: %d page(s) -> %s' % (n, sys.argv[2]))
