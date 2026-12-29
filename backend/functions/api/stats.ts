import articles from '../../dist/posts.json';

const posts = new Set<string>(articles);
const visitorId = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const headers = { 'Cache-Control': 'no-store' };
const addressPattern = /^[0-9a-f:.]+$/i;
const encoder = new TextEncoder();

type Stats = { views: number; likes: number; liked: boolean };
type RateDecision = { allowed: number };

function error(status: number, message: string) {
  return Response.json({ error: message }, { status, headers });
}

async function rateLimitKey(request: Request) {
  const forwarded = request.headers.get('CF-Connecting-IP')?.trim();
  const address = forwarded && forwarded.length <= 45 && addressPattern.test(forwarded)
    ? forwarded.toLowerCase()
    : 'unattributed';
  const digest = await crypto.subtle.digest(
    'SHA-256',
    encoder.encode(`trumpx-blog/write-rate/v1\0${address}`)
  );
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

export const onRequest: PagesFunction<{ DB: D1Database }> = async ({ request, env }) => {
  if (request.method !== 'POST') {
    return new Response(null, { status: 405, headers: { ...headers, Allow: 'POST' } });
  }
  if (request.headers.get('Origin') !== new URL(request.url).origin) {
    return error(403, 'Expected a same-origin request');
  }
  const type = request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase();
  if (type !== 'application/json') return error(415, 'Expected JSON');
  const length = Number(request.headers.get('Content-Length'));
  if (!(length > 0 && length <= 4096)) return error(413, 'Invalid request size');

  const data = await request.json<Record<string, unknown>>().catch(() => null);
  if (!data || typeof data.post !== 'string') return error(400, 'Invalid post');
  const { post, action, visitor = null, liked } = data;
  if (!posts.has(post)) return error(404, 'Unknown post');
  if (action !== 'stats' && action !== 'read' && action !== 'like') {
    return error(400, 'Unknown action');
  }
  const anonymous = action === 'stats' && visitor === null;
  if (!anonymous && (typeof visitor !== 'string' || !visitorId.test(visitor))) {
    return error(400, 'Invalid visitor');
  }
  if (action === 'like' && typeof liked !== 'boolean') return error(400, 'Expected liked boolean');

  try {
    const db = env.DB;
    const queries: D1PreparedStatement[] = [];
    const isWrite = action === 'read' || action === 'like';

    if (isWrite) {
      const clientKey = await rateLimitKey(request);
      const now = "CAST(strftime('%s', 'now') AS INTEGER)";
      const available = `MIN(60, MAX(0, tokens) + MAX(0, ${now} - updated_at))`;
      queries.push(db.prepare(`
        INSERT INTO write_rate_limits (client_key, tokens, updated_at)
        VALUES (?1, 59, ${now})
        ON CONFLICT(client_key) DO UPDATE SET
          tokens = CASE WHEN ${available} > 0 THEN ${available} - 1 ELSE -1 END,
          updated_at = MAX(updated_at, ${now})
        RETURNING tokens >= 0 AS allowed
      `).bind(clientKey));

      const allowed = `EXISTS(
        SELECT 1 FROM write_rate_limits
        WHERE client_key = ?1 AND tokens >= 0
      )`;
      if (action === 'read') {
        queries.push(db.prepare(`
          INSERT INTO daily_reads (day, post, visitor)
          SELECT date('now', '+8 hours'), ?2, ?3
          WHERE ${allowed}
          ON CONFLICT DO NOTHING
        `).bind(clientKey, post, visitor));
      } else {
        const sql = liked
          ? `INSERT INTO likes (post, visitor)
             SELECT ?2, ?3 WHERE ${allowed}
             ON CONFLICT DO NOTHING`
          : `DELETE FROM likes WHERE post = ?2 AND visitor = ?3 AND ${allowed}`;
        queries.push(db.prepare(sql).bind(clientKey, post, visitor));
      }

      queries.push(db.prepare(`
        DELETE FROM write_rate_limits
        WHERE client_key IN (
          SELECT client_key FROM write_rate_limits
          WHERE updated_at < ${now} - 300
          ORDER BY updated_at
          LIMIT 64
        )
      `));
    }

    // The limit, mutation, counter triggers and returned snapshot share a transaction.
    queries.push(db.prepare(`
      SELECT COALESCE((SELECT views FROM totals WHERE post = ?1), 0) AS views,
             COALESCE((SELECT likes FROM totals WHERE post = ?1), 0) AS likes,
             EXISTS(SELECT 1 FROM likes WHERE post = ?1 AND visitor = ?2) AS liked
    `).bind(post, visitor));
    const results = await db.batch<Stats & RateDecision>(queries);
    if (isWrite && !results[0].results[0]?.allowed) {
      return Response.json(
        { error: 'Too many write requests' },
        { status: 429, headers: { ...headers, 'Retry-After': '1' } }
      );
    }
    const row = results[results.length - 1].results[0];
    return Response.json({ views: row.views, likes: row.likes, liked: Boolean(row.liked) }, { headers });
  } catch {
    return error(503, 'Statistics temporarily unavailable');
  }
};
