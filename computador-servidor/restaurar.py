# -*- coding: utf-8 -*-
"""
Pronutre · restauração a partir da cópia completa do computador servidor.

Uso (na pasta do programa, com o config.ini já preenchido):
  python restaurar.py --dia 2026-12-10                      → SIMULA: mostra o que falta e o que difere (não grava nada)
  python restaurar.py --dia 2026-12-10 --aplicar --confirmo → recria só o que está FALTANDO no Firebase
  python restaurar.py --dia 2026-12-10 --aplicar --confirmo --sobrescrever
                                                            → também volta ao conteúdo da cópia os documentos que mudaram
Opções: --colecao negocios --colecao cargas (só estas; padrão: todas menos o histórico "log")
        --usuario gestao@pronutre.com.br (pede a senha; use um usuário de Gestão, porque o usuário "Servidor" não tem
        permissão de gravar contratos, cargas etc.)
NUNCA apaga nada no Firebase: documentos que existem lá e não estão na cópia são só listados.
"""
import argparse, getpass, json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import servidor_pronutre as srv


def codificar(col, obj):
    """Mesmo formato que o ERP grava: {j: JSON, upd: ms} (usuarios e config são gravados como estão)."""
    if col in srv.SEM_UPD:
        return obj
    d = {"j": json.dumps(obj, ensure_ascii=False, separators=(",", ":")), "upd": int(time.time() * 1000), "por": "restauração"}
    if col == "log":
        d["q"] = obj.get("q") or srv.agora_iso()
    return d


def ler_copia(dia, col):
    p = os.path.join(srv.DESTINO, "completo", dia, f"{col}.json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def principal(argv=None):
    ap = argparse.ArgumentParser(description="Restaura o Firebase a partir da cópia completa do dia.")
    ap.add_argument("--dia", required=True, help="AAAA-MM-DD, pasta em completo\\")
    ap.add_argument("--colecao", action="append", help="repita para várias; padrão: todas menos log")
    ap.add_argument("--usuario"); ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--confirmo", action="store_true", help="obrigatório com --aplicar")
    ap.add_argument("--sobrescrever", action="store_true")
    a = ap.parse_args(argv)
    if a.aplicar and not a.confirmo:
        print("Com --aplicar é preciso também --confirmo."); return 2
    if not os.path.isdir(os.path.join(srv.DESTINO, "completo", a.dia)):
        print("Não existe cópia completa de", a.dia, "em", os.path.join(srv.DESTINO, "completo")); return 2
    if a.usuario:
        srv.USUARIO = a.usuario.strip().lower(); srv.SENHA = os.environ.get("PN_SENHA") or getpass.getpass("Senha de " + srv.USUARIO + ": ")
    cols = a.colecao or [c for c in srv.COLECOES + srv.SEM_UPD if c != "log"]
    falta = dif = igual = extra = gravados = 0
    for col in cols:
        copia = ler_copia(a.dia, col)
        if copia is None:
            print(f"[{col}] sem arquivo na cópia; ignorado"); continue
        atual = {i: (d if col in srv.SEM_UPD else srv.abrir(d)) for i, d in srv.listar(col)}
        faltam = [i for i in copia if i not in atual]
        mudaram = [i for i in copia if i in atual and atual[i] != copia[i]]
        sobras = [i for i in atual if i not in copia]
        falta += len(faltam); dif += len(mudaram); extra += len(sobras); igual += len(copia) - len(faltam) - len(mudaram)
        print(f"[{col}] cópia {len(copia)} · faltam no Firebase {len(faltam)} · diferentes {len(mudaram)} · só no Firebase {len(sobras)}")
        if not a.aplicar:
            continue
        alvo = faltam + (mudaram if a.sobrescrever else [])
        for i in alvo:
            campos = {k: v for k, v in codificar(col, copia[i]).items()}
            srv.http("PATCH", f"{srv.BASE}/{col}/{urllib.parse.quote(i, safe='')}", {"fields": {k: srv.para_valor(v) for k, v in campos.items()}}, srv.S.obter())
            gravados += 1
    print(f"\nResumo: iguais {igual} · faltando {falta} · diferentes {dif} · só no Firebase {extra}")
    print(f"Gravados agora: {gravados}" if a.aplicar else "SIMULAÇÃO: nada foi gravado. Para aplicar: --aplicar --confirmo")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
