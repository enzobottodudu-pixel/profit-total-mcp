# -*- coding: utf-8 -*-
"""Botões de barra (Toolbar2000) pela acessibilidade do Windows (MSAA): aperta sem mouse."""
import ctypes, ctypes.wintypes as W
import comtypes, comtypes.client
from comtypes.automation import VARIANT
comtypes.client.GetModule("oleacc.dll")
from comtypes.gen.Accessibility import IAccessible  # noqa: E402

_oleacc = ctypes.oledll.oleacc

def acc_da_janela(h):
    p = ctypes.POINTER(IAccessible)()
    _oleacc.AccessibleObjectFromWindow(W.HWND(h), ctypes.c_long(-4), ctypes.byref(IAccessible._iid_), ctypes.byref(p))
    return p

def _filhos(a):
    out = []
    for i in range(1, a.accChildCount + 1):
        try:
            c = a.accChild(VARIANT(i)).QueryInterface(IAccessible)
            out.append((i, c))
        except Exception:
            pass
    return out

def itens(h):
    """[(nome, desativado, acao)] dos botões da barra."""
    out = []
    for i, c in _filhos(acc_da_janela(h)):
        v = VARIANT(0)
        out.append((c.accName(v), bool(c.accState(v) & 1), c.accDefaultAction(v)))
    return out

PROIBIDOS = ("automa", "ordem", "compra", "venda", "zerar", "boleta", "negocia", "dom", "book", "livro", "cancelar ordens",
             "inverter", "chart", "superdom", "posi\u00e7\u00e3o", "estrat\u00e9gia de sa\u00edda", "replay")

def apertar(h, nome):
    """Aperta o botão de nome exato (sem diferenciar maiúsculas)."""
    if any(p in nome.lower() for p in PROIBIDOS):
        raise PermissionError(f"recusado: '{nome}'")
    for i, c in _filhos(acc_da_janela(h)):
        v = VARIANT(0)
        n = c.accName(v) or ""
        if n.lower() == nome.lower():
            if c.accState(v) & 1:
                raise RuntimeError(f"'{n}' está desativado agora")
            c.accDoDefaultAction(v)
            return n
    raise RuntimeError(f"botão '{nome}' não existe nesta barra: {[x[0] for x in itens(h)]}")
