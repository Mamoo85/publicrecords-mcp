#!/usr/bin/env python3
"""gng-public-data-mcp: single-file MCP server (stdio, JSON-RPC 2.0, stdlib only) that runs the public-data actors of
Apify account `transparent_meteorite` with the CALLER's Apify token (env APIFY_TOKEN). The caller pays Apify run costs
under their own account; this server holds no secret and stores nothing.
Tools: list_data_sources(query?), describe_data_source(actor), run_data_source(actor, input?, limit?, max_charge_usd?).
Env: APIFY_TOKEN (required), APIFY_API_BASE (default https://api.apify.com, used by tests)."""
import sys, os, json, urllib.request, urllib.parse, urllib.error

OWNER = 'transparent_meteorite'
API = os.environ.get('APIFY_API_BASE', 'https://api.apify.com').rstrip('/')
VERSION = '0.1.0'
MAX_LIMIT = 500
DEFAULT_MAX_CHARGE = 1.0
MAX_CHARGE_CEIL = 25.0

TOOLS = [
    {'name': 'list_data_sources', 'description': 'List the public-data actors available (name, title, description). Optional text filter.',
     'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string', 'description': 'Filter by words in name/title'}}}},
    {'name': 'describe_data_source', 'description': 'Show one actor input schema (field names, types, defaults) so you can build a valid input.',
     'inputSchema': {'type': 'object', 'properties': {'actor': {'type': 'string', 'description': 'Actor name, e.g. website-contact-extractor'}}, 'required': ['actor']}},
    {'name': 'run_data_source', 'description': 'Run one actor with the given input using YOUR Apify token and return up to `limit` dataset rows. Pay-per-event charges apply to your account, capped by max_charge_usd.',
     'inputSchema': {'type': 'object', 'properties': {
         'actor': {'type': 'string', 'description': 'Actor name'},
         'input': {'type': 'object', 'description': 'Actor input JSON (see describe_data_source)'},
         'limit': {'type': 'integer', 'description': 'Max rows returned (1-%d, default 20)' % MAX_LIMIT},
         'max_charge_usd': {'type': 'number', 'description': 'Spend cap for this run in USD (default %s)' % DEFAULT_MAX_CHARGE}},
         'required': ['actor']}},
]


def token():
    t = os.environ.get('APIFY_TOKEN', '').strip()
    if not t:
        raise ValueError('APIFY_TOKEN is not set: set it to your own Apify API token (Console > Settings > Integrations).')
    return t


def http(method, path, body=None, timeout=330):
    url = API + path + ('&' if '?' in path else '?') + 'token=' + urllib.parse.quote(token())
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b'null')
    except urllib.error.HTTPError as e:
        raise RuntimeError('Apify API HTTP %s: %s' % (e.code, e.read()[:200].decode('utf-8', 'replace')))


def clean_actor(name):
    name = (name or '').strip()
    if '/' in name:
        owner, name = name.split('/', 1)
        if owner != OWNER:
            raise ValueError('only %s actors are served by this server' % OWNER)
    if not name or not all(c.isalnum() or c in '-_.' for c in name) or name.startswith('.'):
        raise ValueError('invalid actor name')
    return name


def list_sources(query=''):
    d = http('GET', '/v2/store?search=%s&limit=100&username=%s' % (urllib.parse.quote(OWNER + ' ' + (query or '')), OWNER))
    items = [i for i in (d.get('data') or {}).get('items', []) if i.get('username') == OWNER]
    q = [w for w in (query or '').lower().split() if w]
    items = [i for i in items if all(w in (i['name'] + ' ' + (i.get('title') or '') + ' ' + (i.get('description') or '')).lower() for w in q)]
    return [{'actor': i['name'], 'title': i.get('title'), 'description': (i.get('description') or '')[:200]} for i in items]


def describe(actor):
    a = http('GET', '/v2/acts/%s~%s' % (OWNER, clean_actor(actor)))['data']
    b = ((a.get('taggedBuilds') or {}).get('latest') or {}).get('buildId')
    schema = {}
    if b:
        schema = json.loads(http('GET', '/v2/actor-builds/%s' % b)['data'].get('inputSchema') or '{}')
    props = {k: {'type': v.get('type'), 'default': v.get('default'), 'description': (v.get('description') or '')[:160]}
             for k, v in (schema.get('properties') or {}).items()}
    return {'actor': a['name'], 'title': a.get('title'), 'required': schema.get('required', []), 'fields': props}


def run(actor, inp=None, limit=20, max_charge=DEFAULT_MAX_CHARGE):
    limit = max(1, min(int(limit or 20), MAX_LIMIT))
    cap = max(0.01, min(float(max_charge if max_charge is not None else DEFAULT_MAX_CHARGE), MAX_CHARGE_CEIL))
    path = '/v2/acts/%s~%s/run-sync-get-dataset-items?format=json&clean=true&limit=%d&maxTotalChargeUsd=%s' % (OWNER, clean_actor(actor), limit, cap)
    rows = http('POST', path, inp or {})
    return {'actor': actor, 'rows': len(rows) if isinstance(rows, list) else 0, 'items': rows}


def call_tool(name, args):
    if name == 'list_data_sources': return list_sources(args.get('query', ''))
    if name == 'describe_data_source': return describe(args['actor'])
    if name == 'run_data_source': return run(args['actor'], args.get('input'), args.get('limit', 20), args.get('max_charge_usd', DEFAULT_MAX_CHARGE))
    raise ValueError('unknown tool %s' % name)


def handle(msg):
    """One JSON-RPC message -> response dict, or None for a notification."""
    mid, method, p = msg.get('id'), msg.get('method'), msg.get('params') or {}
    def ok(r): return {'jsonrpc': '2.0', 'id': mid, 'result': r}
    if mid is None: return None
    if method == 'initialize':
        return ok({'protocolVersion': p.get('protocolVersion') or '2025-03-26', 'capabilities': {'tools': {}},
                   'serverInfo': {'name': 'gng-public-data-mcp', 'version': VERSION}})
    if method == 'ping': return ok({})
    if method == 'tools/list': return ok({'tools': TOOLS})
    if method == 'tools/call':
        try:
            out = call_tool(p.get('name'), p.get('arguments') or {})
            return ok({'content': [{'type': 'text', 'text': json.dumps(out, ensure_ascii=False)}]})
        except Exception as e:
            return ok({'isError': True, 'content': [{'type': 'text', 'text': '%s: %s' % (type(e).__name__, e)}]})
    return {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601, 'message': 'method not found: %s' % method}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line: continue
        try:
            r = handle(json.loads(line))
        except Exception as e:
            r = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': str(e)}}
        if r is not None:
            sys.stdout.write(json.dumps(r) + '\n'); sys.stdout.flush()


if __name__ == '__main__':
    main()
