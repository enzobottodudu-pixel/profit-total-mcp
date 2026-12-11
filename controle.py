# -*- coding: utf-8 -*-
"""Controle do Profit Pro em SEGUNDO PLANO: mensagens do Windows direto nos controles do Profit (Delphi/VCL).
Não move o mouse, não usa SendInput, não traz a janela para a frente: você continua usando a tela.

Coordenadas: pixels físicos da tela (a janela do Profit maximizada vai de 0,0 a 1920,1032).
Segurança: clique só no Editor de Estratégias, nas caixas de diálogo (exportar, salvar,
mensagens) e na barra de menus do topo. Gráfico de operação, boleta, book, Super DOM e o botão de Automação são
recusados aqui no código, não só por regra."""
from __future__ import annotations
import ctypes, ctypes.wintypes as W, os, subprocess, tempfile, time

u, g32, k32 = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
u.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]; u.SendMessageW.restype = ctypes.c_ssize_t
u.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, ctypes.POINTER(ctypes.c_size_t)]
u.SetWindowPos.argtypes = [W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.UINT]
u.SetLayeredWindowAttributes.argtypes = [W.HWND, W.DWORD, ctypes.c_ubyte, W.DWORD]
u.FindWindowExW.argtypes = [W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR]; u.FindWindowExW.restype = W.HWND
EnumProc = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
AQUI = os.path.dirname(os.path.abspath(__file__))
_ultimo_alvo = {"h": None}

# ---------------------------------------------------------------- janelas
def titulo(h):
    n = u.GetWindowTextLengthW(h); b = ctypes.create_unicode_buffer(n + 1); u.GetWindowTextW(h, b, n + 1); return b.value

def classe(h):
    b = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, b, 256); return b.value

def retangulo(h):
    r = W.RECT(); u.GetWindowRect(h, ctypes.byref(r)); return r.left, r.top, r.right, r.bottom

def principal():
    hs = janelas_profit()
    for h in hs:
        if classe(h) == "TProfitChartForm":
            return h
    raise RuntimeError("Profit não está aberto")

def _pid(h):
    p = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(p)); return p.value

def janelas_profit():
    """Janelas visíveis do processo do Profit (principal + diálogos abertos), da frente para trás."""
    pid = None
    out = []
    def cb(h, _):
        nonlocal pid
        if u.IsWindowVisible(h):
            if classe(h) == "TProfitChartForm" and titulo(h).startswith("ProfitPro"):
                pid = _pid(h)
            out.append(h)
        return True
    u.EnumWindows(EnumProc(cb), 0)
    return [h for h in out if pid and _pid(h) == pid]

def filhos(h):
    out = []
    def cb(c, _):
        out.append(c); return True
    u.EnumChildWindows(h, EnumProc(cb), 0)
    return out

def ancestrais(h, topo=None):
    cad = []
    while h and h != topo:
        cad.append(classe(h)); h = u.GetParent(h)
    return cad

def janela_no_ponto(x, y):
    """Janela do Profit (diálogo primeiro, depois a principal) que contém o ponto de tela."""
    for h in janelas_profit():
        if classe(h) in ("TProfitChartForm", "TApplication") or u.IsIconic(h):
            continue
        l, t, r, b = retangulo(h)
        if l <= x < r and t <= y < b:
            return h
    return principal()

class _WP(ctypes.Structure):
    _fields_ = [("length", W.UINT), ("flags", W.UINT), ("showCmd", W.UINT), ("ptMin", W.POINT),
                ("ptMax", W.POINT), ("rc", W.RECT)]

def base_tela(h):
    """Canto da área do cliente da janela, em pixels de tela, como se estivesse aberta (vale minimizada)."""
    if not u.IsIconic(h):
        p = W.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(p)); return p.x, p.y
    wp = _WP(); wp.length = ctypes.sizeof(_WP); u.GetWindowPlacement(h, ctypes.byref(wp))
    if wp.flags & 2:          # volta maximizada: área de trabalho do monitor principal
        r = W.RECT(); u.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0); return r.left, r.top
    return wp.rc.left, wp.rc.top

def filho_no_ponto(h, x, y):
    """Controle mais profundo sob o ponto (coordenadas de tela da janela aberta). Funciona com o Profit minimizado."""
    bx, by = base_tela(h)
    px, py = x - bx, y - by                     # ponto no cliente de h
    while True:
        o = W.POINT(0, 0); u.ClientToScreen(h, ctypes.byref(o))
        achou = None
        c = u.GetWindow(h, 5)                    # GW_CHILD: o primeiro é o de cima
        while c:
            if u.IsWindowVisible(c):
                l, t, r, b = retangulo(c)
                if l - o.x <= px < r - o.x and t - o.y <= py < b - o.y:
                    achou = c; break
            c = u.GetWindow(c, 2)                # GW_HWNDNEXT
        if not achou:
            return h, px, py
        co = W.POINT(0, 0); u.ClientToScreen(achou, ctypes.byref(co))
        px, py = px + o.x - co.x, py + o.y - co.y
        h = achou

def minimizado():
    return bool(u.IsIconic(principal()))

def achar(classe_alvo, dentro="TLanguageEditorForm"):
    """Primeiro controle visível da classe, dentro do formulário indicado."""
    for c in filhos(principal()):
        if classe(c) == classe_alvo and u.IsWindowVisible(c) and dentro in ancestrais(c):
            return c
    return None

# ---------------------------------------------------------------- segurança
TOPO_PROIBIDO = {"TKoTMDIForm", "TPowerMetersForm", "TCotationManagerForm", "TTreeMapForm"}
PROIBIDO = ("Boleta", "DOM", "Book", "Order", "Ordem", "Automat", "Automac", "Trade", "Negocia", "Posicao", "Position")

def checar_alvo(x, y):
    """Devolve (hwnd_topo, hwnd, cx, cy) ou levanta erro se o ponto não for área segura."""
    topo = janela_no_ponto(x, y)
    h, cx, cy = filho_no_ponto(topo, x, y)
    cad = ancestrais(h, None)
    nomes = " ".join(cad + [titulo(topo)])
    if classe(topo) != "TProfitChartForm" and (classe(topo) in TOPO_PROIBIDO or
                                               any(p in classe(topo).lower() for p in ("chart", "book", "dom", "boleta", "order", "graf"))):
        raise PermissionError(f"recusado: {classe(topo)} '{titulo(topo)}' é janela de mercado/operação (só olhar)")
    if any(p.lower() in nomes.lower() for p in PROIBIDO):
        raise PermissionError(f"recusado: área de operação ({' < '.join(cad[:6])})")
    if classe(topo) == "TProfitChartForm":
        no_editor = "TLanguageEditorForm" in cad
        barra_menu = cad[:2] == ["TTBToolbar", "TTBDock"] and y < 27
        if not (no_editor or barra_menu):
            raise PermissionError("recusado: fora do Editor de Estratégias e da barra de menus "
                                  f"({' < '.join(cad[:6])}). Gráficos de operação, boleta e book são só para olhar.")
        if no_editor and cad[0] == "TTBToolbar":
            # barra "Automação" do editor (cria/ativa automação): nunca. Lida por OCR da própria barra.
            l, t, r, b = retangulo(h)
            if "automa" in ocr(foto(l, t, r, b), 3).lower():
                raise PermissionError("recusado: botão de Automação (ativar/criar automação é só com a mão do usuário)")
    return topo, h, cx, cy

# ---------------------------------------------------------------- busca "Busque Ativos ou Períodos"
# Bug visto em 11/12/2026: uma tecla que chega a um gráfico (TGraphicManager), inclusive o do editor, abre a janela
# "Busque Ativos ou Períodos" (classe TNewTickerForm, título "Novo Ticker"). Ela é SEMPRE-NO-TOPO (WS_EX_TOPMOST),
# abre no meio do monitor e fica por cima de tudo na tela do usuário até alguém clicar no X. Regra daqui para a frente:
# nenhuma busca aberta pelo MCP sobra na tela. `_SemBusca` esconde a janela assim que ela aparece e fecha no fim.
_HWND_NOTOPMOST, _SWP_ESCONDER = -2, 0x0001 | 0x0010 | 0x0200      # NOSIZE | NOACTIVATE | NOOWNERZORDER
_FORA = -32000                                                      # fora de qualquer monitor

def _buscas():
    """Janelas visíveis 'Busque Ativos ou Períodos' do Profit."""
    pid = _pid(principal()); out = []; h = None
    while True:
        h = u.FindWindowExW(None, h, "TNewTickerForm", None)
        if not h:
            return out
        if _pid(h) == pid and u.IsWindowVisible(h):
            out.append(h)

def _esconder_busca(h):
    """Deixa a janela transparente (ela é 'layered'), tira do topo e manda para fora da tela, sem ativar nada.
    Ela continua recebendo mensagens (texto, Enter, Esc)."""
    if retangulo(h)[0] != _FORA:
        if u.GetWindowLongW(h, -20) & 0x80000:                      # WS_EX_LAYERED
            u.SetLayeredWindowAttributes(h, 0, 0, 2)                # LWA_ALPHA = 0: invisível e sem clique
        u.SetWindowPos(h, _HWND_NOTOPMOST, _FORA, _FORA, 0, 0, _SWP_ESCONDER)

def _caixa_busca(h):
    return next((c for c in filhos(h) if classe(c) == "TTransparentEdit"), None)

def _fechar_busca(h, espera=1.5):
    """Esc na caixa de texto da busca (cancela sem trocar nada); se não fechar, WM_CLOSE."""
    _esconder_busca(h)
    e = _caixa_busca(h) or h
    u.PostMessageW(e, 0x100, 0x1B, 1); u.PostMessageW(e, 0x101, 0x1B, 1 | (0xC0 << 24))
    fim = time.time() + espera
    while time.time() < fim:
        if not (u.IsWindow(h) and u.IsWindowVisible(h)):
            return True
        time.sleep(0.02)
    u.PostMessageW(h, 0x10, 0, 0)                                   # WM_CLOSE
    time.sleep(0.3)
    return not (u.IsWindow(h) and u.IsWindowVisible(h))

class _SemBusca:
    """Vigia uma ação (tecla, texto, clique): a busca que ela abrir some da tela na hora e é fechada no fim.
    Buscas que já estavam abertas antes (do usuário) não são tocadas."""
    def __init__(self, manter=False):
        self.manter = manter          # True: só esconde (quem chamou ainda vai usar a busca e fechar depois)
        self.novas = []
    def __enter__(self):
        self.antes = set(_buscas())
        return self
    def vigiar(self, seg):
        """Espera `seg` segundos olhando a cada 5 ms; esconde a busca nova assim que aparecer."""
        fim = time.time() + seg
        while True:
            for h in _buscas():
                if h not in self.antes:
                    _esconder_busca(h)
                    if h not in self.novas:
                        self.novas.append(h)
            if time.time() >= fim:
                return self.novas
            time.sleep(0.005)
    def __exit__(self, *a):
        self.vigiar(0.15)
        if not self.manter:
            for h in self.novas:
                if u.IsWindow(h) and u.IsWindowVisible(h):
                    _fechar_busca(h)

# ---------------------------------------------------------------- mouse e teclado
def clicar(x, y, direito=False, duplo=False):
    if minimizado():
        raise RuntimeError("o Profit está minimizado: clique por coordenada só com ele aberto (não precisa estar na "
                           "frente). Editor (colar/ler código, executar, parar, console) funciona minimizado.")
    topo, h, cx, cy = checar_alvo(x, y)
    lp = (cy << 16) | (cx & 0xFFFF)
    with _SemBusca() as vig:
        u.PostMessageW(h, 0x200, 0, lp)
        if direito:
            u.PostMessageW(h, 0x204, 2, lp); u.PostMessageW(h, 0x205, 0, lp)
        else:
            u.PostMessageW(h, 0x201, 1, lp); u.PostMessageW(h, 0x202, 0, lp)
            if duplo:
                u.PostMessageW(h, 0x203, 1, lp); u.PostMessageW(h, 0x202, 0, lp)
        _ultimo_alvo["h"] = h
        vig.vigiar(0.25)
    aviso = " (fechei a busca 'Busque Ativos' que o clique abriu)" if vig.novas else ""
    return f"clique em {classe(h)} ({' < '.join(ancestrais(h)[1:4])}){aviso}"

VK = dict(ctrl=0x11, shift=0x10, alt=0x12, enter=0x0D, esc=0x1B, tab=0x09, up=0x26, down=0x28, left=0x25,
          right=0x27, home=0x24, end=0x23, pgup=0x21, pgdn=0x22, delete=0x2E, backspace=0x08, space=0x20,
          **{f"f{i}": 0x6F + i for i in range(1, 13)})

def tecla(combo, h=None, vezes=1, manter_busca=False):
    """Tecla em segundo plano. Devolve as buscas 'Busque Ativos' que ela abriu (já fechadas, salvo manter_busca)."""
    h = h or _ultimo_alvo["h"]
    if not h:
        raise RuntimeError("clique antes no controle que vai receber a tecla")
    partes = combo.lower().replace(" ", "").split("+")
    mods = [VK[p] for p in partes[:-1]]
    vk = VK.get(partes[-1]) or ord(partes[-1].upper())
    if 0x11 in mods and vk in (ord("V"),) and "TLanguageEditorForm" not in ancestrais(h) and classe(u.GetAncestor(h, 2)) == "TProfitChartForm":
        raise PermissionError("Ctrl+V só no editor ou em diálogos")
    tid_alvo = u.GetWindowThreadProcessId(h, None); tid_eu = k32.GetCurrentThreadId()
    with _SemBusca(manter_busca) as vig:
        u.AttachThreadInput(tid_eu, tid_alvo, True)
        try:
            est = (ctypes.c_ubyte * 256)(); u.GetKeyboardState(est); orig = bytes(est)
            for m in mods:
                est[m] = 0x80
            u.SetKeyboardState(est)
            sc = u.MapVirtualKeyW(vk, 0)
            for _ in range(vezes):
                for m in mods:
                    u.PostMessageW(h, 0x100, m, 1)
                u.PostMessageW(h, 0x100, vk, 1 | (sc << 16))
                u.PostMessageW(h, 0x101, vk, 1 | (sc << 16) | (0xC0 << 24))
                for m in mods:
                    u.PostMessageW(h, 0x101, m, 1 | (0xC0 << 24))
            vig.vigiar(0.3 + 0.02 * vezes)
            u.SetKeyboardState((ctypes.c_ubyte * 256)(*orig))
        finally:
            u.AttachThreadInput(tid_eu, tid_alvo, False)
    return vig.novas

def digitar(texto, h=None):
    """Caracteres (WM_CHAR) no controle. Devolve as buscas 'Busque Ativos' que abriram (já fechadas)."""
    h = h or _ultimo_alvo["h"]
    if not h:
        raise RuntimeError("clique antes no controle que vai receber o texto")
    with _SemBusca() as vig:
        for ch in texto:
            u.PostMessageW(h, 0x102, ord(ch), 1)
        vig.vigiar(0.2)
    return vig.novas

def definir_texto(x, y, texto):
    """Troca o texto de uma caixa de edição (ex.: nome do arquivo no Salvar) com WM_SETTEXT."""
    topo, h, cx, cy = checar_alvo(x, y)
    buf = ctypes.create_unicode_buffer(texto)
    u.SendMessageW(h, 0x0C, 0, ctypes.addressof(buf))
    _ultimo_alvo["h"] = h
    return f"texto em {classe(h)}"

def ler_texto_controle(h):
    n = ctypes.c_size_t()
    u.SendMessageTimeoutW(h, 0x0E, 0, 0, 2, 2000, ctypes.byref(n))
    b = ctypes.create_unicode_buffer(n.value + 1)
    u.SendMessageTimeoutW(h, 0x0D, n.value + 1, ctypes.addressof(b), 2, 3000, ctypes.byref(ctypes.c_size_t()))
    return b.value

# ---------------------------------------------------------------- área de transferência
def _clip_set(texto):
    tmp = os.path.join(tempfile.gettempdir(), "profit_clip.txt")
    open(tmp, "w", encoding="utf-8").write(texto)
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Get-Content -Raw -Encoding UTF8 '{tmp}' | Set-Clipboard"], check=True, capture_output=True)

def _clip_get():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
                       capture_output=True, text=True, encoding="utf-8")
    return r.stdout

# ---------------------------------------------------------------- foto e OCR
def foto(x0=0, y0=0, x1=None, y1=None, h=None):
    """Imagem da janela do Profit por PrintWindow (funciona com a janela atrás de outras). Devolve PIL.Image."""
    from PIL import Image
    h = h or principal()
    if u.IsIconic(h):
        raise RuntimeError("o Profit está minimizado: sem foto (os cliques, o código e o console funcionam)")
    l, t, r, b = retangulo(h)
    w, hh = r - l, b - t
    hdc = u.GetWindowDC(h); mdc = g32.CreateCompatibleDC(hdc); bmp = g32.CreateCompatibleBitmap(hdc, w, hh)
    g32.SelectObject(mdc, bmp)
    u.PrintWindow(h, mdc, 2)
    class BIH(ctypes.Structure):
        _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                    ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                    ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                    ("biClrImportant", W.DWORD)]
    bi = BIH(); bi.biSize = ctypes.sizeof(BIH); bi.biWidth = w; bi.biHeight = -hh; bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * hh * 4)
    g32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    g32.DeleteObject(bmp); g32.DeleteDC(mdc); u.ReleaseDC(h, hdc)
    img = Image.frombuffer("RGB", (w, hh), buf, "raw", "BGRX", 0, 1)
    x1 = x1 if x1 is not None else r; y1 = y1 if y1 is not None else b
    return img.crop((x0 - l, y0 - t, x1 - l, y1 - t))

def ocr(img, escala=2):
    big = img.resize((img.width * escala, img.height * escala))
    tmp = os.path.join(tempfile.gettempdir(), "profit_ocr.png"); big.save(tmp)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        os.path.join(AQUI, "ocr.ps1"), tmp], capture_output=True, text=True, encoding="utf-8")
    linhas = {}
    for ln in r.stdout.splitlines():
        p = ln.split("\t")
        if len(p) == 6:
            linhas.setdefault(int(p[5]), []).append(p[0])
    return "\n".join(" ".join(v) for _, v in sorted(linhas.items()))

# ---------------------------------------------------------------- editor de estratégias
def editor():
    f = form_editor()
    ed = next((c for c in filhos(f) if classe(c) == "TLanguageEditor"), None)
    if not ed:
        raise RuntimeError("Editor de Estratégias não está aberto/visível no layout Padrão")
    return ed

def _focar_editor(ed):
    rc = W.RECT(); u.GetClientRect(ed, ctypes.byref(rc))
    lp = ((rc.bottom // 2) << 16) | (rc.right // 2)
    u.PostMessageW(ed, 0x201, 1, lp); u.PostMessageW(ed, 0x202, 0, lp)
    _ultimo_alvo["h"] = ed; time.sleep(0.25)

def ler_codigo():
    ed = editor(); _focar_editor(ed)
    tecla("ctrl+a", ed); tecla("ctrl+c", ed); time.sleep(0.3)
    tecla("ctrl+home", ed)
    return _clip_get()

def colar_codigo(codigo):
    ed = editor(); _focar_editor(ed)
    _clip_set(codigo)
    tecla("ctrl+a", ed); tecla("ctrl+v", ed); time.sleep(2.0)
    tecla("ctrl+home", ed)

def _console_h():
    return next((c for c in filhos(form_editor()) if classe(c) == "TRichEdit"), None)

def console():
    re_ = _console_h()
    return ler_texto_controle(re_) if re_ else ""

def limpar_console():
    re_ = _console_h()
    if re_:
        b = ctypes.create_unicode_buffer("")
        u.SendMessageW(re_, 0x0C, 0, ctypes.addressof(b))


def form_editor():
    """Aba ativa do Editor de Estratégias (formulário visível que tem um editor de código)."""
    for c in filhos(principal()):
        if classe(c) == "TLanguageEditorForm" and u.IsWindowVisible(c) and \
                any(classe(x) == "TLanguageEditor" for x in filhos(c)):
            return c
    raise RuntimeError("Editor de Estratégias não está aberto")

def barra_editor(nome):
    """Barra do editor pelo nome MSAA: File, Edit, Backtest (Execução), View, Auto (Automação: proibida)."""
    import msaa
    for c in filhos(form_editor()):
        if classe(c) == "TTBToolbar":
            try:
                n = msaa.acc_da_janela(c).accName(msaa.VARIANT(0)) or ""
            except Exception:
                continue
            if n.startswith(f"TTB{nome}"):
                return c
    raise RuntimeError(f"barra {nome} não achada")

def _barras_editor():
    return [barra_editor(n) for n in ("File", "Edit", "Backtest")]

def _clique_cliente(h, cx, cy):
    lp = (cy << 16) | (cx & 0xFFFF)
    u.PostMessageW(h, 0x200, 0, lp); u.PostMessageW(h, 0x201, 1, lp); u.PostMessageW(h, 0x202, 0, lp)
    time.sleep(0.3)

class _EditorAtivo:
    """O Toolbar2000 só aceita o 'apertar' da acessibilidade com o editor como janela ativa do Profit (visto 11/12/2026:
    E_FAIL com um gráfico ativo). Ativa o editor (ele fica fora da área visível) e devolve a janela que estava ativa."""
    def __enter__(self):
        self.mdi = next((c for c in filhos(principal()) if classe(c) == "MDIClient"), None)
        self.antes = u.SendMessageW(self.mdi, 0x229, 0, 0) if self.mdi else 0
        if self.mdi:
            u.SendMessageW(self.mdi, 0x222, form_editor(), 0); time.sleep(0.3)
    def __exit__(self, *a):
        if self.mdi and self.antes and u.IsWindow(self.antes):
            u.SendMessageW(self.mdi, 0x222, self.antes, 0)

class _MsaaEditor:
    def __init__(self):
        import msaa
        self.m = msaa
    def itens(self, b):
        return self.m.itens(b)
    def apertar(self, b, nome):
        with _EditorAtivo():
            return self.m.apertar(b, nome)

def _execucao():
    return _MsaaEditor(), barra_editor("Backtest")

def botoes_execucao():
    m, b = _execucao(); return m.itens(b)

def executar():
    """▶ Executar (backtest no gráfico do editor), pela acessibilidade do Windows."""
    m, b = _execucao()
    if not dict((n, d) for n, d, _ in m.itens(b)).get("Parar", True):
        m.apertar(b, "Parar"); time.sleep(1.5)
    return m.apertar(b, "Executar")

def parar():
    m, b = _execucao(); return m.apertar(b, "Parar")

def rodando():
    m, b = _execucao(); return not dict((n, d) for n, d, _ in m.itens(b)).get("Parar", True)


def _grafico_editor():
    gm = next((c for c in filhos(form_editor()) if classe(c) == "TGraphicManager" and u.IsWindowVisible(c)), None)
    if not gm:
        raise RuntimeError("o gráfico do editor está desligado (Visualização → gráfico)")
    return gm

def legenda_grafico_editor():
    """Cabeçalho do gráfico do editor (ativo e período, ex.: 'WINFUT 20R'), por OCR. Aproximado: o OCR às vezes
    junta palavras ('WINFUT20R')."""
    from PIL import Image
    gm = _grafico_editor(); gl, gt, gr, _ = retangulo(gm)
    fl, ft, _, _ = retangulo(form_editor())
    cab = foto_editor().crop((gl + 14 - fl, gt - ft, min(gr, gl + 220) - fl, gt - ft + 22))  # "WINFUT 20R (Fch..."
    moldura = Image.new("RGB", (cab.width + 40, cab.height + 30)); moldura.paste(cab, (20, 15))
    palavras = ocr(moldura, 2).replace("\n", " ").split("(")[0].split()
    while palavras and len(palavras[-1]) == 1 and not palavras[-1].isdigit():   # ícones lidos como letra
        palavras.pop()
    return " ".join(palavras)

def periodo_editor(texto):
    """Troca o período ou o ativo do gráfico do EDITOR ('20R', '5', '15', '60', 'WINFUT') sem a busca aparecer
    para o usuário: a 1ª letra no gráfico abre a 'Busque Ativos ou Períodos', que vai na hora para fora da tela;
    o resto é escrito nela, Enter, e no fim nenhuma busca fica aberta."""
    texto = texto.strip()
    if not texto or not texto[0].isascii() or not texto[0].isalnum():
        raise ValueError("comece com letra ou número, ex.: '20R', '15', 'WINFUT'")
    gm = _grafico_editor()
    rc = W.RECT(); u.GetClientRect(gm, ctypes.byref(rc))
    with _SemBusca() as vig, _EditorAtivo():
        _clique_cliente(gm, rc.right - 60, 20)          # alto à direita do gráfico: área vazia, sem botões
        caixas = tecla(texto[0], gm, manter_busca=True) or vig.vigiar(1.5)
        caixas = [h for h in caixas if u.IsWindow(h) and u.IsWindowVisible(h)]
        if not caixas:
            raise RuntimeError("a busca de ativos/períodos não abriu no gráfico do editor")
        vig.novas += [h for h in caixas if h not in vig.novas]
        e = _caixa_busca(caixas[0])
        for ch in texto[1:]:
            u.PostMessageW(e, 0x102, ord(ch), 1)
        vig.vigiar(1.0)                                   # a lista filtra enquanto isso
        u.PostMessageW(e, 0x100, 0x0D, 1); u.PostMessageW(e, 0x101, 0x0D, 1 | (0xC0 << 24))
        fim = time.time() + 3
        while time.time() < fim and any(u.IsWindow(h) and u.IsWindowVisible(h) for h in caixas):
            vig.vigiar(0.05)
        escolhido = not any(u.IsWindow(h) and u.IsWindowVisible(h) for h in caixas)
    time.sleep(1.0)                                       # o gráfico recarrega
    agora = legenda_grafico_editor()
    if not escolhido:
        raise RuntimeError(f"o Enter não escolheu nada para '{texto}' (busca fechada; gráfico continua: {agora})")
    return agora


def barras():
    """Todas as barras (Toolbar2000) visíveis do Profit e dos diálogos, com seus botões (via MSAA)."""
    import msaa
    out = []
    for topo in janelas_profit():
        if classe(topo) in TOPO_PROIBIDO or classe(topo) == "TApplication":
            continue
        for c in filhos(topo) + [topo]:
            if classe(c) not in ("TTBToolbar", "TTBXToolbar", "TTBPopupWindow", "TTBXPopupWindow") or not u.IsWindowVisible(c):
                continue
            try:
                nome = msaa.acc_da_janela(c).accName(msaa.VARIANT(0)) or ""
                itens = [n for n, d, _ in msaa.itens(c) if n]
            except Exception:
                continue
            out.append((c, nome, itens))
    return out

def apertar_botao(nome_barra, botao):
    """Aperta um botão/menu pelo nome. Recusa a barra de Automação e nomes de operação."""
    import msaa
    if not nome_barra or "auto" in nome_barra.lower():
        raise PermissionError("recusado: nome de barra vazio ou barra de Automação")
    for h, nome, itens in barras():
        if nome and nome_barra.lower() in nome.lower():
            topo = u.GetAncestor(h, 2)
            ok = ("TLanguageEditorForm" in ancestrais(h) or nome == "Menu" or classe(topo) != "TProfitChartForm")
            if not ok:
                raise PermissionError("recusado: só barras do Editor, o menu principal e diálogos")
            if "TLanguageEditorForm" in ancestrais(h):
                with _EditorAtivo():
                    return msaa.apertar(h, botao)
            return msaa.apertar(h, botao)
    raise RuntimeError(f"barra '{nome_barra}' não achada")


def _popups():
    pid = _pid(principal()); out = []
    def cb(w, _):
        if _pid(w) == pid and u.IsWindowVisible(w) and "Popup" in classe(w):
            out.append(w)
        return True
    u.EnumWindows(EnumProc(cb), 0)
    return out

def abrir_menu(caminho):
    """Menu principal sem mouse: 'Estratégias/Editor de Estratégias'. F10 + setas (teclado em segundo plano) para
    abrir o menu, e o item final pela acessibilidade do Windows. Recusa Negociação, Automação, boleta etc."""
    import msaa
    from comtypes.automation import VARIANT
    partes = [p.strip() for p in caminho.split("/") if p.strip()]
    for p in partes:
        if any(x in p.lower() for x in msaa.PROIBIDOS):
            raise PermissionError(f"recusado: '{p}'")
    barra = next(h for h, n, _ in barras() if n == "Menu")
    def quente():
        r = [c.accName(VARIANT(0)) for _, c in msaa._filhos(msaa.acc_da_janela(barra)) if c.accState(VARIANT(0)) & 0x84]
        return r[0] if r else None
    def k(vk, alvo):
        u.PostMessageW(alvo, 0x100, vk, 1); u.PostMessageW(alvo, 0x101, vk, 1 | (0xC0 << 24)); time.sleep(0.3)
    top = principal()
    u.PostMessageW(top, 0x104, 0x79, 1); u.PostMessageW(top, 0x105, 0x79, 1 | (0xC0 << 24)); time.sleep(0.6)
    for _ in range(30):
        if quente() == partes[0]:
            break
        k(0x27, barra)
    else:
        k(0x1B, barra); k(0x1B, barra)
        raise RuntimeError(f"menu '{partes[0]}' não achado")
    k(0x28, barra); time.sleep(0.6)
    for p in partes[1:]:
        pops = _popups()
        if not pops:
            raise RuntimeError("o submenu não abriu")
        msaa.apertar(pops[-1], p); time.sleep(0.8)
    return " > ".join(partes)


def foto_editor():
    """Foto do Editor de Estratégias mesmo fora da área visível (PrintWindow sem DWM, flag 0)."""
    from PIL import Image
    f = form_editor(); l, t, r, b = retangulo(f); w, hh = r - l, b - t
    hdc = u.GetDC(0); mdc = g32.CreateCompatibleDC(hdc); bmp = g32.CreateCompatibleBitmap(hdc, w, hh)
    velho = g32.SelectObject(mdc, bmp); u.PrintWindow(f, mdc, 0); g32.SelectObject(mdc, velho)
    class BIH(ctypes.Structure):
        _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                    ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                    ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                    ("biClrImportant", W.DWORD)]
    bi = BIH(); bi.biSize = ctypes.sizeof(BIH); bi.biWidth = w; bi.biHeight = -hh; bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * hh * 4)
    g32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    g32.DeleteObject(bmp); g32.DeleteDC(mdc); u.ReleaseDC(0, hdc)
    return Image.frombuffer("RGB", (w, hh), buf, "raw", "BGRX", 0, 1)

def foto_controle(h):
    """Imagem de um controle via WM_PRINT (funciona com o controle fora da área visível)."""
    from PIL import Image
    l, t, r, b = retangulo(h); w, hh = max(1, r - l), max(1, b - t)
    hdc = u.GetDC(0); mdc = g32.CreateCompatibleDC(hdc); bmp = g32.CreateCompatibleBitmap(hdc, w, hh)
    velho = g32.SelectObject(mdc, bmp)
    u.SendMessageW(h, 0x317, mdc, 0x4 | 0x8 | 0x10 | 0x2)     # WM_PRINT: cliente, filhos, fundo, borda
    g32.SelectObject(mdc, velho)                               # GetDIBits exige o bitmap fora do DC
    class BIH(ctypes.Structure):
        _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                    ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                    ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                    ("biClrImportant", W.DWORD)]
    bi = BIH(); bi.biSize = ctypes.sizeof(BIH); bi.biWidth = w; bi.biHeight = -hh; bi.biPlanes = 1; bi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * hh * 4)
    g32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    g32.DeleteObject(bmp); g32.DeleteDC(mdc); u.ReleaseDC(0, hdc)
    return Image.frombuffer("RGB", (w, hh), buf, "raw", "BGRX", 0, 1)
