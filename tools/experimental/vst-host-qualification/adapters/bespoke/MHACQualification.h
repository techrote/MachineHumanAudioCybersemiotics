// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "juce_core/juce_core.h"
class ModularSynth;
namespace MHACQualification {
#if BESPOKE_MHAC_QUALIFICATION
bool Configure(const juce::StringArray&);
bool Enabled();
std::string PrefsPath();
void Start(ModularSynth&, const juce::String&, const juce::String&);
void Tick(ModularSynth&);
#else
inline bool Configure(const juce::StringArray&) { return true; }
inline bool Enabled() { return false; }
inline std::string PrefsPath() { return {}; }
inline void Start(ModularSynth&, const juce::String&, const juce::String&) {}
inline void Tick(ModularSynth&) {}
#endif
}
