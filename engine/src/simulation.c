
#include "internal.h"

#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

/* =========================================================
   INTERNAL HELPERS
   ========================================================= */

static void free_simulation_resources(Simulation *simulation)
{
    if (simulation == NULL) {
        return;
    }

    free(simulation->history_bodies);
    free(simulation->history_info);
    free(simulation->bodies);
    free(simulation->initial_bodies);

    simulation->history_bodies = NULL;
    simulation->history_info = NULL;
    simulation->bodies = NULL;
    simulation->initial_bodies = NULL;
}


static double elapsed_seconds(
    const struct timespec *start,
    const struct timespec *end
)
{
    return (double)(end->tv_sec - start->tv_sec) +
           (double)(end->tv_nsec - start->tv_nsec) / 1e9;
}


/* =========================================================
   CREATE SIMULATION
   ========================================================= */

NBodyResult nbody_create(
    const SimulationConfig *config,
    const Body *initial_bodies,
    Simulation **out_simulation
)
{
    if (out_simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    *out_simulation = NULL;

    NBodyResult result = validate_config(config);

    if (result != NBODY_SUCCESS) {
        return result;
    }

    result = validate_bodies(initial_bodies, config->num_bodies);

    if (result != NBODY_SUCCESS) {
        return result;
    }

    Simulation *simulation = malloc(sizeof(Simulation));

    if (simulation == NULL) {
        return NBODY_ERROR_ALLOCATION;
    }

    memset(simulation, 0, sizeof(Simulation));

    simulation->config = *config;
    simulation->num_bodies = config->num_bodies;
    simulation->status = SIM_READY;

    simulation->scheduling_strategy = config->scheduling_strategy;
    simulation->scheduling_chunk_size = config->scheduling_chunk_size;
    simulation->loop_strategy = config->loop_strategy;

    /* Initialize lifecycle synchronization first. */

    result = control_sync_init(simulation);

    if (result != NBODY_SUCCESS) {
        control_sync_destroy(simulation);
        free(simulation);
        return result;
    }

    /* Allocate current and original body arrays. */

    simulation->bodies = malloc(
        sizeof(Body) * (size_t)config->num_bodies
    );

    simulation->initial_bodies = malloc(
        sizeof(Body) * (size_t)config->num_bodies
    );

    if (simulation->bodies == NULL ||
        simulation->initial_bodies == NULL) {

        free_simulation_resources(simulation);
        control_sync_destroy(simulation);
        free(simulation);

        return NBODY_ERROR_ALLOCATION;
    }

    memcpy(
        simulation->bodies,
        initial_bodies,
        sizeof(Body) * (size_t)config->num_bodies
    );

    memcpy(
        simulation->initial_bodies,
        initial_bodies,
        sizeof(Body) * (size_t)config->num_bodies
    );

    /* Initialize history storage. */

    simulation->history_bodies = NULL;
    simulation->history_info = NULL;
    simulation->snapshot_count = 0;
    simulation->snapshot_capacity = 0;

    if (config->record_history) {

        size_t capacity =
            (size_t)(config->num_steps /
                     config->snapshot_interval) + 2;

        if (capacity > INT32_MAX ||
            capacity > SIZE_MAX / sizeof(SnapshotInfo) ||
            (size_t)config->num_bodies >
                SIZE_MAX / (capacity * sizeof(Body))) {

            free_simulation_resources(simulation);
            control_sync_destroy(simulation);
            free(simulation);

            return NBODY_ERROR_ALLOCATION;
        }

        simulation->history_bodies =
            malloc(
                capacity *
                (size_t)config->num_bodies *
                sizeof(Body)
            );

        simulation->history_info =
            malloc(capacity * sizeof(SnapshotInfo));

        if (simulation->history_bodies == NULL ||
            simulation->history_info == NULL) {

            free_simulation_resources(simulation);
            control_sync_destroy(simulation);
            free(simulation);

            return NBODY_ERROR_ALLOCATION;
        }

        simulation->snapshot_capacity = (int32_t)capacity;
    }

    /* Record the initial state. */

    result = record_snapshot(simulation);

    if (result != NBODY_SUCCESS) {

        free_simulation_resources(simulation);
        control_sync_destroy(simulation);
        free(simulation);

        return result;
    }

    /* Initialize persistent workers if parallel mode is used. */

    if (config->execution_mode == NBODY_MODE_PARALLEL) {

        result = initialize_parallel_engine(simulation);

        if (result != NBODY_SUCCESS) {

            destroy_parallel_engine(simulation);

            free_simulation_resources(simulation);
            control_sync_destroy(simulation);
            free(simulation);

            return result;
        }
    }

    *out_simulation = simulation;

    return NBODY_SUCCESS;
}


/* =========================================================
   DESTROY SIMULATION
   ========================================================= */

NBodyResult nbody_destroy(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    /*
     * Destruction is not allowed while nbody_run() is active.
     * The caller must first stop the simulation and wait for
     * the run thread to finish.
     */

    if (simulation->control_mutex_initialized) {

        pthread_mutex_lock(&simulation->control_mutex);

        bool active = simulation->run_active;

        pthread_mutex_unlock(&simulation->control_mutex);

        if (active) {
            return NBODY_ERROR_INVALID_STATE;
        }
    }

    if (simulation->config.execution_mode == NBODY_MODE_PARALLEL) {
        destroy_parallel_engine(simulation);
    }

    free_simulation_resources(simulation);

    control_sync_destroy(simulation);

    free(simulation);

    return NBODY_SUCCESS;
}


/* =========================================================
   RUN SIMULATION
   ========================================================= */

NBodyResult nbody_run(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    /* Validate and activate the run under the control mutex. */

    pthread_mutex_lock(&simulation->control_mutex);

    if (simulation->status != SIM_READY ||
        simulation->run_active) {

        pthread_mutex_unlock(&simulation->control_mutex);

        return NBODY_ERROR_INVALID_STATE;
    }

    simulation->status = SIM_RUNNING;
    simulation->run_active = true;

    simulation->pause_requested = false;
    simulation->stop_requested = false;

    simulation->total_paused_time = 0.0;

    clock_gettime(
        CLOCK_MONOTONIC,
        &simulation->run_started_at
    );

    pthread_mutex_unlock(&simulation->control_mutex);

    NBodyResult result = NBODY_SUCCESS;

    /* -----------------------------------------------------
       Sequential execution
       ----------------------------------------------------- */

    if (simulation->config.execution_mode == NBODY_MODE_SEQUENTIAL) {

        while (simulation->completed_steps <
               simulation->config.num_steps) {

            /*
             * Protect body updates from concurrent snapshot
             * readers.
             */

            pthread_mutex_lock(&simulation->snapshot_mutex);

            result = run_sequential_step(simulation);

            if (result == NBODY_SUCCESS) {

                simulation->completed_steps++;

                if (simulation->config.record_history &&
                    simulation->completed_steps %
                        simulation->config.snapshot_interval == 0) {

                    result = record_snapshot(simulation);
                }
            }

            pthread_mutex_unlock(&simulation->snapshot_mutex);

            if (result != NBODY_SUCCESS) {
                break;
            }

            /*
             * Handle pause/stop only after a complete step.
             */

            if (!simulation_control_checkpoint(simulation)) {
                break;
            }
        }
    }

    /* -----------------------------------------------------
       Parallel execution
       ----------------------------------------------------- */

    else if (simulation->config.execution_mode == NBODY_MODE_PARALLEL) {

        /*
         * run_parallel_engine() must perform its own
         * snapshot_mutex locking and call
         * simulation_control_checkpoint() after every
         * completed parallel step.
         */

        result = run_parallel_engine(simulation);
    }

    else {
        result = NBODY_ERROR_INVALID_CONFIG;
    }

    /* -----------------------------------------------------
       Final snapshot
       ----------------------------------------------------- */

    if (result == NBODY_SUCCESS &&
        simulation->config.record_history) {

        pthread_mutex_lock(&simulation->snapshot_mutex);

        if (simulation->snapshot_count == 0 ||
            simulation->history_info[
                simulation->snapshot_count - 1
            ].step != simulation->completed_steps) {

            result = record_snapshot(simulation);
        }

        pthread_mutex_unlock(&simulation->snapshot_mutex);
    }

    /* -----------------------------------------------------
       Finalize run state and timing
       ----------------------------------------------------- */

    struct timespec end_time;

    clock_gettime(CLOCK_MONOTONIC, &end_time);

    pthread_mutex_lock(&simulation->control_mutex);

    double total_duration =
        elapsed_seconds(
            &simulation->run_started_at,
            &end_time
        );

    simulation->elapsed_time =
        total_duration - simulation->total_paused_time;

    if (simulation->elapsed_time < 0.0) {
        simulation->elapsed_time = 0.0;
    }

    if (result != NBODY_SUCCESS) {
        simulation->status = SIM_ERROR;
    }
    else if (simulation->stop_requested) {
        simulation->status = SIM_STOPPED;
    }
    else {
        simulation->status = SIM_COMPLETED;
    }

    simulation->run_active = false;

    pthread_cond_broadcast(
        &simulation->control_condition
    );

    pthread_mutex_unlock(&simulation->control_mutex);

    return result;
}


/* =========================================================
   PAUSE SIMULATION
   ========================================================= */

NBodyResult nbody_pause(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    pthread_mutex_lock(&simulation->control_mutex);

    if (!simulation->run_active) {
        pthread_mutex_unlock(&simulation->control_mutex);
        return NBODY_ERROR_INVALID_STATE;
    }

    if (simulation->status == SIM_PAUSED) {
        pthread_mutex_unlock(&simulation->control_mutex);
        return NBODY_SUCCESS;
    }

    if (simulation->status != SIM_RUNNING) {
        pthread_mutex_unlock(&simulation->control_mutex);
        return NBODY_ERROR_INVALID_STATE;
    }

    simulation->pause_requested = true;

    /*
     * Wait until the run thread reaches a safe step boundary
     * and acknowledges the pause.
     */

    while (simulation->run_active &&
           simulation->status != SIM_PAUSED) {

        pthread_cond_wait(
            &simulation->control_condition,
            &simulation->control_mutex
        );
    }

    NBodyResult result =
        simulation->status == SIM_PAUSED
            ? NBODY_SUCCESS
            : NBODY_ERROR_INVALID_STATE;

    pthread_mutex_unlock(&simulation->control_mutex);

    return result;
}


/* =========================================================
   RESUME SIMULATION
   ========================================================= */

NBodyResult nbody_resume(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    pthread_mutex_lock(&simulation->control_mutex);

    if (!simulation->run_active ||
        simulation->status != SIM_PAUSED) {

        pthread_mutex_unlock(&simulation->control_mutex);

        return NBODY_ERROR_INVALID_STATE;
    }

    simulation->pause_requested = false;
    simulation->status = SIM_RUNNING;

    pthread_cond_broadcast(
        &simulation->control_condition
    );

    pthread_mutex_unlock(&simulation->control_mutex);

    return NBODY_SUCCESS;
}


/* =========================================================
   STOP SIMULATION
   ========================================================= */

NBodyResult nbody_stop(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    pthread_mutex_lock(&simulation->control_mutex);

    if (!simulation->run_active) {

        NBodyResult result =
            simulation->status == SIM_STOPPED
                ? NBODY_SUCCESS
                : NBODY_ERROR_INVALID_STATE;

        pthread_mutex_unlock(&simulation->control_mutex);

        return result;
    }

    simulation->stop_requested = true;
    simulation->pause_requested = false;

    pthread_cond_broadcast(
        &simulation->control_condition
    );

    /*
     * Wait until the run thread finishes the current step
     * and transitions to SIM_STOPPED.
     */

    while (simulation->run_active) {

        pthread_cond_wait(
            &simulation->control_condition,
            &simulation->control_mutex
        );
    }

    NBodyResult result =
        simulation->status == SIM_STOPPED
            ? NBODY_SUCCESS
            : NBODY_ERROR_INTERNAL;

    pthread_mutex_unlock(&simulation->control_mutex);

    return result;
}


/* =========================================================
   GET SIMULATION STATUS
   ========================================================= */

NBodyResult nbody_get_status(
    const Simulation *simulation,
    int32_t *out_status
)
{
    if (simulation == NULL || out_status == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    Simulation *mutable_simulation = (Simulation *)simulation;

    pthread_mutex_lock(&mutable_simulation->control_mutex);

    *out_status = simulation->status;

    pthread_mutex_unlock(&mutable_simulation->control_mutex);

    return NBODY_SUCCESS;
}


/* =========================================================
   GET SIMULATION STATISTICS
   ========================================================= */

NBodyResult nbody_get_stats(
    const Simulation *simulation,
    SimulationStats *out_stats
)
{
    if (simulation == NULL || out_stats == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    Simulation *mutable_simulation = (Simulation *)simulation;

    pthread_mutex_lock(&mutable_simulation->control_mutex);
    pthread_mutex_lock(&mutable_simulation->snapshot_mutex);

    out_stats->elapsed_time = simulation->elapsed_time;
    out_stats->completed_steps = simulation->completed_steps;
    out_stats->total_steps = simulation->config.num_steps;

    pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);
    pthread_mutex_unlock(&mutable_simulation->control_mutex);

    return NBODY_SUCCESS;
}


/* =========================================================
   RESET SIMULATION
   ========================================================= */

NBodyResult nbody_reset(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    pthread_mutex_lock(&simulation->control_mutex);

    if (simulation->run_active ||
        (simulation->status != SIM_READY &&
         simulation->status != SIM_COMPLETED &&
         simulation->status != SIM_STOPPED)) {

        pthread_mutex_unlock(&simulation->control_mutex);

        return NBODY_ERROR_INVALID_STATE;
    }

    pthread_mutex_lock(&simulation->snapshot_mutex);

    memcpy(
        simulation->bodies,
        simulation->initial_bodies,
        (size_t)simulation->num_bodies * sizeof(Body)
    );

    simulation->completed_steps = 0;
    simulation->elapsed_time = 0.0;
    simulation->snapshot_count = 0;

    simulation->pause_requested = false;
    simulation->stop_requested = false;
    simulation->total_paused_time = 0.0;

    NBodyResult result = record_snapshot(simulation);

    simulation->status =
        result == NBODY_SUCCESS ? SIM_READY : SIM_ERROR;

    pthread_mutex_unlock(&simulation->snapshot_mutex);
    pthread_mutex_unlock(&simulation->control_mutex);

    return result;
}


/* =========================================================
   COPY CURRENT SNAPSHOT
   ========================================================= */

NBodyResult nbody_copy_snapshot(
    const Simulation *simulation,
    Body *buffer,
    int32_t buffer_capacity,
    SnapshotInfo *out_info
)
{
    if (simulation == NULL || buffer == NULL || out_info == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    Simulation *mutable_simulation = (Simulation *)simulation;

    pthread_mutex_lock(&mutable_simulation->snapshot_mutex);

    if (buffer_capacity < simulation->num_bodies) {

        pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);

        return NBODY_ERROR_BUFFER_TOO_SMALL;
    }

    memcpy(
        buffer,
        simulation->bodies,
        (size_t)simulation->num_bodies * sizeof(Body)
    );

    out_info->step = simulation->completed_steps;

    out_info->simulation_time =
        simulation->completed_steps * simulation->config.dt;

    pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);

    return NBODY_SUCCESS;
}


/* =========================================================
   GET SNAPSHOT COUNT
   ========================================================= */

NBodyResult nbody_get_snapshot_count(
    const Simulation *simulation,
    int32_t *out_count
)
{
    if (simulation == NULL || out_count == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    Simulation *mutable_simulation = (Simulation *)simulation;

    pthread_mutex_lock(&mutable_simulation->snapshot_mutex);

    if (!simulation->config.record_history) {
        *out_count = 0;
    }
    else {
        *out_count = simulation->snapshot_count;
    }

    pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);

    return NBODY_SUCCESS;
}


/* =========================================================
   RECORD SNAPSHOT
   ========================================================= */

/*
 * Internal helper.
 *
 * The caller must hold snapshot_mutex whenever the
 * simulation is already exposed to other threads.
 */

NBodyResult record_snapshot(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    if (!simulation->config.record_history) {
        return NBODY_SUCCESS;
    }

    /* Avoid duplicate snapshots for the same step. */

    if (simulation->snapshot_count > 0) {

        int32_t last_index = simulation->snapshot_count - 1;

        if (simulation->history_info[last_index].step ==
            simulation->completed_steps) {

            return NBODY_SUCCESS;
        }
    }

    if (simulation->snapshot_count >=
        simulation->snapshot_capacity) {

        return NBODY_ERROR_INTERNAL;
    }

    int32_t index = simulation->snapshot_count;

    Body *destination =
        simulation->history_bodies +
        (size_t)index * (size_t)simulation->num_bodies;

    memcpy(
        destination,
        simulation->bodies,
        (size_t)simulation->num_bodies * sizeof(Body)
    );

    simulation->history_info[index].step =
        simulation->completed_steps;

    simulation->history_info[index].simulation_time =
        simulation->completed_steps * simulation->config.dt;

    simulation->snapshot_count++;

    return NBODY_SUCCESS;
}


/* =========================================================
   COPY RECORDED SNAPSHOT
   ========================================================= */

NBodyResult nbody_copy_recorded_snapshot(
    const Simulation *simulation,
    int32_t snapshot_index,
    Body *buffer,
    int32_t buffer_capacity,
    SnapshotInfo *out_info
)
{
    if (simulation == NULL || buffer == NULL || out_info == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    if (buffer_capacity < 0) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    if (!simulation->config.record_history) {
        return NBODY_ERROR_INVALID_STATE;
    }

    Simulation *mutable_simulation = (Simulation *)simulation;

    pthread_mutex_lock(&mutable_simulation->snapshot_mutex);

    if (snapshot_index < 0 ||
        snapshot_index >= simulation->snapshot_count) {

        pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);

        return NBODY_ERROR_OUT_OF_RANGE;
    }

    if (buffer_capacity < simulation->num_bodies) {

        pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);

        return NBODY_ERROR_BUFFER_TOO_SMALL;
    }

    const Body *source =
        simulation->history_bodies +
        (size_t)snapshot_index * (size_t)simulation->num_bodies;

    memcpy(
        buffer,
        source,
        (size_t)simulation->num_bodies * sizeof(Body)
    );

    *out_info = simulation->history_info[snapshot_index];

    pthread_mutex_unlock(&mutable_simulation->snapshot_mutex);

    return NBODY_SUCCESS;
}
