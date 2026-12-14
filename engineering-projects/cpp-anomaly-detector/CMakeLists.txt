cmake_minimum_required(VERSION 3.16)
project(anomaly_detector LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(MSVC)
  add_compile_options(/W4)
else()
  add_compile_options(-Wall -Wextra -Wpedantic -O2)
endif()

add_executable(anomaly_detector src/main.cpp)
target_include_directories(anomaly_detector PRIVATE include)

enable_testing()
add_executable(test_anomaly tests/test_anomaly.cpp)
target_include_directories(test_anomaly PRIVATE include)
add_test(NAME anomaly_tests COMMAND test_anomaly)
