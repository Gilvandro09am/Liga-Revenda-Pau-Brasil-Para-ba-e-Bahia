from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import pathlib,threading,subprocess,time,sys,json,os
os.chdir(pathlib.Path(__file__).parent)
def atualizar():
    from bases import versao
    if not pathlib.Path('dados.js').exists() or versao()[0]!=version():
        subprocess.run([sys.executable,'direto.py'],check=True)

def version():
    return json.loads(pathlib.Path('dados.js').read_text().split('=',1)[1])['version']
def watch():
    while True:
        try:
            atualizar()
        except Exception as exc:
            print('Falha na leitura. Nova tentativa em 60 segundos.',exc)
        time.sleep(60)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=self.path.split('?',1)[0].strip('/')
        if path=='versao':
            data=version().encode()
            mime='text/plain'
        elif path in ('','index.html','simulador.html','dados.js','img/pau-brasil.png'):
            data=pathlib.Path(path or 'index.html').read_bytes()
            mime={'.js':'application/javascript','.png':'image/png'}.get(pathlib.Path(path).suffix,'text/html')
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mime if mime=='image/png' else mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    threading.Thread(target=watch,daemon=True).start()
    print('Abra http://127.0.0.1:8765')
    if '--abrir' in sys.argv:
        import webbrowser
        webbrowser.open('http://127.0.0.1:8765')
    server.serve_forever()

