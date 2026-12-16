
#ifndef NBODY_INTERNAL_H
#define NBODY_INTERNAL_H

#include "nbody.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <pthread.h>
#include <time.h>

/* =========================================================
   WORKER CONTEXT
   ========================================================= */

typedef struct {
    struct Simulation *simulation;
    int32_t worker_id;
} WorkerContext;


/* =========================================================
   PORTABLE THREAD BARRIER
   ========================================================= */

typedef struct {
    pthread_mutex_t mutex;
    pthread_cond_t condition;

    int32_t thread_count;
    int32_t waiting_count;
    int32_t generation;
} NBodyBarrier;


/* =========================================================
   INTERNAL SIMULATION STRUCTURE
   ========================================================= */

struct Simulation {

    /* -----------------------------------------------------
       Configuration
       ----------------------------------------------------- */

    SimulationConfig config;
    int32_t num_bodies;


    /* -----------------------------------------------------
       Body data
       ----------------------------------------------------- */

    Body *bodies;
    Body *initial_bodies;


    /* -----------------------------------------------------
       Simulation state
       ----------------------------------------------------- */

    int32_t status;
    int32_t completed_steps;
    double elapsed_time;


    /* -----------------------------------------------------
       Parallel scheduling configuration
       ----------------------------------------------------- */

    SchedulingStrategy scheduling_strategy;
    int32_t scheduling_chunk_size;
    LoopParallelizationStrategy loop_strategy;


    /* -----------------------------------------------------
       Recorded simulation history
       ----------------------------------------------------- */

    Body *history_bodies;
    SnapshotInfo *history_info;

    int32_t snapshot_count;
    int32_t snapshot_capacity;


    /* -----------------------------------------------------
       Persistent worker pool
       ----------------------------------------------------- */

    pthread_t *threads;
    WorkerContext *worker_contexts;

    int32_t threads_created;
    bool workers_initialized;


    /* -----------------------------------------------------
       Worker synchronization
       ----------------------------------------------------- */

    NBodyBarrier barrier;

    pthread_mutex_t worker_mutex;
    pthread_cond_t worker_condition;
    pthread_cond_t completion_condition;


    /* -----------------------------------------------------
       Worker synchronization initialization tracking
       ----------------------------------------------------- */

    bool barrier_initialized;
    bool worker_mutex_initialized;
    bool worker_condition_initialized;
    bool completion_condition_initialized;


    /* -----------------------------------------------------
       Worker coordination state
       ----------------------------------------------------- */

    int32_t work_generation;
    int32_t completed_workers;
    int32_t current_step;

    int64_t next_body_index;

    bool shutdown_workers;


    /* -----------------------------------------------------
       Simulation control synchronization
       ----------------------------------------------------- */

    pthread_mutex_t control_mutex;
    pthread_cond_t control_condition;

    bool control_mutex_initialized;
    bool control_condition_initialized;

    /*
     * Requests are made by external API calls and handled
     * by the thread executing nbody_run().
     */

    bool pause_requested;
    bool stop_requested;

    /*
     * True while nbody_run() is actively executing.
     */

    bool run_active;


    /* -----------------------------------------------------
       Snapshot and body-data synchronization
       ----------------------------------------------------- */

    /*
     * Protects body updates, snapshot copies, and history
     * access against concurrent readers.
     *
     * The execution thread holds this mutex around a whole
     * numerical step. Parallel workers do not acquire it
     * individually.
     */

    pthread_mutex_t snapshot_mutex;
    bool snapshot_mutex_initialized;


    /* -----------------------------------------------------
       Execution timing
       ----------------------------------------------------- */

    struct timespec run_started_at;
    struct timespec pause_started_at;

    double total_paused_time;


    /* -----------------------------------------------------
       Shared acceleration storage
       ----------------------------------------------------- */

    double (*accelerations)[3];

    double (*partial_accelerations)[3];
};


/* =========================================================
   INTERNAL VALIDATION FUNCTIONS
   ========================================================= */

NBodyResult validate_config(
    const SimulationConfig *config
);

NBodyResult validate_bodies(
    const Body *bodies,
    int32_t num_bodies
);


/* =========================================================
   INTERNAL SNAPSHOT FUNCTIONS
   ========================================================= */

NBodyResult record_snapshot(
    Simulation *simulation
);


/* =========================================================
   INTERNAL PHYSICS FUNCTIONS
   ========================================================= */

void calculate_accelerations(
    const Body *bodies,
    double (*accelerations)[3],
    int32_t num_bodies
);

void calculate_pair_contribution(
    const Body *bodies,
    int32_t i,
    int32_t j,
    double contribution[3]
);


/* =========================================================
   INTERNAL SEQUENTIAL ENGINE
   ========================================================= */

NBodyResult run_sequential_step(
    Simulation *simulation
);


/* =========================================================
   INTERNAL BARRIER FUNCTIONS
   ========================================================= */

NBodyResult barrier_init(
    NBodyBarrier *barrier,
    int32_t thread_count
);

void barrier_wait(
    NBodyBarrier *barrier
);

void barrier_destroy(
    NBodyBarrier *barrier
);


/* =========================================================
   INTERNAL PARALLEL ENGINE
   ========================================================= */

void *parallel_worker(void *arg);

NBodyResult initialize_parallel_engine(
    Simulation *simulation
);

NBodyResult run_parallel_engine(
    Simulation *simulation
);

void destroy_parallel_engine(
    Simulation *simulation
);

NBodyResult control_sync_init(Simulation *simulation);

void control_sync_destroy(Simulation *simulation);

bool simulation_control_checkpoint(Simulation *simulation);


#endif
