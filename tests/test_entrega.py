"""Confere os arquivos da entrega: fluxo do n8n íntegro, sem segredos e .env.example completo."""
import json
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
WORKFLOW = json.loads((RAIZ / "n8n" / "workflow.json").read_text(encoding="utf-8"))
NODES = {n["name"]: n for n in WORKFLOW["nodes"]}


def test_workflow_conexoes_apontam_para_nodes_existentes():
    for origem, saidas in WORKFLOW["connections"].items():
        assert origem in NODES, f"conexão parte de um node inexistente: {origem}"
        for saida in saidas.get("main", []):
            for destino in saida or []:
                assert destino["node"] in NODES, f"{origem} aponta para node inexistente: {destino['node']}"


def test_workflow_todo_node_esta_conectado():
    ligados = set(WORKFLOW["connections"])
    for saidas in WORKFLOW["connections"].values():
        for saida in saidas.get("main", []):
            ligados.update(d["node"] for d in saida or [])
    soltos = [n for n, no in NODES.items() if not no["type"].endswith("stickyNote") and n not in ligados]
    assert not soltos, f"nodes sem conexão: {soltos}"


def test_workflow_chama_a_api_de_classificacao():
    no = NODES["Classificar com IA (API)"]
    assert no["parameters"]["url"].endswith("/classificar")
    assert no.get("onError") == "continueErrorOutput", "sem saída de erro a contingência nunca roda"


def test_workflow_exportado_sem_credenciais():
    texto = json.dumps(WORKFLOW)
    for no in WORKFLOW["nodes"]:
        for cred in (no.get("credentials") or {}).values():
            assert "data" not in cred, f"credencial com dados no node {no['name']}"
    assert not re.search(r"EAA[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}", texto), "token ou chave no fluxo"


def _arquivos_versionados() -> list[Path]:
    try:
        saida = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git indisponível")
    return [RAIZ / linha for linha in saida.splitlines() if linha]


def test_repositorio_sem_env_nem_chaves():
    arquivos = _arquivos_versionados()
    assert not any(a.name == ".env" for a in arquivos), ".env não pode ir para o GitHub"
    padrao = re.compile(r"AIza[0-9A-Za-z_-]{30,}|EAA[A-Za-z0-9]{40,}|gh[opsu]_[A-Za-z0-9]{30,}")
    for arquivo in arquivos:
        if arquivo.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".pdf"} or not arquivo.is_file():
            continue
        assert not padrao.search(arquivo.read_text(encoding="utf-8", errors="ignore")), f"possível chave em {arquivo}"


def test_readme_nao_tem_imagem_quebrada():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    imagens = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", readme)
    assert imagens, "o README precisa mostrar os prints do fluxo"
    faltando = [i for i in imagens if not i.startswith("http") and not (RAIZ / i).is_file()]
    assert not faltando, f"imagens citadas no README que não existem: {faltando}"


def test_env_example_lista_todas_as_variaveis_da_api():
    usadas = set(re.findall(r'_(?:texto|inteiro|decimal)\("([A-Z_]+)"', (RAIZ / "app" / "config.py").read_text("utf-8")))
    exemplo = set(re.findall(r"^([A-Z_]+)=", (RAIZ / ".env.example").read_text("utf-8"), re.MULTILINE))
    assert usadas and usadas <= exemplo, f"faltam no .env.example: {sorted(usadas - exemplo)}"
