"""Entrada WSGI da Enzonic; mantém todas as rotas do servidor original."""
import os
import sys
from pathlib import Path
from flask import Flask

RAIZ = Path(__file__).resolve().parent
os.environ.setdefault("FITFATEC_DEMO", "1")
sys.path.insert(0, str(RAIZ / "ia_academia"))
import configuracao

app = Flask(__name__, static_folder=str(RAIZ / "public"), static_url_path="")
configuracao.APP_HOST = app
import servidor  # registra as rotas originais no objeto acima
