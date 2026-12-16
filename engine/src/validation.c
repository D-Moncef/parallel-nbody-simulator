
#include "internal.h"

#include <math.h>


/* =========================================================
   CONFIGURATION VALIDATION
   ========================================================= */

NBodyResult validate_config(
    const SimulationConfig *config
) {

    if (config == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    /* Basic simulation configuration */

    if (config->num_bodies <= 0) {
        return NBODY_ERROR_INVALID_CONFIG;
    }

    if (config->num_steps <= 0) {
        return NBODY_ERROR_INVALID_CONFIG;
    }

    if (!isfinite(config->dt) || config->dt <= 0.0) {
        return NBODY_ERROR_INVALID_CONFIG;
    }

    /* Execution mode */

    if (config->execution_mode != NBODY_MODE_SEQUENTIAL &&
        config->execution_mode != NBODY_MODE_PARALLEL) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    if (config->execution_mode == NBODY_MODE_SEQUENTIAL &&
        config->num_threads != 1) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    if (config->execution_mode == NBODY_MODE_PARALLEL &&
        (config->num_threads < 1 || config->num_threads > 256)) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    /* History configuration */

    if (config->record_history != 0 &&
        config->record_history != 1) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    if (config->snapshot_interval <= 0) {
        return NBODY_ERROR_INVALID_CONFIG;
    }

    /* Scheduling strategy */

    if (config->scheduling_strategy != SCHED_STATIC_CONTIGUOUS &&
        config->scheduling_strategy != SCHED_STATIC_CYCLIC &&
        config->scheduling_strategy != SCHED_DYNAMIC &&
        config->scheduling_strategy != SCHED_GUIDED) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    if (config->scheduling_chunk_size <= 0) {
        return NBODY_ERROR_INVALID_CONFIG;
    }

    /* Loop parallelization strategy */

    if (config->loop_strategy != LOOP_OUTER &&
        config->loop_strategy != LOOP_INNER &&
        config->loop_strategy != LOOP_COLLAPSED_2) {

        return NBODY_ERROR_INVALID_CONFIG;
    }

    return NBODY_SUCCESS;
}


/* =========================================================
   BODY VALIDATION
   ========================================================= */

NBodyResult validate_bodies(
    const Body *bodies,
    int32_t num_bodies
) {

    if (bodies == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    if (num_bodies <= 0) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    for (int32_t i = 0; i < num_bodies; i++) {

        const Body *body = &bodies[i];

        if (!isfinite(body->mass) || body->mass <= 0.0) {
            return NBODY_ERROR_INVALID_CONFIG;
        }

        for (int axis = 0; axis < 3; axis++) {

            if (!isfinite(body->position[axis])) {
                return NBODY_ERROR_INVALID_CONFIG;
            }

            if (!isfinite(body->velocity[axis])) {
                return NBODY_ERROR_INVALID_CONFIG;
            }
        }
    }

    return NBODY_SUCCESS;
}
