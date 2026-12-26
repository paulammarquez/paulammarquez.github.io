#pragma once
// Generado por m4l/lookup.py — misma tabla que pm_lookup.js
#include <vector>
#include <utility>
namespace pau {
inline const std::vector<std::pair<int, std::vector<const char*>>>& styleKeywords() {
  static const std::vector<std::pair<int, std::vector<const char*>>> k = {
    { 1, { "dream pop", "shoegaze", "dreamgaze", "ethereal", "ethereal wave", "4ad", "nu gaze" } },
    { 2, { "pop", "synthpop", "synth-pop", "electropop", "dance-pop", "teen pop", "k-pop", "art pop", "pop rock" } },
    { 3, { "indie", "indie rock", "alternative", "alternative rock", "rock", "post-punk", "garage rock", "emo", "pop punk", "grunge", "britpop", "new wave", "punk" } },
    { 4, { "hip hop", "hip-hop", "rap", "trap", "drill", "boom bap", "conscious hip hop" } },
    { 5, { "electronic", "house", "edm", "dance", "disco", "uk garage", "electronica", "synthwave", "drum and bass", "dubstep", "deep house", "french house" } },
    { 6, { "techno", "minimal techno", "industrial techno", "acid techno" } },
    { 7, { "r&b", "rnb", "contemporary r&b", "soul", "neo soul", "neo-soul", "funk", "gospel" } },
    { 8, { "ambient", "experimental", "drone", "modern classical", "post-rock", "noise", "minimalism" } },
    { 9, { "folk", "singer-songwriter", "acoustic", "country", "americana", "indie folk", "bossa nova", "mpb" } },
    { 10, { "rock argentino", "rock nacional", "rock en español", "argentine rock", "latin rock", "rock latino" } },
    { 11, { "metal", "metalcore", "hardcore", "nu metal", "sludge", "doom metal", "heavy metal", "alternative metal" } },
    { 12, { "reggaeton", "reggaetón", "urbano latino", "latin trap", "dembow", "cumbia", "latin urban", "latin pop" } },
    { 13, { "jazz", "bebop", "jazz fusion", "fusion", "big band", "swing", "cool jazz", "spiritual jazz" } },
    { 14, { "lo-fi", "lofi", "lo-fi hip hop", "chillhop", "bedroom pop", "jazz rap" } },
    { 17, { "psychedelic folk", "freak folk", "psych folk" } },
    { 19, { "trip hop", "trip-hop", "bristol sound" } },
  }; return k; }
inline const std::vector<std::pair<int, std::vector<const char*>>>& artistPresets() {
  static const std::vector<std::pair<int, std::vector<const char*>>> k = {
    { 15, { "hayley williams", "paramore" } },
    { 16, { "phoebe bridgers", "boygenius", "better oblivion community center" } },
    { 17, { "jessica pratt" } },
    { 18, { "cocteau twins", "elizabeth fraser", "robin guthrie" } },
    { 19, { "portishead", "beth gibbons" } },
  }; return k; }
inline const char* lookupUserAgent() { return "PMMastering/2.0 ( https://paulammarquez.github.io/pm-mastering/ )"; }
}
