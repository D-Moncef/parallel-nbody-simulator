
#include "internal.h"

#include <stdio.h>

int main(void)
{
    /* Two bodies separated along the X axis. */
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
        .num_bodies = 4,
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

    /* Create simulation. */
    NBodyResult result = nbody_create(
        &config,
        bodies,
        &simulation
    );

    if (result != NBODY_SUCCESS) {
        printf("Creation failed: %d\n", result);
        return 1;
    }

    /* Execute simulation. */
    result = nbody_run(simulation);

    if (result != NBODY_SUCCESS) {
        printf("Simulation failed: %d\n", result);
        nbody_destroy(simulation);
        return 1;
    }

    /* Inspect final internal state. */
    printf("Simulation status: %d\n", simulation->status);
    printf("Completed steps: %d\n", simulation->completed_steps);
    printf("Elapsed time: %.8f seconds\n", simulation->elapsed_time);

    printf("\nFinal body positions:\n");

    for (int i = 0; i < 2; i++) {
        printf(
            "Body %d: x=%.8f, y=%.8f, z=%.8f\n",
            i,
            simulation->bodies[i].position[0],
            simulation->bodies[i].position[1],
            simulation->bodies[i].position[2]
        );
    }

    /* Basic correctness checks. */
    int passed = 1;

    if (simulation->status != SIM_COMPLETED)
        passed = 0;

    if (simulation->completed_steps != config.num_steps)
        passed = 0;

    /* Both bodies should move towards each other. */
    if (simulation->bodies[0].position[0] <= -1.0)
        passed = 0;

    if (simulation->bodies[1].position[0] >= 1.0)
        passed = 0;

    if (passed)
        printf("\nTEST PASSED\n");
    else
        printf("\nTEST FAILED\n");


    printf("\nTesting reset...\n");

    result = nbody_reset(simulation);

    if (result != NBODY_SUCCESS) {
        printf("Reset failed: %d\n", result);
        nbody_destroy(simulation);
        return 1;
    }

    printf("Status after reset: %d\n", simulation->status);
    printf("Completed steps after reset: %d\n",
        simulation->completed_steps);

    printf("Body 0 position after reset: %.8f\n",
        simulation->bodies[0].position[0]);

    printf("Body 1 position after reset: %.8f\n",
        simulation->bodies[1].position[0]);
    
        nbody_destroy(simulation);

    return passed ? 0 : 1;
}
