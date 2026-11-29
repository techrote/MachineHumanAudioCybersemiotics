# SPDX-License-Identifier: GPL-3.0-or-later
# Opt-in native Element integration target. The upstream files stay intact.
# Compile one copied source with a narrow settings/data override. Windows JUCE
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

juce_add_console_app(mhac_element PRODUCT_NAME "mhac_element")
target_sources(mhac_element PRIVATE "${CMAKE_CURRENT_LIST_DIR}/main.cpp")
target_link_libraries(mhac_element PRIVATE kv::element)
target_include_directories(mhac_element PRIVATE
  "${JUCE_MODULES_DIR}/juce_audio_processors_headless/format_types/VST3_SDK")
target_compile_definitions(mhac_element PRIVATE
  MHAC_ELEMENT_SOURCE_SHA="b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac")
