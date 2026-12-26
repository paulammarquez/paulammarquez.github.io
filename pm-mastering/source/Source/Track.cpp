// Pau Mix Track — procesador de pista (port del device de Max for Live)
#include "Common.h"
#include "Presets.h"

using namespace pau;
using APVTS = juce::AudioProcessorValueTreeState;

static APVTS::ParameterLayout trackLayout()
{
    APVTS::ParameterLayout L;
    auto f = [&] (const char* id, const char* name, float mn, float mx, float def, const char* unit = "", float skew = 1.0f)
    {
        juce::NormalisableRange<float> r (mn, mx, 0.0f, skew);
        L.add (std::make_unique<juce::AudioParameterFloat> (juce::ParameterID { id, 1 }, name, r, def,
                                                            juce::AudioParameterFloatAttributes().withLabel (unit)));
    };
    auto b = [&] (const char* id, const char* name)
    { L.add (std::make_unique<juce::AudioParameterBool> (juce::ParameterID { id, 1 }, name, false)); };
    f ("gain", "Ganancia", -24, 24, 0, "dB");
    f ("objetivo", "Objetivo RMS", -30, -6, -18, "dBFS");
    b ("polarity", "Polaridad");
    f ("hpf", "Corte graves", 20, 500, 20, "Hz", 0.4f);
    f ("mud", "Barro 350Hz", -12, 6, 0, "dB");
    f ("pres", "Presencia 3.5k", -12, 12, 0, "dB");
    f ("air", "Aire 12k", -12, 12, 0, "dB");
    f ("vint", "Vintage", 0, 1, 0);
    f ("comp", "Compresion", 0, 1, 0);
    f ("deess", "De-esser", 0, 1, 0);
    f ("sat", "Calidez", 0, 1, 0);
    f ("estab", "Estabilizar volumen", 0, 1, 0);
    f ("width", "Ancho", 0, 2, 1);
    f ("pan", "Paneo", -1, 1, 0);
    f ("depth", "Distancia", 0, 1, 0);
    b ("monolow", "Bajos mono");
    b ("learn", "Aprender nivel");
    return L;
}

class TrackProcessor : public juce::AudioProcessor
{
public:
    APVTS st { *this, nullptr, "PauMixTrack", trackLayout() };
    std::atomic<float> mRider { 0 };
    std::atomic<float> mPeak { -70 }, mRms { -70 }, mCorr { 1 }, mGr { 0 }, mDs { 0 }, mLowSide { -60 },
        mDc { -140 }, mLearn { -70 }, mL { -70 }, mR { -70 };
    int presetIndex = 0;

    TrackProcessor()
        : AudioProcessor (BusesProperties().withInput ("In", juce::AudioChannelSet::stereo(), true)
                                           .withOutput ("Out", juce::AudioChannelSet::stereo(), true)) {}

    const juce::String getName() const override { return "PM Mastering Track"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 0.05; }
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
        erL.setSize ((int) (sr * 0.05)); erR.setSize ((int) (sr * 0.05));
        for (auto* q : { &hpL, &hpR, &muL, &muR, &prL, &prR, &aiL, &aiR, &bp, &dsL, &dsR, &ml, &dhL, &dhR,
                         &lpL, &lpR, &laM, &laS, &vlL, &vlR })
            q->reset();
        tick = 0;
    }
    void releaseResources() override {}

    void getStateInformation (juce::MemoryBlock& d) override
    {
        auto s = st.copyState();
        s.setProperty ("preset", presetIndex, nullptr);
        copyXmlToBinary (*s.createXml(), d);
    }
    void setStateInformation (const void* d, int n) override
    {
        if (auto x = getXmlFromBinary (d, n))
        {
            auto t = juce::ValueTree::fromXml (*x);
            presetIndex = t.getProperty ("preset", 0);
            st.replaceState (t);
        }
    }

    void processBlock (juce::AudioBuffer<float>& buf, juce::MidiBuffer&) override
    {
        juce::ScopedNoDenormals nd;
        const int N = buf.getNumSamples();
        auto* L = buf.getWritePointer (0);
        auto* R = buf.getWritePointer (1);
        auto P = [&] (const char* id) { return (double) st.getRawParameterValue (id)->load(); };
        const double gain = P ("gain"), pol = P ("polarity") > 0.5 ? -1 : 1, hpf = P ("hpf"), mud = P ("mud"),
                     pres = P ("pres"), air = P ("air"), comp = P ("comp"), deess = P ("deess"), sat = P ("sat"),
                     width = P ("width"), pan = P ("pan"), depth = P ("depth"), mono = P ("monolow") > 0.5 ? 1 : 0,
                     vint = P ("vint"), estab = P ("estab");
        const bool learn = P ("learn") > 0.5;
        if (learn && ! learning) { lsum = 0; lcnt = 0; }
        learning = learn;

        const double g = dbToA (gain) * pol, attc = coef (sr, 0.010), relc = coef (sr, 0.120);
        const double cthr = -8 - comp * 22, crat = 1 + comp * 4, mk = comp * (-cthr) * (1 - 1 / crat) * 0.4;
        const double sa = coef (sr, 0.001), srl = coef (sr, 0.060), dthr = -20 - deess * 20;
        const double sk = 1 + sat * 4, vam = std::min (1.0, vint * 4), dlev = dbToA (-depth * 4);
        const double ang = (pan + 1) * juce::MathConstants<double>::pi * 0.25;
        const double gl = std::min (1.0, std::cos (ang) * std::sqrt (2.0)), gr = std::min (1.0, std::sin (ang) * std::sqrt (2.0));
        const double phr = std::exp (-1 / (1.5 * sr)), mc = coef (sr, 0.3), lac = 1 - std::exp (-1 / sr);
        const int t11 = (int) (0.011 * sr), t19 = (int) (0.019 * sr), t29 = (int) (0.029 * sr),
                  t13 = (int) (0.013 * sr), t17 = (int) (0.017 * sr), t31 = (int) (0.031 * sr);
        double grLast = 0;

        for (int i = 0; i < N; ++i)
        {
            if (tick == 0)
            {
                auto set2 = [] (Biquad& a, Biquad& b, Co c) { a.c = c; b.c = c; };
                set2 (hpL, hpR, highPassCo (sr, hpf, 0.707));
                set2 (muL, muR, peakCo (sr, 350, mud, 1.0));
                set2 (prL, prR, peakCo (sr, 3500, pres, 0.9));
                set2 (aiL, aiR, highShelfCo (sr, 12000, air));
                bp.c = bandPassCo (sr, 7000, 1.5);
                set2 (dsL, dsR, highShelfCo (sr, 5000, -dgr));
                ml.c = highPassCo (sr, 120, 0.707);
                set2 (dhL, dhR, highShelfCo (sr, 6000, -depth * 8));
                set2 (lpL, lpR, lowPassCo (sr, 4000, 0.707));
                laM.c = laS.c = lowPassCo (sr, 150, 0.707);
                set2 (vlL, vlR, lowPassCo (sr, 20000 * std::pow (0.25, vint), 0.707));
            }
            tick = (tick + 1) % 32;

            const double inL = safeIn (L[i]), inR = safeIn (R[i]);
            if (learn)
            {
                const double en = (inL * inL + inR * inR) * 0.5;
                if (en > 1e-6) { lsum += en; lcnt += 1; }
                if (lcnt > 0) lmeas = 10 * std::log10 (lsum / lcnt);
            }
            dcav += coef (sr, 1.0) * ((inL + inR) * 0.5 - dcav);

            // DC blocker
            double xl = inL * g, xr = inR * g;
            { double y = xl - dcxL + 0.9995 * dcyL; dcxL = xl; dcyL = y; xl = y; }
            { double y = xr - dcxR + 0.9995 * dcyR; dcxR = xr; dcyR = y; xr = y; }

            xl = aiL.process (prL.process (muL.process (hpL.process (xl))));
            xr = aiR.process (prR.process (muR.process (hpR.process (xr))));

            // estabilizador: solo baja lo que se dispara sobre el nivel habitual
            {
                const double lev = (xl * xl + xr * xr) * 0.5;
                rS += (lev > rS ? coef (sr, 0.04) : coef (sr, 0.06)) * (lev - rS);
                const double dS = 10 * std::log10 (std::max (rS, 1e-10));
                if (dS > -50 && ! rInit && ++rCnt > (int) (0.3 * sr)) { rL = rS; rInit = true; }
                const double dL = 10 * std::log10 (std::max (rL, 1e-10));
                if (dS > -50 && rInit) rL += (std::abs (dS - dL) < 6 ? coef (sr, 3.0) : coef (sr, 12.0)) * (lev - rL);
                const double want = (rInit && estab > 0.001) ? -juce::jlimit (0.0, 24.0, dS - dL - (6 - 4 * estab)) : 0.0;
                rG += (want < rG ? coef (sr, 0.01) : coef (sr, 0.12)) * (want - rG);
                const double rgain = dbToA (rG);
                xl *= rgain; xr *= rgain;
            }

            // compresor
            const double lvl = std::max (std::abs (xl), std::abs (xr));
            cenv += (lvl > cenv ? attc : relc) * (lvl - cenv);
            const double over = aToDb (std::max (cenv, 1e-6)) - cthr;
            double grdb = 0;
            if (over > 3) grdb = over * (1 - 1 / crat);
            else if (over > -3) { const double kt = over + 3; grdb = (1 - 1 / crat) * kt * kt / 12; }
            const double cg = dbToA (mk - grdb);
            xl *= cg; xr *= cg; grLast = grdb;

            // de-esser
            const double av = std::abs (bp.process ((xl + xr) * 0.5));
            senv += (av > senv ? sa : srl) * (av - senv);
            dgr = juce::jlimit (0.0, 12.0, (aToDb (std::max (senv, 1e-6)) - dthr) * 0.7) * (deess > 0.001 ? 1 : 0);
            xl = dsL.process (xl); xr = dsR.process (xr);

            // calidez
            xl = mixd (xl, std::tanh (xl * sk) / sk, sat);
            xr = mixd (xr, std::tanh (xr * sk) / sk, sat);

            // vintage
            xl = mixd (xl, vlL.process (xl), vam);
            xr = mixd (xr, vlR.process (xr), vam);

            // ancho + mono graves
            const double mid = (xl + xr) * 0.5;
            double side = (xl - xr) * 0.5 * width;
            side = mixd (side, ml.process (side), mono);
            xl = mid + side; xr = mid - side;

            // distancia
            erL.write (xl); erR.write (xr);
            double rl = erL.read (t11) * 0.6 + erR.read (t19) * 0.4 + erL.read (t29) * 0.3;
            double rr = erR.read (t13) * 0.6 + erL.read (t17) * 0.4 + erR.read (t31) * 0.3;
            rl = lpL.process (rl); rr = lpR.process (rr);
            xl = dhL.process (xl) * dlev + rl * depth * 0.35;
            xr = dhR.process (xr) * dlev + rr * depth * 0.35;

            const double ol = xl * gl, outr = xr * gr;
            L[i] = (float) safeIn (ol); R[i] = (float) safeIn (outr);

            // medidores
            const double pk = std::max (std::abs (ol), std::abs (outr));
            ph = pk > ph ? pk : ph * phr;
            msq += mc * ((ol * ol + outr * outr) * 0.5 - msq);
            mll += mc * (ol * ol - mll); mrr += mc * (outr * outr - mrr); mlr += mc * (ol * outr - mlr);
            const double lmv = laM.process ((ol + outr) * 0.5), lsv = laS.process ((ol - outr) * 0.5);
            lmE += lac * (lmv * lmv - lmE); lsE += lac * (lsv * lsv - lsE);
            pkL = std::max (pkL * 0.9995, std::abs (ol)); pkR = std::max (pkR * 0.9995, std::abs (outr));
        }
        mRider = (float) rG;
        mPeak = (float) std::max (aToDb (ph), -70.0);
        mRms = (float) std::max (10 * std::log10 (std::max (msq, 1e-8)), -70.0);
        mCorr = (float) (mll * mrr > 1e-12 ? mlr / std::sqrt (mll * mrr) : 1.0);
        mGr = (float) grLast; mDs = (float) dgr;
        mLowSide = (float) (lmE + lsE > 1e-9 ? 10 * std::log10 (std::max (lsE, 1e-12) / std::max (lmE, 1e-12)) : -60.0);
        mDc = (float) aToDb (std::abs (dcav));
        mLearn = (float) lmeas;
        mL = (float) aToDb (pkL); mR = (float) aToDb (pkR);
    }

private:
    double sr = 48000;
    Biquad hpL, hpR, muL, muR, prL, prR, aiL, aiR, bp, dsL, dsR, ml, dhL, dhR, lpL, lpR, laM, laS, vlL, vlR;
    Ring erL, erR;
    int tick = 0;
    bool learning = false;
    double lsum = 0, lcnt = 0, lmeas = -70, dcav = 0, dcxL = 0, dcyL = 0, dcxR = 0, dcyR = 0;
    double rS = 0, rL = 1e-4, rG = 0; int rCnt = 0; bool rInit = false;
    double cenv = 0, senv = 0, dgr = 0, ph = 0, msq = 0, mll = 0, mrr = 0, mlr = 0, lmE = 0, lsE = 0, pkL = 0, pkR = 0;
};

// ============================================================ Editor
class TrackEditor : public juce::AudioProcessorEditor, juce::Timer
{
public:
    explicit TrackEditor (TrackProcessor& p) : AudioProcessorEditor (p), proc (p)
    {
        setLookAndFeel (&lnf);
        auto& st = p.st;
        auto K = [&] (const char* id, const char* name, const char* tip)
        {
            knobs.push_back (std::make_unique<Knob> (st, id, name, tip));
            addAndMakeVisible (*knobs.back());
            return knobs.back().get();
        };
        kTarget = K ("objetivo", "Objetivo", "Nivel promedio al que querés llevar la pista (-18 dBFS es un buen punto).");
        kGain = K ("gain", "Gain", "Ganancia de entrada.");
        kHpf = K ("hpf", "Corte", "Filtro pasa-altos: saca graves que no aportan.");
        kMud = K ("mud", "Barro", "Bajalo si la pista suena opaca o tapada (350 Hz).");
        kPres = K ("pres", "Presencia", "Acerca o aleja la pista (3.5 kHz).");
        kAir = K ("air", "Aire", "Brillo en los agudos (12 kHz).");
        kVint = K ("vint", "Vintage", "Recorta agudos como una cinta vieja.");
        kComp = K ("comp", "Comp", "Más = más parejo y al frente.");
        kDeess = K ("deess", "De-ess", "Suaviza las eses.");
        kSat = K ("sat", "Calidez", "Saturación suave.");
        kEst = K ("estab", "Estabilizar", "Baja solo las palabras o partes que se disparan; lo que suena bien no se toca.");
        kWidth = K ("width", "Ancho", "0 = mono, 1 = original, 2 = muy ancho.");
        kPan = K ("pan", "Paneo", "Izquierda / derecha.");
        kDepth = K ("depth", "Distancia", "Empuja la pista hacia atrás.");

        for (auto& pr : trackPresets()) preset.addItem (juce::String::fromUTF8 (pr.name), preset.getNumItems() + 1);
        preset.setSelectedItemIndex (p.presetIndex, juce::dontSendNotification);
        preset.onChange = [this] { proc.presetIndex = preset.getSelectedItemIndex(); updateTip(); };
        addAndMakeVisible (preset);
        tip.setFont (juce::FontOptions (12.5f));
        tip.setJustificationType (juce::Justification::topLeft);
        tip.setMinimumHorizontalScale (1.0f);
        addAndMakeVisible (tip);
        updateTip();
        apply.setButtonText ("Aplicar preset");
        apply.setColour (juce::TextButton::buttonColourId, col::accentD);
        apply.onClick = [this]
        {
            for (auto& kv : trackPresets()[(size_t) preset.getSelectedItemIndex()].values)
                setParam (proc.st, kv.first, kv.second);
        };
        addAndMakeVisible (apply);

        auto toggle = [&] (juce::TextButton& b, const char* id, const char* text, const char* tipText)
        {
            b.setButtonText (text); b.setClickingTogglesState (true); b.setTooltip (tipText);
            addAndMakeVisible (b);
            toggles.push_back (std::make_unique<APVTS::ButtonAttachment> (st, id, b));
        };
        toggle (learnB, "learn", "Aprender nivel", "Activalo, reproducí la pista y desactivalo: ajusta Gain al objetivo.");
        toggle (polB, "polarity", juce::CharPointer_UTF8 ("Polaridad \xc3\x98"), "Invierte la polaridad si hay problemas de fase.");
        toggle (monoB, "monolow", "Bajos en mono", "Pone en mono lo que está debajo de 120 Hz.");
        learnB.onStateChange = [this]
        {
            const bool on = learnB.getToggleState();
            if (wasLearning && ! on)
            {
                const float m = proc.mLearn.load();
                if (m > -60.0f && m < 0.0f)
                    setParam (proc.st, "gain", juce::jlimit (-24.0f, 24.0f, getParam (proc.st, "objetivo") - m));
            }
            wasLearning = on;
        };

        for (auto* r : { &rPeak, &rRms, &rCorr, &rGr, &rLearn, &rEst }) addAndMakeVisible (*r);
        rEst.name = "Estabilizador"; rEst.unit = "dB"; rEst.c = col::accent;
        rPeak.name = "Pico"; rPeak.unit = "dBFS"; rRms.name = "RMS"; rRms.unit = "dBFS";
        rCorr.name = juce::CharPointer_UTF8 ("Correlaci\xc3\xb3n"); rGr.name = "GR comp / de-ess"; rLearn.name = "Medido";
        cPeak.okText = "Picos OK"; cPeak.warnText = juce::CharPointer_UTF8 ("Picos al m\xc3\xa1ximo: baj\xc3\xa1 Gain");
        cPhase.okText = "Fase OK"; cPhase.warnText = juce::CharPointer_UTF8 ("Fase: prob\xc3\xa1 Polaridad");
        cLow.okText = "Bajos OK"; cLow.warnText = juce::CharPointer_UTF8 ("Bajos en est\xc3\xa9reo: activ\xc3\xa1 Mono");
        cDc.okText = "Sin DC offset"; cDc.warnText = "DC offset (ya filtrado)";
        for (auto* c : { &cPeak, &cPhase, &cLow, &cDc }) addAndMakeVisible (*c);
        addAndMakeVisible (meter);
        userPresets = std::make_unique<UserPresets> (p.st, "Track");
        addAndMakeVisible (*userPresets);
        setSize (760, 430);
        startTimerHz (20);
    }
    ~TrackEditor() override { setLookAndFeel (nullptr); }

    void updateTip()
    {
        tip.setText (juce::String::fromUTF8 (trackPresets()[(size_t) juce::jmax (0, preset.getSelectedItemIndex())].tip),
                     juce::dontSendNotification);
    }

    void paint (juce::Graphics& g) override
    {
        g.fillAll (col::bg);
        g.setColour (col::txt); g.setFont (juce::FontOptions (16.0f, juce::Font::bold));
        g.drawText ("PM MASTERING", 16, 8, 160, 24, juce::Justification::centredLeft);
        g.setColour (col::txt2); g.setFont (juce::FontOptions (13.0f));
        g.drawText ("Pista", 150, 8, 100, 24, juce::Justification::centredLeft);
        drawCard (g, cPreset, juce::CharPointer_UTF8 ("1 \xc2\xb7 PRESET"));
        drawCard (g, cNivel, juce::CharPointer_UTF8 ("2 \xc2\xb7 NIVEL"));
        drawCard (g, cDiag, juce::CharPointer_UTF8 ("DIAGN\xc3\x93STICO"));
        drawCard (g, cTono, juce::CharPointer_UTF8 ("3 \xc2\xb7 TONO"));
        drawCard (g, cDin, juce::CharPointer_UTF8 ("4 \xc2\xb7 DIN\xc3\x81MICA"));
        drawCard (g, cEsp, juce::CharPointer_UTF8 ("5 \xc2\xb7 ESPACIO"));
    }

    void resized() override
    {
        const int top = 40, gap = 12, h1 = 180, h2 = 186;
        cPreset = { 12, top, 250, h1 };
        cNivel = { cPreset.getRight() + gap, top, 180, h1 };
        cDiag = { cNivel.getRight() + gap, top, 760 - 12 - (cNivel.getRight() + gap), h1 };
        const int y2 = top + h1 + gap;
        cTono = { 12, y2, 300, h2 };
        cDin = { cTono.getRight() + gap, y2, 190, h2 };
        cEsp = { cDin.getRight() + gap, y2, 760 - 12 - (cDin.getRight() + gap), h2 };

        userPresets->setBounds (760 - 12 - 380, 8, 380, 26);
        auto in = [] (juce::Rectangle<int> r) { return r.reduced (12).withTrimmedTop (20); };
        auto r = in (cPreset);
        preset.setBounds (r.removeFromTop (26)); r.removeFromTop (6);
        apply.setBounds (r.removeFromBottom (28));
        tip.setBounds (r);

        r = in (cNivel);
        auto row = r.removeFromTop (78);
        kTarget->setBounds (row.removeFromLeft (row.getWidth() / 2)); kGain->setBounds (row);
        r.removeFromTop (4); learnB.setBounds (r.removeFromTop (26)); r.removeFromTop (4);
        rLearn.setBounds (r.removeFromTop (18)); r.removeFromTop (4); polB.setBounds (r.removeFromTop (26));

        r = in (cDiag);
        meter.setBounds (r.removeFromRight (16)); r.removeFromRight (10);
        for (auto* rr : { &rPeak, &rRms, &rCorr, &rEst, &rGr }) { rr->setBounds (r.removeFromTop (19)); }
        r.removeFromTop (4);
        for (auto* c : { &cPeak, &cPhase, &cLow, &cDc }) c->setBounds (r.removeFromTop (18));

        auto grid = [] (juce::Rectangle<int> rr, std::initializer_list<Knob*> ks, int cols)
        {
            const int w = rr.getWidth() / cols, h = 80; int i = 0;
            for (auto* k : ks) { k->setBounds (rr.getX() + (i % cols) * w, rr.getY() + (i / cols) * (h + 6), w, h); ++i; }
        };
        grid (in (cTono), { kHpf, kMud, kPres, kAir, kVint }, 3);
        grid (in (cDin), { kComp, kDeess, kSat, kEst }, 2);
        auto e = in (cEsp);
        grid (e, { kWidth, kPan, kDepth }, 2);
        monoB.setBounds (e.getX() + e.getWidth() / 2 + 6, e.getY() + 86 + 30, e.getWidth() / 2 - 12, 26);
    }

    void timerCallback() override
    {
        rPeak.setValue (proc.mPeak); rRms.setValue (proc.mRms); rCorr.setValue (proc.mCorr);
        rGr.unit = juce::String (proc.mDs.load(), 1); rGr.setValue (proc.mGr); rGr.repaint();
        rEst.setValue (proc.mRider);
        rLearn.setValue (proc.mLearn);
        cPeak.set (proc.mPeak > -0.3f); cPhase.set (proc.mCorr < -0.05f);
        cLow.set (proc.mLowSide > -12.0f); cDc.set (proc.mDc > -60.0f);
        meter.set (proc.mL, proc.mR);
    }

private:
    TrackProcessor& proc;
    LnF lnf;
    juce::TooltipWindow tooltips { this, 500 };
    std::vector<std::unique_ptr<Knob>> knobs;
    Knob *kTarget, *kGain, *kHpf, *kMud, *kPres, *kAir, *kVint, *kComp, *kDeess, *kSat, *kEst, *kWidth, *kPan, *kDepth;
    juce::ComboBox preset;
    juce::Label tip;
    juce::TextButton apply, learnB, polB, monoB;
    std::vector<std::unique_ptr<APVTS::ButtonAttachment>> toggles;
    Readout rPeak, rRms, rCorr, rGr, rLearn, rEst;
    Chip cPeak, cPhase, cLow, cDc;
    Meter meter;
    std::unique_ptr<UserPresets> userPresets;
    juce::Rectangle<int> cPreset, cNivel, cDiag, cTono, cDin, cEsp;
    bool wasLearning = false;
};

juce::AudioProcessorEditor* TrackProcessor::createEditor() { return new TrackEditor (*this); }
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new TrackProcessor(); }
