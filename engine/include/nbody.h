
#ifndef NBODY_H
#define NBODY_H

#include <stdint.h>

/* =========================================================
   SHARED LIBRARY EXPORTS
   ========================================================= */

#if defined(_WIN32)

    #if defined(NBODY_BUILD)
        #define NBODY_API __declspec(dllexport)
    #else
        #define NBODY_API __declspec(dllimport)
    #endif

    #define NBODY_CALL __cdecl

#else

    #define NBODY_API __attribute__((visibility("default")))
    #define NBODY_CALL

#endif


/* =========================================================
   ERROR CODES
   ========================================================= */

typedef enum {
    NBODY_SUCCESS = 0,
    NBODY_ERROR_INVALID_ARGUMENT = 1,
    NBODY_ERROR_INVALID_CONFIG = 2,
    NBODY_ERROR_ALLOCATION = 3,
    NBODY_ERROR_INVALID_STATE = 4,
    NBODY_ERROR_BUFFER_TOO_SMALL = 5,
    NBODY_ERROR_OUT_OF_RANGE = 6,
    NBODY_ERROR_THREAD = 7,
    NBODY_ERROR_INTERNAL = 8
} NBodyResult;


/* =========================================================
   EXECUTION MODES
   ========================================================= */

#define NBODY_MODE_SEQUENTIAL  INT32_C(0)
#define NBODY_MODE_PARALLEL    INT32_C(1)


/* =========================================================
   SIMULATION STATES
   ========================================================= */

#define SIM_READY       INT32_C(0)
#define SIM_RUNNING     INT32_C(1)
#define SIM_PAUSED      INT32_C(2)
#define SIM_COMPLETED   INT32_C(3)
#define SIM_STOPPED     INT32_C(4)
#define SIM_ERROR       INT32_C(5)


/* =========================================================
   SCHEDULING STRATEGIES
   ========================================================= */

typedef enum {
    SCHED_STATIC_CONTIGUOUS = 0,
    SCHED_STATIC_CYCLIC = 1,
    SCHED_DYNAMIC = 2,
    SCHED_GUIDED = 3
} SchedulingStrategy;


/* =========================================================
   LOOP PARALLELIZATION STRATEGIES
   ========================================================= */

typedef enum {
    LOOP_OUTER = 0,
    LOOP_INNER = 1,
    LOOP_COLLAPSED_2 = 2
} LoopParallelizationStrategy;


/* =========================================================
   PUBLIC DATA STRUCTURES
   ========================================================= */

typedef struct {
    double mass;
    double position[3];
    double velocity[3];
} Body;


typedef struct {
    int32_t num_bodies;
    int32_t num_steps;
    int32_t num_threads;
    int32_t execution_mode;

    double dt;

    int32_t record_history;
    int32_t snapshot_interval;

    SchedulingStrategy scheduling_strategy;
    int32_t scheduling_chunk_size;

    LoopParallelizationStrategy loop_strategy;

} SimulationConfig;


typedef struct {
    double elapsed_time;
    int32_t completed_steps;
    int32_t total_steps;
} SimulationStats;


typedef struct {
    int32_t step;
    double simulation_time;
} SnapshotInfo;


/* =========================================================
   OPAQUE SIMULATION OBJECT
   ========================================================= */

typedef struct Simulation Simulation;


/* =========================================================
   SIMULATION LIFECYCLE
   ========================================================= */

NBODY_API NBodyResult NBODY_CALL nbody_create(
    const SimulationConfig *config,
    const Body *initial_bodies,
    Simulation **out_simulation
);

NBODY_API NBodyResult NBODY_CALL nbody_destroy(
    Simulation *simulation
);


/* =========================================================
   SIMULATION CONTROL
   ========================================================= */

NBODY_API NBodyResult NBODY_CALL nbody_run(
    Simulation *simulation
);

NBODY_API NBodyResult NBODY_CALL nbody_pause(
    Simulation *simulation
);

NBODY_API NBodyResult NBODY_CALL nbody_resume(
    Simulation *simulation
);

NBODY_API NBodyResult NBODY_CALL nbody_stop(
    Simulation *simulation
);

NBODY_API NBodyResult NBODY_CALL nbody_reset(
    Simulation *simulation
);


/* =========================================================
   SIMULATION INFORMATION
   ========================================================= */

NBODY_API NBodyResult NBODY_CALL nbody_get_status(
    const Simulation *simulation,
    int32_t *out_status
);

NBODY_API NBodyResult NBODY_CALL nbody_get_stats(
    const Simulation *simulation,
    SimulationStats *out_stats
);


/* =========================================================
   LIVE SNAPSHOT
   ========================================================= */

NBODY_API NBodyResult NBODY_CALL nbody_copy_snapshot(
    const Simulation *simulation,
    Body *buffer,
    int32_t buffer_capacity,
    SnapshotInfo *out_info
);


/* =========================================================
   RECORDED SNAPSHOTS
   ========================================================= */

NBODY_API NBodyResult NBODY_CALL nbody_get_snapshot_count(
    const Simulation *simulation,
    int32_t *out_count
);

NBODY_API NBodyResult NBODY_CALL nbody_copy_recorded_snapshot(
    const Simulation *simulation,
    int32_t snapshot_index,
    Body *buffer,
    int32_t buffer_capacity,
    SnapshotInfo *out_info
);


#endif
