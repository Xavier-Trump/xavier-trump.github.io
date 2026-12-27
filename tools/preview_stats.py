"""Run the bilingual blog with local-only views and likes."""
import argparse
from contextlib import closing, suppress
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from uuid import UUID

from feeds import TIMEZONE

ROOT = Path(__file__).resolve().parents[1]
API = '/api/stats'


def init_db(db):
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS totals (
                post TEXT PRIMARY KEY, views INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS daily_reads (
                day TEXT NOT NULL, post TEXT NOT NULL, visitor TEXT NOT NULL,
                PRIMARY KEY (day, post, visitor)
            );
            CREATE TABLE IF NOT EXISTS likes (
                post TEXT NOT NULL, visitor TEXT NOT NULL,
                PRIMARY KEY (post, visitor)
            );
        ''')


def update_stats(db, post, visitor, action, liked=None, *, day=None):
    if action not in ('stats', 'read', 'like'):
        raise ValueError('Unknown action')
    if visitor is not None or action != 'stats':
        if not isinstance(visitor, str):
            raise ValueError('Invalid visitor')
        identifier = UUID(visitor)
        if identifier.version != 4 or str(identifier) != visitor:
            raise ValueError('Invalid visitor')
    if action == 'like' and not isinstance(liked, bool):
        raise ValueError('Expected a boolean for liked')

    with closing(sqlite3.connect(db, timeout=10)) as conn, conn:
        if action == 'read':
            # Take the write lock before choosing the day, including at midnight.
            conn.execute('BEGIN IMMEDIATE')
            today = day or datetime.now(TIMEZONE).date().isoformat()
            conn.execute('DELETE FROM daily_reads WHERE day < ?', (today,))
            result = conn.execute('INSERT OR IGNORE INTO daily_reads VALUES (?, ?, ?)',
                                  (today, post, visitor))
            if result.rowcount:
                conn.execute('''INSERT INTO totals VALUES (?, 1)
                                ON CONFLICT(post) DO UPDATE SET views = views + 1''', (post,))
        elif action == 'like':
            if liked:
                conn.execute('INSERT OR IGNORE INTO likes VALUES (?, ?)', (post, visitor))
            else:
                conn.execute('DELETE FROM likes WHERE post = ? AND visitor = ?', (post, visitor))

        views, likes, active = conn.execute('''
            SELECT COALESCE((SELECT views FROM totals WHERE post = ?), 0),
                   (SELECT COUNT(*) FROM likes WHERE post = ?),
                   EXISTS(SELECT 1 FROM likes WHERE post = ? AND visitor = ?)
        ''', (post, post, post, visitor)).fetchone()
        return {'views': views, 'likes': likes, 'liked': bool(active)}


class PreviewHandler(SimpleHTTPRequestHandler):
    def handle(self):
        # Reloading or switching languages can cancel a transfer in progress.
        with suppress(ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            super().handle()

    def log_message(self, *args):
        # Keep the local preview free of request logs.
        pass

    def do_POST(self):
        if self.path != API:
            return self.send_error(404)
        if self.headers.get('Origin') != self.server.origin:
            return self.send_error(403)
        if self.headers.get_content_type() != 'application/json':
            return self.send_error(415)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 4096:
                return self.send_error(413)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or not isinstance(data.get('post'), str):
                return self.send_error(400)
            if data['post'] not in self.server.posts:
                return self.send_error(404)
            result = update_stats(self.server.db, data['post'], data.get('visitor'),
                                  data.get('action'), data.get('liked'))
        except ValueError:
            return self.send_error(400)
        except sqlite3.Error:
            return self.send_error(503)
        payload = json.dumps(result).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main():
    from manuscripts import published_articles, translations
    from refresh import write_preview

    parser = argparse.ArgumentParser(description='仅在本机预览文章阅读量和点赞')
    parser.add_argument('--port', type=int, default=8170)
    parser.add_argument('--db', type=Path, default=ROOT.parent / 'blog-stats.sqlite3')
    args = parser.parse_args()
    posts = published_articles(ROOT, None)
    with TemporaryDirectory(prefix='blog-stats-', dir=ROOT.parent) as directory:
        write_preview(Path(directory), posts, translations(ROOT, posts), stats_api=API)
        handler = partial(PreviewHandler, directory=directory)
        with ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
            server.origin = f'http://127.0.0.1:{server.server_port}'
            server.posts = {post.slug for post in posts}
            server.db = args.db
            init_db(server.db)
            entry = posts[0].href if posts else ''
            print(f'本地预览 {server.origin}/{entry}（Ctrl+C 关闭）', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == '__main__':
    main()
