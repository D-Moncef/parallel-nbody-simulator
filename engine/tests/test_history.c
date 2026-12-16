#include "nbody.h"

#include <stdio.h>
#include <math.h>

#define CHECK(condition, message)           \
    do {                                    \
        if (!(condition)) {                 \
            printf("TEST FAILED: %s\n", message); \
            nbody_destroy(simulation);      \
            return 1;                       \
        }                                   \
    } while (0)

int main(void)
{
    SimulationConfig config = {
        .num_bodies = 2,
        .num_steps = 100,
        .num_threads = 4,
        .execution_mode = NBODY_MODE_PARALLEL,
        .dt = 0.001,
        .record_history = 1,
        .snapshot_interval = 10,

        .scheduling_strategy = SCHED_STATIC_CONTIGUOUS,
        .scheduling_chunk_size = 1,
        .loop_strategy = LOOP_OUTER
    };

    Body initial_bodies[2] = {
        {
            .mass = 1.0,
            .position = {-1.0, 0.0, 0.0},
            .velocity = {0.0, 0.0, 0.0}
        },
        {
            .mass = 1.0,
            .position = {1.0, 0.0, 0.0},
            .velocity = {0.0, 0.0, 0.0}
        }
    };

    Simulation *simulation = NULL;

    /* Create simulation. */
    NBodyResult result = nbody_create(
        &config,
        initial_bodies,
        &simulation
    );

    if (result != NBODY_SUCCESS) {
        printf("TEST FAILED: simulation creation\n");
        return 1;
    }

    /* Check initial snapshot. */
    int32_t snapshot_count = 0;

    result = nbody_get_snapshot_count(
        simulation,
        &snapshot_count
    );

    CHECK(result == NBODY_SUCCESS, "getting initial snapshot count");
    CHECK(snapshot_count == 1, "initial snapshot count should be 1");

    Body buffer[2];
    SnapshotInfo info;

    result = nbody_copy_recorded_snapshot(
        simulation,
        0,
        buffer,
        2,
        &info
    );

    CHECK(result == NBODY_SUCCESS, "retrieving initial snapshot");
    CHECK(info.step == 0, "initial snapshot should be at step 0");
    CHECK(fabs(buffer[0].position[0] - (-1.0)) < 1e-9,
          "initial body 0 position");
    CHECK(fabs(buffer[1].position[0] - 1.0) < 1e-9,
          "initial body 1 position");

    printf("Initial snapshot test passed.\n");

    /* Run simulation. */
    result = nbody_run(simulation);

    CHECK(result == NBODY_SUCCESS, "running simulation");

    /* Check total snapshot count. */
    result = nbody_get_snapshot_count(
        simulation,
        &snapshot_count
    );

    CHECK(result == NBODY_SUCCESS, "getting final snapshot count");
    CHECK(snapshot_count == 11, "expected 11 snapshots");

    printf("Snapshot count test passed: %d snapshots.\n",
           snapshot_count);

    /* Check a periodic snapshot at step 10. */
    result = nbody_copy_recorded_snapshot(
        simulation,
        1,
        buffer,
        2,
        &info
    );

    CHECK(result == NBODY_SUCCESS, "retrieving step 10 snapshot");
    CHECK(info.step == 10, "snapshot index 1 should be step 10");

    printf("Periodic snapshot test passed.\n");

    /* Check final snapshot at step 100. */
    result = nbody_copy_recorded_snapshot(
        simulation,
        10,
        buffer,
        2,
        &info
    );

    CHECK(result == NBODY_SUCCESS, "retrieving final snapshot");
    CHECK(info.step == 100, "final snapshot should be step 100");

    printf("Final snapshot test passed.\n");

    /* Reset simulation. */
    result = nbody_reset(simulation);

    CHECK(result == NBODY_SUCCESS, "resetting simulation");

    result = nbody_get_snapshot_count(
        simulation,
        &snapshot_count
    );

    CHECK(result == NBODY_SUCCESS, "getting snapshot count after reset");
    CHECK(snapshot_count == 1, "reset should leave one initial snapshot");

    result = nbody_copy_recorded_snapshot(
        simulation,
        0,
        buffer,
        2,
        &info
    );

    CHECK(result == NBODY_SUCCESS, "retrieving snapshot after reset");
    CHECK(info.step == 0, "reset snapshot should be at step 0");
    CHECK(fabs(buffer[0].position[0] - (-1.0)) < 1e-9,
          "body 0 should return to original position");
    CHECK(fabs(buffer[1].position[0] - 1.0) < 1e-9,
          "body 1 should return to original position");

    printf("Reset history test passed.\n");

    nbody_destroy(simulation);

    printf("\nALL HISTORY TESTS PASSED.\n");

    return 0;
}