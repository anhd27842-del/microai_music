cmake_minimum_required(VERSION 3.18)
project("musicrenderer" C CXX)

add_library(musicrenderer SHARED tsf_impl.cpp)
target_include_directories(musicrenderer PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
find_library(log-lib log)
target_link_libraries(musicrenderer ${log-lib})
