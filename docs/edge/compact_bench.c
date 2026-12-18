#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define CELL_BITS 6
#define CELLS_PER_GROUP (1 << CELL_BITS)

typedef struct {
    uint16_t groups;
    uint16_t cycles;
    uint16_t tests;
    double threshold;
    uint8_t *layout;   /* 6 * groups column indices (uint8) */
    uint8_t *test_cols;   /* adaptive only: window column of each test */
    float *test_cuts;     /* adaptive only: float32 cut of each test */
    int8_t *weights;
    float scale;
    size_t wire_bytes;
    size_t ram_bytes;
} CompactDetector;

static uint8_t *read_all(const char *path, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (sz < 0) { fclose(f); return NULL; }
    uint8_t *buf = (uint8_t *)malloc((size_t)sz);
    if (!buf) { fclose(f); return NULL; }
    if (fread(buf, 1, (size_t)sz, f) != (size_t)sz) {
        free(buf); fclose(f); return NULL;
    }
    fclose(f);
    *out_len = (size_t)sz;
    return buf;
}

static int fill_weights(const uint8_t *bmap, size_t bmap_bytes, const int8_t *vals,
                        size_t n_vals, int8_t *weights, size_t total_cells) {
    (void)bmap_bytes;
    size_t vi = 0;
    for (size_t idx = 0; idx < total_cells; ++idx) {
        uint8_t byte = bmap[idx >> 3];
        uint8_t bit = (byte >> (7 - (idx & 7))) & 1;
        if (bit) {
            if (vi >= n_vals) return -1;
            weights[idx] = vals[vi++];
        }
    }
    return vi == n_vals ? 0 : -1;
}

static void build_layout(uint8_t *layout, const uint8_t *cols, uint16_t groups, uint16_t cycles) {
    /* Reconstruct cyclic shifts (same as Python np.roll(columns, shift, axis=1).ravel()) */
    uint16_t d = groups / cycles;
    for (uint16_t s = 0; s < CELL_BITS; ++s) {
        for (uint16_t c = 0; c < cycles; ++c) {
            for (uint16_t j = 0; j < d; ++j) {
                uint16_t src_j = (uint16_t)((j + d - (s % d)) % d);
                layout[(size_t)s * groups + (size_t)c * d + j] = cols[(size_t)c * d + src_j];
            }
        }
    }
}

static int finish_detector(const uint8_t *buf, size_t len, size_t levels_off,
                           const uint8_t *layout_cols, CompactDetector *det) {
    uint16_t groups = det->groups;
    size_t total_cells = (size_t)groups << CELL_BITS;
    size_t bmap_bytes = (total_cells + 7) / 8;
    if (len < levels_off + 4 + bmap_bytes) return -1;
    float scale = 0.0f;
    memcpy(&scale, buf + levels_off, 4);
    if (!isfinite(scale) || scale < 0) return -1;
    const uint8_t *bmap = buf + levels_off + 4;
    const int8_t *vals = (const int8_t *)(bmap + bmap_bytes);
    size_t n_vals = len - (levels_off + 4 + bmap_bytes);

    uint8_t *layout = (uint8_t *)malloc((size_t)CELL_BITS * groups);
    int8_t *weights = calloc(total_cells, sizeof(*weights));
    if (!layout || !weights) { free(layout); free(weights); return -1; }
    build_layout(layout, layout_cols, groups, det->cycles);
    if (fill_weights(bmap, bmap_bytes, vals, n_vals, weights, total_cells) != 0) {
        free(layout); free(weights); return -1;
    }
    det->layout = layout;
    det->weights = weights;
    det->scale = scale;
    det->wire_bytes = len;
    det->ram_bytes = sizeof(*det) + (size_t)CELL_BITS * groups + total_cells * sizeof(*weights)
                   + (size_t)det->tests * (sizeof(uint8_t) + sizeof(float));
    return 0;
}

static int parse_detector(const uint8_t *buf, size_t len, uint16_t cycles, CompactDetector *det) {
    if (len < 10) return -1;
    uint16_t groups = 0;
    double threshold = 0.0;
    memcpy(&groups, buf, 2);
    memcpy(&threshold, buf + 2, 8);
    if (cycles == 0 || isnan(threshold) || groups == 0 || (groups % cycles) != 0) return -1;
    memset(det, 0, sizeof(*det));
    det->groups = groups;
    det->cycles = cycles;
    det->threshold = threshold;
    return finish_detector(buf, len, 10 + groups, buf + 10, det);
}

/* Adaptive layout: <HHHd> header (cycles, tests, groups, threshold), uint8 test columns,
   float32 test cuts, uint8 layout over tests, then the shared levels block. */
static int parse_adaptive(const uint8_t *buf, size_t len, uint16_t cycles, CompactDetector *det) {
    const size_t head = 14;
    if (len < head) return -1;
    uint16_t hdr_cycles = 0, tests = 0, groups = 0;
    double threshold = 0.0;
    memcpy(&hdr_cycles, buf, 2);
    memcpy(&tests, buf + 2, 2);
    memcpy(&groups, buf + 4, 2);
    memcpy(&threshold, buf + 6, 8);
    if (cycles == 0 || hdr_cycles != cycles || isnan(threshold) || tests == 0 || groups == 0 ||
        (groups % cycles) != 0 || tests > 256) return -1;
    size_t cuts_off = head + tests;
    size_t layout_off = cuts_off + (size_t)tests * sizeof(float);
    size_t levels_off = layout_off + groups;
    if (len < levels_off) return -1;
    memset(det, 0, sizeof(*det));
    det->groups = groups;
    det->cycles = cycles;
    det->tests = tests;
    det->threshold = threshold;
    det->test_cols = (uint8_t *)malloc(tests);
    det->test_cuts = (float *)malloc((size_t)tests * sizeof(float));
    if (!det->test_cols || !det->test_cuts) return -1;
    memcpy(det->test_cols, buf + head, tests);
    memcpy(det->test_cuts, buf + cuts_off, (size_t)tests * sizeof(float));
    for (uint16_t t = 0; t < tests; ++t)
        if (!isfinite(det->test_cuts[t])) return -1;
    for (uint16_t g = 0; g < groups; ++g)
        if (buf[layout_off + g] >= tests) return -1;
    return finish_detector(buf, len, levels_off, buf + layout_off, det);
}

static inline double score_one_window(const CompactDetector *det, const float *w) {
    const uint16_t g = det->groups;
    const uint8_t *l0 = det->layout;
    const uint8_t *l1 = l0 + g;
    const uint8_t *l2 = l1 + g;
    const uint8_t *l3 = l2 + g;
    const uint8_t *l4 = l3 + g;
    const uint8_t *l5 = l4 + g;
    const int8_t *wt = det->weights;
    double acc = 0.0;
    for (uint16_t i = 0; i < g; ++i) {
        uint32_t code = (uint32_t)(w[l0[i]] > 0.0f)
                      | ((uint32_t)(w[l1[i]] > 0.0f) << 1)
                      | ((uint32_t)(w[l2[i]] > 0.0f) << 2)
                      | ((uint32_t)(w[l3[i]] > 0.0f) << 3)
                      | ((uint32_t)(w[l4[i]] > 0.0f) << 4)
                      | ((uint32_t)(w[l5[i]] > 0.0f) << 5);
        acc += (double)(wt[((size_t)i << CELL_BITS) | code] * det->scale);
    }
    return acc / (double)g;
}

static inline double score_one_adaptive(const CompactDetector *det, const float *w) {
    uint8_t bits[256];
    for (uint16_t t = 0; t < det->tests; ++t)
        bits[t] = (uint8_t)(w[det->test_cols[t]] > det->test_cuts[t]);
    const uint16_t g = det->groups;
    double acc = 0.0;
    for (uint16_t i = 0; i < g; ++i) {
        uint32_t code = 0;
        for (uint16_t r = 0; r < CELL_BITS; ++r)
            code |= (uint32_t)bits[det->layout[(size_t)r * g + i]] << r;
        acc += (double)(det->weights[((size_t)i << CELL_BITS) | code] * det->scale);
    }
    return acc / (double)g;
}

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "Usage: %s <detector.bin> <cycles> <windows.bin> <ref.bin> [adaptive]\n",
                argv[0]);
        return 2;
    }
    char *end;
    long count = strtol(argv[2], &end, 10);
    if (*end || count <= 0 || count > UINT16_MAX) return 2;
    uint16_t cycles = (uint16_t)count;
    size_t det_len = 0, win_len = 0, ref_len = 0;
    uint8_t *det_buf = read_all(argv[1], &det_len);
    uint8_t *win_buf = read_all(argv[3], &win_len);
    uint8_t *ref_buf = read_all(argv[4], &ref_len);
    if (!det_buf || !win_buf || !ref_buf) return 3;

    const int adaptive = argc > 5 && strcmp(argv[5], "adaptive") == 0;
    double (*scorer)(const CompactDetector *, const float *) =
        adaptive ? score_one_adaptive : score_one_window;
    CompactDetector det;
    if ((adaptive ? parse_adaptive(det_buf, det_len, cycles, &det)
                  : parse_detector(det_buf, det_len, cycles, &det)) != 0) return 4;

    uint32_t n_win = 0, n_cols = 0;
    if (win_len < 8) return 4;
    memcpy(&n_win, win_buf, 4);
    memcpy(&n_cols, win_buf + 4, 4);
    if (!n_win || !n_cols || n_win > (win_len - 8) / sizeof(float) / n_cols ||
        win_len - 8 != (size_t)n_win * n_cols * sizeof(float) ||
        ref_len != (size_t)n_win * sizeof(double)) return 4;
    for (size_t k = 0; k < (size_t)det.groups * CELL_BITS; ++k)
        if (!adaptive && det.layout[k] >= n_cols) return 4;
    for (uint16_t t = 0; t < det.tests; ++t)
        if (det.test_cols[t] >= n_cols) return 4;
    const float *windows = (const float *)(win_buf + 8);
    const double *ref = (const double *)ref_buf;

    /* Correctness verification */
    double max_err = 0.0;
    size_t alerts = 0;
    size_t ref_alerts = 0;
    for (uint32_t i = 0; i < n_win; ++i) {
        double s = scorer(&det, windows + (size_t)i * n_cols);
        if (!isfinite(s) || !isfinite(ref[i]) ||
            ((s > det.threshold) != (ref[i] > det.threshold))) return 5;
        double err = fabs(s - ref[i]);
        if (err > max_err) max_err = err;
        if (s > det.threshold) alerts++;
        if (ref[i] > det.threshold) ref_alerts++;
    }

    /* Warmup */
    volatile double sink = 0.0;
    for (uint32_t i = 0; i < n_win; ++i) {
        sink += scorer(&det, windows + (size_t)i * n_cols);
    }

    /* Measure per-window latency across 2000 sampled windows (or all if fewer), 500 repetitions */
    uint32_t sample_n = n_win < 2000 ? n_win : 2000;
    double *lat_ns = (double *)malloc((size_t)sample_n * sizeof(double));
    if (!lat_ns) return 3;
    double (*volatile score)(const CompactDetector *, const float *) = scorer;
    const int reps = 500;
    for (uint32_t i = 0; i < sample_n; ++i) {
        const float *w = windows + (size_t)i * n_cols;
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        double acc = 0.0;
        for (int r = 0; r < reps; ++r) {
            acc += score(&det, w);
        }
        clock_gettime(CLOCK_MONOTONIC, &t1);
        sink += acc;
        double ns = (double)(t1.tv_sec - t0.tv_sec) * 1e9 + (double)(t1.tv_nsec - t0.tv_nsec);
        lat_ns[i] = ns / (double)reps;
    }
    qsort(lat_ns, sample_n, sizeof(double), cmp_double);
    double med = lat_ns[sample_n / 2];
    double p95 = lat_ns[(size_t)(sample_n * 0.95)];
    double p99 = lat_ns[(size_t)(sample_n * 0.99)];

    printf("wire_bytes=%zu ram_bytes=%zu max_err=%.3e alerts=%zu/%zu med_ns=%.1f p95_ns=%.1f p99_ns=%.1f\n",
           det.wire_bytes, det.ram_bytes, max_err, alerts, ref_alerts, med, p95, p99);

    free(lat_ns);
    free(det.layout);
    free(det.weights);
    free(det.test_cols);
    free(det.test_cuts);
    free(det_buf);
    free(win_buf);
    free(ref_buf);
    return (max_err < 1e-5 && alerts == ref_alerts) ? 0 : 5;
}
