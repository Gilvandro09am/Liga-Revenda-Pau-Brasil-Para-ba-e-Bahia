import servidor as s
from http.client import HTTPConnection
server=s.ThreadingHTTPServer(('127.0.0.1',0),s.Handler)
s.threading.Thread(target=server.serve_forever,daemon=True).start()
for route,status in [('/',200),('/dados.js',200),('/versao',200),('/temporada.pbix',404)]:
    conn=HTTPConnection(*server.server_address)
    conn.request('GET',route)
    res=conn.getresponse()
    assert res.status==status
    content=res.read()
    if route=='/dados.js':
        groups=s.json.loads(content.split(b'=',1)[1])['groups']
        for rows,n,total in zip(groups.values(),[15,17,11],[120,100,100]):
            assert len(rows)==n
            for r in rows:
                assert sum(i['w'] for i in r['items'])==total
                assert sum(i['w'] for i in r['items'] if i['value']>=i['goal']>0)==r['points']
                assert r['rank']==1+len(set(x['score'] for x in rows if x['score']>r['score'])) if total==120 else r['rank']==1+sum(x['score']>r['score'] for x in rows)
server.shutdown()
print('OK')
