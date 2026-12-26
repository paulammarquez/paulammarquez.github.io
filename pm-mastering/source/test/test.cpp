#include <juce_audio_processors/juce_audio_processors.h>
#include <iostream>
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter();
int main (int argc, char**)
{
    juce::ScopedJuceInitialiser_GUI init;
    std::unique_ptr<juce::AudioProcessor> p (createPluginFilter());
    const double sr = 48000; const int bs = 512;
    p->setPlayConfigDetails (2, 2, sr, bs); p->prepareToPlay (sr, bs);
    auto setp = [&] (const char* id, float v) { for (auto* q : p->getParameters()) if (auto* r = dynamic_cast<juce::RangedAudioParameter*> (q)) if (r->paramID == id) r->setValueNotifyingHost (r->convertTo0to1 (v)); };
    bool master = p->getName().contains ("Master");
    if (master) { setp ("limdrive", 12); setp ("lceil", -1); setp ("satmix", 0.3f); setp ("vint", 0.4f); }
    else { setp ("comp", 0.6f); setp ("deess", 0.5f); setp ("depth", 0.5f); setp ("width", 1.5f); setp ("vint", 0.3f); setp ("monolow", 1); }
    juce::AudioBuffer<float> b (2, bs); juce::MidiBuffer m; juce::Random rnd (1);
    double peak = 0, sum = 0; long n = 0; bool bad = false; double ph = 0;
    for (int blk = 0; blk < (int) (sr * 20 / bs); ++blk)
    {
        for (int i = 0; i < bs; ++i)
        {
            ph += 2 * M_PI * 220 / sr;
            float s = 0.3f * (float) std::sin (ph) + 0.1f * (rnd.nextFloat() * 2 - 1);
            b.setSample (0, i, s); b.setSample (1, i, s * 0.8f + 0.05f * (rnd.nextFloat() * 2 - 1));
        }
        p->processBlock (b, m);
        for (int c = 0; c < 2; ++c) for (int i = 0; i < bs; ++i) { float v = b.getSample (c, i); if (! std::isfinite (v)) bad = true; peak = std::max (peak, (double) std::abs (v)); if (blk > 100) { sum += v * v; ++n; } }
    }
    std::cout << p->getName() << " finite=" << ! bad << " peak_dB=" << 20 * std::log10 (peak) << " rms_dB=" << 10 * std::log10 (sum / n) << "\n";
    return bad ? 1 : 0;
}
