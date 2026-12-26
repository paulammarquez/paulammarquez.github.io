// Pau Mix Master — mastering, medición y referencia (port del device de Max for Live)
#include "Common.h"
#include "Presets.h"
#include "Lookup.h"
#include <map>

using namespace pau;
using APVTS = juce::AudioProcessorValueTreeState;

static APVTS::ParameterLayout masterLayout()
{
    APVTS::ParameterLayout L;
    auto f = [&] (const char* id, const char* name, float mn, float mx, float def, const char* unit = "", float skew = 1.0f)
    {
        juce::NormalisableRange<float> r (mn, mx, 0.0f, skew);
        L.add (std::make_unique<juce::AudioParameterFloat> (juce::ParameterID { id, 1 }, name, r, def,
                                                            juce::AudioParameterFloatAttributes().withLabel (unit)));
    };
    auto b = [&] (const char* id, const char* name, bool def = false)
    { L.add (std::make_unique<juce::AudioParameterBool> (juce::ParameterID { id, 1 }, name, def)); };
    f ("ingain", "Entrada", -24, 24, 0, "dB");
    f ("hpf", "Limpieza subgraves", 10, 60, 10, "Hz", 0.6f);
    f ("eqlo", "Graves 90Hz", -12, 12, 0, "dB");
    f ("eqlomid", "Cuerpo 300Hz", -12, 12, 0, "dB");
    f ("eqpres", "Presencia 3k", -12, 12, 0, "dB");
    f ("eqair", "Aire 10k", -12, 12, 0, "dB");
    f ("vint", "Vintage", 0, 1, 0);
    f ("cthr", "Comp umbral", -40, 0, -18, "dB");
    f ("cratio", "Comp ratio", 1, 10, 2, ":1", 0.5f);
    f ("catt", "Comp ataque", 0.1f, 100, 30, "ms", 0.5f);
    f ("crel", "Comp release", 10, 1000, 200, "ms", 0.5f);
    f ("cmix", "Comp mezcla", 0, 1, 1);
    f ("cmake", "Comp makeup", 0, 12, 0, "dB");
    f ("satdrive", "Saturacion drive", 1, 8, 1, "", 0.5f);
    f ("satmix", "Calidez", 0, 1, 0);
    f ("width", "Ancho", 0, 2, 1);
    b ("monob", "Bajos mono", true);
    f ("monof", "Mono hasta", 40, 300, 120, "Hz", 0.6f);
    f ("target", "Objetivo LUFS", -20, -6, -14, "LUFS");
    f ("limdrive", "Empuje", 0, 24, 0, "dB");
    f ("lceil", "Techo", -6, 0, -1, "dBTP");
    b ("refon", "Analizar referencia");
    b ("ab", "Escuchar referencia");
    return L;
}

static const double kBands[6] = { 50, 120, 350, 1000, 3000, 10000 };

class MasterProcessor : public juce::AudioProcessor
{
public:
    APVTS st { *this, nullptr, "PauMixMaster", masterLayout() };
    std::atomic<float> mST { -70 }, mInt { -70 }, mTP { -70 }, mCorr { 1 }, mGr { 0 }, mLim { 0 }, mL { -70 }, mR { -70 };
    std::atomic<float> mDiff[6] {};
    std::atomic<bool> refLoaded { false };
    std::atomic<bool> resetRequest { false };
    juce::String refName, refPath;
    int styleIndex = 0;

    MasterProcessor()
        : AudioProcessor (BusesProperties().withInput ("In", juce::AudioChannelSet::stereo(), true)
                                           .withOutput ("Out", juce::AudioChannelSet::stereo(), true))
    { fm.registerBasicFormats(); }

    const juce::String getName() const override { return "PM Mastering"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 0.0; }
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram (int) override {}
    const juce::String getProgramName (int) override { return {}; }
    void changeProgramName (int, const juce::String&) override {}
    bool hasEditor() const override { return true; }
    juce::AudioProcessorEditor* createEditor() override;
    bool isBusesLayoutSupported (const BusesLayout& l) const override
    {
        return l.getMainOutputChannelSet() == juce::AudioChannelSet::stereo()
            && l.getMainInputChannelSet() == juce::AudioChannelSet::stereo();
    }

    void prepareToPlay (double s, int) override
    {
        sr = s;
        la = juce::jmax (1, (int) std::floor (0.003 * sr));
        setLatencySamples (la);
        dlL.setSize (la + 8); dlR.setSize (la + 8);
        nst = (int) std::floor (3 * sr); nmo = (int) std::floor (0.4 * sr);
        dst.setSize (nst + 4); dmo.setSize (nmo + 4); drs.setSize (nst + 4);
        sst = smo = srs = 0; tick = 0;
        if (refPath.isNotEmpty() && ! refLoaded) loadReference (juce::File (refPath));
        else if (refLoaded) loadReference (juce::File (refPath)); // re-resample to new rate
    }
    void releaseResources() override {}

    bool loadReference (const juce::File& file)
    {
        std::unique_ptr<juce::AudioFormatReader> rd (fm.createReaderFor (file));
        if (rd == nullptr) return false;
        const int len = (int) juce::jmin<juce::int64> (rd->lengthInSamples, (juce::int64) (rd->sampleRate * 600));
        juce::AudioBuffer<float> raw (2, len);
        rd->read (&raw, 0, len, 0, true, true);
        const double ratio = rd->sampleRate / sr;
        const int outLen = (int) (len / ratio);
        auto nb = std::make_unique<juce::AudioBuffer<float>> (2, juce::jmax (outLen, 2));
        for (int ch = 0; ch < 2; ++ch)
        {
            juce::LagrangeInterpolator li;
            li.process (ratio, raw.getReadPointer (ch), nb->getWritePointer (ch), outLen);
        }
        {
            const juce::SpinLock::ScopedLockType sl (refLock);
            ref = std::move (nb);
            ridx = 0;
        }
        refName = file.getFileName(); refPath = file.getFullPathName();
        refLoaded = true;
        return true;
    }

    void getStateInformation (juce::MemoryBlock& d) override
    {
        auto s = st.copyState();
        s.setProperty ("style", styleIndex, nullptr);
        s.setProperty ("refPath", refPath, nullptr);
        copyXmlToBinary (*s.createXml(), d);
    }
    void setStateInformation (const void* d, int n) override
    {
        if (auto x = getXmlFromBinary (d, n))
        {
            auto t = juce::ValueTree::fromXml (*x);
            styleIndex = t.getProperty ("style", 0);
            refPath = t.getProperty ("refPath", "").toString();
            st.replaceState (t);
            if (refPath.isNotEmpty() && juce::File (refPath).existsAsFile()) loadReference (juce::File (refPath));
        }
    }

    void processBlock (juce::AudioBuffer<float>& buf, juce::MidiBuffer&) override
    {
        juce::ScopedNoDenormals nd;
        const int N = buf.getNumSamples();
        auto* L = buf.getWritePointer (0);
        auto* R = buf.getWritePointer (1);
        auto P = [&] (const char* id) { return (double) st.getRawParameterValue (id)->load(); };
        const double ig = dbToA (P ("ingain")), hpf = P ("hpf"), eqlo = P ("eqlo"), eqlomid = P ("eqlomid"),
                     eqpres = P ("eqpres"), eqair = P ("eqair"), vint = P ("vint"), cthr = P ("cthr"),
                     cratio = P ("cratio"), cmix = P ("cmix"), cmake = P ("cmake"), sk = P ("satdrive"),
                     satmix = P ("satmix"), width = P ("width"), monob = P ("monob") > 0.5 ? 1 : 0,
                     monof = P ("monof"), ca = dbToA (P ("lceil") - 0.6), dg = dbToA (P ("limdrive"));
        const bool refon = P ("refon") > 0.5, ab = P ("ab") > 0.5;
        const double attc = coef (sr, P ("catt") * 0.001), relc = coef (sr, P ("crel") * 0.001);
        const double vam = std::min (1.0, vint * 4), hs = dbToA (-66) * vint;
        const double lrc = coef (sr, 0.08), lac = 1 - std::exp (-1.0 / (la * 0.2));
        const double cc = coef (sr, 0.3), bc = coef (sr, 2.0);
        if (resetRequest.exchange (false)) { isum = 0; icnt = 0; integ = -70; tpmax = 0; }

        const juce::SpinLock::ScopedTryLockType tl (refLock);
        const juce::AudioBuffer<float>* rb = (tl.isLocked() && ref != nullptr && refon) ? ref.get() : nullptr;
        double grLast = 0;

        for (int i = 0; i < N; ++i)
        {
            if (tick == 0)
            {
                auto set2 = [] (Biquad& a, Biquad& b, Co c) { a.c = c; b.c = c; };
                set2 (hpL, hpR, highPassCo (sr, hpf, 0.707));
                set2 (loL, loR, lowShelfCo (sr, 90, eqlo));
                set2 (lmL, lmR, peakCo (sr, 300, eqlomid, 0.8));
                set2 (prL, prR, peakCo (sr, 3000, eqpres, 0.8));
                set2 (aiL, aiR, highShelfCo (sr, 10000, eqair));
                set2 (vlL, vlR, lowPassCo (sr, 20000 * std::pow (0.25, vint), 0.707));
                mb.c = highPassCo (sr, monof, 0.707);
                const Co k1 = highShelfCo (sr, 1681.97, 4.0), k2 = highPassCo (sr, 38.13, 0.5);
                for (auto* q : { &k1a, &k1b, &k1c, &k1d }) q->c = k1;
                for (auto* q : { &k2a, &k2b, &k2c, &k2d }) q->c = k2;
                for (int b = 0; b < 6; ++b) bm[b].c = br[b].c = bandPassCo (sr, kBands[b], 1.0);
            }
            tick = (tick + 1) % 32;

            double xl = safeIn (L[i]) * ig, xr = safeIn (R[i]) * ig;
            xl = aiL.process (prL.process (lmL.process (loL.process (hpL.process (xl)))));
            xr = aiR.process (prR.process (lmR.process (loR.process (hpR.process (xr)))));

            // glue compressor
            const double lvl = std::max (std::abs (xl), std::abs (xr));
            cenv += (lvl > cenv ? attc : relc) * (lvl - cenv);
            const double over = aToDb (std::max (cenv, 1e-6)) - cthr;
            double grdb = 0;
            if (over > 3) grdb = over * (1 - 1 / cratio);
            else if (over > -3) { const double kt = over + 3; grdb = (1 - 1 / cratio) * kt * kt / 12; }
            const double cg = dbToA (cmake - grdb);
            xl = mixd (xl, xl * cg, cmix); xr = mixd (xr, xr * cg, cmix); grLast = grdb * cmix;

            xl = mixd (xl, std::tanh (xl * sk) / sk, satmix);
            xr = mixd (xr, std::tanh (xr * sk) / sk, satmix);

            {   // vintage: agudos de cinta + hiss sutil
                const double nl = (rnd.nextDouble() * 2 - 1) * hs, nr = (rnd.nextDouble() * 2 - 1) * hs;
                const double fl = vlL.process (xl + nl), fr = vlR.process (xr + nr);
                xl = mixd (xl, fl, vam); xr = mixd (xr, fr, vam);
            }

            const double mid = (xl + xr) * 0.5;
            double side = (xl - xr) * 0.5 * width;
            side = mixd (side, mb.process (side), monob);
            xl = mid + side; xr = mid - side;

            // limiter
            const double yl = xl * dg, yr = xr * dg;
            const double pk = std::max (std::max (std::abs (yl), std::abs (yr)), std::max (tp (yl, lim3L), tp (yr, lim3R)));
            const double gt = std::min (1.0, ca / std::max (pk, 1e-9));
            lenv = gt < lenv ? gt : lenv + lrc * (gt - lenv);
            lsm = lenv < lsm ? lsm + lac * (lenv - lsm) : lenv;
            dlL.write (yl); dlR.write (yr);
            const double ol = juce::jlimit (-ca, ca, dlL.read (la + 1) * lsm);
            const double outr = juce::jlimit (-ca, ca, dlR.read (la + 1) * lsm);

            // reference
            double refL = 0, refR = 0, act = 0;
            if (rb != nullptr && rb->getNumSamples() > 1)
            {
                act = 1;
                if (++ridx >= rb->getNumSamples()) ridx = 0;
                refL = rb->getSample (0, ridx); refR = rb->getSample (1, ridx);
            }

            // loudness
            const double kl = k2a.process (k1a.process (ol)), kr = k2b.process (k1b.process (outr));
            const double rkl = k2c.process (k1c.process (refL)), rkr = k2d.process (k1d.process (refR));
            const double en = kl * kl + kr * kr, ren = rkl * rkl + rkr * rkr;
            sst = std::max (0.0, sst + en - dst.read (nst)); dst.write (en);
            smo = std::max (0.0, smo + en - dmo.read (nmo)); dmo.write (en);
            srs = std::max (0.0, srs + ren - drs.read (nst)); drs.write (ren);
            stL = std::max (-70.0, -0.691 + 10 * std::log10 (std::max (sst / nst, 1e-10)));
            const double moL = std::max (-70.0, -0.691 + 10 * std::log10 (std::max (smo / nmo, 1e-10)));
            refST = std::max (-70.0, -0.691 + 10 * std::log10 (std::max (srs / nst, 1e-10)));
            if (++bctr >= (int) std::floor (0.1 * sr))
            {
                bctr = 0;
                if (moL > -70 && moL > integ - 10) { isum += smo / nmo; icnt += 1; integ = -0.691 + 10 * std::log10 (isum / icnt); }
            }

            // true peak (4x hermite)
            tpmax = std::max (tpmax, std::max (tp (ol, tl3), tp (outr, tr3)));

            mll += cc * (ol * ol - mll); mrr += cc * (outr * outr - mrr); mlr += cc * (ol * outr - mlr);

            const double mm = (ol + outr) * 0.5, rm = (refL + refR) * 0.5;
            tm += bc * (mm * mm - tm); trr += bc * (rm * rm - trr);
            for (int b = 0; b < 6; ++b)
            {
                const double a = bm[b].process (mm), c = br[b].process (rm);
                em[b] += bc * (a * a - em[b]); er[b] += bc * (c * c - er[b]);
            }

            double mdb = 0;
            if (act > 0.5 && refST > -60 && stL > -60) mdb = juce::jlimit (-24.0, 24.0, stL - refST);
            absm += 0.002 * ((ab ? 1.0 : 0.0) * act - absm);
            const double mg = dbToA (mdb);
            L[i] = (float) safeIn (mixd (ol, refL * mg, absm));
            R[i] = (float) safeIn (mixd (outr, refR * mg, absm));
            pkL = std::max (pkL * 0.9995, std::abs ((double) L[i])); pkR = std::max (pkR * 0.9995, std::abs ((double) R[i]));
            actLast = act;
        }
        mST = (float) stL; mInt = (float) integ; mTP = (float) std::max (-70.0, aToDb (tpmax));
        mCorr = (float) (mll * mrr > 1e-12 ? mlr / std::sqrt (mll * mrr) : 1.0);
        mGr = (float) grLast; mLim = (float) aToDb (lsm);
        mL = (float) aToDb (pkL); mR = (float) aToDb (pkR);
        const double tmm = std::max (tm, 1e-12), trm = std::max (trr, 1e-12);
        for (int b = 0; b < 6; ++b)
            mDiff[b] = (float) (actLast * (10 * std::log10 (std::max (em[b], 1e-12) / tmm) - 10 * std::log10 (std::max (er[b], 1e-12) / trm)));
    }

private:
    struct TP3 { double z1 = 0, z2 = 0, z3 = 0; };
    static double tp (double x, TP3& s)
    {
        const double y0 = s.z3, y1 = s.z2, y2 = s.z1, y3 = x;
        const double c0 = y1, c1 = 0.5 * (y2 - y0), c2 = y0 - 2.5 * y1 + 2 * y2 - 0.5 * y3, c3 = 0.5 * (y3 - y0) + 1.5 * (y1 - y2);
        double m = std::abs (y1);
        for (double t : { 0.25, 0.5, 0.75 }) m = std::max (m, std::abs (((c3 * t + c2) * t + c1) * t + c0));
        s.z3 = s.z2; s.z2 = s.z1; s.z1 = x;
        return m;
    }

    double sr = 48000;
    int la = 144, nst = 144000, nmo = 19200, tick = 0, bctr = 0, ridx = 0;
    Biquad hpL, hpR, loL, loR, lmL, lmR, prL, prR, aiL, aiR, vlL, vlR, mb;
    Biquad k1a, k1b, k1c, k1d, k2a, k2b, k2c, k2d, bm[6], br[6];
    Ring dlL, dlR, dst, dmo, drs;
    TP3 tl3, tr3, lim3L, lim3R;
    juce::Random rnd;
    double cenv = 0, lenv = 1, lsm = 1, sst = 0, smo = 0, srs = 0, stL = -70, refST = -70;
    double isum = 0, icnt = 0, integ = -70, tpmax = 0, mll = 0, mrr = 0, mlr = 0, absm = 0;
    double tm = 0, trr = 0, em[6] {}, er[6] {}, pkL = 0, pkR = 0, actLast = 0;
    juce::AudioFormatManager fm;
    juce::SpinLock refLock;
    std::unique_ptr<juce::AudioBuffer<float>> ref;
};

// ============================================================ Búsqueda de estilo (MusicBrainz)
struct LookupResult { int style = -1; juce::String message; };

static LookupResult decideStyle (const juce::var& data)
{
    LookupResult r;
    auto* arts = data.getProperty ("artists", juce::var()).getArray();
    const juce::var* a = nullptr;
    if (arts != nullptr)
        for (auto& x : *arts)
            if ((int) x.getProperty ("score", 0) >= 70 && x.getProperty ("tags", juce::var()).size() > 0) { a = &x; break; }
    if (a == nullptr) { r.message = juce::String::fromUTF8 ("No encontré géneros para ese nombre. Elegí el estilo a mano."); return r; }
    std::map<int, double> sc;
    auto* tags = a->getProperty ("tags", juce::var()).getArray();
    juce::StringArray top;
    for (auto& t : *tags)
    {
        const auto tag = t.getProperty ("name", "").toString().toLowerCase();
        const double c = juce::jmax (1, (int) t.getProperty ("count", 1));
        if (top.size() < 3) top.add (t.getProperty ("name", "").toString());
        for (auto& kv : styleKeywords())
            for (auto* kw : kv.second)
            {
                const juce::String k = juce::String::fromUTF8 (kw);
                if (tag == k) sc[kv.first] += c * (2 + juce::StringArray::fromTokens (k, " ", "").size());
                else if (tag.contains (k)) sc[kv.first] += c * 0.5;
            }
    }
    double best = 0;
    for (auto& kv : sc) if (kv.second > best) { best = kv.second; r.style = kv.first; }
    const auto name = a->getProperty ("name", "").toString();
    if (r.style < 0) r.message = name + ": " + top.joinIntoString (" / ") + juce::String::fromUTF8 (". Sin estilo parecido; elegilo a mano.");
    else r.message = juce::String::fromUTF8 ("Sugerido: ") + juce::String::fromUTF8 (masterStyles()[(size_t) r.style].name)
                     + " (" + name + juce::String::fromUTF8 (" · ") + top.joinIntoString (" / ") + juce::String::fromUTF8 ("). Tocá Aplicar estilo.");
    return r;
}

static LookupResult lookupStyle (const juce::String& query)
{
    const auto q = query.trim(), low = q.toLowerCase();
    for (auto& kv : artistPresets())
        for (auto* n : kv.second)
            if (low.contains (n))
                return { kv.first, juce::String::fromUTF8 ("Sugerido: ") + juce::String::fromUTF8 (masterStyles()[(size_t) kv.first].name)
                                       + juce::String::fromUTF8 (" (preset propio del artista). Tocá Aplicar estilo.") };
    const auto artist = q.upToFirstOccurrenceOf (" - ", false, false);
    juce::URL url ("https://musicbrainz.org/ws/2/artist/");
    url = url.withParameter ("fmt", "json").withParameter ("limit", "3").withParameter ("query", artist);
    auto stream = url.createInputStream (juce::URL::InputStreamOptions (juce::URL::ParameterHandling::inAddress)
                                             .withExtraHeaders (juce::String ("User-Agent: ") + lookupUserAgent() + "\r\nAccept: application/json")
                                             .withConnectionTimeoutMs (8000));
    if (stream == nullptr) return { -1, juce::String::fromUTF8 ("No pude conectarme. Revisá internet y probá de nuevo.") };
    return decideStyle (juce::JSON::parse (stream->readEntireStreamAsString()));
}

// ============================================================ Editor
class MasterEditor : public juce::AudioProcessorEditor, juce::Timer
{
public:
    explicit MasterEditor (MasterProcessor& p) : AudioProcessorEditor (p), proc (p)
    {
        setLookAndFeel (&lnf);
        auto& st = p.st;
        auto K = [&] (const char* id, const char* name, const char* tip)
        {
            knobs.push_back (std::make_unique<Knob> (st, id, name, tip));
            addAndMakeVisible (*knobs.back());
            return knobs.back().get();
        };
        tono = { K ("hpf", "Sub", "Saca rumble por debajo de este valor."),
                 K ("eqlo", "Graves", "Cuerpo y peso (90 Hz)."),
                 K ("eqlomid", "Cuerpo", "Bajalo si la mezcla suena turbia (300 Hz)."),
                 K ("eqpres", "Presencia", "Claridad (3 kHz)."),
                 K ("eqair", "Aire", "Brillo (10 kHz)."),
                 K ("vint", "Vintage", "Agudos de cinta y un hiss sutil."),
                 K ("ingain", "Entrada", "Ganancia antes de todo el procesamiento.") };
        compK = { K ("cthr", "Umbral", "Desde qué nivel comprime."),
                  K ("cratio", "Ratio", "Cuánto comprime. 1.5–3 para pegar la mezcla."),
                  K ("cmix", "Mezcla", "Compresión paralela."),
                  K ("catt", "Ataque", "Más lento = deja pasar los golpes."),
                  K ("crel", "Release", "Cuánto tarda en soltar."),
                  K ("cmake", "Makeup", "Recupera volumen.") };
        colorK = { K ("satdrive", "Drive", "Intensidad de la saturación."),
                   K ("satmix", "Calidez", "Cuánta saturación se suma."),
                   K ("width", "Ancho", "Ancho estéreo."),
                   K ("monof", "Mono Hz", "Debajo de esta frecuencia todo va en mono.") };
        loudK = { K ("target", "Objetivo", "Loudness integrado al que querés llegar. Spotify normaliza a -14 LUFS."),
                  K ("limdrive", "Empuje", "Cuánto se empuja contra el limitador."),
                  K ("lceil", "Techo", "Máximo de salida: -1 dBTP, o -2 si el tema supera -14 LUFS.") };

        for (auto& s : masterStyles()) style.addItem (juce::String::fromUTF8 (s.name), style.getNumItems() + 1);
        style.setSelectedItemIndex (p.styleIndex, juce::dontSendNotification);
        style.onChange = [this] { proc.styleIndex = style.getSelectedItemIndex(); updateTip(); };
        addAndMakeVisible (style);
        search.setTextToShowWhenEmpty (juce::String::fromUTF8 ("Buscá un artista o tema y apretá Enter"), col::txt2);
        search.setColour (juce::TextEditor::backgroundColourId, col::dark);
        search.setColour (juce::TextEditor::outlineColourId, col::accentD);
        search.setColour (juce::TextEditor::textColourId, col::txt);
        search.setFont (juce::FontOptions (13.0f));
        search.setTooltip (juce::String::fromUTF8 ("Busca los géneros del artista en MusicBrainz y te sugiere el estilo más parecido."));
        search.onReturnKey = [this]
        {
            const auto q = search.getText();
            if (q.trim().length() < 2) return;
            tip.setText (juce::String::fromUTF8 ("Buscando\xe2\x80\xa6"), juce::dontSendNotification);
            juce::Component::SafePointer<MasterEditor> safe (this);
            juce::Thread::launch ([safe, q]
            {
                auto r = lookupStyle (q);
                juce::MessageManager::callAsync ([safe, r]
                {
                    if (safe == nullptr) return;
                    if (r.style >= 0) safe->style.setSelectedItemIndex (r.style, juce::sendNotificationSync);
                    safe->tip.setText (r.message, juce::dontSendNotification);
                });
            });
        };
        addAndMakeVisible (search);
        tip.setFont (juce::FontOptions (12.5f));
        tip.setJustificationType (juce::Justification::topLeft);
        addAndMakeVisible (tip);
        updateTip();
        apply.setButtonText ("Aplicar estilo");
        apply.setColour (juce::TextButton::buttonColourId, col::accentD);
        apply.onClick = [this]
        {
            for (auto& kv : masterStyles()[(size_t) style.getSelectedItemIndex()].values)
            {
                if (juce::String (kv.first) == "monob") setParam (proc.st, "monob", kv.second > 0.5f ? 1.0f : 0.0f);
                else setParam (proc.st, kv.first, kv.second);
            }
        };
        addAndMakeVisible (apply);

        adjust.setButtonText ("Llevar al objetivo");
        adjust.setColour (juce::TextButton::buttonColourId, col::accentD);
        adjust.setTooltip ("Reproducí la parte más fuerte del tema y tocá: ajusta Empuje para llegar al objetivo.");
        adjust.onClick = [this]
        {
            const float I = proc.mInt.load();
            if (I > -60.0f)
                setParam (proc.st, "limdrive", juce::jlimit (0.0f, 24.0f, getParam (proc.st, "limdrive") + getParam (proc.st, "target") - I));
        };
        addAndMakeVisible (adjust);
        resetB.setButtonText ("Reset");
        resetB.onClick = [this] { proc.resetRequest = true; };
        addAndMakeVisible (resetB);

        auto toggle = [&] (juce::TextButton& b, const char* id, const char* text, const char* tipText)
        {
            b.setButtonText (juce::CharPointer_UTF8 (text)); b.setClickingTogglesState (true); b.setTooltip (tipText);
            addAndMakeVisible (b);
            toggles.push_back (std::make_unique<APVTS::ButtonAttachment> (st, id, b));
        };
        toggle (monoB, "monob", "Bajos en mono", "Graves en mono: más pegada y compatibilidad.");
        toggle (refOn, "refon", "Analizar", "Compara tu mezcla con la referencia por bandas.");
        toggle (abB, "ab", "Escuchar referencia", "Alterna entre tu mezcla y la referencia igualada en volumen.");
        loadRef.setButtonText (p.refLoaded ? p.refName : juce::String (juce::CharPointer_UTF8 ("Cargar referencia\xe2\x80\xa6")));
        loadRef.onClick = [this]
        {
            chooser = std::make_unique<juce::FileChooser> ("Elegí un tema de referencia", juce::File(), "*.wav;*.aif;*.aiff;*.flac;*.mp3");
            chooser->launchAsync (juce::FileBrowserComponent::openMode | juce::FileBrowserComponent::canSelectFiles,
                                  [this] (const juce::FileChooser& fc)
                                  {
                                      auto f = fc.getResult();
                                      if (f.existsAsFile() && proc.loadReference (f)) loadRef.setButtonText (f.getFileName());
                                  });
        };
        addAndMakeVisible (loadRef);

        hInt.name = "LUFS integrado"; hInt.big = true; hInt.fontSize = 30; hInt.unit = "";
        hTP.name = juce::CharPointer_UTF8 ("True peak m\xc3\xa1x"); hTP.big = true; hTP.fontSize = 30; hTP.unit = "";
        rST.name = "Short-term"; rST.unit = "LUFS"; rPLR.name = juce::CharPointer_UTF8 ("PLR (din\xc3\xa1mica)"); rPLR.unit = "dB";
        rCorr.name = juce::CharPointer_UTF8 ("Correlaci\xc3\xb3n"); rSpot.name = "Spotify ajusta"; rSpot.unit = "dB"; rSpot.c = col::accent;
        rGr.name = juce::CharPointer_UTF8 ("Reducci\xc3\xb3n comp"); rGr.unit = "dB"; rGr.c = col::accent;
        rLim.name = juce::CharPointer_UTF8 ("Reducci\xc3\xb3n limitador"); rLim.unit = "dB"; rLim.c = col::accent;
        for (auto* r : { &hInt, &hTP, &rST, &rPLR, &rCorr, &rSpot, &rGr, &rLim }) addAndMakeVisible (*r);
        const char* bn[6] = { "Sub", "Graves", "Cuerpo", "Medios", "Presencia", "Aire" };
        for (int b = 0; b < 6; ++b) { band[b].name = bn[b]; band[b].unit = "dB"; band[b].c = col::accent; addAndMakeVisible (band[b]); }
        cTP.okText = "True peak OK"; cTP.warnText = "True peak sobre el techo";
        cPh.okText = "Fase OK"; cPh.warnText = juce::CharPointer_UTF8 ("Fase: baj\xc3\xa1 el ancho");
        cDyn.okText = juce::CharPointer_UTF8 ("Din\xc3\xa1mica OK"); cDyn.warnText = juce::CharPointer_UTF8 ("Poca din\xc3\xa1mica (PLR < 6)");
        for (auto* c : { &cTP, &cPh, &cDyn }) addAndMakeVisible (*c);
        addAndMakeVisible (meter);
        userPresets = std::make_unique<UserPresets> (p.st, "Master");
        addAndMakeVisible (*userPresets);
        setSize (1000, 500);
        startTimerHz (15);
    }
    ~MasterEditor() override { setLookAndFeel (nullptr); }

    void updateTip()
    {
        tip.setText (juce::String::fromUTF8 (masterStyles()[(size_t) juce::jmax (0, style.getSelectedItemIndex())].tip),
                     juce::dontSendNotification);
    }

    void paint (juce::Graphics& g) override
    {
        g.fillAll (col::bg);
        g.setColour (col::txt); g.setFont (juce::FontOptions (16.0f, juce::Font::bold));
        g.drawText ("PM MASTERING", 16, 8, 160, 24, juce::Justification::centredLeft);
        g.setColour (col::txt2); g.setFont (juce::FontOptions (13.0f));
        g.drawText ("Master", 150, 8, 100, 24, juce::Justification::centredLeft);
        drawCard (g, cEst, juce::CharPointer_UTF8 ("1 \xc2\xb7 ESTILO"));
        drawCard (g, cMed, juce::CharPointer_UTF8 ("MEDICI\xc3\x93N"));
        drawCard (g, cRef, juce::CharPointer_UTF8 ("6 \xc2\xb7 REFERENCIA"));
        drawCard (g, cTono, juce::CharPointer_UTF8 ("2 \xc2\xb7 TONO"));
        drawCard (g, cComp, juce::CharPointer_UTF8 ("3 \xc2\xb7 COMPRESOR"));
        drawCard (g, cCol, juce::CharPointer_UTF8 ("4 \xc2\xb7 COLOR Y EST\xc3\x89REO"));
        drawCard (g, cLoud, juce::CharPointer_UTF8 ("5 \xc2\xb7 LOUDNESS"));
        g.setColour (col::txt2); g.setFont (juce::FontOptions (11.0f));
        g.drawFittedText ("dB vs. referencia: + = tu mezcla tiene m\xc3\xa1s en esa banda", cRef.reduced (12).removeFromBottom (16),
                          juce::Justification::centredLeft, 1);
    }

    void resized() override
    {
        const int top = 40, gap = 12, h1 = 210, W = 1000;
        const int y2 = top + h1 + gap, h2 = 500 - y2 - 12;
        cEst = { 12, top, 290, h1 };
        cRef = { W - 12 - 260, top, 260, h1 };
        cMed = { cEst.getRight() + gap, top, cRef.getX() - gap - (cEst.getRight() + gap), h1 };
        cTono = { 12, y2, 290, h2 };
        cComp = { cTono.getRight() + gap, y2, 220, h2 };
        cCol = { cComp.getRight() + gap, y2, 210, h2 };
        cLoud = { cCol.getRight() + gap, y2, W - 12 - (cCol.getRight() + gap), h2 };

        userPresets->setBounds (1000 - 12 - 380, 8, 380, 26);
        auto in = [] (juce::Rectangle<int> r) { return r.reduced (12).withTrimmedTop (20); };
        auto r = in (cEst);
        search.setBounds (r.removeFromTop (26)); r.removeFromTop (6);
        style.setBounds (r.removeFromTop (26)); r.removeFromTop (6);
        apply.setBounds (r.removeFromBottom (28)); tip.setBounds (r);

        r = in (cMed);
        resetB.setBounds (cMed.getRight() - 64, cMed.getY() + 6, 52, 20);
        meter.setBounds (r.removeFromRight (16)); r.removeFromRight (12);
        auto heroes = r.removeFromTop (56);
        hInt.setBounds (heroes.removeFromLeft (heroes.getWidth() / 2)); hTP.setBounds (heroes);
        r.removeFromTop (6);
        auto left = r.removeFromLeft (r.getWidth() / 2 + 10); r.removeFromLeft (14);
        for (auto* rr : { &rST, &rPLR, &rCorr, &rSpot }) rr->setBounds (left.removeFromTop (22));
        r.removeFromTop (4);
        for (auto* c : { &cTP, &cPh, &cDyn }) c->setBounds (r.removeFromTop (22));

        r = in (cRef);
        loadRef.setBounds (r.removeFromTop (28)); r.removeFromTop (6);
        auto tr = r.removeFromTop (26);
        refOn.setBounds (tr.removeFromLeft (tr.getWidth() / 2 - 3)); tr.removeFromLeft (6); abB.setBounds (tr);
        r.removeFromTop (8); r.removeFromBottom (18);
        for (int b = 0; b < 6; ++b)
            band[b].setBounds (r.getX() + (b % 2) * (r.getWidth() / 2 + 6), r.getY() + (b / 2) * 24, r.getWidth() / 2 - 6, 22);

        auto grid = [] (juce::Rectangle<int> rr, const std::vector<Knob*>& ks, int cols)
        {
            const int w = rr.getWidth() / cols, h = 84; int i = 0;
            for (auto* k : ks) { k->setBounds (rr.getX() + (i % cols) * w, rr.getY() + (i / cols) * (h + 8), w, h); ++i; }
        };
        grid (in (cTono), tono, 4);
        auto cr = in (cComp); rGr.setBounds (cr.removeFromBottom (20)); grid (cr, compK, 3);
        auto co = in (cCol);
        grid (co, colorK, 2);
        monoB.setBounds (co.getX() + co.getWidth() / 2 + 4, co.getY() + 92 + 30, co.getWidth() / 2 - 8, 26);
        auto lo = in (cLoud);
        rLim.setBounds (lo.removeFromBottom (20)); lo.removeFromBottom (6);
        adjust.setBounds (lo.removeFromBottom (30));
        grid (lo, loudK, 3);
    }

    void timerCallback() override
    {
        const float I = proc.mInt, TP = proc.mTP;
        hInt.setValue (I); hTP.setValue (TP);
        rST.setValue (proc.mST); rPLR.setValue (TP - I); rCorr.setValue (proc.mCorr); rSpot.setValue (-14.0f - I);
        rGr.setValue (proc.mGr); rLim.setValue (proc.mLim);
        for (int b = 0; b < 6; ++b) band[b].setValue (proc.mDiff[b]);
        cTP.set (TP > getParam (proc.st, "lceil") + 0.05f); cPh.set (proc.mCorr < -0.05f); cDyn.set (TP - I < 6.0f);
        meter.set (proc.mL, proc.mR);
    }

private:
    MasterProcessor& proc;
    LnF lnf;
    juce::TooltipWindow tooltips { this, 500 };
    std::vector<std::unique_ptr<Knob>> knobs;
    std::vector<Knob*> tono, compK, colorK, loudK;
    juce::ComboBox style;
    juce::TextEditor search;
    juce::Label tip;
    juce::TextButton apply, adjust, resetB, monoB, refOn, abB, loadRef;
    std::vector<std::unique_ptr<APVTS::ButtonAttachment>> toggles;
    std::unique_ptr<juce::FileChooser> chooser;
    Readout hInt, hTP, rST, rPLR, rCorr, rSpot, rGr, rLim, band[6];
    Chip cTP, cPh, cDyn;
    Meter meter;
    std::unique_ptr<UserPresets> userPresets;
    juce::Rectangle<int> cEst, cMed, cRef, cTono, cComp, cCol, cLoud;
};

juce::AudioProcessorEditor* MasterProcessor::createEditor() { return new MasterEditor (*this); }
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new MasterProcessor(); }
