cmake_minimum_required(VERSION 3.22.1)
project(musicviz VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

option(MUSICVIZ_BUILD_CLI "Build the host CLI / integration example" ON)
option(MUSICVIZ_BUILD_TESTS "Build the CTest smoke tests" ON)

add_library(musicviz SHARED
  src/musicviz.cpp
  src/audio_features.cpp
  src/fft.cpp
  src/image.cpp
  src/scene.cpp
  src/scene_glass.cpp
  src/scene_spectrum.cpp
)
target_include_directories(musicviz
  PUBLIC  ${CMAKE_CURRENT_SOURCE_DIR}/include
  PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_compile_definitions(musicviz PRIVATE MUSICVIZ_BUILD=1)
target_compile_features(musicviz PUBLIC cxx_std_17)
target_compile_options(musicviz PRIVATE -O3 -fno-math-errno -Wall -Wextra -Wno-unused-parameter)
if(NOT MSVC)
  target_compile_options(musicviz PRIVATE -fvisibility=hidden)
endif()
if(CMAKE_SYSTEM_PROCESSOR MATCHES "aarch64|arm64|ARM64")
  target_compile_definitions(musicviz PRIVATE MUSICVIZ_NEON=1)
endif()
if(ANDROID)
  # NDK r26d: make the shared object compatible with 16 KB page-size devices.
  target_link_options(musicviz PRIVATE "-Wl,-z,max-page-size=16384")
endif()
if(UNIX AND NOT APPLE)
  target_link_libraries(musicviz PRIVATE m)
endif()

if(MUSICVIZ_BUILD_CLI)
  add_executable(musicviz_cli
    tools/musicviz_cli.cpp
    tools/wav_reader.cpp)
  target_link_libraries(musicviz_cli PRIVATE musicviz)
  target_compile_options(musicviz_cli PRIVATE -O3 -Wall -Wextra)
  if(ANDROID)
    target_link_options(musicviz_cli PRIVATE "-Wl,-z,max-page-size=16384")
  endif()
endif()

if(MUSICVIZ_BUILD_TESTS)
  include(CTest)
  add_executable(musicviz_test tests/test_api.cpp)
  target_link_libraries(musicviz_test PRIVATE musicviz)
  target_compile_options(musicviz_test PRIVATE -O2 -Wall -Wextra)
  add_test(NAME musicviz_api COMMAND musicviz_test)
endif()

install(TARGETS musicviz
  LIBRARY DESTINATION lib
  ARCHIVE DESTINATION lib
  RUNTIME DESTINATION bin)
install(DIRECTORY include/ DESTINATION include)
