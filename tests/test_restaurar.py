"""Testa computador-servidor/restaurar.py contra um Firestore de mentira (servidor HTTP local)."""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, urllib.parse, unittest

AQUI = os.path.dirname(os.path.abspath(__file__)); PROG = os.path.join(AQUI, '..', 'computador-servidor')
BANCO = {}      # (col, id) -> fields(Firestore)
PATCHES = []

class Falso(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, o, c=200):
        b = json.dumps(o).encode(); self.send_response(c); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length', 0) or 0))
        self._j({'idToken': 't', 'refreshToken': 'r', 'expiresIn': '3600'})
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path.split('/documents/empresas/pronutre/')[1].split('/')
        col = p[0]; base = 'projects/p/databases/(default)/documents/empresas/pronutre/'
        docs = [{'name': base + f'{c}/{i}', 'fields': f} for (c, i), f in BANCO.items() if c == col]
        self._j({'documents': docs} if docs else {})
    def do_PATCH(self):
        n = int(self.headers.get('Content-Length', 0)); corpo = json.loads(self.rfile.read(n))
        p = urllib.parse.urlparse(self.path).path.split('/documents/empresas/pronutre/')[1].split('/')
        BANCO[(p[0], urllib.parse.unquote(p[1]))] = corpo['fields']; PATCHES.append((p[0], urllib.parse.unquote(p[1]))); self._j({})

def doc(obj): return {'j': {'stringValue': json.dumps(obj, ensure_ascii=False)}, 'upd': {'integerValue': '1'}}

class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Falso); c.porta = c.srv.server_address[1]
        threading.Thread(target=c.srv.serve_forever, daemon=True).start()
        c.tmp = tempfile.mkdtemp(); c.dest = os.path.join(c.tmp, 'dados'); os.makedirs(os.path.join(c.dest, 'completo', '2026-12-10'))
        with open(os.path.join(c.tmp, 'config.ini'), 'w') as f:
            f.write(f"[firebase]\napi_key=x\nprojeto=p\nempresa=pronutre\n[acesso]\nemail=a@b.c\nsenha=s\n[pastas]\ndestino={c.dest}\n"
                    f"[teste]\nurl_auth=http://127.0.0.1:{c.porta}\nurl_token=http://127.0.0.1:{c.porta}\nurl_firestore=http://127.0.0.1:{c.porta}\n")
        def salvar(col, o): json.dump(o, open(os.path.join(c.dest, 'completo', '2026-12-10', col + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        salvar('cargas', {'g1': {'id': 'g1', 'num': 1, 'pesoOrig': 30000}, 'g2': {'id': 'g2', 'num': 2, 'pesoOrig': 31000}, 'g3': {'id': 'g3', 'num': 3, 'obs': 'ação'}})
        salvar('negocios', {'n1': {'id': 'n1', 'cod': 'N-1'}})
        BANCO[('cargas', 'g1')] = doc({'id': 'g1', 'num': 1, 'pesoOrig': 30000})            # igual
        BANCO[('cargas', 'g2')] = doc({'id': 'g2', 'num': 2, 'pesoOrig': 99999})            # diferente
        BANCO[('cargas', 'gx')] = doc({'id': 'gx', 'num': 9})                                # só no Firebase
    @classmethod
    def tearDownClass(c): c.srv.shutdown(); shutil.rmtree(c.tmp, ignore_errors=True)
    def rodar(self, *args):
        env = dict(os.environ, PN_CONFIG=os.path.join(self.tmp, 'config.ini'))
        return subprocess.run([sys.executable, os.path.join(PROG, 'restaurar.py'), '--dia', '2026-12-10', '--colecao', 'cargas', '--colecao', 'negocios', *args],
                              capture_output=True, text=True, env=env, cwd=self.tmp)
    def test_1_simulacao_nao_grava(self):
        r = self.rodar(); self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(PATCHES, [])
        self.assertIn('faltam no Firebase 1 · diferentes 1 · só no Firebase 1', r.stdout); self.assertIn('SIMULAÇÃO', r.stdout)
    def test_2_aplicar_exige_confirmo(self):
        r = self.rodar('--aplicar'); self.assertEqual(r.returncode, 2); self.assertEqual(PATCHES, [])
    def test_3_recria_so_o_que_falta(self):
        r = self.rodar('--aplicar', '--confirmo'); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(PATCHES), [('cargas', 'g3'), ('negocios', 'n1')])
        self.assertEqual(json.loads(BANCO[('cargas', 'g3')]['j']['stringValue'])['obs'], 'ação')      # acento preservado
        self.assertEqual(json.loads(BANCO[('cargas', 'g2')]['j']['stringValue'])['pesoOrig'], 99999)   # diferente NÃO foi tocado
        self.assertIn(('cargas', 'gx'), BANCO)                                                          # nunca apaga
    def test_4_sobrescrever_volta_o_diferente(self):
        PATCHES.clear(); r = self.rodar('--aplicar', '--confirmo', '--sobrescrever'); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(PATCHES, [('cargas', 'g2')])
        self.assertEqual(json.loads(BANCO[('cargas', 'g2')]['j']['stringValue'])['pesoOrig'], 31000)

if __name__ == '__main__': unittest.main(verbosity=2)
