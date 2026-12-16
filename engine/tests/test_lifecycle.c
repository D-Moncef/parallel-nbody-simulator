
#include "nbody.h"

#include <pthread.h>
#include <stdio.h>
#include <time.h>

/* =========================================================
   TEST CONFIGURATION
   ========================================================= */

#define TEST_NUM_STEPS 100000000
#define TEST_TIMEOUT_SECONDS 10

/* =========================================================
   THREAD CONTEXT
   ========================================================= */

typedef struct {
    Simulation *simulation;
    NBodyResult result;

    pthread_mutex_t finished_mutex;
    int finished;
} RunContext;

/* =========================================================
   RUN SIMULATION IN A SEPARATE THREAD
   ========================================================= */

static void *run_simulation(void *arg)
{
    RunContext *context = (RunContext *)arg;

    context->result = nbody_run(context->simulation);

    pthread_mutex_lock(&context->finished_mutex);
    context->finished = 1;
    pthread_mutex_unlock(&context->finished_mutex);

    return NULL;
}

/* =========================================================
   CHECK WHETHER THE RUN THREAD HAS FINISHED
   ========================================================= */

static int is_finished(RunContext *context)
{
    int finished;

    pthread_mutex_lock(&context->finished_mutex);
    finished = context->finished;
    pthread_mutex_unlock(&context->finished_mutex);

    return finished;
}

/* =========================================================
   WAIT FOR A SIMULATION STATUS
   ========================================================= */

static int wait_for_status(
    Simulation *simulation,
    RunContext *context,
    int expected_status)
{
    struct timespec delay = {
        .tv_sec = 0,
        .tv_nsec = 10000000
    };

    for (int i = 0; i < TEST_TIMEOUT_SECONDS * 100; i++) {
        int32_t status;

        if (nbody_get_status(simulation, &status) != NBODY_SUCCESS) {
            return 0;
        }

        if (status == expected_status) {
            return 1;
        }

        if (is_finished(context)) {
            return 0;
        }

        nanosleep(&delay, NULL);
    }

    return 0;
}

/* =========================================================
   MAIN TEST
   ========================================================= */

int main(void)
{
    Simulation *simulation = NULL;
    pthread_t runner;
    int runner_created = 0;
    int test_failed = 0;
    int mutex_initialized = 0;

    /* -----------------------------------------------------
       1. INITIAL BODIES
       ----------------------------------------------------- */

    Body bodies[2] = {
        {
            .mass = 1.0,
            .position = {-1.0, 0.0, 0.0},
            .velocity = {0.0, 0.1, 0.0}
        },
        {
            .mass = 1.0,
            .position = {1.0, 0.0, 0.0},
            .velocity = {0.0, -0.1, 0.0}
        }
    };

    /* -----------------------------------------------------
       2. SIMULATION CONFIGURATION
       ----------------------------------------------------- */

    SimulationConfig config = {
        .num_bodies = 2,
        .num_steps = TEST_NUM_STEPS,
        .num_threads = 1,

        .execution_mode = NBODY_MODE_SEQUENTIAL,

        .dt = 0.001,

        .record_history = 1,
        .snapshot_interval = 1000,

        .scheduling_strategy = SCHED_STATIC_CONTIGUOUS,
        .scheduling_chunk_size = 1,

        .loop_strategy = LOOP_OUTER
    };

    printf("\n====================================\n");
    printf("       LIFECYCLE TEST\n");
    printf("====================================\n");

    /* -----------------------------------------------------
       3. CREATE SIMULATION
       ----------------------------------------------------- */

    printf("\n[1] Creating simulation...\n");

    NBodyResult result = nbody_create(
        &config,
        bodies,
        &simulation
    );

    if (result != NBODY_SUCCESS) {
        printf("FAILED: nbody_create returned %d\n", result);
        return 1;
    }

    printf("PASSED: Simulation created.\n");

    /* -----------------------------------------------------
       4. INITIALIZE TEST THREAD CONTEXT
       ----------------------------------------------------- */

    RunContext context = {
        .simulation = simulation,
        .result = NBODY_ERROR_INTERNAL,
        .finished = 0
    };

    if (pthread_mutex_init(&context.finished_mutex, NULL) != 0) {
        printf("FAILED: Could not initialize test mutex.\n");
        nbody_destroy(simulation);
        return 1;
    }

    mutex_initialized = 1;

    /* -----------------------------------------------------
       5. START SIMULATION IN BACKGROUND THREAD
       ----------------------------------------------------- */

    printf("\n[2] Starting simulation...\n");

    if (pthread_create(
            &runner,
            NULL,
            run_simulation,
            &context) != 0) {

        printf("FAILED: Could not create runner thread.\n");
        test_failed = 1;
        goto cleanup;
    }

    runner_created = 1;

    if (!wait_for_status(simulation, &context, SIM_RUNNING)) {
        printf("FAILED: Simulation did not enter RUNNING state.\n");
        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Simulation is RUNNING.\n");

    /* -----------------------------------------------------
       6. PAUSE SIMULATION
       ----------------------------------------------------- */

    printf("\n[3] Pausing simulation...\n");

    result = nbody_pause(simulation);

    if (result != NBODY_SUCCESS) {
        printf("FAILED: nbody_pause returned %d\n", result);
        test_failed = 1;
        goto cleanup;
    }

    int32_t status;

    result = nbody_get_status(simulation, &status);

    if (result != NBODY_SUCCESS || status != SIM_PAUSED) {
        printf("FAILED: Simulation did not enter PAUSED state.\n");
        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Simulation is PAUSED.\n");

    /* -----------------------------------------------------
       7. RESUME SIMULATION
       ----------------------------------------------------- */

    printf("\n[4] Resuming simulation...\n");

    result = nbody_resume(simulation);

    if (result != NBODY_SUCCESS) {
        printf("FAILED: nbody_resume returned %d\n", result);
        test_failed = 1;
        goto cleanup;
    }

    result = nbody_get_status(simulation, &status);

    if (result != NBODY_SUCCESS || status != SIM_RUNNING) {
        printf("FAILED: Simulation did not return to RUNNING state.\n");
        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Simulation resumed.\n");

    /* -----------------------------------------------------
       8. STOP SIMULATION
       ----------------------------------------------------- */

    printf("\n[5] Stopping simulation...\n");

    result = nbody_stop(simulation);

    if (result != NBODY_SUCCESS) {
        printf("FAILED: nbody_stop returned %d\n", result);
        test_failed = 1;
        goto cleanup;
    }

    result = nbody_get_status(simulation, &status);

    if (result != NBODY_SUCCESS || status != SIM_STOPPED) {
        printf("FAILED: Simulation did not enter STOPPED state.\n");
        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Simulation stopped.\n");

    /* -----------------------------------------------------
       9. JOIN RUNNER THREAD
       ----------------------------------------------------- */

    printf("\n[6] Waiting for runner thread...\n");

    if (pthread_join(runner, NULL) != 0) {
        printf("FAILED: Could not join runner thread.\n");
        runner_created = 0;
        test_failed = 1;
        goto cleanup;
    }

    runner_created = 0;

    if (context.result != NBODY_SUCCESS) {
        printf("FAILED: nbody_run returned %d\n", context.result);
        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Runner thread finished successfully.\n");

    /* -----------------------------------------------------
       10. RESET SIMULATION
       ----------------------------------------------------- */

    printf("\n[7] Resetting simulation...\n");

    result = nbody_reset(simulation);

    if (result != NBODY_SUCCESS) {
        printf("FAILED: nbody_reset returned %d\n", result);
        test_failed = 1;
        goto cleanup;
    }

    result = nbody_get_status(simulation, &status);

    if (result != NBODY_SUCCESS || status != SIM_READY) {
        printf("FAILED: Simulation did not return to READY state.\n");
        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Simulation reset to READY.\n");

    /* -----------------------------------------------------
       11. VERIFY RESET STATISTICS
       ----------------------------------------------------- */

    printf("\n[8] Checking reset statistics...\n");

    SimulationStats stats;

    result = nbody_get_stats(simulation, &stats);

    if (result != NBODY_SUCCESS) {
        printf("FAILED: nbody_get_stats returned %d\n", result);
        test_failed = 1;
        goto cleanup;
    }

    if (stats.completed_steps != 0) {
        printf(
            "FAILED: Expected 0 completed steps, got %d.\n",
            stats.completed_steps
        );

        test_failed = 1;
        goto cleanup;
    }

    printf("PASSED: Completed steps reset to zero.\n");

    /* -----------------------------------------------------
       12. CLEANUP
       ----------------------------------------------------- */

cleanup:

    /*
     * If the runner is still active, request a stop before
     * joining it. Do not destroy the simulation while the
     * runner thread might still be using it.
     */

    if (runner_created) {
        if (nbody_get_status(simulation, &status) == NBODY_SUCCESS) {
            if (status == SIM_RUNNING || status == SIM_PAUSED) {
                nbody_stop(simulation);
            }
        }

        pthread_join(runner, NULL);
        runner_created = 0;
    }

    if (simulation != NULL) {
        nbody_destroy(simulation);
        simulation = NULL;
    }

    if (mutex_initialized) {
        pthread_mutex_destroy(&context.finished_mutex);
    }

    /* -----------------------------------------------------
       FINAL RESULT
       ----------------------------------------------------- */

    printf("\n====================================\n");

    if (test_failed) {
        printf("       LIFECYCLE TEST FAILED\n");
    } else {
        printf("       LIFECYCLE TEST PASSED\n");
    }

    printf("====================================\n");

    return test_failed ? 1 : 0;
}
