"""
ATUALIZAR CONCURSOS DO PARANÁ (com prazo de inscrição)

Lê a seção "Paraná" da página pública do PCI Concursos (região Sul) e gera
data/concursos_pr.json. Só biblioteca padrão, sem segredo.

Não é um feed oficial: se a página mudar de formato, o script avisa, mantém o
JSON anterior e sai com erro (o site mostra quando foi a última atualização).
"""

import datetime
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "data" / "concursos_pr.json"
URL = "https://www.pciconcursos.com.br/concursos/sul/"
MINIMO = 5  # menos que isso = o formato da página mudou


def texto(trecho):
    trecho = re.sub(r"<br\s*/?>|</span>", " | ", trecho)
    trecho = html.unescape(re.sub(r"<[^>]+>", "", trecho))
    return " ".join(trecho.split()).strip(" |")


def bloco(item, classe):
    m = re.search(r'<div class="%s">(.*?)</div>' % classe, item, re.S)
    return texto(m.group(1)) if m else ""


def data_iso(dia, mes, ano):
    try:
        return datetime.date(int(ano), int(mes), int(dia)).isoformat()
    except ValueError:
        return ""


def prazo(bruto):
    """'06/01/2027', '04 a | 25/01/2027', '30/12/2026 a | 01/02/2027' -> (inicio, fim)."""
    datas = re.findall(r"(\d{2})/(\d{2})/(\d{4})", bruto)
    if not datas:
        return "", ""
    fim = data_iso(*datas[-1])
    inicio = ""
    m = re.match(r"\s*(\d{2})(?:/(\d{2}))?(?:/(\d{4}))?\s+a\b", bruto)
    if m:
        dia, mes, ano = m.groups()
        inicio = data_iso(dia, mes or datas[-1][1], ano or datas[-1][2])
    return inicio, fim


def extrair(pagina):
    a = pagina.find('id="PR"')
    b = pagina.find('id="RS"', a)
    if a < 0 or b < 0:
        return []
    itens, vistos = [], set()
    for item in re.split(r'(?=<div class="(?:na|da|ea)")', pagina[a:b]):
        m = re.search(r'<a href="([^"]+)"[^>]*>(.*?)</a>', item, re.S)
        if not m or not m.group(1).startswith("https://www.pciconcursos.com.br/"):
            continue
        info = [p.strip() for p in bloco(item, "cd").split("|") if p.strip()]
        inicio, fim = prazo(bloco(item, "ce"))
        if not fim:
            continue
        reg = {
            "orgao": texto(m.group(2)),
            "link": m.group(1),
            "resumo_vagas": info[0] if info else "",
            "cargos": info[1] if len(info) > 1 else "",
            "escolaridade": info[2] if len(info) > 2 else "",
            "inicio": inicio,
            "fim": fim,
        }
        chave = tuple(reg.values())
        if chave not in vistos:
            vistos.add(chave)
            itens.append(reg)
    itens.sort(key=lambda r: (r["fim"], r["orgao"]))
    return itens


def main():
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (EstudaAi)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            pagina = r.read().decode("utf-8", "replace")
    except Exception as erro:
        print(f"::warning::PCI Concursos não respondeu: {erro}")
        return 1
    itens = extrair(pagina)
    if len(itens) < MINIMO:
        print(f"::warning::Só {len(itens)} itens do PR; o formato da página pode ter mudado.")
        return 1
    SAIDA.write_text(
        json.dumps(
            {
                "atualizado_em": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "fonte": {"nome": "PCI Concursos", "url": URL},
                "concursos": itens,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"OK: {len(itens)} concursos do Paraná")
    return 0


if __name__ == "__main__":
    sys.exit(main())
