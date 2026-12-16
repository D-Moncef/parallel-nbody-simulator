
#include "internal.h"
#include <stdlib.h>

NBodyResult run_sequential_step(Simulation *simulation)
{
    if (simulation == NULL) {
        return NBODY_ERROR_INVALID_ARGUMENT;
    }

    int32_t num_bodies = simulation->num_bodies;

    /* Allocate temporary storage for accelerations. */
    double (*accelerations)[3] =
        malloc((size_t)num_bodies * sizeof(*accelerations));

    if (accelerations == NULL) {
        return NBODY_ERROR_ALLOCATION;
    }

    /*
     * Phase 1:
     * Calculate all accelerations using the current positions.
     * No body is modified during this phase.
     */
    calculate_accelerations(
        simulation->bodies,
        accelerations,
        num_bodies
    );

    /*
     * Phase 2:
     * Update velocities and then positions.
     */
    double dt = simulation->config.dt;

    for (int32_t i = 0; i < num_bodies; i++) {

        for (int axis = 0; axis < 3; axis++) {

            simulation->bodies[i].velocity[axis] +=
                accelerations[i][axis] * dt;

            simulation->bodies[i].position[axis] +=
                simulation->bodies[i].velocity[axis] * dt;
        }
    }

    free(accelerations);

    return NBODY_SUCCESS;
}
