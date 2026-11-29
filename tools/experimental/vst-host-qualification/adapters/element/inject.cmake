# SPDX-License-Identifier: GPL-3.0-or-later
# CMAKE_PROJECT_element_INCLUDE is evaluated during project(). Delay the target
# until Element has defined kv::element. No upstream file is edited.
if(NOT MHAC_ELEMENT_ADAPTER_CMAKE)
  message(FATAL_ERROR "MHAC_ELEMENT_ADAPTER_CMAKE is required")
endif()
cmake_language(DEFER CALL include "${MHAC_ELEMENT_ADAPTER_CMAKE}")
