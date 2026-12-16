
#include "nbody.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define NUM_STEPS 20
#define TOLERANCE 1e-9

static const int32_t body_counts[] = {
    16, 64, 256
};

static const int32_t thread_counts[] = {
    1, 2, 4, 8, 16
};

static const SchedulingStrategy scheduling_strategies[] = {
    SCHED_STATIC_CONTIGUOUS,
    SCHED_STATIC_CYCLIC,
    SCHED_DYNAMIC,
    SCHED_GUIDED
};

static const LoopParallelizationStrategy loop_strategies[] = {
    LOOP_OUTER,
    LOOP_INNER,
    LOOP_COLLAPSED_2
};

static const int32_t chunk_sizes[] = {
    1, 4, 16
};

/* =========================================================
   INITIAL CONDITIONS
   ========================================================= */

static Body *create_initial_bodies(int32_t num_bodies)
{
    Body *bodies = malloc((size_t)num_bodies * sizeof(Body));

    if (bodies == NULL) {
        return NULL;
    }

    for (int32_t i = 0; i < num_bodies; ++i) {
        double value = (double)(i + 1);

        bodies[i].mass = 1.0 + 0.1 * value;

        bodies[i].position[0] = sin(value * 0.7) * 10.0;
        bodies[i].position[1] = cos(value * 0.5) * 10.0;
        bodies[i].position[2] = sin(value * 0.3) * 10.0;

        bodies[i].velocity[0] = cos(value * 0.2) * 0.1;
        bodies[i].velocity[1] = sin(value * 0.4) * 0.1;
        bodies[i].velocity[2] = cos(value * 0.6) * 0.1;
    }

    return bodies;
}

/* =========================================================
   CONFIGURATION
   ========================================================= */

static SimulationConfig create_config(
    int32_t num_bodies,
    int32_t num_threads,
    int32_t execution_mode,
    SchedulingStrategy scheduling_strategy,
    int32_t chunk_size,
    LoopParallelizationStrategy loop_strategy
)
{
    SimulationConfig config;

    memset(&config, 0, sizeof(config));

    config.num_bodies = num_bodies;
    config.num_steps = NUM_STEPS;
    config.num_threads = num_threads;
    config.execution_mode = execution_mode;

    config.dt = 0.001;

    config.record_history = 0;
    config.snapshot_interval = 1;

    config.scheduling_strategy = scheduling_strategy;
    config.scheduling_chunk_size = chunk_size;
    config.loop_strategy = loop_strategy;

    return config;
}

/* =========================================================
   NUMERICAL COMPARISON
   ========================================================= */

static int bodies_match(
    const Body *reference,
    const Body *candidate,
    int32_t num_bodies
)
{
    for (int32_t i = 0; i < num_bodies; ++i) {

        if (fabs(reference[i].mass - candidate[i].mass) > TOLERANCE) {
            return 0;
        }

        for (int axis = 0; axis < 3; ++axis) {

            if (fabs(
                reference[i].position[axis] -
                candidate[i].position[axis]
            ) > TOLERANCE) {
                return 0;
            }

            if (fabs(
                reference[i].velocity[axis] -
                candidate[i].velocity[axis]
            ) > TOLERANCE) {
                return 0;
            }
        }
    }

    return 1;
}

/* =========================================================
   SINGLE TEST
   ========================================================= */

static int run_single_test(
    int32_t num_bodies,
    int32_t num_threads,
    SchedulingStrategy scheduling_strategy,
    int32_t chunk_size,
    LoopParallelizationStrategy loop_strategy
)
{
    int passed = 0;

    Body *initial_bodies = NULL;
    Body *sequential_bodies = NULL;
    Body *parallel_bodies = NULL;

    Simulation *sequential_simulation = NULL;
    Simulation *parallel_simulation = NULL;

    NBodyResult result;

    SnapshotInfo sequential_info;
    SnapshotInfo parallel_info;

    initial_bodies = create_initial_bodies(num_bodies);

    sequential_bodies = malloc(
        (size_t)num_bodies * sizeof(Body)
    );

    parallel_bodies = malloc(
        (size_t)num_bodies * sizeof(Body)
    );

    if (
        initial_bodies == NULL ||
        sequential_bodies == NULL ||
        parallel_bodies == NULL
    ) {
        fprintf(stderr, "Memory allocation failed.\n");
        goto cleanup;
    }

    /* -----------------------------------------------------
       Create and run sequential reference simulation
       ----------------------------------------------------- */

    SimulationConfig sequential_config = create_config(
        num_bodies,
        1,
        NBODY_MODE_SEQUENTIAL,
        SCHED_STATIC_CONTIGUOUS,
        1,
        LOOP_OUTER
    );

    result = nbody_create(
        &sequential_config,
        initial_bodies,
        &sequential_simulation
    );

    if (result != NBODY_SUCCESS) {
        fprintf(stderr,
            "Sequential creation failed: %d\n", result);
        goto cleanup;
    }

    result = nbody_run(sequential_simulation);

    if (result != NBODY_SUCCESS) {
        fprintf(stderr,
            "Sequential execution failed: %d\n", result);
        goto cleanup;
    }

    /* -----------------------------------------------------
       Create and run parallel simulation
       ----------------------------------------------------- */

    SimulationConfig parallel_config = create_config(
        num_bodies,
        num_threads,
        NBODY_MODE_PARALLEL,
        scheduling_strategy,
        chunk_size,
        loop_strategy
    );

    result = nbody_create(
        &parallel_config,
        initial_bodies,
        &parallel_simulation
    );

    if (result != NBODY_SUCCESS) {
        fprintf(stderr,
            "Parallel creation failed: %d\n", result);
        goto cleanup;
    }

    result = nbody_run(parallel_simulation);

    if (result != NBODY_SUCCESS) {
        fprintf(stderr,
            "Parallel execution failed: %d\n", result);
        goto cleanup;
    }

    /* -----------------------------------------------------
       Verify final simulation status
       ----------------------------------------------------- */

    int32_t sequential_status;
    int32_t parallel_status;

    result = nbody_get_status(
        sequential_simulation,
        &sequential_status
    );

    if (result != NBODY_SUCCESS ||
        sequential_status != SIM_COMPLETED) {
        fprintf(stderr, "Sequential status check failed.\n");
        goto cleanup;
    }

    result = nbody_get_status(
        parallel_simulation,
        &parallel_status
    );

    if (result != NBODY_SUCCESS ||
        parallel_status != SIM_COMPLETED) {
        fprintf(stderr, "Parallel status check failed.\n");
        goto cleanup;
    }

    /* -----------------------------------------------------
       Verify completed steps
       ----------------------------------------------------- */

    SimulationStats sequential_stats;
    SimulationStats parallel_stats;

    result = nbody_get_stats(
        sequential_simulation,
        &sequential_stats
    );

    if (result != NBODY_SUCCESS) {
        fprintf(stderr, "Sequential stats retrieval failed.\n");
        goto cleanup;
    }

    result = nbody_get_stats(
        parallel_simulation,
        &parallel_stats
    );

    if (result != NBODY_SUCCESS) {
        fprintf(stderr, "Parallel stats retrieval failed.\n");
        goto cleanup;
    }

    if (
        sequential_stats.completed_steps != NUM_STEPS ||
        parallel_stats.completed_steps != NUM_STEPS
    ) {
        fprintf(stderr, "Completed steps mismatch.\n");
        goto cleanup;
    }

    /* -----------------------------------------------------
       Retrieve final snapshots

       out_info MUST NOT be NULL.
       ----------------------------------------------------- */

    result = nbody_copy_snapshot(
        sequential_simulation,
        sequential_bodies,
        num_bodies,
        &sequential_info
    );

    if (result != NBODY_SUCCESS) {
        fprintf(stderr,
            "Sequential snapshot failed: %d\n", result);
        goto cleanup;
    }

    result = nbody_copy_snapshot(
        parallel_simulation,
        parallel_bodies,
        num_bodies,
        &parallel_info
    );

    if (result != NBODY_SUCCESS) {
        fprintf(stderr,
            "Parallel snapshot failed: %d\n", result);
        goto cleanup;
    }

    /* -----------------------------------------------------
       Verify snapshot metadata
       ----------------------------------------------------- */

    if (
        sequential_info.step != NUM_STEPS ||
        parallel_info.step != NUM_STEPS
    ) {
        fprintf(stderr, "Snapshot step mismatch.\n");
        goto cleanup;
    }

    if (fabs(
        sequential_info.simulation_time -
        parallel_info.simulation_time
    ) > TOLERANCE) {
        fprintf(stderr, "Simulation time mismatch.\n");
        goto cleanup;
    }

    /* -----------------------------------------------------
       Compare sequential and parallel results
       ----------------------------------------------------- */

    if (!bodies_match(
        sequential_bodies,
        parallel_bodies,
        num_bodies
    )) {
        fprintf(stderr,
            "Numerical mismatch: bodies=%d threads=%d "
            "schedule=%d chunk=%d loop=%d\n",
            num_bodies,
            num_threads,
            (int)scheduling_strategy,
            chunk_size,
            (int)loop_strategy
        );

        goto cleanup;
    }

    passed = 1;

cleanup:

    if (sequential_simulation != NULL) {
        nbody_destroy(sequential_simulation);
    }

    if (parallel_simulation != NULL) {
        nbody_destroy(parallel_simulation);
    }

    free(initial_bodies);
    free(sequential_bodies);
    free(parallel_bodies);

    return passed;
}

/* =========================================================
   MAIN TEST
   ========================================================= */

int main(void)
{
    int total_tests = 0;
    int passed_tests = 0;

    const int body_count_size =
        (int)(sizeof(body_counts) / sizeof(body_counts[0]));

    const int thread_count_size =
        (int)(sizeof(thread_counts) / sizeof(thread_counts[0]));

    const int scheduling_size =
        (int)(sizeof(scheduling_strategies) /
              sizeof(scheduling_strategies[0]));

    const int loop_size =
        (int)(sizeof(loop_strategies) /
              sizeof(loop_strategies[0]));

    const int chunk_size_count =
        (int)(sizeof(chunk_sizes) / sizeof(chunk_sizes[0]));

    printf("\n========================================\n");
    printf(" PARALLEL SCALABILITY TESTS\n");
    printf("========================================\n");

    for (int b = 0; b < body_count_size; ++b) {

        int32_t num_bodies = body_counts[b];

        printf("\nTesting %d bodies...\n", num_bodies);

        for (int l = 0; l < loop_size; ++l) {

            LoopParallelizationStrategy loop_strategy =
                loop_strategies[l];

            for (int t = 0; t < thread_count_size; ++t) {

                int32_t num_threads = thread_counts[t];

                for (int s = 0; s < scheduling_size; ++s) {

                    SchedulingStrategy scheduling_strategy =
                        scheduling_strategies[s];

                    int chunks_to_test =
                        scheduling_strategy ==
                        SCHED_STATIC_CONTIGUOUS
                            ? 1
                            : chunk_size_count;

                    for (int c = 0; c < chunks_to_test; ++c) {

                        int32_t chunk_size =
                            scheduling_strategy ==
                            SCHED_STATIC_CONTIGUOUS
                                ? 1
                                : chunk_sizes[c];

                        ++total_tests;

                        int success = run_single_test(
                            num_bodies,
                            num_threads,
                            scheduling_strategy,
                            chunk_size,
                            loop_strategy
                        );

                        if (success) {
                            ++passed_tests;
                        } else {
                            printf(
                                "FAILED: bodies=%d threads=%d "
                                "schedule=%d chunk=%d loop=%d\n",
                                num_bodies,
                                num_threads,
                                (int)scheduling_strategy,
                                chunk_size,
                                (int)loop_strategy
                            );
                        }
                    }
                }
            }
        }
    }

    printf("\n========================================\n");
    printf(" SCALABILITY TEST SUMMARY\n");
    printf("========================================\n");

    printf("Total tests : %d\n", total_tests);
    printf("Passed      : %d\n", passed_tests);
    printf("Failed      : %d\n", total_tests - passed_tests);

    if (passed_tests == total_tests) {
        printf("\nALL %d SCALABILITY TESTS PASSED.\n",
            total_tests);
        return EXIT_SUCCESS;
    }

    printf("\nSOME SCALABILITY TESTS FAILED.\n");
    return EXIT_FAILURE;
}
