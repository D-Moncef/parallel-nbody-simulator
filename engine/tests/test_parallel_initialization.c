
#include "internal.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void)
{
    Simulation simulation;

    /* Start with a clean simulation structure. */
    memset(&simulation, 0, sizeof(simulation));

    simulation.config.num_threads = 4;
    simulation.num_bodies = 2;

    printf("Testing parallel engine initialization...\n");

    /* Initialize the worker pool. */
    NBodyResult result = initialize_parallel_engine(&simulation);

    if (result != NBODY_SUCCESS) {
        printf("FAIL: Parallel initialization returned %d\n", result);
        return EXIT_FAILURE;
    }

    /* Verify worker creation. */
    if (!simulation.workers_initialized ||
        simulation.threads_created != 4) {

        printf("FAIL: Worker pool was not fully initialized.\n");

        destroy_parallel_engine(&simulation);
        return EXIT_FAILURE;
    }

    printf("Worker creation test passed: %d workers.\n",
           simulation.threads_created);

    /* Verify allocated resources. */
    if (simulation.threads == NULL ||
        simulation.worker_contexts == NULL ||
        simulation.accelerations == NULL) {

        printf("FAIL: Worker resources were not allocated.\n");

        destroy_parallel_engine(&simulation);
        return EXIT_FAILURE;
    }

    printf("Resource allocation test passed.\n");

    /* Destroy the worker pool. */
    destroy_parallel_engine(&simulation);

    /* Verify cleanup. */
    if (simulation.workers_initialized ||
        simulation.threads_created != 0 ||
        simulation.threads != NULL ||
        simulation.worker_contexts != NULL ||
        simulation.accelerations != NULL ||
        simulation.barrier_initialized ||
        simulation.worker_mutex_initialized ||
        simulation.worker_condition_initialized ||
        simulation.completion_condition_initialized) {

        printf("FAIL: Worker resources were not fully released.\n");
        return EXIT_FAILURE;
    }

    printf("Worker shutdown test passed.\n");
    printf("Resource cleanup test passed.\n");

    printf("\nALL PARALLEL INITIALIZATION TESTS PASSED.\n");

    return EXIT_SUCCESS;
}
