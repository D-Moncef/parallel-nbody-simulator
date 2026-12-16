
cmake_minimum_required(VERSION 3.15)

project(ParallelNBodySimulator
    VERSION 1.0
    LANGUAGES C
)

# ---------------------------------------
# Project configuration
# ---------------------------------------

find_package(Threads REQUIRED)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

# ---------------------------------------
# N-Body shared library
# ---------------------------------------

add_library(nbody SHARED

    engine/src/simulation.c
    engine/src/validation.c
    engine/src/physics.c
    engine/src/sequential.c
    engine/src/synchronization.c
    engine/src/parallel.c
)

# Public and private include directories.
target_include_directories(nbody

    PUBLIC
        ${CMAKE_CURRENT_SOURCE_DIR}/engine/include

    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/engine/src

)

# Export macro used when building the library.
target_compile_definitions(nbody PRIVATE NBODY_BUILD)

# The engine uses Pthreads.
target_link_libraries(nbody PRIVATE Threads::Threads)

# Enable useful compiler warnings.
if(MSVC)

    target_compile_options(nbody PRIVATE /W4)

else()

    target_compile_options(nbody PRIVATE
        -Wall
        -Wextra
        -Wpedantic
    )

endif()

# Link the math library on Unix-like platforms.
if(UNIX AND NOT APPLE)

    target_link_libraries(nbody PRIVATE m)

endif()

# ---------------------------------------
# Sequential engine test
# ---------------------------------------

add_executable(test_sequential
    engine/tests/test_sequential.c
)

target_include_directories(test_sequential PRIVATE
    engine/include
    engine/src
)

target_link_libraries(test_sequential PRIVATE nbody)

# ---------------------------------------
# Public API test
# ---------------------------------------

add_executable(test_public_api
    engine/tests/test_public_api.c
)

target_link_libraries(test_public_api PRIVATE nbody)

# ---------------------------------------
# History recording test
# ---------------------------------------

add_executable(test_history
    engine/tests/test_history.c
)

target_link_libraries(test_history PRIVATE nbody)

# ---------------------------------------
# Synchronization test
# ---------------------------------------

add_executable(
    test_synchronization
    engine/tests/test_synchronization.c
    engine/src/synchronization.c
)

target_include_directories(
    test_synchronization
    PRIVATE
        engine/include
        engine/src
)

target_link_libraries(
    test_synchronization
    PRIVATE Threads::Threads
)

# ---------------------------------------
# Parallel initialization test
# ---------------------------------------

add_executable(
    test_parallel_initialization
    engine/tests/test_parallel_initialization.c
)

target_include_directories(
    test_parallel_initialization
    PRIVATE
        engine/include
        engine/src
)

target_link_libraries(
    test_parallel_initialization
    PRIVATE nbody
)

# ---------------------------------------
# Parallel execution test
# ---------------------------------------

add_executable(test_parallel_execution
    engine/tests/test_parallel_execution.c
)

target_link_libraries(
    test_parallel_execution
    PRIVATE nbody
)

# ---------------------------------------
# Parallel scalability test
# ---------------------------------------

add_executable(test_parallel_scalability
    engine/tests/test_parallel_scalability.c
)

target_link_libraries(
    test_parallel_scalability
    PRIVATE nbody
)

# ---------------------------------------
# Lifecycle test
# ---------------------------------------

add_executable(test_lifecycle
    engine/tests/test_lifecycle.c
)

target_link_libraries(
    test_lifecycle
    PRIVATE
        nbody
        Threads::Threads
)
