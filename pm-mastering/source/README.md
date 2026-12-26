# PM Mastering — código fuente

- `Source/` — plugins VST3/AU en C++ (JUCE 8): **PM Mastering** (master) y **PM Mastering Track** (pista).
- `m4l/` — generadores de los devices de Max for Live (`python3 ui.py` crea los `.amxd`).
- `test/` — prueba offline del procesamiento (`cmake -B build -DPAU_TESTS=ON`).

## Compilar en Mac
Necesitás Xcode Command Line Tools y CMake (`brew install cmake`).

```
cmake -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64"
cmake --build build --config Release -j8
```
Los plugins quedan en `build/*_artefacts/Release/VST3` y `.../AU`.

La compilación automática para Mac y Windows está en `.github/workflows/pm-mastering.yml` (en la raíz del repo).
