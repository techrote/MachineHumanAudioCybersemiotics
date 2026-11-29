cmake_minimum_required(VERSION 3.25)
project(MHACVSTTTSFoundry VERSION 0.2.0 LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
find_package(Threads REQUIRED)
enable_testing()
function(mhac_strict target)
  if(MSVC)
    target_compile_options(${target} PRIVATE /W4 /WX)
  else()
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Werror)
  endif()
endfunction()
add_executable(mhac_tts_native_test native_test.cpp)
mhac_strict(mhac_tts_native_test)
add_test(NAME tts_native COMMAND mhac_tts_native_test)
add_executable(mhac_tts_state_test state_test.cpp)
mhac_strict(mhac_tts_state_test)
add_test(NAME tts_state COMMAND mhac_tts_state_test)
add_executable(mhac_tts_thread_test thread_test.cpp)
target_link_libraries(mhac_tts_thread_test PRIVATE Threads::Threads)
mhac_strict(mhac_tts_thread_test)
add_test(NAME tts_thread COMMAND mhac_tts_thread_test)
add_executable(mhac_tts_render render.cpp)
mhac_strict(mhac_tts_render)
add_test(NAME tts_specimens COMMAND mhac_tts_render "${CMAKE_BINARY_DIR}/specimens")

option(MHAC_BUILD_VST3 "Build LOGOS and ARTICULUM VST3 modules against exact SDK 3.8.0" OFF)
if(MHAC_BUILD_VST3)
  set(MHAC_VST3_SDK "" CACHE PATH "Clean recursive VST3 SDK 3.8.0 checkout")
  find_package(Git REQUIRED)
  execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${MHAC_VST3_SDK}" rev-parse HEAD OUTPUT_VARIABLE sdk_head OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE rc)
  if(NOT rc EQUAL 0 OR NOT sdk_head STREQUAL "9fad9770f2ae8542ab1a548a68c1ad1ac690abe0")
    message(FATAL_ERROR "SDK must be exact VST3 3.8.0 build 66")
  endif()
  execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${MHAC_VST3_SDK}" status --porcelain --untracked-files=all --ignore-submodules=none OUTPUT_VARIABLE dirty RESULT_VARIABLE rc)
  if(NOT rc EQUAL 0 OR dirty)
    message(FATAL_ERROR "SDK checkout must be recursively clean")
  endif()
  set(SMTG_ENABLE_VSTGUI_SUPPORT ON CACHE BOOL "" FORCE)
  set(SMTG_ENABLE_VST3_PLUGIN_EXAMPLES OFF CACHE BOOL "" FORCE)
  set(SMTG_ENABLE_VST3_HOSTING_EXAMPLES OFF CACHE BOOL "" FORCE)
  set(SMTG_CREATE_PLUGIN_LINK OFF CACHE BOOL "" FORCE)
  set(SMTG_RUN_VST_VALIDATOR OFF CACHE BOOL "" FORCE)
  add_subdirectory("${MHAC_VST3_SDK}" "${CMAKE_BINARY_DIR}/sdk")
  set(SDK_ROOT "${MHAC_VST3_SDK}")
  set(public_sdk_SOURCE_DIR "${SDK_ROOT}/public.sdk")
  smtg_setup_platform_toolset()
  smtg_setup_symbol_visibility()
  # VST3 SDK 3.8.0's smtg_target_add_plugin_resource() uses the input
  # resource as add_custom_command(MAIN_DEPENDENCY). CMake permits each source
  # file to be MAIN_DEPENDENCY for at most one command. Reusing LICENSE.txt or
  # SDK-LOCK.txt across both plug-in targets therefore aliases the second
  # Unix-Makefiles rule to the first target's output. Give each target a
  # byte-identical private input path while preserving the SDK helper itself.
  function(mhac_target_add_verified_resources target uidesc)
    set(resource_input_dir "${CMAKE_CURRENT_BINARY_DIR}/resource-inputs/${target}")
    file(MAKE_DIRECTORY "${resource_input_dir}")
    configure_file("${SDK_ROOT}/LICENSE.txt" "${resource_input_dir}/LICENSE.txt" COPYONLY)
    configure_file("${CMAKE_CURRENT_SOURCE_DIR}/SDK-LOCK.txt" "${resource_input_dir}/SDK-LOCK.txt" COPYONLY)
    smtg_target_add_plugin_resources(${target}
      RESOURCES
        "${resource_input_dir}/LICENSE.txt"
        "${resource_input_dir}/SDK-LOCK.txt"
        "${CMAKE_CURRENT_SOURCE_DIR}/${uidesc}"
    )
  endfunction()

  smtg_add_vst3plugin(MHACLogos logos_vst3.cpp)
  target_include_directories(MHACLogos PRIVATE "${SDK_ROOT}")
  target_link_libraries(MHACLogos PRIVATE sdk vstgui_support)
  mhac_target_add_verified_resources(MHACLogos logos.uidesc)
  smtg_add_vst3plugin(MHACArticulum articulum_vst3.cpp)
  target_include_directories(MHACArticulum PRIVATE "${SDK_ROOT}")
  target_link_libraries(MHACArticulum PRIVATE sdk vstgui_support)
  mhac_target_add_verified_resources(MHACArticulum articulum.uidesc)
  if(APPLE)
    smtg_target_set_bundle(MHACLogos BUNDLE_IDENTIFIER "org.mhac.logos" COMPANY_NAME "MHAC")
    smtg_target_set_bundle(MHACArticulum BUNDLE_IDENTIFIER "org.mhac.articulum" COMPANY_NAME "MHAC")
  endif()
  if(WIN32)
    set(MHAC_MODULE_SOURCE "${SDK_ROOT}/public.sdk/source/vst/hosting/module_win32.cpp")
  elseif(UNIX AND NOT APPLE)
    set(MHAC_MODULE_SOURCE "${SDK_ROOT}/public.sdk/source/vst/hosting/module_linux.cpp")
  endif()
  if(MHAC_MODULE_SOURCE)
    add_executable(mhac_tts_sdk_probe tts_sdk_probe.cpp "${MHAC_MODULE_SOURCE}" "${SDK_ROOT}/public.sdk/source/common/memorystream.cpp")
    target_include_directories(mhac_tts_sdk_probe PRIVATE "${SDK_ROOT}")
    target_link_libraries(mhac_tts_sdk_probe PRIVATE sdk_hosting Threads::Threads ${CMAKE_DL_LIBS})
    add_executable(mhac_tts_editor_probe
      tts_editor_probe.cpp
      "${MHAC_MODULE_SOURCE}"
      "${SDK_ROOT}/public.sdk/source/common/memorystream.cpp"
      "${SDK_ROOT}/public.sdk/source/vst/hosting/plugprovider.cpp"
      "${SDK_ROOT}/public.sdk/source/vst/hosting/connectionproxy.cpp")
    target_include_directories(mhac_tts_editor_probe PRIVATE "${SDK_ROOT}")
    target_link_libraries(mhac_tts_editor_probe PRIVATE sdk_hosting Threads::Threads ${CMAKE_DL_LIBS})
    add_executable(mhac_tts_audition
      tts_audition.cpp
      "${MHAC_MODULE_SOURCE}"
      "${SDK_ROOT}/public.sdk/source/common/memorystream.cpp")
    target_include_directories(mhac_tts_audition PRIVATE "${SDK_ROOT}")
    target_link_libraries(mhac_tts_audition PRIVATE sdk_hosting Threads::Threads ${CMAKE_DL_LIBS})
    add_executable(mhac_tts_preset_bank
      preset_bank.cpp
      "${SDK_ROOT}/public.sdk/source/vst/vstpresetfile.cpp"
      "${SDK_ROOT}/public.sdk/source/common/memorystream.cpp")
    target_include_directories(mhac_tts_preset_bank PRIVATE "${SDK_ROOT}")
    target_link_libraries(mhac_tts_preset_bank PRIVATE sdk)
    add_test(NAME tts_preset_bank COMMAND mhac_tts_preset_bank "${CMAKE_BINARY_DIR}/preset-bank")
    if(WIN32)
      target_compile_definitions(mhac_tts_sdk_probe PRIVATE NOMINMAX)
      target_compile_definitions(mhac_tts_editor_probe PRIVATE NOMINMAX)
      target_compile_definitions(mhac_tts_audition PRIVATE NOMINMAX)
      target_link_libraries(mhac_tts_editor_probe PRIVATE user32)
    endif()
  endif()
endif()
