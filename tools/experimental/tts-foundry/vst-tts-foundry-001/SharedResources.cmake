# Independent destination-owned copy rules for shared VST3 bundle resources.
# SDK 3.8.0 build 66's smtg_target_add_plugin_resource attaches its custom
# command to the input SOURCE via MAIN_DEPENDENCY. A source can own at most
# one such command. Registering the same file on two modules therefore
# gives both Unix Makefiles/Ninja targets the first module's output.
# Use explicit output/target dependencies; keep the SDK checkout unmodified.
function(mhac_target_add_shared_resources target)
  if(SMTG_LINUX OR (SMTG_WIN AND SMTG_CREATE_BUNDLE_FOR_WINDOWS))
    get_target_property(package_path "${target}" SMTG_PLUGIN_PACKAGE_PATH)
    get_target_property(resource_path "${target}" SMTG_PLUGIN_PACKAGE_RESOURCES)
    set(outputs)
    foreach(input IN LISTS ARGN)
      get_filename_component(source "${input}" ABSOLUTE)
      get_filename_component(name "${input}" NAME)
      set(destination "${package_path}/${resource_path}/${name}")
      add_custom_command(
        OUTPUT "${destination}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${package_path}/${resource_path}"
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "${source}" "${destination}"
        DEPENDS "${source}"
        COMMENT "Copy ${target} shared resource ${name}"
        VERBATIM
      )
      list(APPEND outputs "${destination}")
    endforeach()
    add_custom_target("${target}_mhac_shared_resources" DEPENDS ${outputs})
    add_dependencies("${target}" "${target}_mhac_shared_resources")
  else()
    smtg_target_add_plugin_resources("${target}" RESOURCES ${ARGN})
  endif()
endfunction()
