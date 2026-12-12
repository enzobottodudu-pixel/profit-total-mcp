<p align="center">
  <img src="docs/banner.svg" alt="profit-total: o Claude usa o Profit Pro em segundo plano" width="100%">
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white">
  <img alt="MCP" src="https://img.shields.io/badge/MCP-servidor%20stdio-22d3ee">
  <img alt="Licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-34d399">
  <img alt="Não oficial" src="https://img.shields.io/badge/projeto-n%C3%A3o%20oficial-f87171">
</p>

> [!IMPORTANT]
> **Projeto não oficial.** Sem vínculo, patrocínio ou aprovação da **Nelogica**. "Profit" e "Profit Pro" são marcas
> da Nelogica, citadas só para dizer com qual programa este servidor conversa. Use por sua conta e risco, respeitando
> os termos de uso do Profit. Nada aqui é recomendação de investimento, e backtest não garante resultado.

**profit-total** é um servidor [MCP](https://modelcontextprotocol.io) que deixa o Claude usar o **Profit Pro** no
Windows **em segundo plano**: ler e colar código NTSL no Editor de Estratégias, rodar o backtest, ler o console
(`ConsoleLog`), apertar botões de menu, tirar foto da janela e ler texto por OCR.

Tudo acontece por mensagens do Windows enviadas direto aos controles do Profit. O mouse não se mexe, nada é digitado
no seu teclado e o Profit não vem para a frente. Você continua usando o PC enquanto o Claude trabalha.

<p align="center">
  <img src="docs/backtest.gif" alt="O Claude cola uma estratégia de exemplo no Editor de Estratégias, roda o backtest e lê o console; à direita, quadros reais do editor capturados em segundo plano" width="100%">
</p>
<p align="center"><sub>
  Captura real: <code>profit_codigo_colar</code> e <code>profit_executar</code> chamados pelo protocolo MCP, com o editor
  fotografado por <code>PrintWindow</code> enquanto ficava escondido atrás dos gráficos. As esperas aparecem aceleradas.
  A estratégia é <a href="exemplos/demo_medias.ntsl"><code>exemplos/demo_medias.ntsl</code></a>, só um exemplo didático:
  sem custos, sem slippage e sem recomendação.
</sub></p>

## Sumário

- [Como funciona](#como-funciona)
- [Travas de segurança](#travas-de-segurança)
- [Ferramentas](#ferramentas)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Configuração no Claude](#configuração-no-claude)
- [Exemplos de pedidos](#exemplos-de-pedidos)
- [Limitações conhecidas](#limitações-conhecidas)
- [Problemas resolvidos](#problemas-resolvidos)
- [Extensões locais](#extensões-locais)
- [Licença](#licença)

## Como funciona

<p align="center">
  <img src="docs/fluxo.svg" alt="Claude chama o MCP, o MCP fala com o Profit por mensagens do Windows e devolve o resultado" width="100%">
</p>

| Peça | O que faz |
|---|---|
| `PostMessage` | Cliques e teclas entregues direto no controle certo (o editor de código, uma caixa de diálogo). |
| `AttachThreadInput` + `SetKeyboardState` | Empresta Ctrl/Shift à thread do Profit só durante a tecla, para `Ctrl+A`, `Ctrl+V` etc. |
| MSAA (`IAccessible`) | Aperta botões das barras (Executar, Parar, Salvar, menus) **pelo nome**, sem coordenada. |
| `WM_MDIACTIVATE` | Ativa o Editor de Estratégias por um instante (as barras só respondem com ele ativo) e devolve a janela que estava ativa. |
| `PrintWindow` / `WM_PRINT` | Foto da janela mesmo atrás de outras; foto do editor mesmo fora da área visível. |
| OCR do Windows | Lê texto de uma região da foto (`Windows.Media.Ocr`, sem instalar nada além do idioma). |

## Travas de segurança

<p align="center">
  <img src="docs/travas.svg" alt="Liberado: editor, diálogos, menus, leitura. Recusado: ordens, boleta, book, DOM, gráficos de operação, automação" width="100%">
</p>

As travas estão **no código** (`controle.checar_alvo`, `msaa.PROIBIDOS`, `apertar_botao`, `abrir_menu`), não só em
instrução para o Claude:

- **Nenhuma ferramenta envia ordem.** Não existe função de compra, venda, zerar ou cancelar.
- Clique por coordenada só vale no **Editor de Estratégias**, nas **caixas de diálogo** e na **barra de menus** do
  topo. Gráficos flutuantes, boleta, book, Super DOM, grade de cotações e medidores são recusados.
- Qualquer controle cuja classe, janela-mãe ou título fale em boleta, DOM, book, ordem, automação, negociação ou
  posição é recusado.
- Botões e menus com nomes como *Automação*, *Ordem*, *Compra*, *Venda*, *Zerar*, *Inverter*, *Replay* e
  *Estratégia de saída* são recusados, e a barra de Automação do editor é reconhecida por OCR e bloqueada.
- `Ctrl+V` só no editor ou em diálogos.
- **Ativar, pausar ou parar automação é sempre com a mão do usuário.**

Mesmo assim: rode primeiro no **Simulador** e acompanhe as primeiras sessões.

## Ferramentas

**Olhar**

| Ferramenta | Para quê |
|---|---|
| `profit_foto` | Foto da janela do Profit (mesmo atrás de outras), recortada numa região. |
| `profit_foto_editor` | Foto do Editor de Estratégias, mesmo fora da área visível. |
| `profit_ler_tela` | Texto (OCR) de uma região da janela. |
| `profit_janelas` | Janelas do Profit abertas (principal e diálogos), com o retângulo de cada uma. |
| `profit_controle` | Qual controle está num ponto da tela e se o ponto é área liberada. |
| `profit_barras` | Barras e menus com os nomes dos botões (acessibilidade do Windows). |

**Editor de Estratégias**

| Ferramenta | Para quê |
|---|---|
| `profit_codigo_ler` | Código NTSL da aba ativa do editor. |
| `profit_codigo_colar` | Substitui o código da aba ativa (texto ou arquivo `.ntsl`) e confere se colou igual. Não salva. |
| `profit_executar` | ▶ Executar (backtest no gráfico do editor), espera o console parar e devolve o começo e o fim dele. |
| `profit_parar` | ■ Parar a execução. |
| `profit_botoes_execucao` | Estado dos botões da barra Execução. |
| `profit_console` | Texto do console do editor (avisos de compilação e linhas de `ConsoleLog`). |
| `profit_periodo_editor` | Troca o ativo ou o período do gráfico do editor: `20R`, `5`, `15`, `60`, `WINFUT`. |

**Agir (sempre passando pelas travas)**

| Ferramenta | Para quê |
|---|---|
| `profit_botao` | Aperta um botão ou abre um menu **pelo nome** (o jeito mais confiável). |
| `profit_menu` | Abre um item do menu principal, ex.: `Estratégias/Editor de Estratégias`. |
| `profit_clicar` | Clique em segundo plano num ponto (pixels físicos da tela). |
| `profit_tecla` | Tecla no último controle clicado: `enter`, `esc`, `tab`, `down`, `ctrl+a`, `f1`… |
| `profit_digitar` | Digita texto no último controle clicado. |
| `profit_texto` | Troca o texto inteiro de uma caixa de edição. |

**Dados**

| Ferramenta | Para quê |
|---|---|
| `profit_importar_negocios` | Compacta as exportações "Trade" (negócio a negócio) em `ATIVO_AAAA-MM-DD.csv.gz` (`data;hora;preco;qtd;agr`). |

## Requisitos

- Windows 10 ou 11.
- Profit Pro 5.0.4.x aberto e logado (testado no 5.0.4.43). Para as ferramentas do editor, deixe o **Editor de
  Estratégias** aberto; ele pode ficar atrás dos gráficos.
- Python 3.10 ou mais novo (testado no 3.12), o **mesmo usuário do Windows** que roda o Profit.
- Para `profit_ler_tela`: OCR do Windows com o idioma português instalado (Configurações → Hora e idioma → Idioma).

## Instalação

```powershell
git clone https://github.com/enzobottodudu-pixel/profit-total-mcp.git
cd profit-total-mcp
python -m pip install -r requirements.txt
```

Teste rápido, com o Profit aberto (lista as janelas dele):

```powershell
python -c "import controle; print([controle.classe(h) for h in controle.janelas_profit()])"
```

## Configuração no Claude

**Claude Code** (terminal):

```powershell
claude mcp add profit-total -- python C:\caminho\para\profit-total-mcp\servidor.py
```

**Claude Desktop**: em *Configurações → Desenvolvedor → Editar configuração* (`claude_desktop_config.json`), junte
o bloco abaixo (há uma cópia em [`exemplos/claude_desktop_config.json`](exemplos/claude_desktop_config.json)) e
reinicie o Claude:

```json
{
  "mcpServers": {
    "profit-total": {
      "command": "python",
      "args": ["C:\\caminho\\para\\profit-total-mcp\\servidor.py"],
      "env": {
        "PROFIT_EXPORT_DIR": "C:\\profit_trades",
        "PROFIT_CODIGO_DIR": "C:\\caminho\\para\\minhas_estrategias"
      }
    }
  }
}
```

Variáveis de ambiente (todas opcionais):

| Variável | Padrão | Uso |
|---|---|---|
| `PROFIT_EXPORT_DIR` | `%USERPROFILE%\Documents\profit_trades` | Onde o Profit grava as exportações. Use um caminho **sem acento**: o Profit se perde com "Á". |
| `PROFIT_DADOS_DIR` | `dados\` ao lado do `servidor.py` | Onde `profit_importar_negocios` guarda os `.csv.gz`. |
| `PROFIT_CODIGO_DIR` | pasta onde o servidor foi iniciado | Base dos caminhos relativos de `profit_codigo_colar`. |

## Exemplos de pedidos

- "Lê o código da aba ativa do editor e me explica o que ele faz."
- "Cola `estrategias/minha_media.ntsl` no editor, roda o backtest e me mostra o que saiu no console."
- "Troca o gráfico do editor para WINFUT 15 minutos e roda de novo."
- "Tira uma foto do editor e confere se compilou."

## Limitações conhecidas

- Coordenadas de `profit_clicar`, `profit_foto` e `profit_ler_tela` são **pixels físicos da tela**, pensadas para o
  Profit maximizado no monitor principal. Prefira `profit_botao`, `profit_menu` e as ferramentas do editor, que não
  dependem de coordenada.
- Com o Profit **minimizado** não há foto nem clique por coordenada. Ler/colar código, executar, parar e console
  continuam funcionando.
- `profit_texto` (WM_SETTEXT) muda o texto que aparece mas nem sempre o valor que o Profit usa (ex.: o campo *Nome*
  do "Salvar como"). Nesses campos: `profit_clicar` → `profit_tecla ctrl+a` → `profit_digitar`, e confira com foto.
- O Profit é um programa Delphi com controles próprios; uma atualização dele pode mudar nomes de classes. As
  classes usadas estão em `controle.py`.
- Diálogos abertos num segundo monitor podem sair pretos no `PrintWindow`.

## Problemas resolvidos

### A janelinha "Busque Ativos ou Períodos" que ficava na tela

<p align="center">
  <img src="docs/busca.svg" alt="Antes a busca ficava na tela até clicar no X; agora some em cerca de 10 ms" width="100%">
</p>

Uma tecla que chega a um gráfico do Profit (inclusive o gráfico do editor) abre a janela **"Busque Ativos ou
Períodos"** (`TNewTickerForm`). Ela é **sempre-no-topo** e abre no meio do monitor, por cima de tudo, até alguém
clicar no ✕.

Agora toda tecla, texto e clique do MCP é vigiado (`controle._SemBusca`): se uma busca nova aparecer, ela fica
transparente e vai para fora da tela em cerca de 10 ms, e é fechada com Esc no fim, sem trocar nada no gráfico. Uma
busca que **você** abriu antes não é tocada. Para trocar ativo ou período do gráfico do editor de propósito, use
`profit_periodo_editor`.

## Extensões locais

Se existir um arquivo `extras_locais.py` ao lado do `servidor.py`, a função `registrar(mcp, servidor)` dele é
chamada na partida. É o lugar para ferramentas só suas (por exemplo, um backtest em Python que compara com o
Profit). O `.gitignore` já deixa esse arquivo fora do repositório.

```python
# extras_locais.py
def registrar(mcp, servidor):
    @mcp.tool()
    def minha_ferramenta() -> str:
        """Descrição que o Claude vai ler."""
        return "ok"
```

## Licença

[MIT](LICENSE). Projeto não oficial, sem vínculo com a Nelogica.
