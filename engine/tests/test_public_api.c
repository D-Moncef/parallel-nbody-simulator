
#include "nbody.h"

#include <stdio.h>

int main(void)
{
    Body bodies[2] = {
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

    Simulation *simulation = NULL;

    NBodyResult result = nbody_create(
        &config, bodies, &simulation
    );

    if (result != NBODY_SUCCESS) {
        printf("Creation failed: %d\n", result);
        return 1;
    }

    /* Run the simulation. */
    result = nbody_run(simulation);

    if (result != NBODY_SUCCESS) {
        printf("Execution failed: %d\n", result);
        nbody_destroy(simulation);
        return 1;
    }

    /* Retrieve status. */
    int32_t status = -1;

    result = nbody_get_status(simulation, &status);

    if (result != NBODY_SUCCESS) {
        printf("Status retrieval failed.\n");
        nbody_destroy(simulation);
        return 1;
    }

    /* Retrieve statistics. */
    SimulationStats stats;

    result = nbody_get_stats(simulation, &stats);

    if (result != NBODY_SUCCESS) {
        printf("Statistics retrieval failed.\n");
        nbody_destroy(simulation);
        return 1;
    }

    /* Retrieve current snapshot. */
    Body snapshot[2];
    SnapshotInfo info;

    result = nbody_copy_snapshot(
        simulation,
        snapshot,
        2,
        &info
    );

    if (result != NBODY_SUCCESS) {
        printf("Snapshot retrieval failed.\n");
        nbody_destroy(simulation);
        return 1;
    }

    printf("Status: %d\n", status);
    printf("Completed steps: %d\n", stats.completed_steps);
    printf("Total steps: %d\n", stats.total_steps);
    printf("Elapsed time: %.8f\n", stats.elapsed_time);

    printf("\nSnapshot information:\n");
    printf("Step: %d\n", info.step);
    printf("Simulation time: %.4f\n", info.simulation_time);

    for (int i = 0; i < 2; i++) {
        printf(
            "Body %d: position=(%.8f, %.8f, %.8f)\n",
            i,
            snapshot[i].position[0],
            snapshot[i].position[1],
            snapshot[i].position[2]
        );
    }

    int passed =
        status == SIM_COMPLETED &&
        stats.completed_steps == 100 &&
        stats.total_steps == 100 &&
        info.step == 100 &&
        snapshot[0].position[0] > -1.0 &&
        snapshot[1].position[0] < 1.0;

    printf("\n%s\n", passed ? "TEST PASSED" : "TEST FAILED");

    nbody_destroy(simulation);

    return passed ? 0 : 1;
}
