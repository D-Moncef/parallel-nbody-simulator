
#include "internal.h"

#include <string.h>

/* =========================================================
   PORTABLE THREAD BARRIER
   ========================================================= */

NBodyResult barrier_init(
    NBodyBarrier *barrier,
    int32_t thread_count
)
{
    if (barrier == NULL || thread_count <= 0) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    barrier->thread_count = thread_count;
    barrier->waiting_count = 0;
    barrier->generation = 0;

    if (pthread_mutex_init(&barrier->mutex, NULL) != 0) {
        return NBODY_ERROR_THREAD;
    }

    if (pthread_cond_init(&barrier->condition, NULL) != 0) {
        pthread_mutex_destroy(&barrier->mutex);
        return NBODY_ERROR_THREAD;
    }

    return NBODY_SUCCESS;
}


void barrier_wait(NBodyBarrier *barrier)
{
    pthread_mutex_lock(&barrier->mutex);

    int32_t generation = barrier->generation;

    barrier->waiting_count++;

    if (barrier->waiting_count == barrier->thread_count) {

        barrier->waiting_count = 0;
        barrier->generation++;

        pthread_cond_broadcast(&barrier->condition);

    } else {

        while (generation == barrier->generation) {

            pthread_cond_wait(
                &barrier->condition,
                &barrier->mutex
            );
        }
    }

    pthread_mutex_unlock(&barrier->mutex);
}


void barrier_destroy(NBodyBarrier *barrier)
{
    if (barrier == NULL) {
        return;
    }

    pthread_cond_destroy(&barrier->condition);
    pthread_mutex_destroy(&barrier->mutex);
}


/* =========================================================
   SIMULATION CONTROL SYNCHRONIZATION
   ========================================================= */

/*
 * Initialize the synchronization objects used by the
 * public simulation control API.
 *
 * This function also initializes snapshot_mutex.
 *
 * Initialization flags allow safe cleanup if one of the
 * initialization operations fails.
 */

NBodyResult control_sync_init(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    if (pthread_mutex_init(
            &simulation->control_mutex, NULL) != 0) {

        return NBODY_ERROR_THREAD;
    }

    simulation->control_mutex_initialized = true;

    if (pthread_cond_init(
            &simulation->control_condition, NULL) != 0) {

        return NBODY_ERROR_THREAD;
    }

    simulation->control_condition_initialized = true;

    if (pthread_mutex_init(
            &simulation->snapshot_mutex, NULL) != 0) {

        return NBODY_ERROR_THREAD;
    }

    simulation->snapshot_mutex_initialized = true;

    simulation->pause_requested = false;
    simulation->stop_requested = false;
    simulation->run_active = false;

    simulation->total_paused_time = 0.0;

    memset(&simulation->run_started_at, 0,
           sizeof(simulation->run_started_at));

    memset(&simulation->pause_started_at, 0,
           sizeof(simulation->pause_started_at));

    return NBODY_SUCCESS;
}


/*
 * Destroy the simulation control synchronization objects.
 *
 * Call this only after the simulation run has finished
 * and no other thread is using the simulation.
 */

void control_sync_destroy(Simulation *simulation)
{
    if (simulation == NULL) {
        return;
    }

    if (simulation->snapshot_mutex_initialized) {

        pthread_mutex_destroy(&simulation->snapshot_mutex);

        simulation->snapshot_mutex_initialized = false;
    }

    if (simulation->control_condition_initialized) {

        pthread_cond_destroy(&simulation->control_condition);

        simulation->control_condition_initialized = false;
    }

    if (simulation->control_mutex_initialized) {

        pthread_mutex_destroy(&simulation->control_mutex);

        simulation->control_mutex_initialized = false;
    }
}


/* =========================================================
   SIMULATION CONTROL CHECKPOINT
   ========================================================= */

/*
 * Called by the thread executing nbody_run() after a
 * complete numerical step.
 *
 * If a pause has been requested:
 *   1. Mark the simulation as PAUSED.
 *   2. Notify the thread that requested the pause.
 *   3. Wait until resume or stop is requested.
 *   4. Account for the paused duration.
 *
 * Returns:
 *   true  -> execution may continue.
 *   false -> a stop request was received.
 *
 * This function must never be called by individual
 * parallel workers. It is called by the run thread only,
 * after all workers have completed their current step.
 */


bool simulation_control_checkpoint(Simulation *simulation)
{
    if (simulation == NULL ||
        !simulation->control_mutex_initialized) {
        return false;
    }

    pthread_mutex_lock(&simulation->control_mutex);

    if (simulation->stop_requested) {
        pthread_mutex_unlock(&simulation->control_mutex);
        return false;
    }

    if (simulation->pause_requested) {

        simulation->status = SIM_PAUSED;

        clock_gettime(
            CLOCK_MONOTONIC,
            &simulation->pause_started_at
        );

        pthread_cond_broadcast(
            &simulation->control_condition
        );

        while (simulation->pause_requested &&
               !simulation->stop_requested) {

            pthread_cond_wait(
                &simulation->control_condition,
                &simulation->control_mutex
            );
        }

        struct timespec pause_ended_at;

        clock_gettime(
            CLOCK_MONOTONIC,
            &pause_ended_at
        );

        double paused_duration =
            (double)(pause_ended_at.tv_sec -
                     simulation->pause_started_at.tv_sec) +
            (double)(pause_ended_at.tv_nsec -
                     simulation->pause_started_at.tv_nsec) / 1e9;

        if (paused_duration > 0.0) {
            simulation->total_paused_time += paused_duration;
        }

        if (!simulation->stop_requested) {
            simulation->status = SIM_RUNNING;
        }

        pthread_cond_broadcast(
            &simulation->control_condition
        );
    }

    bool should_continue = !simulation->stop_requested;

    pthread_mutex_unlock(&simulation->control_mutex);

    return should_continue;
}

