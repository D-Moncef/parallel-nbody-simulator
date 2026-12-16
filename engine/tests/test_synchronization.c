
#include "internal.h"

#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>

#define THREAD_COUNT 4
#define NUM_ROUNDS 3

typedef struct {
    NBodyBarrier *barrier;
    atomic_int *arrivals;
    atomic_int *failures;
} WorkerData;


static void *worker_function(void *arg) {
    WorkerData *data = (WorkerData *)arg;

    for (int round = 0; round < NUM_ROUNDS; round++) {

        /* Signal that this thread has reached the barrier. */
        atomic_fetch_add(data->arrivals, 1);

        /* First barrier: wait for all threads to arrive. */
        barrier_wait(data->barrier);

        /* Verify that every thread arrived. */
        int expected = (round + 1) * THREAD_COUNT;
        int actual = atomic_load(data->arrivals);

        if (actual != expected) {
            atomic_fetch_add(data->failures, 1);
        }

        /*
         * Second barrier: prevent any thread from starting
         * the next round before all checks are completed.
         */
        barrier_wait(data->barrier);
    }

    return NULL;
}


int main(void) {
    pthread_t threads[THREAD_COUNT];

    atomic_int arrivals = 0;
    atomic_int failures = 0;

    NBodyBarrier barrier;

    /* Initialize the barrier for four participating threads. */
    NBodyResult result = barrier_init(&barrier, THREAD_COUNT);

    if (result != NBODY_SUCCESS) {
        printf("Barrier initialization failed.\n");
        return EXIT_FAILURE;
    }

    WorkerData data = {
        .barrier = &barrier,
        .arrivals = &arrivals,
        .failures = &failures
    };

    /* Create the worker threads. */
    for (int i = 0; i < THREAD_COUNT; i++) {
        if (pthread_create(
                &threads[i],
                NULL,
                worker_function,
                &data
            ) != 0) {
            fprintf(stderr, "Failed to create thread %d.\n", i);
            exit(EXIT_FAILURE);
        }
    }

    /* Wait for all worker threads to finish. */
    for (int i = 0; i < THREAD_COUNT; i++) {
        pthread_join(threads[i], NULL);
    }

    /* Release barrier resources. */
    barrier_destroy(&barrier);

    /* Verify the result. */
    if (atomic_load(&failures) == 0 &&
        atomic_load(&arrivals) == THREAD_COUNT * NUM_ROUNDS) {

        printf("Barrier initialization test passed.\n");
        printf("Thread synchronization test passed.\n");
        printf("Repeated synchronization test passed.\n");
        printf("\nALL SYNCHRONIZATION TESTS PASSED.\n");

        return EXIT_SUCCESS;
    }

    printf("Synchronization test failed.\n");
    printf("Number of failures: %d\n", atomic_load(&failures));

    return EXIT_FAILURE;
}
