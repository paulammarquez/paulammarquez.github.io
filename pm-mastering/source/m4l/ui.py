"""Pau Mix v2 — UI rediseñada + presets de artista. DSP importado de build.py."""
from build import track_code, master_code, write_amxd, APPV
import lookup
import automix

# ---------------------------------------------------------------- design tokens
CARD = [0.165, 0.165, 0.185, 1.0]
CARD_LINE = [0.24, 0.24, 0.27, 1.0]
ACCENT = [0.80, 0.66, 0.98, 1.0]       # lavanda
ACCENT_DIM = [0.55, 0.45, 0.74, 1.0]
TXT = [0.90, 0.90, 0.92, 1.0]
TXT2 = [0.60, 0.60, 0.65, 1.0]
OKC = [0.55, 0.85, 0.64, 1.0]
WARNC = [1.0, 0.72, 0.36, 1.0]
KNOB_BG = [0.30, 0.30, 0.34, 1.0]
DARK = [0.10, 0.10, 0.11, 1.0]
F_LABEL, F_SMALL, F_HDR = 9.0, 8.5, 9.0


def col(c):
    return " ".join(f"{v:.2f}" for v in c)


class P:
    def __init__(self):
        self.boxes, self.lines, self.n = [], [], 0
        self.fix_chips = {}

    def add(self, b, pres=None):
        self.n += 1
        i = f"obj-{self.n}"
        b["id"] = i
        if "patching_rect" not in b:
            k = self.n
            b["patching_rect"] = [20 + (k // 50) * 230, 20 + (k % 50) * 34, 150, 22]
        if pres:
            b["presentation"] = 1
            b["presentation_rect"] = pres
        self.boxes.append({"box": b})
        return i

    def obj(self, text, ni, no, ot=None):
        return self.add({"maxclass": "newobj", "text": text, "numinlets": ni, "numoutlets": no,
                         "outlettype": ot if ot is not None else [""] * no})

    def msg(self, text):
        return self.add({"maxclass": "message", "text": text, "numinlets": 2, "numoutlets": 1, "outlettype": [""]})

    def c(self, a, ao, b, bi):
        self.lines.append({"patchline": {"source": [a, ao], "destination": [b, bi]}})

    # ---- visual primitives
    def card(self, x, w, title, y=3, h=163):
        self.add({"maxclass": "panel", "numinlets": 1, "numoutlets": 0, "bgcolor": CARD, "rounded": 6,
                  "border": 1, "bordercolor": CARD_LINE, "ignoreclick": 1, "background": 1}, [x, y, w, h])
        self.label(title, [x + 7, y + 4, w - 10, 13], F_HDR, ACCENT, bold=True)

    def label(self, text, pres, size=F_LABEL, color=None, bold=False, just=0):
        b = {"maxclass": "comment", "text": text, "numinlets": 1, "numoutlets": 0, "fontsize": size,
             "textcolor": color or TXT2, "textjustification": just, "ignoreclick": 1}
        if bold:
            b["fontface"] = 1
        if pres:
            b["patching_rect"] = [20, 20 + self.n * 3, pres[2], pres[3]]
        return self.add(b, pres)

    def dial(self, var, long, short, mn, mx, init, unit, pres, exp=1.0, info=""):
        return self.add({"maxclass": "live.dial", "numinlets": 1, "numoutlets": 2, "outlettype": ["", "float"],
                         "parameter_enable": 1, "varname": var, "fontsize": F_LABEL,
                         "activedialcolor": ACCENT, "dialcolor": KNOB_BG, "needlecolor": TXT,
                         "textcolor": TXT2, "annotation": info, "annotation_name": long,
                         "saved_attribute_attributes": {"valueof": {
                             "parameter_longname": long, "parameter_shortname": short, "parameter_type": 0,
                             "parameter_mmin": mn, "parameter_mmax": mx, "parameter_initial_enable": 1,
                             "parameter_initial": [init], "parameter_unitstyle": unit,
                             "parameter_exponent": exp, "parameter_info": info}}}, pres)

    def text(self, var, long, short, off, on, pres, mode=1, info="", primary=False):
        b = {"maxclass": "live.text", "mode": mode, "text": off, "texton": on, "fontsize": F_LABEL,
             "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 1, "varname": var,
             "annotation": info, "annotation_name": long,
             "bgcolor": ACCENT_DIM if primary else KNOB_BG, "textcolor": TXT,
             "activebgcolor": ACCENT_DIM if primary else KNOB_BG,
             "bgoncolor": ACCENT, "activebgoncolor": ACCENT, "textoncolor": DARK, "activetextoncolor": DARK,
             "bordercolor": CARD_LINE, "rounded": 4,
             "saved_attribute_attributes": {"valueof": {
                 "parameter_longname": long, "parameter_shortname": short, "parameter_type": 2,
                 "parameter_enum": ["off", "on"], "parameter_mmax": 1,
                 "parameter_initial_enable": 1, "parameter_initial": [0], "parameter_info": info}}}
        return self.add(b, pres)

    def tab(self, var, long, short, items, pres, info="", init=0):
        return self.add({"maxclass": "live.tab", "numinlets": 1, "numoutlets": 3,
                         "outlettype": ["", "", "float"], "parameter_enable": 1, "varname": var,
                         "fontsize": F_SMALL, "num_lines_patching": 1, "num_lines_presentation": 1,
                         "annotation": info, "annotation_name": long,
                         "bgcolor": KNOB_BG, "bgoncolor": ACCENT, "activebgcolor": KNOB_BG,
                         "activebgoncolor": ACCENT, "textcolor": TXT, "textoncolor": DARK,
                         "activetextcolor": TXT, "activetextoncolor": DARK, "bordercolor": CARD_LINE,
                         "rounded": 4,
                         "saved_attribute_attributes": {"valueof": {
                             "parameter_longname": long, "parameter_shortname": short, "parameter_type": 2,
                             "parameter_enum": items, "parameter_mmax": len(items) - 1,
                             "parameter_initial_enable": 1, "parameter_initial": [init],
                             "parameter_info": info}}}, pres)

    def menu(self, var, long, short, items, pres, info=""):
        return self.add({"maxclass": "live.menu", "numinlets": 1, "numoutlets": 3,
                         "outlettype": ["", "", "float"], "parameter_enable": 1, "varname": var,
                         "fontsize": F_LABEL, "annotation": info, "annotation_name": long,
                         "activebgcolor": DARK, "bgcolor": DARK, "textcolor": TXT, "activetextcolor": TXT,
                         "tricolor": ACCENT, "rounded": 4,
                         "saved_attribute_attributes": {"valueof": {
                             "parameter_longname": long, "parameter_shortname": short, "parameter_type": 2,
                             "parameter_enum": items, "parameter_mmax": len(items) - 1,
                             "parameter_initial_enable": 1, "parameter_initial": [0],
                             "parameter_info": info}}}, pres)

    def num(self, pres, size=10.0, color=None):
        return self.add({"maxclass": "flonum", "numinlets": 1, "numoutlets": 2, "outlettype": ["", "bang"],
                         "parameter_enable": 0, "numdecimalplaces": 1, "ignoreclick": 1, "fontsize": size,
                         "fontface": 1, "triangle": 0, "bgcolor": CARD, "bordercolor": CARD,
                         "textcolor": color or TXT, "textjustification": 2}, pres)

    def meter(self, pres):
        return self.add({"maxclass": "live.meter~", "numinlets": 1, "numoutlets": 1, "outlettype": ["list"],
                         "coldcolor": ACCENT_DIM, "warmcolor": ACCENT, "hotcolor": WARNC,
                         "overloadcolor": [1, 0.35, 0.35, 1]}, pres)

    def gen(self, code, nouts):
        boxes = [{"box": {"id": "obj-1", "maxclass": "codebox", "code": code, "fontface": 0,
                          "fontname": "<Monospaced>", "fontsize": 12.0, "numinlets": 2, "numoutlets": nouts,
                          "outlettype": [""] * nouts, "patching_rect": [30, 60, 900, 700]}},
                 {"box": {"id": "obj-2", "maxclass": "newobj", "text": "in 1", "numinlets": 0, "numoutlets": 1,
                          "outlettype": [""], "patching_rect": [30, 20, 30, 22]}},
                 {"box": {"id": "obj-3", "maxclass": "newobj", "text": "in 2", "numinlets": 0, "numoutlets": 1,
                          "outlettype": [""], "patching_rect": [400, 20, 30, 22]}}]
        lines = [{"patchline": {"source": ["obj-2", 0], "destination": ["obj-1", 0]}},
                 {"patchline": {"source": ["obj-3", 0], "destination": ["obj-1", 1]}}]
        for k in range(nouts):
            oid = f"obj-{4 + k}"
            boxes.append({"box": {"id": oid, "maxclass": "newobj", "text": f"out {k + 1}", "numinlets": 1,
                                  "numoutlets": 0, "patching_rect": [30 + k * 55, 790, 40, 22]}})
            lines.append({"patchline": {"source": ["obj-1", k], "destination": [oid, 0]}})
        sub = {"fileversion": 1, "appversion": APPV, "classnamespace": "dsp.gen", "rect": [100, 100, 1000, 850],
               "bglocked": 0, "openinpresentation": 0, "default_fontsize": 12.0, "default_fontface": 0,
               "default_fontname": "Arial", "gridonopen": 1, "gridsize": [15, 15], "gridsnaponopen": 1,
               "objectsnaponopen": 1, "statusbarvisible": 2, "toolbarvisible": 1, "boxes": boxes, "lines": lines}
        return self.add({"maxclass": "newobj", "text": "gen~", "numinlets": 2, "numoutlets": nouts,
                         "outlettype": ["signal"] * nouts, "patcher": sub, "patching_rect": [20, 900, 400, 22]})

    def chip(self, src, cmp_text, on_text, off_text, pres):
        """Status chip: ● verde OK / ● ámbar aviso."""
        cmp = self.obj(cmp_text, 2, 1, ["int"])
        ch = self.obj("change", 1, 3, ["", "int", "int"])
        sel = self.obj("sel 1 0", 3, 3, ["bang", "bang", ""])
        m1 = self.msg(f"set ● {on_text}, textcolor {col(WARNC)}")
        m0 = self.msg(f"set ● {off_text}, textcolor {col(OKC)}")
        cm = self.label("● " + off_text, pres, F_SMALL, OKC)
        self.c(src, 0, cmp, 0); self.c(cmp, 0, ch, 0); self.c(ch, 0, sel, 0)
        self.c(sel, 0, m1, 0); self.c(sel, 1, m0, 0); self.c(m1, 0, cm, 0); self.c(m0, 0, cm, 0)
        self.last_chip = cm
        return cmp

    def chip_fix(self, src, cmp_text, on_text, off_text, pres, fix_word, target_js):
        """Chip + botón «Arreglar» que manda 'fix <palabra>' al script."""
        x, y, w, h = pres
        cmp = self.chip(src, cmp_text, on_text, off_text, [x, y, w - 50, h])
        btn = self.add({"maxclass": "live.text", "mode": 0, "text": "Arreglar", "texton": "Arreglar",
                        "fontsize": 7.5, "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""],
                        "parameter_enable": 0, "bgcolor": KNOB_BG, "activebgcolor": KNOB_BG,
                        "textcolor": TXT2, "activetextcolor": TXT2, "rounded": 3,
                        "annotation": "Corrige este aviso con un clic."}, [x + w - 46, y, 46, h])
        ch = self.obj("change", 1, 3, ["", "int", "int"])
        sel = self.obj("sel 1 0", 3, 3, ["bang", "bang", ""])
        on = self.msg(f"bgcolor {col(ACCENT)}, activebgcolor {col(ACCENT)}, textcolor {col(DARK)}, activetextcolor {col(DARK)}, textoncolor {col(DARK)}, activetextoncolor {col(DARK)}")
        off = self.msg(f"bgcolor {col(KNOB_BG)}, activebgcolor {col(KNOB_BG)}, textcolor {col(TXT2)}, activetextcolor {col(TXT2)}, textoncolor {col(TXT2)}, activetextoncolor {col(TXT2)}")
        self.c(cmp, 0, ch, 0); self.c(ch, 0, sel, 0); self.c(sel, 0, on, 0); self.c(sel, 1, off, 0)
        self.c(on, 0, btn, 0); self.c(off, 0, btn, 0)
        t = self.obj("t b", 1, 1, ["bang"]); m = self.msg(f"fix {fix_word}")
        self.c(btn, 0, t, 0); self.c(t, 0, m, 0); self.c(m, 0, target_js, 0)
        self.fix_chips[fix_word] = self.last_chip
        return cmp

    def patcher(self, width):
        panels = [b for b in self.boxes if b["box"]["maxclass"] == "panel"]
        others = [b for b in self.boxes if b["box"]["maxclass"] != "panel"]
        self.boxes = others + panels
        return {"patcher": {
            "fileversion": 1, "appversion": APPV, "classnamespace": "box", "rect": [40, 80, 1500, 950],
            "bglocked": 0, "openinpresentation": 1, "default_fontsize": 10.0, "default_fontface": 0,
            "default_fontname": "Arial", "gridonopen": 1, "gridsize": [8.0, 8.0], "gridsnaponopen": 1,
            "objectsnaponopen": 1, "statusbarvisible": 2, "toolbarvisible": 1, "lefttoolbarpinned": 0,
            "toptoolbarpinned": 0, "righttoolbarpinned": 0, "bottomtoolbarpinned": 0,
            "toolbars_unpinned_last_save": 0, "tallnewobj": 0, "boxanimatetime": 200, "enablehscroll": 1,
            "enablevscroll": 1, "devicewidth": float(width), "description": "", "digest": "", "tags": "",
            "style": "", "subpatcher_template": "", "assistshowspatchername": 0,
            "boxes": self.boxes, "lines": self.lines, "dependency_cache": [], "latency": 0, "is_mpe": 0,
            "external_mpe_tuning_enabled": 0, "minimum_live_version": "", "minimum_max_version": "",
            "platform_compatibility": 0, "autosave": 0}}


def io(p, g):
    pin = p.obj("plugin~", 2, 2, ["signal", "signal"])
    pout = p.obj("plugout~", 2, 0)
    p.c(pin, 0, g, 0); p.c(pin, 1, g, 1); p.c(g, 0, pout, 0); p.c(g, 1, pout, 1)
    return p.obj("live.thisdevice", 1, 3, ["bang", "int", "int"])


def snap(p, g, outlet, ms=100):
    s = p.obj(f"snapshot~ {ms}", 2, 1, ["float"])
    p.c(g, outlet, s, 0)
    return s


def preset_block(p, menu, apply, presets, keys, tipbox, tip_index):
    """menu → texto de ayuda inmediato; botón Aplicar → valores."""
    holder = p.obj("i", 2, 1, ["int"])
    tb = p.obj("t b", 1, 1, ["bang"])
    p.c(menu, 0, holder, 1); p.c(apply, 0, tb, 0); p.c(tb, 0, holder, 0)
    n = len(presets)
    sel = p.obj("sel " + " ".join(map(str, range(n))), 2, n + 1, ["bang"] * n + [""])
    p.c(holder, 0, sel, 0)
    send = p.obj("s ---pst", 1, 0)
    sel2 = p.obj("sel " + " ".join(map(str, range(n))), 2, n + 1, ["bang"] * n + [""])
    p.c(menu, 0, sel2, 0)
    for i, pr in enumerate(presets):
        vals = pr[tip_index + 1:]
        m = p.msg(", ".join(f"{k} {v}" for k, v in zip(keys, vals)))
        p.c(sel, i, m, 0); p.c(m, 0, send, 0)
        t = p.msg("set " + pr[tip_index].replace(",", "\\,"))
        p.c(sel2, i, t, 0); p.c(t, 0, tipbox, 0)


def user_presets_card(p, x, tg, kind):
    """Card «Mis ajustes»: guardar / cargar configuraciones propias (archivo en la User Library)."""
    p.card(x, 170, "MIS AJUSTES")
    X, W = x + 6, 158
    p.label("Guardá esta configuración con un nombre", [X, 20, W, 12], 7.5)
    name = p.add({"maxclass": "textedit", "numinlets": 1, "numoutlets": 4, "outlettype": ["", "int", "", ""],
                  "parameter_enable": 0, "lines": 1, "wordwrap": 0, "keymode": 1, "tabmode": 0, "fontsize": F_LABEL, "rounded": 4,
                  "bgcolor": DARK, "textcolor": TXT, "bordercolor": ACCENT_DIM, "border": 1, "text": "",
                  "annotation": "Escribí un nombre (por ejemplo «Voz demo dic») y tocá Guardar o apretá Enter."},
                 [X, 33, W, 18])
    save = p.add({"maxclass": "live.text", "mode": 0, "text": "Guardar", "texton": "Guardar", "fontsize": F_LABEL,
                  "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
                  "bgcolor": ACCENT_DIM, "activebgcolor": ACCENT_DIM, "textcolor": TXT, "rounded": 4,
                  "annotation": "Guarda todos los valores actuales con el nombre de arriba."}, [X, 55, W, 18])
    p.label("Guardados", [X, 77, W, 12], 7.5)
    menu = p.add({"maxclass": "umenu", "numinlets": 1, "numoutlets": 3, "outlettype": ["int", "", ""],
                  "parameter_enable": 0, "fontsize": F_LABEL, "items": [], "rounded": 4,
                  "bgcolor": DARK, "textcolor": TXT, "arrowcolor": ACCENT, "bgfillcolor_color": DARK,
                  "annotation": "Tus ajustes guardados. Elegí uno y tocá Cargar."}, [X, 90, W, 18])
    load = p.add({"maxclass": "live.text", "mode": 0, "text": "Cargar", "texton": "Cargar", "fontsize": F_LABEL,
                  "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
                  "bgcolor": KNOB_BG, "activebgcolor": KNOB_BG, "textcolor": TXT, "rounded": 4,
                  "annotation": "Aplica el ajuste elegido."}, [X, 112, 77, 18])
    dele = p.add({"maxclass": "live.text", "mode": 0, "text": "Borrar", "texton": "Borrar", "fontsize": F_LABEL,
                  "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
                  "bgcolor": KNOB_BG, "activebgcolor": KNOB_BG, "textcolor": TXT, "rounded": 4,
                  "annotation": "Borra el ajuste elegido."}, [X + 81, 112, 77, 18])
    st = p.label("Se guardan en tu User Library: siguen ahí aunque cierres Live o apagues la compu.",
                 [X, 134, W, 30], 7.5)
    js = p.add({"maxclass": "newobj", "text": f"js pm_presets {kind}", "numinlets": 1, "numoutlets": 3,
                "outlettype": ["", "", ""], "saved_object_attributes": {"filename": "pm_presets", "parameter_enable": 0}})
    rt = p.obj("route text", 2, 2)
    ps = p.obj("prepend save", 2, 1)
    tb = p.obj("t b", 1, 1, ["bang"])
    p.c(name, 0, rt, 0); p.c(rt, 0, ps, 0); p.c(ps, 0, js, 0)
    p.c(save, 0, tb, 0); p.c(tb, 0, name, 0)
    psel = p.obj("prepend sel", 2, 1)
    p.c(menu, 1, psel, 0); p.c(psel, 0, js, 0)
    for btn, word in ((load, "load"), (dele, "remove")):
        t = p.obj("t b", 1, 1, ["bang"]); m = p.msg(word)
        p.c(btn, 0, t, 0); p.c(t, 0, m, 0); p.c(m, 0, js, 0)
    p.c(js, 1, menu, 0); p.c(js, 2, st, 0)
    snd = p.obj("s ---pst", 1, 0)
    p.c(js, 0, snd, 0)
    for k, d in tg.items():
        if k in ("ab", "refon"):
            continue
        c = p.obj(f"prepend cur {k}", 2, 1)
        p.c(d, 0, c, 0); p.c(c, 0, js, 0)
    return js


# ================================================================ TRACK
# name, tip, hpf, mud, pres, air, comp, deess, sat, width, depth, monolow, vint, estab
TRACK_PRESETS = [
    ("Neutro", "Sin cambios: punto de partida limpio.", 20, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0),
    ("Voz principal", "Voz al frente: limpia graves y suma presencia y aire.", 90, -2, 2, 2.5, 0.45, 0.4, 0.15, 1, 0, 1, 0, 0.5),
    ("Coros / voces dobles", "Coros más anchos y atrás que la voz principal.", 150, -3, 1, 3, 0.5, 0.5, 0.1, 1.4, 0.35, 1, 0, 0.4),
    ("Guitarra", "Despeja el barro para dejar lugar a la voz.", 100, -2.5, 1.5, 1, 0.25, 0, 0.1, 1.2, 0.15, 1, 0, 0.3),
    ("Bajo", "Mono y firme; un poco de saturación para que se escuche en parlantes chicos.", 30, -1.5, 1, -2, 0.5, 0, 0.25, 0, 0, 1, 0, 0.4),
    ("Bateria / bombo", "Pegada y control de medios-graves.", 30, -3, 1.5, 1.5, 0.35, 0, 0.15, 1, 0, 1, 0, 0),
    ("Synth / pad", "Ancho y de fondo para envolver sin tapar.", 120, -2, 0, 1, 0.2, 0, 0.05, 1.5, 0.4, 1, 0, 0.2),
    ("Piano / teclas", "Natural con un poco de aire.", 60, -1.5, 0.5, 1, 0.25, 0, 0, 1.1, 0.1, 1, 0, 0.3),
    ("FX / ambiente", "Muy ancho y lejano.", 200, -2, -1, 1, 0.1, 0, 0, 1.6, 0.6, 1, 0, 0.2),
    # --- artistas
    ("Voz · Hayley Williams", "Pulida y al frente con aire. Dobles y armonías en otras pistas con preset Coros.", 100, -2, 2.5, 3, 0.55, 0.45, 0.2, 1, 0.05, 1, 0, 0.5),
    ("Voz · Phoebe Bridgers", "Íntima y cercana. Doblala en otra pista y usá un reverb corto y oscuro.", 80, -2.5, 1, 1.5, 0.4, 0.35, 0.1, 1, 0, 1, 0.05, 0.5),
    ("Voz · Jessica Pratt", "Susurrada y cálida con agudos de cinta. Reverb largo y suave en un send.", 120, -1, -1, -2, 0.3, 0.2, 0.4, 1, 0.45, 1, 0.5, 0.4),
    ("Voz · Elizabeth Fraser", "Etérea (Cocteau Twins): muy aireada y algo lejana. Delay + reverb largos en sends.", 150, -3, 1, 3.5, 0.5, 0.5, 0.1, 1.3, 0.4, 1, 0, 0.5),
    ("Guitarra · Cocteau Twins", "Muy ancha y brillante. Poné chorus y delays en cascada antes del device.", 120, -3, 0.5, 2, 0.2, 0, 0.15, 1.7, 0.5, 1, 0, 0.3),
    ("Voz · Beth Gibbons", "Oscura y vintage (Portishead): agudos apagados y saturada.", 150, -1, 1.5, -2, 0.6, 0.3, 0.45, 0.9, 0.25, 1, 0.5, 0.5),
    ("Beat · Portishead", "Batería sampleada y polvorienta: comprimida, saturada y sin brillo.", 40, -2, 0, -4, 0.6, 0, 0.6, 1, 0, 1, 0.6, 0),
]
TP_KEYS = ["hpf", "mud", "pres", "air", "comp", "deess", "sat", "width", "depth", "monolow", "vint", "estab"]


def build_track():
    p = P()
    W = 1000
    # cards first (painted behind)
    p.card(4, 140, "1 · PRESET")
    p.card(148, 100, "2 · NIVEL")
    p.card(252, 144, "3 · TONO")
    p.card(400, 98, "4 · DINÁMICA")
    p.card(502, 120, "5 · ESPACIO")
    p.card(626, 170, "DIAGNÓSTICO")

    g = p.gen(track_code(), 17)
    dev = io(p, g)
    tg = {}

    def gd(param, long, short, mn, mx, init, unit, pres, exp=1.0, info=""):
        d = p.dial(param, long, short, mn, mx, init, unit, pres, exp, info)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(d, 0, pp, 0); p.c(pp, 0, g, 0); p.c(dev, 0, d, 0)
        tg[param] = d
        return d

    def gt(param, long, short, off, on, pres, info="", init=0):
        t = p.tab(param, long, short, [off, on], pres, info=info, init=init)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(t, 0, pp, 0); p.c(pp, 0, g, 0); p.c(dev, 0, t, 0)
        tg[param] = t
        return t

    D = 44, 46
    # 1 preset
    names = [t[0] for t in TRACK_PRESETS]
    mn = p.menu("instrumento", "Instrumento", "Instr", names, [10, 22, 128, 18],
                "Elegí qué hay en esta pista. El texto de abajo explica el preset; tocá Aplicar para cargarlo.")
    tip = p.label(TRACK_PRESETS[0][1], [10, 44, 128, 88], F_SMALL, TXT2)
    ap = p.text("aplicar", "Aplicar preset", "Aplicar", "Aplicar", "Aplicar", [10, 136, 128, 20], mode=0,
                info="Carga los valores del preset elegido. No cambia la ganancia ni el paneo.", primary=True)
    preset_block(p, mn, ap, TRACK_PRESETS, TP_KEYS, tip, 1)

    # 2 nivel
    target = p.dial("objetivo", "Objetivo RMS", "Objetivo", -30, -6, -18, 4, [152, 22, *D],
                    info="Nivel promedio al que querés llevar la pista. -18 dBFS es un buen punto para mezclar.")
    p.c(dev, 0, target, 0)
    tg["objetivo"] = target
    gain = gd("gain", "Ganancia", "Gain", -24, 24, 0, 4, [198, 22, *D], info="Ganancia de entrada de la pista.")
    learn = p.text("learn", "Aprender nivel", "Learn", "Aprender", "● Midiendo", [152, 76, 92, 20],
                   info="Activalo, reproducí la parte más representativa y desactivalo: ajusta Gain al objetivo.",
                   primary=True)
    p.label("Medido", [152, 100, 50, 13], F_SMALL)
    meas = p.num([196, 99, 48, 14], 9.0, TXT)
    gt("polarity", "Polaridad", "Pol", "Ø", "Ø inv.", [152, 136, 92, 20],
       info="Invierte la polaridad. Usalo si el diagnóstico marca problemas de fase con otra pista.")

    tii = p.obj("t i i", 1, 2, ["int", "int"])
    p.c(learn, 0, tii, 0)
    pl = p.obj("prepend learn", 2, 1)
    p.c(tii, 1, pl, 0); p.c(pl, 0, g, 0)
    s0 = p.obj("sel 0", 2, 2, ["bang", ""])
    p.c(tii, 0, s0, 0)
    fm = p.obj("f -70.", 2, 1, ["float"])
    p.c(s0, 0, fm, 0)
    sm = snap(p, g, 5)
    p.c(sm, 0, fm, 1); p.c(sm, 0, meas, 0)
    spl = p.obj("split -60. 0.", 3, 2, ["", ""])
    sub = p.obj("!- -18.", 2, 1, ["float"])
    clip = p.obj("clip -24. 24.", 3, 1, [""])
    p.c(fm, 0, spl, 0); p.c(spl, 0, sub, 0); p.c(target, 0, sub, 1); p.c(sub, 0, clip, 0); p.c(clip, 0, gain, 0)

    # 3 tono
    gd("hpf", "Corte graves", "Corte", 20, 500, 20, 3, [256, 22, *D], 2.0, "Filtro pasa-altos: saca graves que no aportan.")
    gd("mud", "Barro 350Hz", "Barro", -12, 6, 0, 4, [302, 22, *D], info="Bajalo si la pista suena opaca o tapada.")
    gd("pres", "Presencia 3.5k", "Presencia", -12, 12, 0, 4, [348, 22, *D], info="Acerca o aleja la pista.")
    gd("air", "Aire 12k", "Aire", -12, 12, 0, 4, [256, 96, *D], info="Brillo y aire en los agudos.")
    gd("vint", "Vintage", "Vintage", 0, 1, 0, 1, [302, 96, *D], info="Recorta agudos como una cinta vieja.")

    # 4 dinamica
    gd("comp", "Compresion", "Comp", 0, 1, 0, 1, [404, 22, *D], info="Más = más parejo y al frente.")
    gd("deess", "De-esser", "De-ess", 0, 1, 0, 1, [450, 22, *D], info="Suaviza las eses y sibilancias.")
    gd("sat", "Saturacion", "Calidez", 0, 1, 0, 1, [404, 96, *D], info="Saturación suave: calidez y densidad.")
    gd("estab", "Estabilizar volumen", "Estabilizar", 0, 1, 0, 1, [450, 96, *D],
       info="Baja solo las palabras o partes que se disparan por encima del nivel habitual; lo que suena bien no se toca. Más valor = menos margen (0.3 deja pasar ~5 dB de más, 1 solo 2 dB).")

    # 5 espacio
    gd("width", "Ancho", "Ancho", 0, 2, 1, 1, [506, 22, *D], info="0 = mono, 1 = original, 2 = muy ancho.")
    gd("pan", "Paneo", "Paneo", -1, 1, 0, 1, [552, 22, *D], info="Ubicación izquierda / derecha.")
    gd("depth", "Profundidad", "Distancia", 0, 1, 0, 1, [506, 96, *D],
       info="Empuja la pista hacia atrás: menos brillo y primeras reflexiones.")
    gt("monolow", "Mono graves", "MonoLo", "St", "Mono", [552, 110, 64, 20],
       info="Pone en mono lo que está por debajo de 120 Hz. Recomendado en casi todo.")

    # diagnostico
    rows = [("Pico", 2, "dBFS"), ("RMS", 3, "dBFS"), ("Correlación", 4, ""), ("Comp / De-ess", None, "")]
    S = {}
    for r, (lab, o, u) in enumerate(rows[:3]):
        y = 22 + r * 14
        p.label(lab, [632, y, 80, 14], F_SMALL)
        n = p.num([714, y - 1, 46, 15], 9.5)
        p.label(u, [762, y, 30, 14], 7.5)
        s = snap(p, g, o)
        p.c(s, 0, n, 0)
        S[o] = s
    p.label("GR comp / de-ess", [632, 78, 90, 14], F_SMALL)
    p.label("Estabilizador", [632, 64, 80, 14], F_SMALL)
    nst_ = p.num([714, 63, 46, 15], 9.5, ACCENT)
    p.label("dB", [762, 64, 30, 14], 7.5)
    p.c(snap(p, g, 16), 0, nst_, 0)
    n1, n2 = p.num([714, 77, 36, 15], 9.5), p.num([752, 77, 36, 15], 9.5)
    p.c(snap(p, g, 6), 0, n1, 0); p.c(snap(p, g, 7), 0, n2, 0)
    s_ls, s_dc = snap(p, g, 8, 250), snap(p, g, 9, 250)
    p.chip(s_dc, "> -40.", "DC offset (ya filtrado)", "Sin DC offset", [632, 142, 160, 14])

    m1, m2 = p.meter([802, 8, 8, 154]), p.meter([812, 8, 8, 154])
    p.c(g, 0, m1, 0); p.c(g, 1, m2, 0)

    # ---- auto-mezcla (pista)
    am = p.add({"maxclass": "newobj", "text": "js pm_automix_track", "numinlets": 1, "numoutlets": 4,
                "outlettype": ["", "", "", ""], "saved_object_attributes": {"filename": "pm_automix_track", "parameter_enable": 0}})
    rc = p.obj("r pm_am_cmd", 0, 1)
    p.c(rc, 0, am, 0)
    p.c(am, 0, g, 0)
    sndp = p.obj("s ---pst", 1, 0)
    p.c(am, 1, sndp, 0)
    p.c(am, 2, tip, 0)
    pr_ = p.obj("prepend role", 2, 1)
    p.c(mn, 0, pr_, 0); p.c(pr_, 0, am, 0)
    for o, key in ((5, "rms"), (10, "lm"), (11, "pr"), (12, "ai"), (13, "sib"), (14, "crest"), (15, "ls")):
        s = snap(p, g, o, 200)
        pm = p.obj(f"prepend m {key}", 2, 1)
        p.c(s, 0, pm, 0); p.c(pm, 0, am, 0)
    for k, d in tg.items():
        c = p.obj(f"prepend cur {k}", 2, 1)
        p.c(d, 0, c, 0); p.c(c, 0, am, 0)

    p.chip_fix(S[2], "> -0.3", "Picos al máximo", "Picos OK", [632, 94, 164, 14], "peak", am)
    p.chip_fix(S[4], "< -0.05", "Fase en estéreo", "Fase OK", [632, 110, 164, 14], "phase", am)
    p.chip_fix(s_ls, "> -12.", "Bajos en estéreo", "Bajos OK", [632, 126, 164, 14], "lows", am)
    for key, s_ in (("peak", S[2]), ("corr", S[4])):
        pm = p.obj(f"prepend m {key}", 2, 1)
        p.c(s_, 0, pm, 0); p.c(pm, 0, am, 0)
    rfb = p.obj("route peak phase lows", 2, 4)
    p.c(am, 3, rfb, 0)
    for i, w in enumerate(("peak", "phase", "lows")):
        p.c(rfb, i, p.fix_chips[w], 0)

    user_presets_card(p, 826, tg, "Track")
    pj = [b["box"]["id"] for b in p.boxes if b["box"].get("text", "").startswith("js pm_presets")][0]
    im = p.msg("init")
    p.c(dev, 0, im, 0); p.c(im, 0, pj, 0)

    rp = p.obj("r ---pst", 0, 1)
    keys = list(tg.keys())
    rt = p.obj("route " + " ".join(keys), 2, len(keys) + 1)
    p.c(rp, 0, rt, 0)
    for i, k in enumerate(keys):
        p.c(rt, i, tg[k], 0)
    return p.patcher(W)


# ================================================================ MASTER
# name, tip, eqlo, eqlomid, eqpres, eqair, cthr, cratio, catt, crel, cmix, satdrive, satmix, width, monob, monof, lceil, target, vint
STYLES = [
    ("Neutro / transparente", "Punto de partida sin color.", 0, 0, 0, 0, -18, 1.5, 30, 200, 1, 1, 0, 1, 1, 100, -1, -14, 0),
    ("Dream pop / shoegaze", "Ej.: Cocteau Twins / Beach House / Slowdive.", 0.5, -1, -0.5, 1.5, -20, 1.8, 40, 300, 0.7, 1.5, 0.25, 1.2, 1, 120, -1, -12, 0),
    ("Pop", "Ej.: Dua Lipa / Paramore / Taylor Swift.", 1, -1, 1, 1.5, -16, 2.5, 20, 150, 1, 1.5, 0.15, 1.1, 1, 120, -2, -10, 0),
    ("Indie / rock alternativo", "Ej.: Arctic Monkeys / The Strokes / Radiohead.", 0.5, -1, 1, 0.5, -18, 2, 30, 200, 0.8, 2, 0.3, 1.05, 1, 120, -2, -11, 0),
    ("Hip hop / trap", "Ej.: Kendrick Lamar / Travis Scott / Duki.", 2, -1.5, 0.5, 1, -14, 3, 30, 120, 1, 2, 0.3, 1, 1, 150, -2, -9, 0),
    ("Electrónica / house", "Ej.: Daft Punk / Disclosure / Fred again..", 1.5, -1, 0.5, 1.5, -12, 3, 10, 100, 1, 2, 0.25, 1.1, 1, 150, -2, -9, 0),
    ("Techno", "Ej.: Charlotte de Witte / Amelie Lens / Richie Hawtin.", 1.5, -1.5, 0, 1, -12, 3, 10, 80, 1, 2.5, 0.3, 1.05, 1, 150, -2, -8, 0),
    ("R&B / soul", "Ej.: SZA / Frank Ocean / H.E.R.", 1.5, -1.5, 0, 1.5, -18, 2, 40, 200, 0.8, 1.5, 0.2, 1.1, 1, 120, -2, -11, 0),
    ("Ambient / experimental", "Ej.: Brian Eno / Grouper / Tim Hecker.", 0, -0.5, -1, 1, -24, 1.3, 80, 500, 0.5, 1, 0, 1.3, 1, 100, -1, -16, 0),
    ("Folk / acústico", "Ej.: Bon Iver / Phoebe Bridgers / Jorge Drexler.", 0, -1, 0.5, 1, -20, 1.5, 40, 250, 0.7, 1, 0.1, 1.05, 1, 100, -1, -14, 0),
    ("Rock nacional", "Ej.: Soda Stereo / Spinetta / Cerati.", 0.5, -1, 1, 1, -18, 2, 30, 200, 0.8, 2, 0.25, 1.05, 1, 120, -2, -11, 0),
    ("Metal", "Ej.: Deftones / Gojira / Metallica.", 1, -2, 1.5, 1, -12, 3, 15, 120, 1, 2.5, 0.3, 1, 1, 150, -2, -8, 0),
    ("Reggaetón / urbano", "Ej.: Bad Bunny / Bizarrap / Karol G.", 2, -1.5, 1, 1, -14, 3, 20, 120, 1, 2, 0.25, 1.05, 1, 150, -2, -8, 0),
    ("Jazz", "Ej.: Bill Evans / Kamasi Washington / Snarky Puppy.", 0, -0.5, 0, 0.5, -24, 1.3, 50, 300, 0.5, 1, 0, 1.05, 1, 80, -1, -16, 0),
    ("Lo-fi", "Ej.: Nujabes / J Dilla / Tomppabeats.", 1, 0, -1.5, -3, -18, 2.5, 30, 200, 0.8, 3, 0.5, 0.9, 1, 120, -1, -12, 0),
    # --- artistas
    ("Artista · Hayley Williams", "Petals for Armor: producción pulida y aireada, voces en capas y graves con swing R&B.", 1.5, -1.5, 1, 2, -16, 2.5, 25, 150, 0.9, 1.5, 0.15, 1.15, 1, 120, -2, -10, 0),
    ("Artista · Phoebe Bridgers", "Punisher: íntimo y dinámico, folk con capas electrónicas. Poca compresión, voz cercana.", 0.5, -1, 0.5, 1, -22, 1.6, 40, 250, 0.6, 1.3, 0.15, 1.1, 1, 100, -1, -13, 0.1),
    ("Artista · Jessica Pratt", "Quiet Signs: calidez de cinta con hiss, agudos suaves y mucho rango dinámico.", 0.5, 0, -1, -2, -24, 1.4, 60, 400, 0.5, 2, 0.35, 0.95, 1, 100, -1, -15, 0.5),
    ("Artista · Cocteau Twins", "Heaven or Las Vegas: guitarras en capas muy anchas, agudos brillantes, medios-graves limpios.", 0, -1.5, 0, 2.5, -20, 1.8, 40, 300, 0.7, 1.5, 0.2, 1.35, 1, 140, -1, -12, 0),
    ("Artista · Portishead", "Dummy: oscuro y polvoriento como vinilo gastado, graves pesados y saturación.", 2, -1, -1, -3, -16, 3, 20, 150, 0.8, 3, 0.45, 1, 1, 150, -1, -11, 0.45),
]
ST_KEYS = ["eqlo", "eqlomid", "eqpres", "eqair", "cthr", "cratio", "catt", "crel", "cmix", "satdrive", "satmix",
           "width", "monob", "monof", "lceil", "target", "vint"]


def build_master():
    p = P()
    W = 1624
    p.card(4, 170, "1 · ESTILO")
    p.card(178, 188, "2 · TONO")
    p.card(370, 142, "3 · COMPRESOR")
    p.card(516, 142, "4 · COLOR Y ESTÉREO")
    p.card(662, 142, "5 · LOUDNESS")
    p.card(808, 190, "MEDICIÓN")
    p.card(1026, 222, "6 · REFERENCIA")

    g = p.gen(master_code(), 16)
    dev = io(p, g)
    tg = {}

    def gd(param, long, short, mn, mx, init, unit, pres, exp=1.0, info=""):
        d = p.dial(param, long, short, mn, mx, init, unit, pres, exp, info)
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(d, 0, pp, 0); p.c(pp, 0, g, 0); p.c(dev, 0, d, 0)
        tg[param] = d
        return d

    def gt(param, long, short, off, on, pres, init_bang=True, info="", primary=False, init=0):
        t = (p.tab(param, long, short, [off, on], pres, info=info, init=init) if init_bang
             else p.text(param, long, short, off, on, pres, info=info, primary=primary))
        pp = p.obj(f"prepend {param}", 2, 1)
        p.c(t, 0, pp, 0); p.c(pp, 0, g, 0)
        if init_bang:
            p.c(dev, 0, t, 0)
        tg[param] = t
        return t

    D = 44, 46
    # 1 estilo
    names = [s[0] for s in STYLES]
    p.label("Buscá un artista o tema y apretá Enter", [10, 20, 158, 12], 7.5)
    search = p.add({"maxclass": "textedit", "numinlets": 1, "numoutlets": 4, "outlettype": ["", "int", "", ""],
                    "parameter_enable": 0, "lines": 1, "wordwrap": 0, "keymode": 1, "tabmode": 0, "fontsize": F_LABEL, "rounded": 4,
                    "bgcolor": DARK, "textcolor": TXT, "bordercolor": ACCENT_DIM, "border": 1, "text": "",
                    "annotation": "Escribí un artista (o «artista - tema») y apretá Enter: busca sus géneros en MusicBrainz y te sugiere el estilo más parecido."},
                   [10, 33, 158, 18])
    mn = p.menu("estilo", "Estilo", "Estilo", names, [10, 56, 158, 18],
                "Elegí un género o artista. Leé la descripción y tocá Aplicar para cargar el punto de partida.")
    tip = p.label(STYLES[0][1], [10, 78, 158, 54], F_SMALL, TXT2)
    ap = p.text("aplicar", "Aplicar estilo", "Aplicar", "Aplicar estilo", "Aplicar estilo", [10, 136, 158, 20],
                mode=0, info="Carga EQ, compresor, color, estéreo, techo y objetivo del estilo.", primary=True)
    jsb = p.add({"maxclass": "newobj", "text": "js pm_lookup", "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""],
                 "saved_object_attributes": {"filename": "pm_lookup", "parameter_enable": 0}})
    p.c(search, 0, jsb, 0); p.c(jsb, 0, mn, 0); p.c(jsb, 1, tip, 0)
    preset_block(p, mn, ap, STYLES, ST_KEYS, tip, 1)

    # 2 tono
    x = [182, 228, 274, 320]
    gd("hpf", "Limpieza subgraves", "Sub", 10, 60, 10, 3, [x[0], 22, *D], 1.5, "Saca rumble por debajo de este valor.")
    gd("eqlo", "Graves 90Hz", "Graves", -12, 12, 0, 4, [x[1], 22, *D], info="Cuerpo y peso.")
    gd("eqlomid", "Medios-graves 300Hz", "Cuerpo", -12, 12, 0, 4, [x[2], 22, *D], info="Bajalo si la mezcla suena turbia.")
    gd("eqpres", "Presencia 3k", "Presencia", -12, 12, 0, 4, [x[3], 22, *D], info="Claridad de voces e instrumentos.")
    gd("eqair", "Aire 10k", "Aire", -12, 12, 0, 4, [x[0], 96, *D], info="Brillo y aire.")
    gd("vint", "Vintage", "Vintage", 0, 1, 0, 1, [x[1], 96, *D], info="Agudos de cinta y un hiss sutil.")
    gd("ingain", "Entrada", "Entrada", -24, 24, 0, 4, [x[2], 96, *D], info="Ganancia antes de todo el procesamiento.")

    # 3 comp
    x = [374, 420, 466]
    gd("cthr", "Comp umbral", "Umbral", -40, 0, -18, 4, [x[0], 22, *D], info="Desde qué nivel empieza a comprimir.")
    gd("cratio", "Comp ratio", "Ratio", 1, 10, 2, 1, [x[1], 22, *D], 2.0, "Cuánto comprime. 1.5–3 para pegar la mezcla.")
    gd("cmix", "Comp mezcla", "Mezcla", 0, 1, 1, 1, [x[2], 22, *D], info="Compresión paralela: mezcla seco y comprimido.")
    gd("catt", "Comp ataque", "Ataque", 0.1, 100, 30, 2, [x[0], 96, *D], 2.0, "Más lento = deja pasar los golpes.")
    gd("crel", "Comp release", "Release", 10, 1000, 200, 2, [x[1], 96, *D], 2.0, "Cuánto tarda en soltar.")
    gd("cmake", "Comp makeup", "Makeup", 0, 12, 0, 4, [x[2], 96, *D], info="Recupera el volumen perdido.")
    p.label("GR", [458, 7, 20, 12], 7.5)
    ngr = p.num([474, 6, 34, 13], 8.5, ACCENT)
    p.c(snap(p, g, 6), 0, ngr, 0)

    # 4 color / estereo
    x = [520, 566, 612]
    gd("satdrive", "Saturacion drive", "Drive", 1, 8, 1, 1, [x[0], 22, *D], 2.0, "Intensidad de la saturación.")
    gd("satmix", "Saturacion mezcla", "Calidez", 0, 1, 0, 1, [x[1], 22, *D], info="Cuánta saturación se suma.")
    gd("width", "Ancho estereo", "Ancho", 0, 2, 1, 1, [x[2], 22, *D], info="Ancho de la imagen estéreo.")
    gd("monof", "Mono hasta", "Mono Hz", 40, 300, 120, 3, [x[0], 96, *D], 1.5, "Frecuencia bajo la cual todo va en mono.")
    gt("monob", "Graves en mono", "Mono", "St", "Mono", [x[1], 110, 90, 20], init=1,
       info="Graves en mono: más pegada y compatibilidad con parlantes y vinilo.")

    # 5 loudness
    x = [666, 712, 758]
    target = p.dial("target", "Objetivo LUFS", "Objetivo", -20, -6, -14, 4, [x[0], 22, *D],
                    info="Loudness integrado al que querés llegar. Spotify normaliza a -14 LUFS.")
    p.c(dev, 0, target, 0)
    tg["target"] = target
    lim = gd("limdrive", "Limitador drive", "Empuje", 0, 24, 0, 4, [x[1], 22, *D], info="Cuánto se empuja contra el limitador.")
    ceilD = gd("lceil", "Techo true peak", "Techo", -6, 0, -1, 4, [x[2], 22, *D],
               info="Máximo de salida. -1 dBTP, o -2 si el tema supera -14 LUFS.")
    adj = p.text("ajustar", "Llevar a objetivo", "Ajustar", "Llevar al objetivo", "Llevar al objetivo",
                 [666, 80, 134, 22], mode=0, primary=True,
                 info="Reproducí la parte más fuerte del tema y tocá: ajusta Empuje para llegar al objetivo.")
    p.label("Tocalo mientras suena la parte más fuerte.", [666, 104, 134, 26], 7.5)
    p.label("Reducción del limitador", [666, 140, 100, 14], F_SMALL)
    nlg = p.num([764, 139, 36, 15], 9.0, ACCENT)
    p.c(snap(p, g, 7), 0, nlg, 0)

    # medicion
    p.label("LUFS integrado", [814, 22, 90, 12], 8.0)
    p.label("True peak máx", [904, 22, 90, 12], 8.0)
    S = {}
    hero_int = p.num([812, 32, 80, 26], 18.0, TXT)
    hero_tp = p.num([902, 32, 80, 26], 18.0, TXT)
    for o in (2, 3, 4, 5, 15):
        S[o] = snap(p, g, o)
    p.c(S[3], 0, hero_int, 0)
    p.c(S[4], 0, hero_tp, 0)
    rows = [("Short-term", S[2], "LUFS"), ("PLR (dinámica)", S[15], "dB"), ("Correlación", S[5], "")]
    for r, (lab, s, u) in enumerate(rows):
        y = 64 + r * 14
        p.label(lab, [814, y, 90, 13], F_SMALL)
        n = p.num([904, y - 1, 50, 14], 9.0)
        p.label(u, [956, y, 34, 13], 7.5)
        p.c(s, 0, n, 0)
    p.label("Spotify ajusta", [814, 106, 90, 13], F_SMALL)
    nsp = p.num([904, 105, 50, 14], 9.0, ACCENT)
    p.label("dB", [956, 106, 34, 13], 7.5)
    sp = p.obj("expr ($f1 > -60) * (-14. - $f1)", 1, 1, [""])
    p.c(S[3], 0, sp, 0); p.c(sp, 0, nsp, 0)

    rst = p.text("resetmed", "Reset medicion", "Reset", "Reset", "Reset", [948, 6, 44, 14], mode=0,
                 info="Reinicia el loudness integrado y el true peak máximo.")

    tbr = p.obj("t b", 1, 1, ["bang"])
    cnt = p.obj("counter 0 1", 3, 4, ["int", "", "", "int"])
    pr = p.obj("prepend rstm", 2, 1)
    p.c(rst, 0, tbr, 0); p.c(tbr, 0, cnt, 0); p.c(cnt, 0, pr, 0); p.c(pr, 0, g, 0)
    tba = p.obj("t b", 1, 1, ["bang"])
    fi = p.obj("f -70.", 2, 1, ["float"])
    p.c(S[3], 0, fi, 1)
    spl = p.obj("split -60. 0.", 3, 2, ["", ""])
    dif = p.obj("!- -14.", 2, 1, ["float"])
    pl = p.obj("+ 0.", 2, 1, ["float"])
    cl = p.obj("clip 0. 24.", 3, 1, [""])
    p.c(adj, 0, tba, 0); p.c(tba, 0, fi, 0); p.c(fi, 0, spl, 0); p.c(spl, 0, dif, 0)
    p.c(target, 0, dif, 1); p.c(dif, 0, pl, 0); p.c(lim, 0, pl, 1); p.c(pl, 0, cl, 0); p.c(cl, 0, lim, 0)

    m1, m2 = p.meter([1003, 8, 8, 154]), p.meter([1013, 8, 8, 154])
    p.c(g, 0, m1, 0); p.c(g, 1, m2, 0)

    # 6 referencia
    drop = p.add({"maxclass": "live.drop", "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""],
                  "parameter_enable": 1, "varname": "refdrop", "fontsize": F_SMALL,
                  "bgcolor": DARK, "bordercolor": ACCENT_DIM, "textcolor": TXT2, "legend": "Soltá acá un tema de referencia",
                  "annotation": "Arrastrá acá un tema de referencia (WAV/AIFF/MP3) a la misma frecuencia de muestreo que tu proyecto.",
                  "saved_attribute_attributes": {"valueof": {"parameter_longname": "Archivo referencia",
                                                             "parameter_shortname": "Ref", "parameter_type": 4,
                                                             "parameter_invisible": 1}}},
                 [1032, 22, 210, 30])
    buf = p.obj("buffer~ ---ref", 2, 2, ["float", "bang"])
    prep = p.obj("prepend replace", 2, 1)
    p.c(drop, 0, prep, 0); p.c(prep, 0, buf, 0); p.c(dev, 0, drop, 0)
    lm = p.obj("loadmess refbuf ---ref", 1, 1)
    tbb = p.obj("t b", 1, 1, ["bang"])
    p.c(buf, 0, tbb, 0); p.c(buf, 1, tbb, 0); p.c(tbb, 0, lm, 0); p.c(lm, 0, g, 0)
    gt("refon", "Analizar referencia", "Analizar", "Off", "Analizar", [1032, 56, 103, 20],
       info="Compara tu mezcla con la referencia por bandas.", primary=True)
    gt("ab", "Escuchar referencia", "A/B", "Oír: mezcla", "Oír: referencia", [1139, 56, 103, 20],
       init_bang=False, info="Alterna entre tu mezcla y la referencia igualada en volumen.")
    bands = ["Sub", "Graves", "Cuerpo", "Medios", "Presencia", "Aire"]
    for i, b in enumerate(bands):
        cx, r = i % 3, i // 3
        xx, yy = 1032 + cx * 72, 82 + r * 30
        p.label(b, [xx, yy, 68, 12], 7.5)
        nb = p.num([xx, yy + 11, 66, 16], 11.0, ACCENT)
        p.c(snap(p, g, 8 + i, 250), 0, nb, 0)
    p.label("dB vs. referencia · + = tu mezcla tiene más en esa banda", [1032, 142, 212, 22], 7.5)

    # ---- desplazar todo para hacer lugar a la auto-mezcla a la izquierda
    SH = 194
    for b in p.boxes:
        if b["box"].get("presentation"):
            b["box"]["presentation_rect"][0] += SH

    # ---- auto-mezcla (master)
    p.card(4, 190, "✦ AUTO-MEZCLA")
    amst = p.label("1 · Poné PM Mastering Track en cada pista y elegí su instrumento. 2 · Reproducí el estribillo y tocá Empezar.",
                   [10, 21, 178, 69], F_SMALL, TXT)
    bar = p.add({"maxclass": "panel", "numinlets": 1, "numoutlets": 0, "bgcolor": ACCENT, "rounded": 3,
                 "border": 0, "ignoreclick": 1}, [10, 92, 1, 6])
    go = p.add({"maxclass": "live.text", "mode": 0, "text": "▶  Empezar a escuchar", "texton": "▶  Empezar a escuchar",
                "fontsize": 10.0, "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
                "bgcolor": ACCENT_DIM, "activebgcolor": ACCENT_DIM, "bgoncolor": ACCENT, "activebgoncolor": ACCENT,
                "textcolor": TXT, "textoncolor": DARK, "activetextoncolor": DARK, "rounded": 5,
                "annotation": "Dale play al estribillo y tocá: escucha todas las pistas durante 20 segundos y después ajusta pistas y master. Mientras escucha, el botón sirve para cancelar."},
               [10, 102, 178, 28])
    p.label("Un clic: escucha 20 s y ajusta todo", [10, 133, 178, 12], 7.5)
    und = p.add({"maxclass": "live.text", "mode": 0, "text": "Deshacer auto-mezcla", "texton": "Deshacer auto-mezcla",
                 "fontsize": 8.0, "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
                 "bgcolor": KNOB_BG, "activebgcolor": KNOB_BG, "textcolor": TXT2, "rounded": 4,
                 "annotation": "Vuelve todas las pistas y el master a como estaban antes de la auto-mezcla."},
                [10, 147, 110, 15])
    amj = p.add({"maxclass": "newobj", "text": "js pm_automix_master", "numinlets": 1, "numoutlets": 7,
                 "outlettype": ["", "", "", "", "", "", ""],
                 "saved_object_attributes": {"filename": "pm_automix_master", "parameter_enable": 0}})
    tg_ = p.obj("t b", 1, 1, ["bang"]); pc = p.msg("press")
    p.c(go, 0, tg_, 0); p.c(tg_, 0, pc, 0); p.c(pc, 0, amj, 0)
    tu = p.obj("t b", 1, 1, ["bang"]); mu = p.msg("undo")
    p.c(und, 0, tu, 0); p.c(tu, 0, mu, 0); p.c(mu, 0, amj, 0)
    rr = p.obj("r pm_am_rep", 0, 1); prr = p.obj("prepend rep", 2, 1)
    p.c(rr, 0, prr, 0); p.c(prr, 0, amj, 0)
    pi_ = p.obj("prepend integ", 2, 1); p.c(S[3], 0, pi_, 0); p.c(pi_, 0, amj, 0)
    ps_ = p.obj("prepend st", 2, 1); p.c(S[2], 0, ps_, 0); p.c(ps_, 0, amj, 0)
    pt_ = p.obj("prepend target", 2, 1); p.c(target, 0, pt_, 0); p.c(pt_, 0, amj, 0)
    pl_ = p.obj("prepend lim", 2, 1); p.c(lim, 0, pl_, 0); p.c(pl_, 0, amj, 0)
    p.c(amj, 0, amst, 0); p.c(amj, 1, go, 0)
    pb = p.obj("expr 178.*$f1+1.", 1, 1, [""])
    pbm = p.msg("presentation_rect 10 92 $1 6")
    p.c(amj, 2, pb, 0); p.c(pb, 0, pbm, 0); p.c(pbm, 0, bar, 0)
    p.c(amj, 3, lim, 0)
    p.c(amj, 4, tbr, 0)
    imm = p.msg("init"); p.c(dev, 0, imm, 0); p.c(imm, 0, amj, 0)

    # ---- avisos con «Arreglar» (ya desplazados: x + 194)
    tpc = p.chip_fix(S[4], "> -1.", "True peak alto", "True peak OK", [814 + SH, 122, 184, 13], "tp", amj)
    cplus = p.obj("+ 0.05", 2, 1, [""])
    p.c(ceilD, 0, cplus, 0); p.c(cplus, 0, tpc, 1)
    p.chip_fix(S[5], "< -0.05", "Fase: cancelación", "Fase OK", [814 + SH, 136, 184, 13], "phase", amj)
    p.chip_fix(S[15], "< 6.", "Poca dinámica", "Dinámica OK", [814 + SH, 150, 184, 13], "dyn", amj)
    for key, src in (("tp", S[4]), ("plr", S[15]), ("corr", S[5]), ("width", tg["width"]), ("ceil", ceilD)):
        pm_ = p.obj(f"prepend {key}", 2, 1); p.c(src, 0, pm_, 0); p.c(pm_, 0, amj, 0)
    sndm = p.obj("s ---pst", 1, 0)
    p.c(amj, 5, sndm, 0)
    rfm = p.obj("route tp phase dyn", 2, 4)
    p.c(amj, 6, rfm, 0)
    for i, w in enumerate(("tp", "phase", "dyn")):
        p.c(rfm, i, p.fix_chips[w], 0)

    # ---- mis ajustes
    user_presets_card(p, 1448, tg, "Master")
    pj = [b["box"]["id"] for b in p.boxes if b["box"].get("text", "").startswith("js pm_presets")][0]
    im = p.msg("init")
    p.c(dev, 0, im, 0); p.c(im, 0, pj, 0)

    rp = p.obj("r ---pst", 0, 1)
    keys = [k for k in tg.keys() if k not in ("ab", "refon")]
    rt = p.obj("route " + " ".join(keys), 2, len(keys) + 1)
    p.c(rp, 0, rt, 0)
    for i, k in enumerate(keys):
        p.c(rt, i, tg[k], 0)
    return p.patcher(W)


if __name__ == "__main__":
    write_amxd("PM Mastering Track.amxd", build_track(),
               [("pm_automix_track.js", "TEXT", automix.track_js(TRACK_PRESETS, TP_KEYS).encode("utf-8")),
                ("pm_presets.js", "TEXT", automix.PRESETS_JS.encode("utf-8"))])
    js = lookup.js_code([s[0] for s in STYLES]).encode("utf-8")
    write_amxd("PM Mastering.amxd", build_master(),
               [("pm_lookup.js", "TEXT", js),
                ("pm_automix_master.js", "TEXT", automix.MASTER_JS.encode("utf-8")),
                ("pm_presets.js", "TEXT", automix.PRESETS_JS.encode("utf-8"))])
    open("pm_lookup.js", "wb").write(js)
    open("/home/claude/PauMix/Source/Lookup.h", "w").write(lookup.cpp_header())
    print("ok")
