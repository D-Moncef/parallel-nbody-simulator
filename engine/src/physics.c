
#include "internal.h"
#include <math.h>

/*
 * Gravitational constant and softening parameter.
 *
 * These are internal simulation constants for now.
 * They are not part of the public API.
 */
#define GRAVITATIONAL_CONSTANT 1.0
#define SOFTENING 0.01


void calculate_pair_contribution(
    const Body *bodies,
    int32_t i,
    int32_t j,
    double contribution[3]
) {
    if (i == j) {
        contribution[0] = 0.0;
        contribution[1] = 0.0;
        contribution[2] = 0.0;
        return;
    }

    double dx = bodies[j].position[0] - bodies[i].position[0];
    double dy = bodies[j].position[1] - bodies[i].position[1];
    double dz = bodies[j].position[2] - bodies[i].position[2];

    double distance_squared =
        dx * dx + dy * dy + dz * dz
        + SOFTENING * SOFTENING;

    double inverse_distance_cubed =
        1.0 / (distance_squared * sqrt(distance_squared));

    double factor =
        GRAVITATIONAL_CONSTANT *
        bodies[j].mass *
        inverse_distance_cubed;

    contribution[0] = factor * dx;
    contribution[1] = factor * dy;
    contribution[2] = factor * dz;
}



void calculate_accelerations(
    const Body *bodies,
    double (*accelerations)[3],
    int32_t num_bodies
) {
    for (int32_t i = 0; i < num_bodies; i++) {

        accelerations[i][0] = 0.0;
        accelerations[i][1] = 0.0;
        accelerations[i][2] = 0.0;

        for (int32_t j = 0; j < num_bodies; j++) {

            if (i == j) {
                continue;
            }

            double contribution[3];

            calculate_pair_contribution(
                bodies,
                i,
                j,
                contribution
            );

            accelerations[i][0] += contribution[0];
            accelerations[i][1] += contribution[1];
            accelerations[i][2] += contribution[2];
        }
    }
}

