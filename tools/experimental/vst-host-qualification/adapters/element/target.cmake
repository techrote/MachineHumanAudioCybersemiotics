# SPDX-License-Identifier: GPL-3.0-or-later
# Opt-in native Element integration target. The upstream files stay intact.
# Compile copied sources with narrow settings/data and callback witnesses. Windows JUCE
# uses CSIDL APIs, so APPDATA environment overrides are not sufficient.
file(READ "${PROJECT_SOURCE_DIR}/src/datapath.cpp" _mhac_datapath)
foreach(_method applicationDataDir defaultUserDataPath)
  set(_anchor "const File DataPath::${_method}()\n{")
  string(FIND "${_mhac_datapath}" "${_anchor}" _found)
  if(_found EQUAL -1)
    message(FATAL_ERROR "Pinned Element DataPath seam changed: ${_method}")
  endif()
  string(REPLACE "${_anchor}"
    "${_anchor}\n    const auto mhacRoot = SystemStats::getEnvironmentVariable (\"MHAC_QUALIFICATION_ROOT\", {});\n    if (File::isAbsolutePath (mhacRoot))\n        return File (mhacRoot).getChildFile (\"${_method}\");"
    _mhac_datapath "${_mhac_datapath}")
endforeach()
file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/mhac-overrides")
file(WRITE "${CMAKE_BINARY_DIR}/mhac-overrides/datapath.cpp" "${_mhac_datapath}")
get_target_property(_mhac_sources element SOURCES)
list(REMOVE_ITEM _mhac_sources "${PROJECT_SOURCE_DIR}/src/datapath.cpp")
set_property(TARGET element PROPERTY SOURCES ${_mhac_sources})
target_sources(element PRIVATE "${CMAKE_BINARY_DIR}/mhac-overrides/datapath.cpp")

# Count only completed, non-bypassed callbacks of the actual loaded instance.
# Observing here proves that the native graph renderer reached the plugin;
# nonzero effect input alone must never be accepted as processing evidence.
file(READ "${PROJECT_SOURCE_DIR}/src/engine/graphbuilder.cpp" _mhac_graphbuilder)
set(_mhac_process_anchor "processor->processBlock (buffer, *midiPipe.getWriteBuffer (0));")
string(FIND "${_mhac_graphbuilder}" "${_mhac_process_anchor}" _mhac_process_found)
if(_mhac_process_found EQUAL -1)
  message(FATAL_ERROR "Pinned Element native process callback seam changed")
endif()
string(REPLACE "${_mhac_process_anchor}"
  "const auto mhacInputMidiEvents = midiPipe.getWriteBuffer (0)->getNumEvents();\n                    if (mhac_element_midi_trace_active (processor))\n                        for (const auto metadata : *midiPipe.getWriteBuffer (0))\n                            mhac_element_midi_event (processor, buffer.getNumSamples(), metadata.samplePosition, metadata.data, metadata.numBytes);\n                    ${_mhac_process_anchor}\n                    mhac_element_processed (processor, buffer.getNumSamples(), mhacInputMidiEvents);"
  _mhac_graphbuilder "${_mhac_graphbuilder}")
file(WRITE "${CMAKE_BINARY_DIR}/mhac-overrides/graphbuilder.cpp"
  "extern \"C\" void mhac_element_processed (const void*, int, int);\nextern \"C\" bool mhac_element_midi_trace_active (const void*);\nextern \"C\" void mhac_element_midi_event (const void*, int, int, const unsigned char*, int);\n${_mhac_graphbuilder}")
get_target_property(_mhac_sources element SOURCES)
list(REMOVE_ITEM _mhac_sources "${PROJECT_SOURCE_DIR}/src/engine/graphbuilder.cpp")
set_property(TARGET element PROPERTY SOURCES ${_mhac_sources})
target_sources(element PRIVATE "${CMAKE_BINARY_DIR}/mhac-overrides/graphbuilder.cpp")

# A failed native instantiation normally opens an asynchronous application
# alert. In unattended qualification that dialog can hang or crash when the
# display is unavailable. Retain the native failure and report it through the
# caller's JSON error path; no replacement instance or success is introduced.
file(READ "${PROJECT_SOURCE_DIR}/src/engine/graphmanager.cpp" _mhac_graphmanager)
set(_mhac_alert_anchor "static void showFailedInstantiationAlert (const PluginDescription& desc, const bool async = false)\n{")
string(FIND "${_mhac_graphmanager}" "${_mhac_alert_anchor}" _mhac_alert_found)
if(_mhac_alert_found EQUAL -1)
  message(FATAL_ERROR "Pinned Element native instantiation failure seam changed")
endif()
string(REPLACE "${_mhac_alert_anchor}"
  "${_mhac_alert_anchor}\n    if (File::isAbsolutePath (SystemStats::getEnvironmentVariable (\"MHAC_QUALIFICATION_ROOT\", {})))\n    {\n        Logger::writeToLog (\"[mhac-element] Native plugin instantiation failed: \" + desc.name);\n        return;\n    }"
  _mhac_graphmanager "${_mhac_graphmanager}")
file(WRITE "${CMAKE_BINARY_DIR}/mhac-overrides/graphmanager.cpp" "${_mhac_graphmanager}")
get_target_property(_mhac_sources element SOURCES)
list(REMOVE_ITEM _mhac_sources "${PROJECT_SOURCE_DIR}/src/engine/graphmanager.cpp")
set_property(TARGET element PROPERTY SOURCES ${_mhac_sources})
target_sources(element PRIVATE "${CMAKE_BINARY_DIR}/mhac-overrides/graphmanager.cpp")

juce_add_console_app(mhac_element PRODUCT_NAME "mhac_element")
target_sources(mhac_element PRIVATE "${CMAKE_CURRENT_LIST_DIR}/main.cpp")
target_link_libraries(mhac_element PRIVATE kv::element)
target_include_directories(mhac_element PRIVATE
  "${JUCE_MODULES_DIR}/juce_audio_processors_headless/format_types/VST3_SDK")
target_compile_definitions(mhac_element PRIVATE
  MHAC_ELEMENT_SOURCE_SHA="b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac")
