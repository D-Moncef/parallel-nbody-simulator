cmake_minimum_required(VERSION 3.15)

project(ParallelNBodySimulator LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_executable(nbody
    engine/src/main.c
)

target_compile_options(nbody PRIVATE
    -Wall
    -Wextra
    -Wpedantic
)