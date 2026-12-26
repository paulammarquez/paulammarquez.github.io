cmake_minimum_required(VERSION 3.22)
project(PMMastering VERSION 2.0.0)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "")

# JUCE: carpeta local ../JUCE o descarga automática
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/JUCE/CMakeLists.txt")
  add_subdirectory(JUCE)
else()
  include(FetchContent)
  FetchContent_Declare(JUCE GIT_REPOSITORY https://github.com/juce-framework/JUCE.git GIT_TAG 8.0.4 GIT_SHALLOW ON)
  FetchContent_MakeAvailable(JUCE)
endif()

if(APPLE)
  set(PAU_FORMATS VST3 AU)
else()
  set(PAU_FORMATS VST3)
endif()

function(pau_plugin target name code source)
  juce_add_plugin(${target}
    COMPANY_NAME "PM"
    PRODUCT_NAME "${name}"
    BUNDLE_ID "com.pm.${target}"
    PLUGIN_MANUFACTURER_CODE Paum
    PLUGIN_CODE ${code}
    FORMATS ${PAU_FORMATS}
    IS_SYNTH FALSE NEEDS_MIDI_INPUT FALSE NEEDS_MIDI_OUTPUT FALSE
    VST3_CATEGORIES Fx
    AU_MAIN_TYPE kAudioUnitType_Effect
    COPY_PLUGIN_AFTER_BUILD FALSE)
  target_sources(${target} PRIVATE ${source})
  target_compile_definitions(${target} PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0)
  target_link_libraries(${target} PRIVATE juce::juce_audio_utils juce::juce_audio_formats
    PUBLIC juce::juce_recommended_config_flags juce::juce_recommended_lto_flags juce::juce_recommended_warning_flags)
endfunction()

pau_plugin(PauMixTrack "PM Mastering Track" Pmtr Source/Track.cpp)
pau_plugin(PauMixMaster "PM Mastering" Pmms Source/Master.cpp)

option(PAU_TESTS "Build offline tests" OFF)
if(PAU_TESTS)
  foreach(t PauMixTrack PauMixMaster)
    add_executable(test_${t} test/test.cpp)
    target_link_libraries(test_${t} PRIVATE ${t} juce::juce_audio_processors juce::juce_audio_formats juce::juce_gui_extra)
    target_compile_definitions(test_${t} PRIVATE JUCE_STANDALONE_APPLICATION=1)
  endforeach()
endif()
