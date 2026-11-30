"""Sincroniza o banco com a planilha SEM perder votos/avaliacoes ja registrados.

Uso:
    python scripts/sincronizar_planilha.py caminho/planilha.xlsx            # so mostra o que mudaria
    python scripts/sincronizar_planilha.py caminho/planilha.xlsx --aplicar  # aplica

- Entra: funcionario novo (chave setor + nome) e criado; setor/lider novos tambem.
- Muda de lider: o funcionario passa para o novo lider (votos/avaliacoes seguem o funcionario).
- Sai: funcionario ausente da planilha e removido, desde que nao tenha voto nem
  avaliacao. Se tiver, o script para e avisa (nada e alterado).
- Lideres ausentes da planilha NAO sao apagados (preserva votos ja dados por eles).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import openpyxl

from importar_planilha import cpf_valido, normalizar, normalizar_cpf
from app.db import SessionLocal
from app.models import Avaliacao, Funcionario, Lider, Setor, Voto
from app.seed import init_db


def ler(caminho):
    ws = openpyxl.load_workbook(caminho, data_only=True).active
    cab = [normalizar(c).lower() for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
    try:
        ix = {k: cab.index(k) for k in ("setor", "lider", "cpf", "funcionario")}
    except ValueError:
        raise SystemExit("A planilha precisa ter as colunas: setor, lider, cpf, funcionario")
    linhas = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r or not normalizar(r[ix["funcionario"]]):
            continue
        setor, lider = normalizar(r[ix["setor"]]), normalizar(r[ix["lider"]])
        cpf, func = normalizar_cpf(r[ix["cpf"]]), normalizar(r[ix["funcionario"]])
        if not setor or not lider or not cpf_valido(cpf):
            raise SystemExit(f"Linha invalida (setor/lider/CPF): {setor} | {lider} | {r[ix['cpf']]}")
        if (setor, func) in linhas:
            raise SystemExit(f"Funcionario repetido no mesmo setor: {setor} | {func}")
        linhas[(setor, func)] = (cpf, lider)
    return linhas


def main(caminho, aplicar):
    init_db()
    novas = ler(caminho)
    db = SessionLocal()
    try:
        setores = {s.nome: s for s in db.query(Setor).all()}
        lideres = {l.cpf: l for l in db.query(Lider).all()}
        existentes = {(f.setor.nome, f.nome): f for f in db.query(Funcionario).all()}
        com_voto = {v.funcionario_id for v in db.query(Voto).all()}
        com_aval = {a.funcionario_id for a in db.query(Avaliacao).all()}

        sair = [k for k in existentes if k not in novas]
        bloqueados = [k for k in sair if existentes[k].id in com_voto or existentes[k].id in com_aval]
        if bloqueados:
            print("PARADO: estes funcionarios saem da planilha mas ja tem voto/avaliacao:")
            for k in bloqueados:
                print("  ", k)
            raise SystemExit(1)

        n_setor = n_lider = n_entra = n_troca = 0
        for (nome_setor, func), (cpf, nome_lider) in sorted(novas.items()):
            setor = setores.get(nome_setor)
            if not setor:
                setor = Setor(nome=nome_setor)
                db.add(setor); db.flush(); setores[nome_setor] = setor; n_setor += 1
            lider = lideres.get(cpf)
            if not lider:
                lider = Lider(nome=nome_lider, cpf=cpf)
                db.add(lider); db.flush(); lideres[cpf] = lider; n_lider += 1
            elif lider.nome != nome_lider:
                print(f"  nome do lider atualizado: {lider.nome} -> {nome_lider}")
                lider.nome = nome_lider
            f = existentes.get((nome_setor, func))
            if not f:
                db.add(Funcionario(nome=func, setor_id=setor.id, lider_id=lider.id)); n_entra += 1
            elif f.lider_id != lider.id:
                f.lider_id = lider.id; n_troca += 1

        for k in sair:
            db.delete(existentes[k])

        cpfs_planilha = {c for c, _ in novas.values()}
        orfaos = [l.nome for c, l in lideres.items() if c not in cpfs_planilha]
        print(f"setores novos: {n_setor} | lideres novos: {n_lider} | entram: {n_entra} | "
              f"mudam de lider: {n_troca} | saem: {len(sair)}")
        print("lideres fora da planilha (mantidos, sem liderados):", orfaos)
        if aplicar:
            db.commit()
            print("APLICADO.")
        else:
            db.rollback()
            print("Simulacao: nada foi gravado (use --aplicar).")
    finally:
        db.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    main(args[0], "--aplicar" in sys.argv)
