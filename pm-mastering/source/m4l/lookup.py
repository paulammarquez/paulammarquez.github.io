"""Búsqueda de estilo por artista/tema (MusicBrainz) — genera el .js de Max y el .h de C++."""
import json

# índice de estilo (orden de STYLES en ui.py) -> palabras clave de géneros/tags
KEYWORDS = {
    1: ["dream pop", "shoegaze", "dreamgaze", "ethereal", "ethereal wave", "4ad", "nu gaze"],
    2: ["pop", "synthpop", "synth-pop", "electropop", "dance-pop", "teen pop", "k-pop", "art pop", "pop rock"],
    3: ["indie", "indie rock", "alternative", "alternative rock", "rock", "post-punk", "garage rock", "emo",
        "pop punk", "grunge", "britpop", "new wave", "punk"],
    4: ["hip hop", "hip-hop", "rap", "trap", "drill", "boom bap", "conscious hip hop"],
    5: ["electronic", "house", "edm", "dance", "disco", "uk garage", "electronica", "synthwave", "drum and bass",
        "dubstep", "deep house", "french house"],
    6: ["techno", "minimal techno", "industrial techno", "acid techno"],
    7: ["r&b", "rnb", "contemporary r&b", "soul", "neo soul", "neo-soul", "funk", "gospel"],
    8: ["ambient", "experimental", "drone", "modern classical", "post-rock", "noise", "minimalism"],
    9: ["folk", "singer-songwriter", "acoustic", "country", "americana", "indie folk", "bossa nova", "mpb"],
    10: ["rock argentino", "rock nacional", "rock en español", "argentine rock", "latin rock", "rock latino"],
    11: ["metal", "metalcore", "hardcore", "nu metal", "sludge", "doom metal", "heavy metal", "alternative metal"],
    12: ["reggaeton", "reggaetón", "urbano latino", "latin trap", "dembow", "cumbia", "latin urban", "latin pop"],
    13: ["jazz", "bebop", "jazz fusion", "fusion", "big band", "swing", "cool jazz", "spiritual jazz"],
    14: ["lo-fi", "lofi", "lo-fi hip hop", "chillhop", "bedroom pop", "jazz rap"],
    17: ["psychedelic folk", "freak folk", "psych folk"],
    19: ["trip hop", "trip-hop", "bristol sound"],
}
# artistas con preset propio (sin buscar en internet)
ARTISTS = {
    15: ["hayley williams", "paramore"],
    16: ["phoebe bridgers", "boygenius", "better oblivion community center"],
    17: ["jessica pratt"],
    18: ["cocteau twins", "elizabeth fraser", "robin guthrie"],
    19: ["portishead", "beth gibbons"],
}
UA = "PMMastering/2.0 ( https://paulammarquez.github.io/pm-mastering/ )"


def js_code(style_names):
    return """// PM Mastering — sugerir estilo a partir de un artista o tema (MusicBrainz)
autowatch = 0;
inlets = 1;
outlets = 2;   // 0: índice de estilo · 1: mensaje de estado para el comentario

var KEYWORDS = %s;
var ARTISTS = %s;
var NAMES = %s;
var UA = %s;

function status(t) { outlet(1, ["set"].concat(String(t).split(" "))); }

function text() { lookup(arrayfromargs(arguments).join(" ")); }
function anything() { lookup(arrayfromargs(messagename, arguments).join(" ")); }

function lookup(q) {
    q = String(q).replace(/^\\s+|\\s+$/g, "");
    if (q.length < 2) { status("Escribí un artista o un tema."); return; }
    var low = q.toLowerCase();
    for (var k in ARTISTS) {
        for (var i = 0; i < ARTISTS[k].length; i++) {
            if (low.indexOf(ARTISTS[k][i]) >= 0) { pick(parseInt(k), "preset propio del artista"); return; }
        }
    }
    var artist = q.split(" - ")[0];
    status("Buscando " + artist + "…");
    var req = new XMLHttpRequest();
    req.open("GET", "https://musicbrainz.org/ws/2/artist/?fmt=json&limit=3&query=" + encodeURIComponent(artist));
    req.setRequestHeader("User-Agent", UA);
    req.setRequestHeader("Accept", "application/json");
    req.onreadystatechange = function () {
        if (this.readyState != 4) return;
        if (this.status != 200) { status("No pude conectarme. Revisá internet y probá de nuevo."); return; }
        try { decide(JSON.parse(this.responseText)); }
        catch (e) { status("No entendí la respuesta. Probá con otro nombre."); }
    };
    req.send();
}

function decide(data) {
    var arts = data.artists || [];
    var a = null;
    for (var i = 0; i < arts.length; i++) {
        if ((arts[i].score || 0) >= 70 && arts[i].tags && arts[i].tags.length) { a = arts[i]; break; }
    }
    if (!a) { status("No encontré géneros para ese nombre. Elegí el estilo a mano."); return; }
    var scores = {}, best = -1, bestScore = 0;
    for (var t = 0; t < a.tags.length; t++) {
        var tag = String(a.tags[t].name).toLowerCase(), c = Math.max(1, a.tags[t].count || 1);
        for (var s in KEYWORDS) {
            for (var w = 0; w < KEYWORDS[s].length; w++) {
                var kw = KEYWORDS[s][w];
                if (tag == kw) scores[s] = (scores[s] || 0) + c * (2 + kw.split(" ").length);
                else if (tag.indexOf(kw) >= 0) scores[s] = (scores[s] || 0) + c * 0.5;
            }
        }
    }
    for (var s2 in scores) if (scores[s2] > bestScore) { bestScore = scores[s2]; best = parseInt(s2); }
    var tags = [];
    for (var j = 0; j < Math.min(3, a.tags.length); j++) tags.push(a.tags[j].name);
    if (best < 0) { status(a.name + ": " + tags.join(" / ") + ". Sin estilo parecido; elegilo a mano."); return; }
    pick(best, a.name + " · " + tags.join(" / "));
}

function pick(i, why) {
    outlet(0, i);
    status("Sugerido: " + NAMES[i] + " (" + why + "). Tocá Aplicar estilo.");
}
""" % (json.dumps(KEYWORDS), json.dumps(ARTISTS), json.dumps(style_names, ensure_ascii=False), json.dumps(UA))


def cpp_header():
    def arr(d):
        out = []
        for k, ws in d.items():
            out.append("    { %d, { %s } }," % (k, ", ".join('"%s"' % w for w in ws)))
        return "\n".join(out)
    return """#pragma once
// Generado por m4l/lookup.py — misma tabla que pm_lookup.js
#include <vector>
#include <utility>
namespace pau {
inline const std::vector<std::pair<int, std::vector<const char*>>>& styleKeywords() {
  static const std::vector<std::pair<int, std::vector<const char*>>> k = {
%s
  }; return k; }
inline const std::vector<std::pair<int, std::vector<const char*>>>& artistPresets() {
  static const std::vector<std::pair<int, std::vector<const char*>>> k = {
%s
  }; return k; }
inline const char* lookupUserAgent() { return "%s"; }
}
""" % (arr(KEYWORDS), arr(ARTISTS), UA)
