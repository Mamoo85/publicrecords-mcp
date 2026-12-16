#!/usr/bin/env python3
"""PublicRecords MCP: 44 public-record tools (one per actor) + generic list/describe/run for the other ~137 actors.
Extends ../gng_public_data_mcp.py (reuse: http/run/describe/list). stdio JSON-RPC, stdlib only.
Caller's own APIFY_TOKEN pays Apify pay-per-event prices (passed through, shown in each tool description).
Limits: rows <=MAX_LIMIT per call, per-call spend cap (default $0.50, ceiling $5), per-session cap env PUBLICRECORDS_SESSION_CAP_USD (default $5)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gng_public_data_mcp as base

VERSION = '0.2.0'
CAT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'catalog.json'), encoding='utf-8'))
BY_TOOL = {c['actor'].replace('-', '_'): c for c in CAT['tools']}
CALL_CAP_DEFAULT, CALL_CAP_CEIL, MAX_LIMIT = 0.50, 5.0, 200
SESSION_CAP = float(os.environ.get('PUBLICRECORDS_SESSION_CAP_USD', '5'))
spent = [0.0]


def price_text(c):
    ev = {k: v for k, v in c['events'].items() if k != 'apify-actor-start' and v is not None}
    return '; '.join('$%s per %s' % (('%.5f' % v).rstrip('0').rstrip('.'), k) for k, v in ev.items()) or 'pay-per-event'


def make_tool(tn, c):
    props = {k: v for k, v in c['properties'].items()}
    props['limit'] = {'type': 'integer', 'description': 'Max rows returned (1-%d, default 20)' % MAX_LIMIT}
    props['max_charge_usd'] = {'type': 'number', 'description': 'Spend cap for this call in USD (default %s, max %s)' % (CALL_CAP_DEFAULT, CALL_CAP_CEIL)}
    return {'name': tn, 'description': '%s %s Pricing passthrough (billed to YOUR Apify account): %s.' % ((c['title'] or tn) + '.', c['description'], price_text(c)),
            'inputSchema': {'type': 'object', 'properties': props, 'required': c['required']}}


GENERIC = [t for t in base.TOOLS]
GENERIC.append({'name': 'list_public_record_tools', 'description': 'List the %d curated public-record tools with price per result, plus actors coming in January 2027.' % len(BY_TOOL),
                'inputSchema': {'type': 'object', 'properties': {}}})
TOOLS = [make_tool(tn, c) for tn, c in BY_TOOL.items()] + GENERIC


def spend(cap):
    if spent[0] + cap > SESSION_CAP:
        raise ValueError('session spend cap reached (%.2f of %.2f USD); raise PUBLICRECORDS_SESSION_CAP_USD to continue' % (spent[0], SESSION_CAP))
    spent[0] += cap  # upper-bound accounting: the Apify-side maxTotalChargeUsd guarantees we never exceed it


def call_tool(name, args):
    args = dict(args or {})
    if name in BY_TOOL:
        c = BY_TOOL[name]
        limit = args.pop('limit', 20)
        cap = min(float(args.pop('max_charge_usd', CALL_CAP_DEFAULT)), CALL_CAP_CEIL)
        spend(cap)
        r = base.run(c['actor'], args, min(int(limit or 20), MAX_LIMIT), cap)
        r['pricing'] = price_text(c)
        return r
    if name == 'list_public_record_tools':
        return {'tools': [{'tool': k, 'title': c['title'], 'price': price_text(c)} for k, c in BY_TOOL.items()], 'coming_january_2027': CAT['coming_january']}
    if name == 'run_data_source':
        cap = min(float(args.get('max_charge_usd', CALL_CAP_DEFAULT)), CALL_CAP_CEIL)
        spend(cap)
        return base.run(args['actor'], args.get('input'), min(int(args.get('limit', 20)), MAX_LIMIT), cap)
    return base.call_tool(name, args)


def handle(msg):
    mid, method, p = msg.get('id'), msg.get('method'), msg.get('params') or {}
    ok = lambda r: {'jsonrpc': '2.0', 'id': mid, 'result': r}
    if mid is None: return None
    if method == 'initialize':
        return ok({'protocolVersion': p.get('protocolVersion') or '2025-03-26', 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'publicrecords-mcp', 'version': VERSION}})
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
        try: r = handle(json.loads(line))
        except Exception as e: r = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': str(e)}}
        if r is not None:
            sys.stdout.write(json.dumps(r) + '\n'); sys.stdout.flush()


if __name__ == '__main__':
    main()
