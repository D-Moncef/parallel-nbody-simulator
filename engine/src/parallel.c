
#include "internal.h"

#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <limits.h>

/* =========================================================
   STATIC CONTIGUOUS PARTITIONING
   ========================================================= */

/*
 * Divide an iteration space of int64_t elements
 * into approximately equal contiguous ranges.
 */

static void get_static_range(
    int32_t worker_id,
    int32_t num_workers,
    int64_t total_work,
    int64_t *start,
    int64_t *end
)
{
    int64_t base = total_work / num_workers;
    int64_t remainder = total_work % num_workers;

    int64_t extra_before =
        worker_id < remainder ? worker_id : remainder;

    *start = (int64_t)worker_id * base + extra_before;

    int64_t count = base +
        (worker_id < remainder ? 1 : 0);

    *end = *start + count;
}


/* =========================================================
   BODY PROCESSING
   ========================================================= */

/*
 * phase = 0: calculate accelerations (LOOP_OUTER)
 * phase = 1: update bodies
 *
 * This function is used by LOOP_OUTER.
 */

static void process_body_range(
    Simulation *simulation,
    int32_t start,
    int32_t end,
    int32_t phase
)
{
    if (phase == 0) {

        for (int32_t i = start; i < end; i++) {

            for (int32_t j = 0;
                 j < simulation->num_bodies;
                 j++) {

                double contribution[3];

                calculate_pair_contribution(
                    simulation->bodies,
                    i,
                    j,
                    contribution
                );

                simulation->accelerations[i][0] += contribution[0];
                simulation->accelerations[i][1] += contribution[1];
                simulation->accelerations[i][2] += contribution[2];
            }
        }

    } else {

        double dt = simulation->config.dt;

        for (int32_t i = start; i < end; i++) {

            for (int32_t axis = 0; axis < 3; axis++) {

                simulation->bodies[i].velocity[axis] +=
                    simulation->accelerations[i][axis] * dt;

                simulation->bodies[i].position[axis] +=
                    simulation->bodies[i].velocity[axis] * dt;

                simulation->accelerations[i][axis] = 0.0;
            }
        }
    }
}


/* =========================================================
   WORKER-PRIVATE PARTIAL ACCELERATIONS
   ========================================================= */

/*
 * Both LOOP_INNER and LOOP_COLLAPSED_2 use private
 * partial acceleration arrays.
 *
 * Each worker writes exclusively to its own array:
 *
 * partial_accelerations[worker_id * num_bodies + i]
 *
 * This avoids concurrent writes to the same acceleration.
 */

static double (*get_worker_partials(
    Simulation *simulation,
    int32_t worker_id
))[3]
{
    return simulation->partial_accelerations +
        (size_t)worker_id * (size_t)simulation->num_bodies;
}


/*
 * Clear one worker's partial acceleration array.
 */

static void clear_worker_partials(
    Simulation *simulation,
    int32_t worker_id
)
{
    int32_t num_bodies = simulation->num_bodies;

    double (*worker_partials)[3] =
        get_worker_partials(simulation, worker_id);

    for (int32_t i = 0; i < num_bodies; i++) {

        worker_partials[i][0] = 0.0;
        worker_partials[i][1] = 0.0;
        worker_partials[i][2] = 0.0;
    }
}


/* =========================================================
   INNER-LOOP PARALLELIZATION
   ========================================================= */

/*
 * Each worker processes a range of source bodies (j).
 *
 * For every assigned source body, it calculates its
 * contribution to every target body (i).
 */

static void process_source_range(
    Simulation *simulation,
    int32_t worker_id,
    int32_t start,
    int32_t end
)
{
    int32_t num_bodies = simulation->num_bodies;

    double (*worker_partials)[3] =
        get_worker_partials(simulation, worker_id);

    for (int32_t j = start; j < end; j++) {

        for (int32_t i = 0; i < num_bodies; i++) {

            double contribution[3];

            calculate_pair_contribution(
                simulation->bodies,
                i,
                j,
                contribution
            );

            worker_partials[i][0] += contribution[0];
            worker_partials[i][1] += contribution[1];
            worker_partials[i][2] += contribution[2];
        }
    }
}


/* =========================================================
   COLLAPSED TWO-LOOP PARALLELIZATION
   ========================================================= */

/*
 * Treat the two nested loops as one flattened iteration
 * space containing num_bodies * num_bodies pairs.
 *
 * Flattened index:
 *
 *     index = i * num_bodies + j
 *
 * Recover the original indices:
 *
 *     i = index / num_bodies
 *     j = index % num_bodies
 *
 * Each worker processes a range of flattened indices.
 *
 * Its contributions are accumulated in its own private
 * partial acceleration array.
 */

static void process_collapsed_range(
    Simulation *simulation,
    int32_t worker_id,
    int64_t start,
    int64_t end
)
{
    int32_t num_bodies = simulation->num_bodies;

    double (*worker_partials)[3] =
        get_worker_partials(simulation, worker_id);

    for (int64_t index = start; index < end; index++) {

        int32_t i = (int32_t)(index / num_bodies);
        int32_t j = (int32_t)(index % num_bodies);

        double contribution[3];

        calculate_pair_contribution(
            simulation->bodies,
            i,
            j,
            contribution
        );

        worker_partials[i][0] += contribution[0];
        worker_partials[i][1] += contribution[1];
        worker_partials[i][2] += contribution[2];
    }
}


/* =========================================================
   REDUCE PARTIAL ACCELERATIONS
   ========================================================= */

/*
 * Combine the partial accelerations calculated by all
 * workers.
 *
 * Each worker reduces a different range of target bodies.
 * Therefore, each final acceleration entry has one writer.
 */

static void reduce_partial_accelerations(
    Simulation *simulation,
    int32_t worker_id
)
{
    int32_t num_workers =
        simulation->config.num_threads;

    int32_t num_bodies =
        simulation->num_bodies;

    int64_t start;
    int64_t end;

    get_static_range(
        worker_id,
        num_workers,
        num_bodies,
        &start,
        &end
    );

    for (int32_t i = (int32_t)start;
         i < (int32_t)end;
         i++) {

        double sum_x = 0.0;
        double sum_y = 0.0;
        double sum_z = 0.0;

        for (int32_t worker = 0;
             worker < num_workers;
             worker++) {

            size_t index =
                (size_t)worker * (size_t)num_bodies +
                (size_t)i;

            sum_x +=
                simulation->partial_accelerations[index][0];

            sum_y +=
                simulation->partial_accelerations[index][1];

            sum_z +=
                simulation->partial_accelerations[index][2];
        }

        simulation->accelerations[i][0] = sum_x;
        simulation->accelerations[i][1] = sum_y;
        simulation->accelerations[i][2] = sum_z;
    }
}


/* =========================================================
   DYNAMIC AND GUIDED CHUNK ALLOCATION
   ========================================================= */

/*
 * Claim a chunk from the shared iteration space.
 *
 * The shared index and total work use int64_t because
 * LOOP_COLLAPSED_2 can contain N * N iterations.
 */

static bool claim_chunk(
    Simulation *simulation,
    int64_t total_work,
    int64_t *start,
    int64_t *end
)
{
    pthread_mutex_lock(&simulation->worker_mutex);

    int64_t next = simulation->next_body_index;

    if (next >= total_work) {

        pthread_mutex_unlock(&simulation->worker_mutex);

        return false;
    }

    int64_t remaining = total_work - next;

    int64_t chunk_size =
        simulation->scheduling_chunk_size;

    if (simulation->scheduling_strategy == SCHED_GUIDED) {

        int32_t num_workers =
            simulation->config.num_threads;

        int64_t guided_chunk =
            remaining / num_workers;

        if (guided_chunk < chunk_size) {
            guided_chunk = chunk_size;
        }

        chunk_size = guided_chunk;
    }

    if (chunk_size > remaining) {
        chunk_size = remaining;
    }

    *start = next;
    *end = next + chunk_size;

    simulation->next_body_index = *end;

    pthread_mutex_unlock(&simulation->worker_mutex);

    return true;
}


/* =========================================================
   SCHEDULED RANGE PROCESSING
   ========================================================= */

/*
 * Dispatch a range according to the selected loop strategy.
 *
 * Phase 1 always updates target bodies, regardless of
 * the acceleration calculation strategy.
 */

static void process_scheduled_range(
    Simulation *simulation,
    int32_t worker_id,
    int64_t start,
    int64_t end,
    int32_t phase
)
{
    if (phase == 1) {

        process_body_range(
            simulation,
            (int32_t)start,
            (int32_t)end,
            phase
        );

        return;
    }

    switch (simulation->loop_strategy) {

        case LOOP_OUTER:

            process_body_range(
                simulation,
                (int32_t)start,
                (int32_t)end,
                phase
            );

            break;

        case LOOP_INNER:

            process_source_range(
                simulation,
                worker_id,
                (int32_t)start,
                (int32_t)end
            );

            break;

        case LOOP_COLLAPSED_2:

            process_collapsed_range(
                simulation,
                worker_id,
                start,
                end
            );

            break;

        default:
            break;
    }
}


/* =========================================================
   EXECUTE ONE PARALLEL PHASE
   ========================================================= */

static void execute_worker_phase(
    Simulation *simulation,
    int32_t worker_id,
    int32_t phase
)
{
    int32_t num_workers =
        simulation->config.num_threads;

    int32_t num_bodies =
        simulation->num_bodies;

    int32_t chunk_size =
        simulation->scheduling_chunk_size;

    /*
     * Determine the iteration space.
     *
     * Acceleration phase:
     *   OUTER     -> N target bodies
     *   INNER     -> N source bodies
     *   COLLAPSED -> N * N pairs
     *
     * Update phase:
     *   All strategies -> N bodies
     */

    int64_t total_work;

    if (phase == 0 &&
        simulation->loop_strategy == LOOP_COLLAPSED_2) {

        total_work =
            (int64_t)num_bodies * (int64_t)num_bodies;

    } else {

        total_work = num_bodies;
    }

    /*
     * Clear private partials before acceleration
     * calculations for INNER and COLLAPSED.
     */

    if (phase == 0 &&
        simulation->loop_strategy != LOOP_OUTER) {

        clear_worker_partials(
            simulation,
            worker_id
        );
    }

    switch (simulation->scheduling_strategy) {

        /* -----------------------------------------------
           STATIC CONTIGUOUS
           ----------------------------------------------- */

        case SCHED_STATIC_CONTIGUOUS:
        {
            int64_t start;
            int64_t end;

            get_static_range(
                worker_id,
                num_workers,
                total_work,
                &start,
                &end
            );

            process_scheduled_range(
                simulation,
                worker_id,
                start,
                end,
                phase
            );

            break;
        }

        /* -----------------------------------------------
           STATIC CYCLIC
           ----------------------------------------------- */

        case SCHED_STATIC_CYCLIC:
        {
            int64_t stride =
                (int64_t)chunk_size * num_workers;

            for (int64_t position =
                     (int64_t)worker_id * chunk_size;
                 position < total_work;
                 position += stride) {

                int64_t start = position;

                int64_t end =
                    start + chunk_size;

                if (end > total_work) {
                    end = total_work;
                }

                process_scheduled_range(
                    simulation,
                    worker_id,
                    start,
                    end,
                    phase
                );
            }

            break;
        }

        /* -----------------------------------------------
           DYNAMIC
           ----------------------------------------------- */

        case SCHED_DYNAMIC:
        case SCHED_GUIDED:
        {
            int64_t start;
            int64_t end;

            while (claim_chunk(
                simulation,
                total_work,
                &start,
                &end
            )) {

                process_scheduled_range(
                    simulation,
                    worker_id,
                    start,
                    end,
                    phase
                );
            }

            break;
        }

        default:
            break;
    }
}


/* =========================================================
   WORKER THREAD
   ========================================================= */

void *parallel_worker(void *arg)
{
    WorkerContext *context = (WorkerContext *)arg;

    if (context == NULL || context->simulation == NULL) {
        return NULL;
    }

    Simulation *simulation = context->simulation;

    int32_t observed_generation = 0;

    while (true) {

        pthread_mutex_lock(&simulation->worker_mutex);

        while (simulation->work_generation == observed_generation &&
               !simulation->shutdown_workers) {

            pthread_cond_wait(
                &simulation->worker_condition,
                &simulation->worker_mutex
            );
        }

        if (simulation->shutdown_workers) {

            pthread_mutex_unlock(&simulation->worker_mutex);

            break;
        }

        observed_generation = simulation->work_generation;

        pthread_mutex_unlock(&simulation->worker_mutex);

        /*
         * PHASE 1:
         * Calculate accelerations.
         */

        execute_worker_phase(
            simulation,
            context->worker_id,
            0
        );

        /*
         * All acceleration calculations must finish
         * before the reduction begins.
         */

        barrier_wait(&simulation->barrier);

        /*
         * INNER and COLLAPSED:
         * Combine worker-private partial accelerations.
         */

        if (simulation->loop_strategy != LOOP_OUTER) {

            reduce_partial_accelerations(
                simulation,
                context->worker_id
            );
        }

        /*
         * Reset the shared chunk index before the
         * body-update phase.
         *
         * The following barrier also guarantees that
         * every worker has finished the reduction.
         */

        if (context->worker_id == 0) {

            pthread_mutex_lock(&simulation->worker_mutex);

            simulation->next_body_index = 0;

            pthread_mutex_unlock(&simulation->worker_mutex);
        }

        barrier_wait(&simulation->barrier);

        /*
         * PHASE 2:
         * Update positions and velocities.
         */

        execute_worker_phase(
            simulation,
            context->worker_id,
            1
        );

        /*
         * All updates must finish before the next step.
         */

        barrier_wait(&simulation->barrier);

        /*
         * Report completion.
         */

        pthread_mutex_lock(&simulation->worker_mutex);

        simulation->completed_workers++;

        if (simulation->completed_workers ==
            simulation->config.num_threads) {

            pthread_cond_signal(
                &simulation->completion_condition
            );
        }

        pthread_mutex_unlock(&simulation->worker_mutex);
    }

    return NULL;
}


/* =========================================================
   INITIALIZE PARALLEL ENGINE
   ========================================================= */

NBodyResult initialize_parallel_engine(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    /*
     * All three loop strategies are now supported.
     */

    if (simulation->loop_strategy != LOOP_OUTER &&
        simulation->loop_strategy != LOOP_INNER &&
        simulation->loop_strategy != LOOP_COLLAPSED_2) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    int32_t num_threads =
        simulation->config.num_threads;

    int32_t num_bodies =
        simulation->num_bodies;

    simulation->threads = malloc(
        (size_t)num_threads * sizeof(*simulation->threads)
    );

    simulation->worker_contexts = malloc(
        (size_t)num_threads * sizeof(*simulation->worker_contexts)
    );

    simulation->accelerations = calloc(
        (size_t)num_bodies,
        sizeof(*simulation->accelerations)
    );

    /*
     * INNER and COLLAPSED require worker-private
     * partial acceleration storage.
     *
     * Layout:
     *
     * [worker 0: body 0 ... body N-1]
     * [worker 1: body 0 ... body N-1]
     * ...
     */

    if (simulation->loop_strategy != LOOP_OUTER) {

        size_t workers = (size_t)num_threads;
        size_t bodies = (size_t)num_bodies;

        if (workers > SIZE_MAX / bodies) {

            destroy_parallel_engine(simulation);

            return NBODY_ERROR_ALLOCATION;
        }

        size_t partial_count = workers * bodies;

        if (partial_count >
            SIZE_MAX / sizeof(*simulation->partial_accelerations)) {

            destroy_parallel_engine(simulation);

            return NBODY_ERROR_ALLOCATION;
        }

        simulation->partial_accelerations = calloc(
            partial_count,
            sizeof(*simulation->partial_accelerations)
        );
    }

    if (simulation->threads == NULL ||
        simulation->worker_contexts == NULL ||
        simulation->accelerations == NULL ||
        (simulation->loop_strategy != LOOP_OUTER &&
         simulation->partial_accelerations == NULL)) {

        destroy_parallel_engine(simulation);

        return NBODY_ERROR_ALLOCATION;
    }

    if (pthread_mutex_init(
            &simulation->worker_mutex, NULL) != 0) {

        destroy_parallel_engine(simulation);

        return NBODY_ERROR_THREAD;
    }

    simulation->worker_mutex_initialized = true;

    if (pthread_cond_init(
            &simulation->worker_condition, NULL) != 0) {

        destroy_parallel_engine(simulation);

        return NBODY_ERROR_THREAD;
    }

    simulation->worker_condition_initialized = true;

    if (pthread_cond_init(
            &simulation->completion_condition, NULL) != 0) {

        destroy_parallel_engine(simulation);

        return NBODY_ERROR_THREAD;
    }

    simulation->completion_condition_initialized = true;

    NBodyResult result = barrier_init(
        &simulation->barrier,
        num_threads
    );

    if (result != NBODY_SUCCESS) {

        destroy_parallel_engine(simulation);

        return result;
    }

    simulation->barrier_initialized = true;

    simulation->work_generation = 0;
    simulation->completed_workers = 0;
    simulation->current_step = 0;
    simulation->next_body_index = 0;
    simulation->shutdown_workers = false;
    simulation->threads_created = 0;
    simulation->workers_initialized = false;

    for (int32_t i = 0; i < num_threads; i++) {

        simulation->worker_contexts[i].simulation = simulation;
        simulation->worker_contexts[i].worker_id = i;

        if (pthread_create(
                &simulation->threads[i],
                NULL,
                parallel_worker,
                &simulation->worker_contexts[i]
            ) != 0) {

            destroy_parallel_engine(simulation);

            return NBODY_ERROR_THREAD;
        }

        simulation->threads_created++;
    }

    simulation->workers_initialized = true;

    return NBODY_SUCCESS;
}


/* =========================================================
   RUN PARALLEL ENGINE
   ========================================================= */


/* =========================================================
   RUN PARALLEL ENGINE
   ========================================================= */

NBodyResult run_parallel_engine(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    if (!simulation->workers_initialized) {
        return NBODY_ERROR_INVALID_STATE;
    }

    int32_t num_threads =
        simulation->config.num_threads;

    while (simulation->completed_steps <
           simulation->config.num_steps) {

        /*
         * Protect the current body state and recorded history.
         *
         * Snapshot readers cannot observe a partially updated
         * simulation step.
         */

        pthread_mutex_lock(&simulation->snapshot_mutex);

        /* -------------------------------------------------
           Dispatch work to persistent workers
           ------------------------------------------------- */

        pthread_mutex_lock(&simulation->worker_mutex);

        simulation->completed_workers = 0;

        simulation->current_step =
            simulation->completed_steps;

        simulation->next_body_index = 0;

        simulation->work_generation++;

        pthread_cond_broadcast(
            &simulation->worker_condition
        );

        /*
         * Wait until every worker has completed:
         *   1. Acceleration calculation
         *   2. Acceleration reduction when required
         *   3. Position and velocity updates
         */

        while (simulation->completed_workers < num_threads) {

            pthread_cond_wait(
                &simulation->completion_condition,
                &simulation->worker_mutex
            );
        }

        pthread_mutex_unlock(&simulation->worker_mutex);

        /* -------------------------------------------------
           Complete the numerical step
           ------------------------------------------------- */

        simulation->completed_steps++;

        /* -------------------------------------------------
           Record periodic history snapshot
           ------------------------------------------------- */

        if (simulation->config.record_history &&
            simulation->completed_steps %
                simulation->config.snapshot_interval == 0) {

            NBodyResult result = record_snapshot(simulation);

            if (result != NBODY_SUCCESS) {

                pthread_mutex_unlock(
                    &simulation->snapshot_mutex
                );

                return result;
            }
        }

        pthread_mutex_unlock(&simulation->snapshot_mutex);

        /* -------------------------------------------------
           Handle pause and stop requests
           ------------------------------------------------- */

        /*
         * This checkpoint is deliberately outside the
         * worker barriers and snapshot mutex.
         *
         * All workers have finished the current step.
         * They can safely wait for the next generation.
         */

        if (!simulation_control_checkpoint(simulation)) {
            break;
        }
    }

    return NBODY_SUCCESS;
}



/* =========================================================
   DESTROY PARALLEL ENGINE
   ========================================================= */

void destroy_parallel_engine(Simulation *simulation)
{
    if (simulation == NULL) {
        return;
    }

    if (simulation->worker_mutex_initialized &&
        simulation->worker_condition_initialized) {

        pthread_mutex_lock(&simulation->worker_mutex);

        simulation->shutdown_workers = true;

        pthread_cond_broadcast(
            &simulation->worker_condition
        );

        pthread_mutex_unlock(&simulation->worker_mutex);
    }

    for (int32_t i = 0; i < simulation->threads_created; i++) {

        pthread_join(simulation->threads[i], NULL);
    }

    simulation->threads_created = 0;
    simulation->workers_initialized = false;

    if (simulation->barrier_initialized) {

        barrier_destroy(&simulation->barrier);

        simulation->barrier_initialized = false;
    }

    if (simulation->completion_condition_initialized) {

        pthread_cond_destroy(&simulation->completion_condition);

        simulation->completion_condition_initialized = false;
    }

    if (simulation->worker_condition_initialized) {

        pthread_cond_destroy(&simulation->worker_condition);

        simulation->worker_condition_initialized = false;
    }

    if (simulation->worker_mutex_initialized) {

        pthread_mutex_destroy(&simulation->worker_mutex);

        simulation->worker_mutex_initialized = false;
    }

    free(simulation->threads);
    simulation->threads = NULL;

    free(simulation->worker_contexts);
    simulation->worker_contexts = NULL;

    free(simulation->accelerations);
    simulation->accelerations = NULL;

    free(simulation->partial_accelerations);
    simulation->partial_accelerations = NULL;
}
