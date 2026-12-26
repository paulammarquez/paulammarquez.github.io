#include <algorithm>
#include <cmath>
#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_audio_formats/juce_audio_formats.h>
#include <juce_gui_extra/juce_gui_extra.h>
#include <array>
#include <cmath>
#include <vector>

namespace pau
{
// ============================================================ DSP basics
using Co = std::array<double, 5>;
constexpr double kTwoPi = 6.283185307179586;

inline Co peakCo (double sr, double f, double gdb, double q)
{
    const double A = std::pow (10.0, gdb / 40.0), w = kTwoPi * f / sr, al = std::sin (w) / (2 * q), cw = std::cos (w);
    const double n = 1 + al / A;
    return { (1 + al * A) / n, (-2 * cw) / n, (1 - al * A) / n, (-2 * cw) / n, (1 - al / A) / n };
}
inline Co lowShelfCo (double sr, double f, double gdb)
{
    const double A = std::pow (10.0, gdb / 40.0), w = kTwoPi * f / sr, cw = std::cos (w);
    const double al = std::sin (w) * 0.5 * std::sqrt (2.0), sa = 2 * std::sqrt (A) * al;
    const double n = (A + 1) + (A - 1) * cw + sa;
    return { A * ((A + 1) - (A - 1) * cw + sa) / n, 2 * A * ((A - 1) - (A + 1) * cw) / n,
             A * ((A + 1) - (A - 1) * cw - sa) / n, -2 * ((A - 1) + (A + 1) * cw) / n,
             ((A + 1) + (A - 1) * cw - sa) / n };
}
inline Co highShelfCo (double sr, double f, double gdb)
{
    const double A = std::pow (10.0, gdb / 40.0), w = kTwoPi * f / sr, cw = std::cos (w);
    const double al = std::sin (w) * 0.5 * std::sqrt (2.0), sa = 2 * std::sqrt (A) * al;
    const double n = (A + 1) - (A - 1) * cw + sa;
    return { A * ((A + 1) + (A - 1) * cw + sa) / n, -2 * A * ((A - 1) + (A + 1) * cw) / n,
             A * ((A + 1) + (A - 1) * cw - sa) / n, 2 * ((A - 1) - (A + 1) * cw) / n,
             ((A + 1) - (A - 1) * cw - sa) / n };
}
inline Co highPassCo (double sr, double f, double q)
{
    const double w = kTwoPi * f / sr, cw = std::cos (w), al = std::sin (w) / (2 * q), n = 1 + al;
    return { ((1 + cw) * 0.5) / n, (-(1 + cw)) / n, ((1 + cw) * 0.5) / n, (-2 * cw) / n, (1 - al) / n };
}
inline Co lowPassCo (double sr, double f, double q)
{
    f = std::min (f, sr * 0.45);
    const double w = kTwoPi * f / sr, cw = std::cos (w), al = std::sin (w) / (2 * q), n = 1 + al;
    return { ((1 - cw) * 0.5) / n, (1 - cw) / n, ((1 - cw) * 0.5) / n, (-2 * cw) / n, (1 - al) / n };
}
inline Co bandPassCo (double sr, double f, double q)
{
    const double w = kTwoPi * f / sr, cw = std::cos (w), al = std::sin (w) / (2 * q), n = 1 + al;
    return { al / n, 0.0, (-al) / n, (-2 * cw) / n, (1 - al) / n };
}

inline double safeIn (double x) { return std::isfinite (x) ? std::clamp (x, -16.0, 16.0) : 0.0; }

struct Biquad
{
    Co c { 1, 0, 0, 0, 0 };
    double x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    void reset() { x1 = x2 = y1 = y2 = 0; }
    inline double process (double x)
    {
        double y = c[0] * x + c[1] * x1 + c[2] * x2 - c[3] * y1 - c[4] * y2;
        if (! std::isfinite (y)) { x1 = x2 = y1 = y2 = 0; y = 0; x = 0; }
        else if (std::abs (y) < 1e-20) y = 0;
        else y = std::clamp (y, -64.0, 64.0);
        x2 = x1; x1 = x; y2 = y1; y1 = y;
        return y;
    }
};

struct Ring
{
    std::vector<double> d; int w = 0;
    void setSize (int n) { d.assign ((size_t) std::max (n, 4), 0.0); w = 0; }
    inline void write (double x) { d[(size_t) w] = x; w = (w + 1) % (int) d.size(); }
    // sample written n samples ago (n>=1)
    inline double read (int n) const { int i = w - n; while (i < 0) i += (int) d.size(); return d[(size_t) i]; }
};

inline double dbToA (double db) { return std::pow (10.0, db / 20.0); }
inline double aToDb (double a) { return 20.0 * std::log10 (std::max (a, 1e-7)); }
inline double mixd (double a, double b, double t) { return a + (b - a) * t; }
inline double coef (double sr, double seconds) { return 1.0 - std::exp (-1.0 / (seconds * sr)); }

// ============================================================ Look & feel
namespace col
{
const juce::Colour bg      { 0xff1c1c20 };
const juce::Colour card    { 0xff2a2a2f };
const juce::Colour line    { 0xff3d3d45 };
const juce::Colour accent  { 0xffcca8fa };
const juce::Colour accentD { 0xff6b5c85 };
const juce::Colour txt     { 0xffe6e6eb };
const juce::Colour txt2    { 0xff9999a6 };
const juce::Colour ok      { 0xff8cd9a3 };
const juce::Colour warn    { 0xffffb85c };
const juce::Colour knob    { 0xff4d4d57 };
const juce::Colour dark    { 0xff19191c };
}

struct LnF : juce::LookAndFeel_V4
{
    LnF()
    {
        setColour (juce::Slider::textBoxTextColourId, col::txt2);
        setColour (juce::Slider::textBoxOutlineColourId, juce::Colours::transparentBlack);
        setColour (juce::ComboBox::backgroundColourId, col::dark);
        setColour (juce::ComboBox::outlineColourId, col::line);
        setColour (juce::ComboBox::textColourId, col::txt);
        setColour (juce::ComboBox::arrowColourId, col::accent);
        setColour (juce::PopupMenu::backgroundColourId, col::card);
        setColour (juce::PopupMenu::highlightedBackgroundColourId, col::accentD);
        setColour (juce::PopupMenu::textColourId, col::txt);
        setColour (juce::TextButton::buttonColourId, col::knob);
        setColour (juce::TextButton::buttonOnColourId, col::accent);
        setColour (juce::TextButton::textColourOffId, col::txt);
        setColour (juce::TextButton::textColourOnId, col::dark);
        setColour (juce::Label::textColourId, col::txt2);
    }
    void drawRotarySlider (juce::Graphics& g, int x, int y, int w, int h, float pos, float a0, float a1,
                           juce::Slider&) override
    {
        auto b = juce::Rectangle<float> ((float) x, (float) y, (float) w, (float) h).reduced (4);
        const float r = std::min (b.getWidth(), b.getHeight()) * 0.5f, cx = b.getCentreX(), cy = b.getCentreY();
        const float thick = std::max (3.0f, r * 0.16f);
        juce::Path bgArc, valArc;
        bgArc.addCentredArc (cx, cy, r - thick, r - thick, 0, a0, a1, true);
        valArc.addCentredArc (cx, cy, r - thick, r - thick, 0, a0, a0 + pos * (a1 - a0), true);
        g.setColour (col::knob);
        g.strokePath (bgArc, juce::PathStrokeType (thick, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
        g.setColour (col::accent);
        g.strokePath (valArc, juce::PathStrokeType (thick, juce::PathStrokeType::curved, juce::PathStrokeType::rounded));
        const float ang = a0 + pos * (a1 - a0), ir = r - thick * 2.4f;
        g.setColour (col::txt);
        g.drawLine (cx, cy, cx + std::sin (ang) * ir, cy - std::cos (ang) * ir, 2.0f);
    }
    void drawButtonBackground (juce::Graphics& g, juce::Button& b, const juce::Colour& base, bool over, bool down) override
    {
        auto r = b.getLocalBounds().toFloat().reduced (0.5f);
        auto c = b.getToggleState() ? col::accent : base;
        if (over) c = c.brighter (0.08f);
        if (down) c = c.darker (0.1f);
        g.setColour (c);
        g.fillRoundedRectangle (r, 5.0f);
    }
    juce::Font getTextButtonFont (juce::TextButton&, int) override { return juce::Font (juce::FontOptions (13.0f)); }
};

// A knob = label + rotary slider + attachment
struct Knob : juce::Component
{
    juce::Slider s { juce::Slider::RotaryHorizontalVerticalDrag, juce::Slider::TextBoxBelow };
    juce::Label l;
    std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment> att;
    Knob (juce::AudioProcessorValueTreeState& st, const juce::String& id, const juce::String& name, const juce::String& tip)
    {
        l.setText (name, juce::dontSendNotification);
        l.setJustificationType (juce::Justification::centred);
        l.setFont (juce::FontOptions (12.0f));
        s.setTextBoxStyle (juce::Slider::TextBoxBelow, false, 70, 16);
        s.setTooltip (tip);
        l.setTooltip (tip);
        addAndMakeVisible (l);
        addAndMakeVisible (s);
        att = std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment> (st, id, s);
    }
    void resized() override
    {
        auto r = getLocalBounds();
        l.setBounds (r.removeFromTop (16));
        s.setBounds (r);
    }
};

inline void drawCard (juce::Graphics& g, juce::Rectangle<int> r, const juce::String& title)
{
    g.setColour (col::card);
    g.fillRoundedRectangle (r.toFloat(), 8.0f);
    g.setColour (col::line);
    g.drawRoundedRectangle (r.toFloat().reduced (0.5f), 8.0f, 1.0f);
    g.setColour (col::accent);
    g.setFont (juce::FontOptions (12.5f, juce::Font::bold));
    g.drawText (title, r.reduced (12, 0).removeFromTop (26), juce::Justification::centredLeft);
}

// Status chip text helper
struct Chip : juce::Component
{
    juce::String okText, warnText; bool warn = false;
    void set (bool w) { if (w != warn) { warn = w; repaint(); } }
    void paint (juce::Graphics& g) override
    {
        auto c = warn ? col::warn : col::ok;
        g.setColour (c);
        g.fillEllipse (0, (float) getHeight() * 0.5f - 4, 8, 8);
        g.setFont (juce::FontOptions (12.0f));
        g.drawText (warn ? warnText : okText, getLocalBounds().withTrimmedLeft (14), juce::Justification::centredLeft);
    }
};

// Read-out: label left, value right
struct Readout : juce::Component
{
    juce::String name, unit; float value = 0; float fontSize = 13.0f; bool big = false; juce::Colour c = col::txt;
    void setValue (float v) { if (std::abs (v - value) > 0.04f) { value = v; repaint(); } }
    void paint (juce::Graphics& g) override
    {
        auto r = getLocalBounds();
        if (big)
        {
            g.setColour (col::txt2); g.setFont (juce::FontOptions (11.5f));
            g.drawText (name, r.removeFromTop (16), juce::Justification::centredLeft);
            g.setColour (c); g.setFont (juce::FontOptions (fontSize, juce::Font::bold));
            g.drawText (juce::String (value, 1) + " " + unit, r, juce::Justification::centredLeft);
            return;
        }
        g.setColour (col::txt2); g.setFont (juce::FontOptions (12.0f));
        g.drawText (name, r, juce::Justification::centredLeft);
        g.setColour (c); g.setFont (juce::FontOptions (fontSize, juce::Font::bold));
        g.drawText (juce::String (value, 1) + (unit.isEmpty() ? "" : " " + unit), r, juce::Justification::centredRight);
    }
};

struct Meter : juce::Component
{
    float l = -70, r = -70;
    void set (float a, float b) { l = a; r = b; repaint(); }
    void paint (juce::Graphics& g) override
    {
        auto b = getLocalBounds().toFloat();
        auto bar = [&] (juce::Rectangle<float> rr, float db)
        {
            g.setColour (col::dark); g.fillRoundedRectangle (rr, 2);
            float n = juce::jlimit (0.0f, 1.0f, (db + 60.0f) / 60.0f);
            auto f = rr.withTrimmedTop (rr.getHeight() * (1 - n));
            g.setColour (db > -1.0f ? col::warn : col::accent); g.fillRoundedRectangle (f, 2);
        };
        bar (b.removeFromLeft (b.getWidth() * 0.5f - 1), l);
        b.removeFromLeft (2);
        bar (b, r);
    }
};


// «Mis ajustes»: guarda/carga el estado completo en ~/Library/Application Support/PM Mastering (o AppData en Windows)
struct UserPresets : juce::Component
{
    juce::AudioProcessorValueTreeState& st;
    juce::String kind;
    juce::ComboBox list;
    juce::TextButton saveB { "Guardar" }, delB { "Borrar" };
    std::unique_ptr<juce::AlertWindow> ask;

    UserPresets (juce::AudioProcessorValueTreeState& s, juce::String k) : st (s), kind (std::move (k))
    {
        list.setTextWhenNothingSelected (juce::String::fromUTF8 ("Mis ajustes\xe2\x80\xa6"));
        list.setTextWhenNoChoicesAvailable (juce::String::fromUTF8 ("Todav\xc3\xad" "a no guardaste ajustes"));
        list.setTooltip (juce::String::fromUTF8 ("Tus ajustes guardados. Se conservan aunque cierres el programa."));
        list.onChange = [this] { load (list.getText()); };
        saveB.setTooltip (juce::String::fromUTF8 ("Guarda todos los valores actuales con un nombre."));
        delB.setTooltip (juce::String::fromUTF8 ("Borra el ajuste elegido."));
        saveB.onClick = [this] { askName(); };
        delB.onClick = [this] { remove (list.getText()); };
        for (auto* c : std::initializer_list<juce::Component*> { &list, &saveB, &delB }) addAndMakeVisible (c);
        refresh();
    }
    juce::File file() const
    {
        auto d = juce::File::getSpecialLocation (juce::File::userApplicationDataDirectory).getChildFile ("PM Mastering");
        d.createDirectory();
        return d.getChildFile (kind + " - mis ajustes.xml");
    }
    std::unique_ptr<juce::XmlElement> readAll() const
    {
        if (auto x = juce::XmlDocument::parse (file())) return x;
        return std::make_unique<juce::XmlElement> ("PMPresets");
    }
    void refresh()
    {
        list.clear (juce::dontSendNotification);
        auto x = readAll(); int id = 1;
        for (auto* e : x->getChildIterator()) list.addItem (e->getStringAttribute ("name"), id++);
    }
    void load (const juce::String& name)
    {
        auto x = readAll();
        for (auto* e : x->getChildIterator())
            if (e->getStringAttribute ("name") == name && e->getFirstChildElement() != nullptr)
                st.replaceState (juce::ValueTree::fromXml (*e->getFirstChildElement()));
    }
    void save (const juce::String& raw)
    {
        const auto name = raw.trim();
        if (name.isEmpty()) return;
        auto x = readAll();
        for (auto* e : x->getChildIterator())
            if (e->getStringAttribute ("name") == name) { x->removeChildElement (e, true); break; }
        auto* e = x->createNewChildElement ("preset");
        e->setAttribute ("name", name);
        e->addChildElement (st.copyState().createXml().release());
        x->writeTo (file());
        refresh();
        list.setText (name, juce::dontSendNotification);
    }
    void remove (const juce::String& name)
    {
        if (name.isEmpty()) return;
        auto x = readAll();
        for (auto* e : x->getChildIterator())
            if (e->getStringAttribute ("name") == name) { x->removeChildElement (e, true); break; }
        x->writeTo (file());
        refresh();
    }
    void askName()
    {
        ask = std::make_unique<juce::AlertWindow> (juce::String::fromUTF8 ("Guardar ajuste"),
                                                   juce::String::fromUTF8 ("Eleg\xc3\xad un nombre para esta configuraci\xc3\xb3n."),
                                                   juce::MessageBoxIconType::NoIcon, this);
        ask->addTextEditor ("name", list.getText());
        ask->addButton ("Guardar", 1, juce::KeyPress (juce::KeyPress::returnKey));
        ask->addButton ("Cancelar", 0, juce::KeyPress (juce::KeyPress::escapeKey));
        juce::Component::SafePointer<UserPresets> safe (this);
        ask->enterModalState (true, juce::ModalCallbackFunction::create ([safe] (int r)
        {
            if (safe == nullptr) return;
            if (r == 1) safe->save (safe->ask->getTextEditorContents ("name"));
            safe->ask.reset();
        }), false);
    }
    void resized() override
    {
        auto r = getLocalBounds();
        delB.setBounds (r.removeFromRight (70)); r.removeFromRight (6);
        saveB.setBounds (r.removeFromRight (80)); r.removeFromRight (6);
        list.setBounds (r);
    }
};

inline void setParam (juce::AudioProcessorValueTreeState& st, const juce::String& id, float v)
{
    if (auto* p = st.getParameter (id))
    {
        p->beginChangeGesture();
        p->setValueNotifyingHost (p->convertTo0to1 (v));
        p->endChangeGesture();
    }
}
inline float getParam (juce::AudioProcessorValueTreeState& st, const juce::String& id)
{
    return st.getRawParameterValue (id)->load();
}
} // namespace pau
