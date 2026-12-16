
#include "nbody.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define NUM_BODIES 4
#define NUM_STEPS 100
#define TOLERANCE 1e-10

#define NUM_THREAD_CONFIGS 6
#define NUM_CHUNK_CONFIGS 3

static const int32_t thread_counts[NUM_THREAD_CONFIGS] = {
    1, 2, 4, 6, 8, 16
};

static const int32_t chunk_sizes[NUM_CHUNK_CONFIGS] = {
    1, 2, 4
};

static const SchedulingStrategy scheduling_strategies[] = {
    SCHED_STATIC_CONTIGUOUS,
    SCHED_STATIC_CYCLIC,
    SCHED_DYNAMIC,
    SCHED_GUIDED
};

#define NUM_SCHEDULING_STRATEGIES \
    (sizeof(scheduling_strategies) / sizeof(scheduling_strategies[0]))

static const LoopParallelizationStrategy loop_strategies[] = {
    LOOP_OUTER,
    LOOP_INNER,
    LOOP_COLLAPSED_2
};

#define NUM_LOOP_STRATEGIES \
    (sizeof(loop_strategies) / sizeof(loop_strategies[0]))


/* =========================================================
   STRATEGY NAMES
   ========================================================= */

static const char *get_strategy_name(SchedulingStrategy strategy)
{
    switch (strategy) {
        case SCHED_STATIC_CONTIGUOUS:
            return "STATIC_CONTIGUOUS";

        case SCHED_STATIC_CYCLIC:
            return "STATIC_CYCLIC";

        case SCHED_DYNAMIC:
            return "DYNAMIC";

        case SCHED_GUIDED:
            return "GUIDED";

        default:
            return "UNKNOWN";
    }
}


static const char *get_loop_strategy_name(
    LoopParallelizationStrategy strategy
)
{
    switch (strategy) {
        case LOOP_OUTER:
            return "LOOP_OUTER";

        case LOOP_INNER:
            return "LOOP_INNER";

        case LOOP_COLLAPSED_2:
            return "LOOP_COLLAPSED_2";

        default:
            return "UNKNOWN";
    }
}


/* =========================================================
   NUMERICAL COMPARISON
   ========================================================= */

static int compare_bodies(
    const Body *reference,
    const Body *candidate
)
{
    for (int32_t i = 0; i < NUM_BODIES; i++) {

        if (fabs(reference[i].mass - candidate[i].mass) > TOLERANCE) {
            printf("Mass mismatch: body %d\n", i);
            return 0;
        }

        for (int axis = 0; axis < 3; axis++) {

            if (fabs(reference[i].position[axis] -
                      candidate[i].position[axis]) > TOLERANCE) {

                printf("Position mismatch: body %d, axis %d\n",
                       i, axis);
                return 0;
            }

            if (fabs(reference[i].velocity[axis] -
                      candidate[i].velocity[axis]) > TOLERANCE) {

                printf("Velocity mismatch: body %d, axis %d\n",
                       i, axis);
                return 0;
            }
        }
    }

    return 1;
}


/* =========================================================
   RUN ONE PARALLEL CONFIGURATION
   ========================================================= */

static int run_parallel_test(
    const Body *initial_bodies,
    const SimulationConfig *base_config,
    const Body *reference_bodies,
    int32_t num_threads,
    SchedulingStrategy strategy,
    int32_t chunk_size,
    LoopParallelizationStrategy loop_strategy
)
{
    SimulationConfig config = *base_config;

    config.execution_mode = NBODY_MODE_PARALLEL;
    config.num_threads = num_threads;
    config.scheduling_strategy = strategy;
    config.scheduling_chunk_size = chunk_size;
    config.loop_strategy = loop_strategy;

    Simulation *simulation = NULL;

    NBodyResult result = nbody_create(
        &config,
        initial_bodies,
        &simulation
    );

    if (result != NBODY_SUCCESS) {

        printf(
            "Creation failed: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d, error=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size,
            result
        );

        return 0;
    }

    result = nbody_run(simulation);

    if (result != NBODY_SUCCESS) {

        printf(
            "Execution failed: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d, error=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size,
            result
        );

        nbody_destroy(simulation);
        return 0;
    }

    int32_t status;
    SimulationStats stats;

    if (nbody_get_status(simulation, &status) != NBODY_SUCCESS ||
        nbody_get_stats(simulation, &stats) != NBODY_SUCCESS) {

        printf(
            "Could not retrieve results: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size
        );

        nbody_destroy(simulation);
        return 0;
    }

    if (status != SIM_COMPLETED ||
        stats.completed_steps != NUM_STEPS ||
        stats.total_steps != NUM_STEPS) {

        printf(
            "Incorrect final state: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size
        );

        nbody_destroy(simulation);
        return 0;
    }

    Body parallel_bodies[NUM_BODIES];
    SnapshotInfo snapshot_info;

    result = nbody_copy_snapshot(
        simulation,
        parallel_bodies,
        NUM_BODIES,
        &snapshot_info
    );

    if (result != NBODY_SUCCESS) {

        printf(
            "Snapshot retrieval failed: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size
        );

        nbody_destroy(simulation);
        return 0;
    }

    if (snapshot_info.step != NUM_STEPS) {

        printf(
            "Incorrect final snapshot step: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size
        );

        nbody_destroy(simulation);
        return 0;
    }

    if (!compare_bodies(reference_bodies, parallel_bodies)) {

        printf(
            "Numerical comparison failed: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size
        );

        nbody_destroy(simulation);
        return 0;
    }

    int32_t snapshot_count;

    if (nbody_get_snapshot_count(
            simulation, &snapshot_count) != NBODY_SUCCESS ||
        snapshot_count != 11) {

        printf(
            "History test failed: loop=%s, strategy=%s, "
            "threads=%d, chunk=%d\n",
            get_loop_strategy_name(loop_strategy),
            get_strategy_name(strategy),
            num_threads,
            chunk_size
        );

        nbody_destroy(simulation);
        return 0;
    }

    printf(
        "PASS: %-18s %-18s threads=%2d chunk=%d\n",
        get_loop_strategy_name(loop_strategy),
        get_strategy_name(strategy),
        num_threads,
        chunk_size
    );

    nbody_destroy(simulation);

    return 1;
}


/* =========================================================
   MAIN TEST
   ========================================================= */

int main(void)
{
    printf(
        "Testing parallel execution across loop and "
        "scheduling strategies...\n"
    );

    Body initial_bodies[NUM_BODIES] = {
        {
            .mass = 1.0,
            .position = {-1.0, 0.0, 0.0},
            .velocity = {0.0, 0.1, 0.0}
        },
        {
            .mass = 2.0,
            .position = {1.0, 0.0, 0.0},
            .velocity = {0.0, -0.1, 0.0}
        },
        {
            .mass = 1.5,
            .position = {0.0, 1.5, 0.0},
            .velocity = {-0.1, 0.0, 0.0}
        },
        {
            .mass = 0.8,
            .position = {0.0, -1.5, 0.0},
            .velocity = {0.1, 0.0, 0.0}
        }
    };

    SimulationConfig config = {
        .num_bodies = NUM_BODIES,
        .num_steps = NUM_STEPS,
        .num_threads = 1,
        .execution_mode = NBODY_MODE_SEQUENTIAL,
        .dt = 0.001,
        .record_history = 1,
        .snapshot_interval = 10,

        .scheduling_strategy = SCHED_STATIC_CONTIGUOUS,
        .scheduling_chunk_size = 1,
        .loop_strategy = LOOP_OUTER
    };

    /*
     * Generate the sequential reference result.
     *
     * All three parallel loop strategies will be
     * compared against this same reference.
     */

    Simulation *sequential_simulation = NULL;

    NBodyResult result = nbody_create(
        &config,
        initial_bodies,
        &sequential_simulation
    );

    if (result != NBODY_SUCCESS) {

        printf("Sequential creation failed: %d\n", result);
        return EXIT_FAILURE;
    }

    result = nbody_run(sequential_simulation);

    if (result != NBODY_SUCCESS) {

        printf("Sequential execution failed: %d\n", result);

        nbody_destroy(sequential_simulation);
        return EXIT_FAILURE;
    }

    Body reference_bodies[NUM_BODIES];
    SnapshotInfo reference_info;

    result = nbody_copy_snapshot(
        sequential_simulation,
        reference_bodies,
        NUM_BODIES,
        &reference_info
    );

    if (result != NBODY_SUCCESS) {

        printf("Could not retrieve sequential reference.\n");

        nbody_destroy(sequential_simulation);
        return EXIT_FAILURE;
    }

    nbody_destroy(sequential_simulation);


    /* =====================================================
       TEST ALL CONFIGURATIONS
       ===================================================== */

    int total_tests = 0;

    /*
     * Test all three loop parallelization strategies.
     */

    for (size_t loop_index = 0;
         loop_index < NUM_LOOP_STRATEGIES;
         loop_index++) {

        LoopParallelizationStrategy loop_strategy =
            loop_strategies[loop_index];

        printf(
            "\n========================================\n"
            "Testing %s\n"
            "========================================\n\n",
            get_loop_strategy_name(loop_strategy)
        );

        /*
         * Test every scheduling strategy.
         */

        for (size_t strategy_index = 0;
             strategy_index < NUM_SCHEDULING_STRATEGIES;
             strategy_index++) {

            SchedulingStrategy strategy =
                scheduling_strategies[strategy_index];

            /*
             * STATIC_CONTIGUOUS does not use chunk size.
             *
             * The other strategies test chunk sizes
             * 1, 2, and 4.
             */

            int chunk_tests =
                (strategy == SCHED_STATIC_CONTIGUOUS)
                    ? 1
                    : NUM_CHUNK_CONFIGS;

            /*
             * Test every thread count.
             */

            for (int thread_index = 0;
                 thread_index < NUM_THREAD_CONFIGS;
                 thread_index++) {

                int32_t num_threads =
                    thread_counts[thread_index];

                /*
                 * Test applicable chunk sizes.
                 */

                for (int chunk_index = 0;
                     chunk_index < chunk_tests;
                     chunk_index++) {

                    int32_t chunk_size =
                        (strategy == SCHED_STATIC_CONTIGUOUS)
                            ? 1
                            : chunk_sizes[chunk_index];

                    total_tests++;

                    if (!run_parallel_test(
                            initial_bodies,
                            &config,
                            reference_bodies,
                            num_threads,
                            strategy,
                            chunk_size,
                            loop_strategy)) {

                        printf(
                            "\nTEST FAILED after %d configurations.\n",
                            total_tests
                        );

                        return EXIT_FAILURE;
                    }
                }
            }
        }
    }

    printf(
        "\nALL %d PARALLEL CONFIGURATION TESTS PASSED.\n",
        total_tests
    );

    return EXIT_SUCCESS;
}
