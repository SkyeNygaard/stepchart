// The site's only server code: POST /rate keeps one rating (1 to 5 stars) from the player (web/app.js, "rating") as one entry in the
// key-value space RATINGS (wrangler.toml). It stores what the page sent plus the time - no address, no cookie; the address only counts
// toward a limit of 10 ratings a minute (limit/, a Worker of its own), and is not kept.
// Only this site's own page may post, and only a small JSON body: anyone can reach this URL.
const no = status => new Response(null, { status });

export async function onRequestPost({ request, env }) {
  if (request.headers.get('Origin') !== new URL(request.url).origin) return no(403);
  if (!(+request.headers.get('Content-Length') <= 400000)) return no(413);       // (no length given: refused too)
  const lim = await env.LIMIT?.fetch('https://limit/', { headers: { 'x-key': request.headers.get('CF-Connecting-IP') || '' } }).catch(() => null);
  if (lim?.status == 429) return no(429);   // over 10 a minute from this address (limit/); limiter unreachable: kept anyway
  let b;
  try { b = JSON.parse(await request.text()); } catch (e) { return no(400); }
  if (!b || typeof b != 'object' || Array.isArray(b) || ![1, 2, 3, 4, 5].includes(b.rating) || typeof b.sm != 'string') return no(400);
  // A rating sent again with the same id (the page's Update, or a resend) replaces the earlier one: the id is the time it was
  // first sent and 12 random letters, so keys still sort by first sending and nobody can guess another's. Without one (pages
  // older than 12-07): a new key, as before.
  if (b.id != null && !(typeof b.id == 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z\/[a-z0-9]{12}$/.test(b.id))) return no(400);
  const when = new Date().toISOString();
  await env.RATINGS.put(b.id ? `r/${b.id}` : `r/${when}/${crypto.randomUUID().slice(0, 8)}`, JSON.stringify({ ...b, when }));
  return Response.json({ ok: true });
}
