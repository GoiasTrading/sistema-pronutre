"""Teste de fumaça: abre o protótipo (sem Firebase) num Chrome sem tela e visita todas as telas do menu.
Falha se houver erro de JavaScript ou tela vazia. Erros de rede externa (IBGE, fontes) são ignorados."""
import http.server, socketserver, threading, os, sys, functools
from playwright.sync_api import sync_playwright

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=RAIZ)
H.log_message = lambda *a, **k: None
srv = socketserver.TCPServer(('127.0.0.1', 0), H); porta = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{porta}/sistema/prototipo-sem-firebase.html'
chrome = os.environ.get('CHROME', '/usr/bin/google-chrome')
erros, vazias = [], []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=chrome, args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1280, 'height': 800})
    pg.on('pageerror', lambda e: erros.append(str(e)[:300]))
    pg.goto(url); pg.wait_for_timeout(1200)
    telas = [v for v in pg.eval_on_selector_all('[data-v]', 'els=>[...new Set(els.map(e=>e.dataset.v))]')
             if v not in ('claro', 'escuro', 'verde', 'mapa')]
    for v in telas:
        pg.goto(url); pg.wait_for_timeout(500)
        pg.evaluate("v=>document.querySelector('[data-v=\"'+v+'\"]')?.click()", v); pg.wait_for_timeout(300)
        if len(pg.inner_text('body')) < 300: vazias.append(v)
    print('telas visitadas:', len(telas))
    b.close()
srv.shutdown()
if erros or vazias:
    print('ERROS JS:', erros); print('TELAS VAZIAS:', vazias); sys.exit(1)
print('fumaça ok')
