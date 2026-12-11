# -*- coding: utf-8 -*-
"""MCP "profit-total": o Claude usa o Profit Pro (Nelogica) em SEGUNDO PLANO, sem a sua tela.

Tudo por mensagens do Windows direto nos controles do Profit (controle.py): não mexe no mouse, não digita no
teclado físico, não traz a janela para a frente. Você continua usando o PC normalmente.

Segurança no código (controle.checar_alvo): clique só no Editor de Estratégias, nas caixas de diálogo (exportar,
salvar, mensagens) e na barra de menus do topo. Gráfico de operação, boleta, book, Super DOM e o botão Automação
são recusados. Nenhuma ferramenta manda ordem nem ativa automação.

Projeto NÃO oficial, sem vínculo com a Nelogica.

Extensões suas (fora do git): se existir `extras_locais.py` ao lado deste arquivo, a função `registrar(mcp, servidor)`
dele é chamada no início (para ferramentas próprias, como backtests em Python).
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

from mcp.server.fastmcp import FastMCP, Image  # noqa: E402

import controle as C  # noqa: E402

# Pasta onde o Profit grava as exportações (Arquivo → Exportar Dados Históricos). Sem acento no caminho: o Profit se
# perde com "Á". Pasta onde profit_importar_negocios guarda os negócios compactados.
PASTA_EXPORT = os.environ.get("PROFIT_EXPORT_DIR") or os.path.join(os.path.expanduser("~"), "Documents", "profit_trades")
PASTA_NEG = os.environ.get("PROFIT_DADOS_DIR") or os.path.join(AQUI, "dados")
# Base dos caminhos relativos de profit_codigo_colar (ex.: "estrategias/minha.ntsl").
PASTA_CODIGO = os.environ.get("PROFIT_CODIGO_DIR") or os.getcwd()

mcp = FastMCP("profit-total", instructions=(
    "Controle do Profit Pro em SEGUNDO PLANO, sem a tela do usuário: NUNCA usar computer-use no Profit; usar "
    "estas ferramentas. Coordenadas = pixels físicos da tela com o Profit maximizado (0,0 a 1920,1032); "
    "profit_foto mostra a janela mesmo atrás de outras (não funciona minimizado). Editor: profit_codigo_ler, "
    "profit_codigo_colar (arquivo .ntsl ou texto), profit_executar (backtest; botões pela acessibilidade do Windows), "
    "profit_parar, profit_botoes_execucao, profit_console (lê o ConsoleLog; o Executar mostra pavio H/L e agressão "
    "de cada candle via ConsoleLog), profit_periodo_editor (troca ativo/período do gráfico do editor: '20R', '15', "
    "'WINFUT'; nunca por profit_tecla no gráfico, que abre a busca sempre-no-topo na tela do usuário). "
    "Menu principal: profit_menu (ex. Estratégias/Editor de Estratégias). Genérico: profit_barras + profit_botao (aperta botão/menu pelo nome, o jeito mais confiável), profit_clicar, profit_tecla (ctrl+a, enter, down...), profit_digitar, profit_texto (caixa de edição), "
    "profit_janelas (diálogos abertos), profit_controle (o que há num ponto), profit_ler_tela (OCR de uma região). "
    "Dados: profit_importar_negocios (compacta exportações 'Trade'). Recusa no código: gráfico de operação, "
    "boleta, book, DOM e botão Automação. Nunca mandar ordem nem ativar/pausar automação. Responder em pt-BR, curto."))


def _img(img, largura):
    if largura and img.width > largura:
        img = img.resize((largura, int(img.height * largura / img.width)))
    b = io.BytesIO(); img.convert("RGB").save(b, "JPEG", quality=80)
    return Image(data=b.getvalue(), format="jpeg")


# ------------------------------------------------------------------ olhar
@mcp.tool()
def profit_foto(x0: int = 0, y0: int = 0, x1: int = 1920, y1: int = 1032, largura: int = 1400) -> Image:
    """Foto da janela do Profit (mesmo atrás de outras janelas), recortada em x0,y0-x1,y1 (pixels físicos)."""
    return _img(C.foto(x0, y0, x1, y1), largura)


@mcp.tool()
def profit_ler_tela(x0: int, y0: int, x1: int, y1: int) -> str:
    """Texto (OCR) de uma região da janela do Profit."""
    return C.ocr(C.foto(x0, y0, x1, y1)) or "(nenhum texto lido)"


@mcp.tool()
def profit_janelas() -> str:
    """Janelas do Profit abertas (principal e diálogos), com o retângulo de cada uma."""
    out = []
    for h in C.janelas_profit():
        if C.classe(h) == "TApplication":
            continue
        out.append(f"{h} {C.classe(h)} '{C.titulo(h)}' {C.retangulo(h)}{' MINIMIZADA' if C.u.IsIconic(h) else ''}")
    return "\n".join(out)


@mcp.tool()
def profit_controle(x: int, y: int) -> str:
    """Qual controle do Profit está no ponto (classe e cadeia de pais) e se é área liberada."""
    topo = C.janela_no_ponto(x, y)
    h, cx, cy = C.filho_no_ponto(topo, x, y)
    try:
        C.checar_alvo(x, y); ok = "liberado"
    except Exception as e:  # noqa: BLE001
        ok = str(e)
    return f"{C.classe(h)} < {' < '.join(C.ancestrais(h)[1:7])} | texto='{C.ler_texto_controle(h)[:80]}' | {ok}"


# ------------------------------------------------------------------ agir
@mcp.tool()
def profit_clicar(x: int, y: int, direito: bool = False, duplo: bool = False) -> str:
    """Clique em segundo plano (não mexe no mouse). Só Editor, diálogos e barra de menus."""
    return C.clicar(x, y, direito, duplo)


_AVISO_BUSCA = (" | AVISO: isto abriu a 'Busque Ativos ou Períodos' (sempre no topo da tela do usuário); já foi fechada. "
                "Para trocar ativo/período do gráfico do editor use profit_periodo_editor.")


@mcp.tool()
def profit_tecla(combo: str, vezes: int = 1) -> str:
    """Tecla no último controle clicado: 'enter', 'esc', 'tab', 'down', 'ctrl+a', 'ctrl+c', 'f1'...
    Se a tecla abrir a busca de ativos/períodos de um gráfico, ela é escondida e fechada na hora."""
    novas = C.tecla(combo, vezes=vezes)
    return f"{combo} x{vezes}" + (_AVISO_BUSCA if novas else "")


@mcp.tool()
def profit_digitar(texto: str) -> str:
    """Digita texto (caractere a caractere) no último controle clicado. Nunca deixa busca aberta na tela."""
    novas = C.digitar(texto)
    return f"digitado ({len(texto)} caracteres)" + (_AVISO_BUSCA if novas else "")


@mcp.tool()
def profit_periodo_editor(texto: str) -> str:
    """Troca o período ou o ativo do gráfico do Editor de Estratégias: '20R' (Renko 20), '5', '15', '60', 'WINFUT'.
    A busca 'Busque Ativos ou Períodos' abre fora da tela e fecha sozinha. Devolve o cabeçalho do gráfico (OCR)."""
    return "gráfico do editor agora: " + C.periodo_editor(texto)


@mcp.tool()
def profit_texto(x: int, y: int, texto: str) -> str:
    """Troca o texto inteiro da caixa de edição no ponto (ex.: nome do arquivo na janela Salvar)."""
    return C.definir_texto(x, y, texto)


@mcp.tool()
def profit_barras() -> str:
    """Barras e menus do Profit com os nomes dos botões (lidos pela acessibilidade do Windows)."""
    return "\n".join(f"{nome or '(sem nome)'} @{retangulo}: {', '.join(itens)}"
                     for h, nome, itens in C.barras() for retangulo in [C.retangulo(h)])


@mcp.tool()
def profit_botao(barra: str, botao: str) -> str:
    """Aperta um botão ou abre um menu pelo NOME, sem mouse (ex.: barra='FileSubmenu', botao='Salvar';
    barra='Menu', botao='Arquivo'). Recusa Automação, Negociação, boleta, DOM e gráficos de operação."""
    return "apertado: " + C.apertar_botao(barra, botao)


@mcp.tool()
def profit_foto_editor() -> Image:
    """Foto do Editor de Estratégias, mesmo aberto fora da área visível do Profit."""
    img = C.foto_editor(); buf = io.BytesIO(); img.save(buf, "JPEG", quality=80)
    return Image(data=buf.getvalue(), format="jpeg")


@mcp.tool()
def profit_menu(caminho: str) -> str:
    """Abre um item do menu principal SEM mouse, ex.: 'Estratégias/Editor de Estratégias'. Recusa Negociação,
    Automação, boleta, DOM."""
    return "aberto: " + C.abrir_menu(caminho)


# ------------------------------------------------------------------ editor de estratégias
@mcp.tool()
def profit_codigo_ler() -> str:
    """Código NTSL da aba ativa do Editor de Estratégias."""
    return C.ler_codigo()


@mcp.tool()
def profit_codigo_colar(arquivo: str = "", codigo: str = "") -> str:
    """Substitui o código da aba ativa do editor (arquivo .ntsl do projeto ou texto). Não salva no Profit."""
    if arquivo:
        cam = arquivo if os.path.isabs(arquivo) else os.path.join(PASTA_CODIGO, arquivo)
        codigo = open(cam, encoding="utf-8").read()
    if not codigo:
        return "nada para colar"
    C.colar_codigo(codigo)
    lido = C.ler_codigo()
    ok = lido.replace("\r\n", "\n").strip() == codigo.replace("\r\n", "\n").strip()
    return f"colado ({len(codigo)} caracteres); conferido: {'igual' if ok else 'DIFERENTE'}"


@mcp.tool()
def profit_executar(espera_max_s: int = 120, salvar_console: str = "") -> str:
    """▶ Executar no editor (para antes se já estiver rodando), espera o console parar de crescer e devolve
    o começo e o fim dele. salvar_console = caminho .txt para gravar o console inteiro."""
    C.limpar_console(); C.executar()
    ant, estavel, fim = -1, 0, time.time() + espera_max_s
    while time.time() < fim and estavel < 3:
        time.sleep(2)
        n = len(C.console())
        estavel = estavel + 1 if n == ant and n > 0 else 0
        ant = n
    t = C.console()
    if salvar_console:
        open(salvar_console, "w", encoding="utf-8").write(t)
    if len(t) > 6000:
        t = t[:3000] + f"\n... ({len(t)} caracteres; use salvar_console) ...\n" + t[-2500:]
    return t or "(console vazio)"


@mcp.tool()
def profit_parar() -> str:
    """■ Parar a execução do editor."""
    return C.parar()


@mcp.tool()
def profit_botoes_execucao() -> str:
    """Estado dos botões da barra Execução do editor (Executar, Próxima instrução, Reiniciar, Parar)."""
    return "\n".join(f"{n}: {'desativado' if d else 'ativo'}" for n, d, _ in C.botoes_execucao())


@mcp.tool()
def profit_console(limpar: bool = False, salvar: str = "") -> str:
    """Texto do console do editor (avisos de compilação e linhas de ConsoleLog)."""
    t = C.console()
    if limpar:
        C.limpar_console()
    if salvar:
        open(salvar, "w", encoding="utf-8").write(t)
    if len(t) > 8000:
        t = t[:4000] + f"\n... ({len(t)} caracteres; use salvar) ...\n" + t[-3500:]
    return t or "(console vazio)"


# ------------------------------------------------------------------ dados
@mcp.tool()
def profit_importar_negocios() -> str:
    """Compacta as exportações 'Trade' (negócio a negócio) do Profit, da pasta PROFIT_EXPORT_DIR, em
    PROFIT_DADOS_DIR/ATIVO_AAAA-MM-DD.csv.gz (data;hora;preco;qtd;agr com C/V/L) e apaga o CSV bruto.
    WINFUT vira WIN e WDOFUT vira WDO no nome do arquivo."""
    os.makedirs(PASTA_NEG, exist_ok=True)
    feitos = []
    for nome in sorted(os.listdir(PASTA_EXPORT)):
        if not ("_Trade_" in nome and nome.endswith(".csv")):
            continue
        ativo = nome.split("_", 1)[0]
        ativo = {"WINFUT": "WIN", "WDOFUT": "WDO"}.get(ativo, ativo)
        d = nome.rsplit("_", 1)[1][:-4]                      # dd-mm-aaaa
        dd, mm, aa = d.split("-")
        src = os.path.join(PASTA_EXPORT, nome)
        dst = os.path.join(PASTA_NEG, f"{ativo}_{aa}-{mm}-{dd}.csv.gz")
        linhas = []
        with open(src, encoding="latin-1") as f:
            for r in csv.reader(f, delimiter=";"):
                if len(r) < 8 or not r[2][:1].isdigit():
                    continue
                a = r[7].strip()
                ag = "C" if a.startswith("Comprador") else ("V" if a.startswith("Vendedor") else "L")
                linhas.append((r[1], r[2], r[4].replace(".", "").replace(",", "."), r[5].replace(".", ""), ag))
        linhas.reverse()
        with gzip.open(dst, "wt", encoding="ascii", newline="") as g:
            g.write("data;hora;preco;qtd;agr\n")
            for x in linhas:
                g.write(";".join(x) + "\n")
        os.remove(src)
        feitos.append(f"{ativo} {aa}-{mm}-{dd}: {len(linhas)} negócios")
    return "\n".join(feitos) or "nenhuma exportação 'Trade' nova"


# ------------------------------------------------------------------ extensões locais (opcional, fora do git)
try:
    import extras_locais  # noqa: E402
except ImportError:
    extras_locais = None
if extras_locais is not None:
    extras_locais.registrar(mcp, sys.modules[__name__])


if __name__ == "__main__":
    mcp.run()
