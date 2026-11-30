import csv
import io
import re
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .avaliacao_config import ESCALA, PERGUNTAS, TEXTOS, classificar
from .models import Avaliacao, Funcionario, Lider, Setor, Voto
from .security import COOKIE_NAME, cookie_resultados_valido, criar_cookie_resultados
from .seed import init_db


def normalizar_cpf(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def buscar_lider(db: Session, nome: str, cpf: str):
    nome = (nome or "").strip()
    cpf = normalizar_cpf(cpf)
    if not nome or not cpf:
        return None
    return (
        db.query(Lider)
        .filter(func.lower(Lider.nome) == nome.lower(), Lider.cpf == cpf)
        .first()
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/lideres/verificar")
def api_lideres_verificar(payload: dict, db: Session = Depends(get_db)):
    nome = (payload.get("nome") or "").strip()
    cpf = normalizar_cpf(payload.get("cpf") or "")
    if not nome or not cpf:
        return JSONResponse({"erro": "Informe seu nome completo e CPF."}, status_code=400)

    lider = (
        db.query(Lider)
        .filter(func.lower(Lider.nome) == nome.lower(), Lider.cpf == cpf)
        .first()
    )
    if not lider:
        return JSONResponse({"erro": "Nome ou CPF não conferem com o cadastro."}, status_code=404)

    setores = sorted({f.setor.nome for f in lider.funcionarios})
    return {"id": lider.id, "nome": lider.nome, "setor": ", ".join(setores)}


@app.get("/api/funcionarios")
def api_funcionarios(lider_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(Funcionario)
        .filter(Funcionario.lider_id == lider_id)
        .order_by(Funcionario.nome.asc())
        .all()
    )
    return {"funcionarios": [{"id": r.id, "nome": r.nome} for r in rows]}


@app.post("/api/votos")
def api_votos_criar(payload: dict, db: Session = Depends(get_db)):
    lider_id = payload.get("lider_id")
    funcionario_id = payload.get("funcionario_id")
    if not lider_id or not funcionario_id:
        return JSONResponse({"erro": "Selecione seu nome e o destaque do setor."}, status_code=400)

    lider = db.query(Lider).filter(Lider.id == lider_id).first()
    if not lider:
        return JSONResponse({"erro": "Líder não encontrado."}, status_code=404)

    funcionario = db.query(Funcionario).filter(Funcionario.id == funcionario_id).first()
    if not funcionario or funcionario.lider_id != lider.id:
        return JSONResponse({"erro": "Funcionário inválido para este líder."}, status_code=400)

    if db.query(Voto).filter(Voto.lider_id == lider.id).first():
        return JSONResponse(
            {"erro": "Você já registrou o destaque do seu setor nesta rodada."},
            status_code=409,
        )

    voto = Voto(lider_id=lider.id, funcionario_id=funcionario.id)
    db.add(voto)
    db.commit()
    return {"ok": True}


@app.get("/resultados", response_class=HTMLResponse)
def resultados_menu(request: Request):
    if not cookie_resultados_valido(request.cookies.get(COOKIE_NAME)):
        return templates.TemplateResponse("resultados_login.html", {"request": request, "erro": None})
    return templates.TemplateResponse("resultados_menu.html", {"request": request})


@app.get("/resultados/destaques", response_class=HTMLResponse)
def resultados(request: Request, db: Session = Depends(get_db)):
    if not cookie_resultados_valido(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse(url="/resultados", status_code=303)

    votos = (
        db.query(Voto)
        .join(Lider, Voto.lider_id == Lider.id)
        .join(Funcionario, Voto.funcionario_id == Funcionario.id)
        .join(Setor, Funcionario.setor_id == Setor.id)
        .order_by(Setor.nome.asc(), Lider.nome.asc())
        .all()
    )

    setores = {}
    for v in votos:
        setor_nome = v.funcionario.setor.nome
        setores.setdefault(setor_nome, []).append(
            {
                "lider": v.lider.nome,
                "destaque": v.funcionario.nome,
                "data": v.criado_em.strftime("%d/%m/%Y %H:%M") if v.criado_em else "",
            }
        )
    grupos = [{"setor": nome, "itens": itens} for nome, itens in sorted(setores.items())]

    return templates.TemplateResponse("resultados.html", {"request": request, "grupos": grupos})


# ------------------------------------------------------------ avaliacao ----

@app.get("/avaliacao", response_class=HTMLResponse)
def avaliacao_page(request: Request):
    return templates.TemplateResponse(
        "avaliacao.html",
        {"request": request, "perguntas": PERGUNTAS, "textos": TEXTOS, "escala": ESCALA},
    )


@app.post("/api/avaliacao/liderados")
def api_avaliacao_liderados(payload: dict, db: Session = Depends(get_db)):
    lider = buscar_lider(db, payload.get("nome"), payload.get("cpf"))
    if not lider:
        return JSONResponse({"erro": "Nome ou CPF não conferem com o cadastro."}, status_code=404)

    feitas = {a.funcionario_id for a in db.query(Avaliacao).filter(Avaliacao.lider_id == lider.id).all()}
    liderados = sorted(lider.funcionarios, key=lambda f: (f.setor.nome, f.nome))
    return {
        "lider": lider.nome,
        "liderados": [
            {"id": f.id, "nome": f.nome, "setor": f.setor.nome, "avaliado": f.id in feitas}
            for f in liderados
        ],
    }


@app.post("/api/avaliacao")
def api_avaliacao_criar(payload: dict, db: Session = Depends(get_db)):
    lider = buscar_lider(db, payload.get("nome"), payload.get("cpf"))
    if not lider:
        return JSONResponse({"erro": "Nome ou CPF não conferem com o cadastro."}, status_code=404)

    funcionario = db.query(Funcionario).filter(Funcionario.id == payload.get("funcionario_id")).first()
    if not funcionario or funcionario.lider_id != lider.id:
        return JSONResponse({"erro": "Colaborador inválido para este líder."}, status_code=400)

    notas = payload.get("notas")
    if (
        not isinstance(notas, list)
        or len(notas) != len(PERGUNTAS)
        or any(isinstance(n, bool) or not isinstance(n, int) or n < 0 or n > 10 for n in notas)
    ):
        return JSONResponse({"erro": "Responda todas as perguntas com notas de 0 a 10."}, status_code=400)

    if (
        db.query(Avaliacao)
        .filter(Avaliacao.lider_id == lider.id, Avaliacao.funcionario_id == funcionario.id)
        .first()
    ):
        return JSONResponse({"erro": "Este colaborador já foi avaliado por você."}, status_code=409)

    dados = {f"nota_{i + 1}": n for i, n in enumerate(notas)}
    for campo, _, _ in TEXTOS:
        dados[campo] = (payload.get(campo) or "").strip()[:2000] or None
    db.add(Avaliacao(lider_id=lider.id, funcionario_id=funcionario.id, **dados))
    db.commit()
    return {"ok": True}


def _avaliacoes_resumo(db: Session):
    avals = (
        db.query(Avaliacao)
        .join(Funcionario, Avaliacao.funcionario_id == Funcionario.id)
        .join(Setor, Funcionario.setor_id == Setor.id)
        .order_by(Setor.nome.asc(), Funcionario.nome.asc())
        .all()
    )
    grupos = {}
    for a in avals:
        grupos.setdefault(a.funcionario.setor.nome, []).append(
            {
                "funcionario": a.funcionario.nome,
                "lider": a.lider.nome,
                "notas": a.notas,
                "media": a.media,
                "classificacao": classificar(a.media),
                "pontos_fortes": a.pontos_fortes or "",
                "pontos_desenvolver": a.pontos_desenvolver or "",
                "reconhecimento": a.reconhecimento or "",
                "data": a.criado_em.strftime("%d/%m/%Y %H:%M") if a.criado_em else "",
            }
        )

    avaliadas_por_lider = {}
    for a in avals:
        avaliadas_por_lider[a.lider_id] = avaliadas_por_lider.get(a.lider_id, 0) + 1
    progresso = [
        {"lider": l.nome, "feitas": avaliadas_por_lider.get(l.id, 0), "total": len(l.funcionarios)}
        for l in db.query(Lider).order_by(Lider.nome.asc()).all()
    ]
    return grupos, progresso, len(avals)


@app.get("/resultados/avaliacoes", response_class=HTMLResponse)
def resultados_avaliacoes(request: Request, db: Session = Depends(get_db)):
    if not cookie_resultados_valido(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse(url="/resultados", status_code=303)
    grupos, progresso, total = _avaliacoes_resumo(db)
    return templates.TemplateResponse(
        "resultados_avaliacoes.html",
        {
            "request": request,
            "grupos": [{"setor": k, "itens": v} for k, v in sorted(grupos.items())],
            "progresso": progresso,
            "total": total,
            "n_perguntas": len(PERGUNTAS),
        },
    )


@app.get("/resultados/avaliacoes.csv")
def resultados_avaliacoes_csv(request: Request, db: Session = Depends(get_db)):
    if not cookie_resultados_valido(request.cookies.get(COOKIE_NAME)):
        return RedirectResponse(url="/resultados", status_code=303)
    grupos, _, _ = _avaliacoes_resumo(db)
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";")
    w.writerow(
        ["Setor", "Colaborador", "Líder"]
        + [f"P{i}" for i in range(1, len(PERGUNTAS) + 1)]
        + ["Média", "Classificação"]
        + [titulo for _, titulo, _ in TEXTOS]
        + ["Data"]
    )
    for setor, itens in sorted(grupos.items()):
        for it in itens:
            w.writerow(
                [setor, it["funcionario"], it["lider"]]
                + it["notas"]
                + [f"{it['media']:.1f}".replace(".", ","), it["classificacao"]]
                + [it["pontos_fortes"], it["pontos_desenvolver"], it["reconhecimento"]]
                + [it["data"]]
            )
    corpo = saida.getvalue().encode("utf-8-sig")  # BOM para o Excel abrir em UTF-8
    return Response(
        corpo,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="avaliacoes.csv"'},
    )


@app.get("/resultados/sair")
def resultados_sair():
    resp = RedirectResponse(url="/resultados", status_code=303)
    resp.delete_cookie(COOKIE_NAME)
    return resp


@app.post("/resultados", response_class=HTMLResponse)
def resultados_login(request: Request, senha: str = Form(...)):
    if senha != config.RESULTS_KEY:
        return templates.TemplateResponse(
            "resultados_login.html",
            {"request": request, "erro": "Senha incorreta."},
            status_code=401,
        )
    resp = RedirectResponse(url="/resultados", status_code=303)
    resp.set_cookie(
        COOKIE_NAME,
        criar_cookie_resultados(),
        httponly=True,
        samesite="lax",
    )
    return resp
