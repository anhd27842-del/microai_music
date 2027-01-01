cmake_minimum_required(VERSION 3.22.1)
project(tsf_midi LANGUAGES CXX)

add_library(tsf_midi SHARED tsf_impl.cpp)

target_include_directories(tsf_midi PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})

find_library(log-lib log)
target_link_libraries(tsf_midi ${log-lib})
