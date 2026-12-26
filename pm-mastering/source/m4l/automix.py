"""Scripts embebidos: auto-mezcla (pista y master) y «Mis ajustes» (guardar/cargar)."""
import json

# referencias espectrales con ruido rosa (dB respecto de la suma medios-graves + presencia + aire)
REF = {"lm": -4.57, "pr": -4.48, "ai": -5.31, "sib": -6.77}

# índice del preset de pista -> categoría
CATS = ["other", "vocal", "coros", "guitar", "bass", "drums", "pad", "keys", "fx",
        "vocal", "vocal", "vocal", "vocal", "guitar", "vocal", "drums"]
TARGET = {"vocal": -16, "coros": -21, "guitar": -20, "bass": -18, "drums": -17, "pad": -23, "keys": -20,
          "fx": -25, "other": -20}
IDEAL = {"vocal": {"lm": 0, "pr": 2, "ai": 0}, "coros": {"lm": -2, "pr": 1, "ai": 2},
         "guitar": {"lm": 0, "pr": 1}, "bass": {"lm": 2}, "drums": {"lm": -2, "pr": 1},
         "pad": {"lm": -2}, "keys": {"lm": 0}, "fx": {}, "other": {}}
COMP = {"vocal": [10, 10, 0.75], "coros": [10, 10, 0.7], "guitar": [11, 12, 0.5], "bass": [8, 10, 0.7],
        "drums": [14, 12, 0.6], "pad": [12, 14, 0.35], "keys": [12, 12, 0.45], "fx": [14, 14, 0.3],
        "other": [12, 12, 0.5]}


def track_js(presets, keys):
    table = {i: dict(zip(keys, p[2:])) for i, p in enumerate(presets)}
    return """// PM Mastering Track — auto-mezcla: escucha, analiza y ajusta esta pista
autowatch = 0;
inlets = 1;
outlets = 4;   // 0: al gen~ (learn) · 1: parámetros "clave valor" · 2: estado · 3: feedback en el aviso

var PRESETS = %s;
var CATS = %s;
var TARGET = %s;
var IDEAL = %s;
var COMP = %s;
var REF = %s;
var LABEL = { mud: "Barro", pres: "Presencia", air: "Aire", comp: "Comp", deess: "De-ess" };

var roleIdx = 0, m = {}, cur = {}, before = null, listening = false;
var waitTask = new Task(decide, this);

function clip(v, a, b) { return Math.max(a, Math.min(b, v)); }
function fmt(v) { return (v > 0 ? "+" : "") + (Math.round(v * 10) / 10); }
function status(t) { outlet(2, ["set"].concat(String(t).split(" "))); }

function role(i) { roleIdx = Math.max(0, Math.min(CATS.length - 1, Math.floor(i))); }
function msg_float(v) {}
function anything() {
    var a = arrayfromargs(arguments);
    if (messagename == "m") m[a[0]] = a[1];
    else if (messagename == "cur") cur[a[0]] = a[1];
}

function start() {
    listening = true;
    outlet(0, "learn", 0);
    outlet(0, "learn", 1);
    status("● Escuchando para la auto-mezcla…");
    messnamed("pm_am_rep", "hello");
}

function cancel() {
    if (!listening) return;
    listening = false;
    outlet(0, "learn", 0);
    status("Auto-mezcla cancelada.");
}

function stop() {
    if (!listening) return;
    listening = false;
    outlet(0, "learn", 0);
    status("Analizando…");
    waitTask.schedule(400);
}

function decide() {
    if (m.rms === undefined || m.rms < -60) {
        status("Esta pista no sonó durante la escucha, así que no la ajusté.");
        messnamed("pm_am_rep", "done", 0);
        return;
    }
    before = {};
    for (var k in cur) before[k] = cur[k];
    var cat = CATS[roleIdx];
    var v = {};
    var base = PRESETS[roleIdx];
    for (var b in base) v[b] = base[b];
    var ideal = IDEAL[cat];
    var dev = { lm: m.lm - REF.lm, pr: m.pr - REF.pr, ai: m.ai - REF.ai };
    if (ideal.lm !== undefined) v.mud = clip(v.mud - 0.4 * (dev.lm - ideal.lm), -10, 4);
    if (ideal.pr !== undefined) v.pres = clip(v.pres - 0.4 * (dev.pr - ideal.pr), -6, 6);
    if (ideal.ai !== undefined) v.air = clip(v.air - 0.4 * (dev.ai - ideal.ai), -6, 6);
    var c = COMP[cat];
    if (m.crest !== undefined) v.comp = clip((m.crest - c[0]) / c[1], 0, c[2]);
    if ((cat == "vocal" || cat == "coros") && m.sib !== undefined)
        v.deess = clip(0.25 + 0.08 * (m.sib - REF.sib), 0.1, 0.8);
    if (m.ls !== undefined && m.ls > -15) v.monolow = 1;
    var EST = { vocal: 0.55, coros: 0.45, guitar: 0.3, bass: 0.4, drums: 0, pad: 0.2, keys: 0.3, fx: 0.2, other: 0.3 };
    v.estab = EST[cat];
    var gain = clip(TARGET[cat] - m.rms, -24, 24);
    v.gain = gain;
    for (var p in v) outlet(1, p, Math.round(v[p] * 100) / 100);
    var parts = ["Gain " + fmt(gain) + " dB"];
    var keys = ["mud", "pres", "air"];
    for (var i = 0; i < keys.length; i++)
        if (Math.abs(v[keys[i]] - base[keys[i]]) >= 0.3) parts.push(LABEL[keys[i]] + " " + fmt(v[keys[i]]));
    parts.push("Comp " + Math.round(v.comp * 100) / 100);
    if (v.estab > 0) parts.push("Estabilizar " + v.estab);
    if (cat == "vocal" || cat == "coros") parts.push("De-ess " + Math.round(v.deess * 100) / 100);
    var warn = roleIdx == 0 ? " · Elegí el instrumento en el preset para un ajuste más fino." : "";
    status("✓ Auto-mezcla: " + parts.join(" · ") + warn);
    messnamed("pm_am_rep", "done", 1);
}

function undo() {
    if (!before) return;
    for (var k in before) outlet(1, k, before[k]);
    before = null;
    status("Auto-mezcla deshecha en esta pista.");
}

// ---- arreglos de un clic desde el diagnóstico
var fbTask = null, fbWhat = "", fbText = "";
function chipSay() { outlet(3, fbWhat, "textcolor", 0.55, 0.85, 0.64, 1.); outlet(3, [fbWhat, "set"].concat(fbText.split(" "))); }
function feedback(what, text) {
    fbWhat = what; fbText = "● " + text;
    chipSay();
    if (!fbTask) fbTask = new Task(chipSay, this);
    fbTask.schedule(700);   // de nuevo, después de que el aviso se actualice solo
}

function fix(what) {
    if (what == "peak") {
        if (m.peak === undefined || m.peak <= -0.3) { status("Los picos están bien: no hace falta corregir."); return; }
        var g = clip((cur.gain || 0) - (m.peak + 6), -24, 24);
        outlet(1, "gain", Math.round(g * 10) / 10);
        status("✓ Bajé Gain a " + fmt(g) + " dB para dejar los picos cerca de -6 dBFS.");
        feedback("peak", "Corregido: Gain " + fmt(g) + " dB");
    } else if (what == "phase") {
        if (m.corr === undefined || m.corr >= -0.05) { status("La fase está bien: no hace falta corregir."); return; }
        var w = m.corr < -0.5 ? 0 : Math.min(cur.width === undefined ? 1 : cur.width, 0.6);
        outlet(1, "width", w);
        feedback("phase", "Corregido: Ancho " + w);
        status("✓ Reduje el Ancho a " + w + " para que los canales izquierdo y derecho no se cancelen." + (w == 0 ? " La pista quedó en mono." : ""));
    } else if (what == "lows") {
        outlet(1, "monolow", 1);
        status("✓ Activé Bajos mono: lo que está debajo de 120 Hz ahora suena en mono.");
        feedback("lows", "Corregido: Bajos en mono");
    }
}
""" % (json.dumps(table), json.dumps(CATS), json.dumps(TARGET), json.dumps(IDEAL), json.dumps(COMP),
       json.dumps(REF))


MASTER_JS = """// PM Mastering — auto-mezcla: coordina todas las pistas y ajusta el master
autowatch = 0;
inlets = 1;
outlets = 7;   // 0: estado · 1: botón · 2: barra 0-1 · 3: Empuje · 4: reset de medición · 5: parámetros · 6: feedback en el aviso

var state = "idle", t0 = 0, tm0 = 0, hellos = 0, dones = 0;
var integ = -70, st = -70, target = -14, lim = 0, prevLim = null, pass2 = false;
var tp = -70, plr = 20, corr = 1, width = 1, ceil = -1;
var IDLE = "1 · Poné PM Mastering Track en cada pista y elegí su instrumento. 2 · Dale play al estribillo y tocá Empezar: escucha 20 segundos y ajusta todo solo.";
var T_GO = "▶  Empezar a escuchar", T_STOP = "■  Cancelar", T_WAIT = "Ajustando…";
var LISTEN_S = 20;
var task = new Task(tick, this);
task.interval = 250;

function status(t) { outlet(0, ["set"].concat(String(t).split(" "))); }
function now() { return new Date().getTime(); }
function clip(v, a, b) { return Math.max(a, Math.min(b, v)); }

function label(t) { outlet(1, "text", t); }
function init() { state = "idle"; status(IDLE); label(T_GO); outlet(2, 0); }

function anything() {
    var a = arrayfromargs(arguments);
    if (messagename == "integ") integ = a[0];
    else if (messagename == "st") st = a[0];
    else if (messagename == "tp") tp = a[0];
    else if (messagename == "plr") plr = a[0];
    else if (messagename == "corr") corr = a[0];
    else if (messagename == "width") width = a[0];
    else if (messagename == "ceil") ceil = a[0];
    else if (messagename == "target") target = a[0];
    else if (messagename == "lim") lim = a[0];
    else if (messagename == "rep") {
        if (a[0] == "hello") hellos++;
        else if (a[0] == "done" && a[1] == 1) dones++;
    }
}

function press() {
    if (state == "master") return;
    if (state == "listen") {
        messnamed("pm_am_cmd", "cancel");
        task.cancel(); state = "idle"; label(T_GO); outlet(2, 0);
        status("Escucha cancelada: no se cambió nada. Cuando quieras, dale play al estribillo y tocá Empezar.");
        return;
    }
    state = "listen"; hellos = 0; dones = 0; t0 = now();
    label(T_STOP);
    messnamed("pm_am_cmd", "start");
    task.repeat();
    tick();
}

function beginMaster() {
    messnamed("pm_am_cmd", "stop");
    state = "master"; tm0 = now(); prevLim = lim; pass2 = false;
    label(T_WAIT);
    outlet(4, "bang");
}

function tick() {
    if (state == "listen") {
        var el = (now() - t0) / 1000, s = Math.min(LISTEN_S, Math.floor(el));
        outlet(2, clip(el / LISTEN_S, 0, 1));
        if (el > 1.5 && hellos == 0) {
            messnamed("pm_am_cmd", "cancel");
            task.cancel(); state = "idle"; label(T_GO); outlet(2, 0);
            status("(!) No encontré pistas con PM Mastering Track. Agregalo en cada pista y volvé a tocar Empezar.");
            return;
        }
        status("● Escuchando · " + s + " de " + LISTEN_S + " s · " + hellos + (hellos == 1 ? " pista" : " pistas") +
               ". Dejá sonar el estribillo sin parar la reproducción. Al terminar ajusta todo solo.");
        if (el >= LISTEN_S) { beginMaster(); tick(); }
        return;
    } else if (state == "master") {
        var e2 = (now() - tm0) / 1000, total = 13;
        outlet(2, clip(e2 / total, 0, 1));
        status("Ajustando el master… seguí reproduciendo (" + Math.max(0, Math.ceil(total - e2)) + " s) · " + dones + (dones == 1 ? " pista ajustada." : " pistas ajustadas."));
        if (!pass2 && e2 >= 8) {
            pass2 = true;
            if (integ > -60) outlet(3, clip(lim + target - integ, 0, 24));
        }
        if (e2 >= total) {
            if (st > -60 && Math.abs(target - st) > 0.4) outlet(3, clip(lim + 0.8 * (target - st), 0, 24));
            finish();
        }
    }
}

function finish() {
    task.cancel(); outlet(2, 0); label(T_GO); state = "done";
    var tracks = dones + (dones == 1 ? " pista ajustada" : " pistas ajustadas");
    if (dones == 0) {
        status("(!) Ninguna pista sonó durante la escucha. Reproducí el estribillo (con play) y volvé a tocar Empezar.");
        return;
    }
    if (integ > -60) {
        status("✓ Listo: " + tracks + " y master llevado a " + target + " LUFS. Escuchá y retocá a gusto. ¿No te convence? Deshacer.");
    } else {
        status("✓ " + tracks + ". El master no se ajustó porque no había sonido: reproducí la parte más fuerte y tocá «Llevar al objetivo».");
    }
}

var fbTask = null, fbWhat = "", fbText = "";
function chipSay() { outlet(6, fbWhat, "textcolor", 0.55, 0.85, 0.64, 1.); outlet(6, [fbWhat, "set"].concat(fbText.split(" "))); }
function feedback(what, text) {
    fbWhat = what; fbText = "● " + text;
    chipSay();
    if (!fbTask) fbTask = new Task(chipSay, this);
    fbTask.schedule(700);
}
function r1(v) { return Math.round(v * 10) / 10; }
var chkTask = null, chkWhat = "";
function recheck() {
    var still = (chkWhat == "tp" && tp > ceil + 0.05) || (chkWhat == "phase" && corr < -0.05) || (chkWhat == "dyn" && plr < 6);
    if (still) {
        outlet(6, chkWhat, "textcolor", 1., 0.72, 0.36, 1.);
        outlet(6, [chkWhat, "set"].concat("● Sigue: tocá Arreglar otra vez".split(" ")));
    }
}
function scheduleCheck(w) { chkWhat = w; if (!chkTask) chkTask = new Task(recheck, this); chkTask.schedule(4000); }

function fix(what) {
    if (state == "listen" || state == "master") { status("Esperá a que termine la auto-mezcla para usar Arreglar."); return; }
    if (what == "tp") {
        if (tp <= ceil + 0.05) { feedback("tp", "True peak OK: nada que corregir"); return; }
        var need = tp - ceil + 0.5;
        if (lim >= need) {
            outlet(3, clip(lim - need, 0, 24));
            feedback("tp", "Corregido: Empuje -" + r1(need) + " dB");
            status("✓ Bajé el Empuje " + r1(need) + " dB y reinicié la medición. Reproducí de nuevo para comprobar el true peak.");
        } else {
            var nc = clip(ceil - need, -6, 0);
            outlet(5, "lceil", r1(nc));
            feedback("tp", "Corregido: Techo " + r1(nc) + " dB");
            status("✓ Bajé el Techo a " + r1(nc) + " dBTP y reinicié la medición. Reproducí de nuevo para comprobar el true peak.");
        }
        outlet(4, "bang");
        scheduleCheck("tp");
    } else if (what == "phase") {
        if (corr >= -0.05) { feedback("phase", "Fase OK: nada que corregir"); return; }
        var w = Math.max(0, Math.round((Math.min(width, 1) - 0.25) * 100) / 100);
        outlet(5, "width", w);
        feedback("phase", "Corregido: Ancho " + w);
        scheduleCheck("phase");
        status("✓ Reduje el Ancho estéreo a " + w + ". Si sigue en ámbar, revisá la pista que tiene la fase invertida.");
    } else if (what == "dyn") {
        if (plr >= 6) { feedback("dyn", "Dinámica OK: nada que corregir"); return; }
        if (lim < 0.5) {
            feedback("dyn", "Bajá Mezcla o Ratio del compresor");
            status("La falta de dinámica no viene del limitador (Empuje en 0): bajá la Mezcla o el Ratio del compresor.");
            return;
        }
        var d2 = Math.min(lim, Math.max(2, (7 - plr) * 1.5));
        outlet(3, clip(lim - d2, 0, 24));
        outlet(4, "bang");
        feedback("dyn", "Corregido: Empuje -" + r1(d2) + " dB");
        scheduleCheck("dyn");
        status("✓ Bajé el Empuje " + r1(d2) + " dB para recuperar dinámica. Reproducí de nuevo para medir.");
    }
}

function undo() {
    if (state == "listen" || state == "master") return;
    messnamed("pm_am_cmd", "undo");
    if (prevLim !== null) { outlet(3, prevLim); prevLim = null; }
    state = "idle";
    status("Auto-mezcla deshecha en todas las pistas y el master.");
}
"""

PRESETS_JS = """// PM Mastering — «Mis ajustes»: guarda y carga configuraciones propias en un archivo
autowatch = 0;
inlets = 1;
outlets = 3;   // 0: parámetros "clave valor" · 1: menú (clear/append) · 2: estado

var kind = jsarguments.length > 1 ? String(jsarguments[1]) : "device";
var cur = {}, store = {}, selected = "";

function status(t) { outlet(2, ["set"].concat(String(t).split(" "))); }

function filePath() {
    var p = this.patcher.filepath;
    if (!p) return null;
    return p.substring(0, p.lastIndexOf("/") + 1) + "PM Mastering " + kind + " - mis ajustes.json";
}

function readStore() {
    store = {};
    var p = filePath();
    if (!p) return;
    var f = new File(p, "read");
    if (!f.isopen) return;
    var s = "";
    while (f.position < f.eof) s += f.readstring(1024);
    f.close();
    try { store = JSON.parse(s) || {}; } catch (e) { store = {}; }
}

function writeStore() {
    var p = filePath();
    if (!p) { status("(!) No pude ubicar la carpeta del device para guardar."); return false; }
    var f = new File(p, "write", "TEXT");
    if (!f.isopen) { status("(!) No pude escribir el archivo de ajustes."); return false; }
    f.eof = 0;
    var s = JSON.stringify(store);
    for (var i = 0; i < s.length; i += 1000) f.writestring(s.substring(i, i + 1000));
    f.eof = f.position;
    f.close();
    return true;
}

function names() { var n = []; for (var k in store) n.push(k); n.sort(); return n; }

function refresh() {
    outlet(1, "clear");
    var n = names();
    for (var i = 0; i < n.length; i++) outlet(1, "append", n[i]);
    if (n.length == 0) { selected = ""; status("Todavía no guardaste ajustes."); return; }
    var idx = n.indexOf(selected);
    if (idx < 0) { idx = 0; selected = n[0]; }
    outlet(1, "set", idx);
}

function init() { selected = ""; readStore(); refresh(); }

function anything() {
    var a = arrayfromargs(arguments);
    if (messagename == "cur") cur[a[0]] = a[1];
}

function sel() { selected = arrayfromargs(arguments).join(" "); status("Elegido: «" + selected + "». Tocá Cargar."); }

function save() {
    var name = arrayfromargs(arguments).join(" ").replace(/^\\s+|\\s+$/g, "");
    if (!name) { status("Escribí un nombre y tocá Guardar."); return; }
    readStore();
    var copy = {};
    for (var k in cur) copy[k] = cur[k];
    var existed = store.hasOwnProperty(name);
    store[name] = copy;
    if (writeStore()) { selected = name; refresh(); status((existed ? "Actualizado" : "Guardado") + " «" + name + "»."); }
}

function load() {
    if (!selected || !store[selected]) { status("Elegí un ajuste de la lista."); return; }
    var v = store[selected];
    for (var k in v) outlet(0, k, v[k]);
    status("✓ Cargado «" + selected + "».");
}

function remove() {
    if (!selected || !store[selected]) { status("Elegí un ajuste de la lista."); return; }
    readStore();
    delete store[selected];
    if (writeStore()) { var gone = selected; selected = ""; refresh(); status("Borrado «" + gone + "»."); }
}
"""
