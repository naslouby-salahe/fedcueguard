#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifndef EPISODE_LIMIT
#define EPISODE_LIMIT 16
#endif

#define CELL_BITS 6
#define BUNDLE_COUNT 5
#define BUNDLE_HEADER_BYTES 32

typedef struct {
    uint16_t groups;
    uint16_t cycles;
    double threshold;
    uint8_t *layout;
    int8_t *weights;
    float scale;
    size_t wire_bytes;
    size_t ram_bytes;
} CompactDetector;

typedef struct {
    uint32_t count;
    double threshold;
    CompactDetector models[BUNDLE_COUNT];
    size_t wire_bytes;
    size_t ram_bytes;
} StreamModel;

typedef struct {
    double total;
    uint32_t step;
} StreamState;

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

static int fill_weights(const uint8_t *bmap, const int8_t *vals, size_t n_vals,
                        int8_t *weights, size_t total_cells) {
    size_t vi = 0;
    for (size_t idx = 0; idx < total_cells; ++idx) {
        uint8_t bit = (bmap[idx >> 3] >> (7 - (idx & 7))) & 1;
        if (bit) {
            if (vi >= n_vals) return -1;
            weights[idx] = vals[vi++];
        }
    }
    return vi == n_vals ? 0 : -1;
}

static void build_layout(uint8_t *layout, const uint8_t *cols, uint16_t groups, uint16_t cycles) {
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

static int parse_single(const uint8_t *buf, size_t len, uint16_t cycles, CompactDetector *det) {
    if (len < 10) return -1;
    uint16_t groups = 0;
    double threshold = 0.0;
    memcpy(&groups, buf, 2);
    memcpy(&threshold, buf + 2, 8);
    if (cycles == 0 || isnan(threshold) || groups == 0 || (groups % cycles) != 0) return -1;
    size_t levels_off = 10 + (size_t)groups;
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
    int8_t *weights = (int8_t *)calloc(total_cells, sizeof(*weights));
    if (!layout || !weights) { free(layout); free(weights); return -1; }
    build_layout(layout, buf + 10, groups, cycles);
    if (fill_weights(bmap, vals, n_vals, weights, total_cells) != 0) {
        free(layout); free(weights); return -1;
    }
    memset(det, 0, sizeof(*det));
    det->groups = groups;
    det->cycles = cycles;
    det->threshold = threshold;
    det->layout = layout;
    det->weights = weights;
    det->scale = scale;
    det->wire_bytes = len;
    det->ram_bytes = sizeof(*det) + (size_t)CELL_BITS * groups + total_cells * sizeof(*weights);
    return 0;
}

static void free_model(StreamModel *m) {
    for (uint32_t k = 0; k < m->count; ++k) {
        free(m->models[k].layout);
        free(m->models[k].weights);
    }
}

static int parse_stream_model(const uint8_t *buf, size_t len, uint16_t cycles,
                              int is_bundle, StreamModel *out) {
    memset(out, 0, sizeof(*out));
    if (!is_bundle) {
        if (parse_single(buf, len, cycles, &out->models[0]) != 0) return -1;
        out->count = 1;
        out->threshold = out->models[0].threshold;
        out->wire_bytes = len;
        out->ram_bytes = sizeof(StreamState) + sizeof(StreamModel) + out->models[0].ram_bytes - sizeof(CompactDetector);
        return 0;
    }
    if (len < BUNDLE_HEADER_BYTES || memcmp(buf, "FCG1", 4) != 0) return -1;
    double threshold = 0.0;
    uint32_t sizes[BUNDLE_COUNT];
    memcpy(&threshold, buf + 4, 8);
    memcpy(sizes, buf + 12, sizeof(sizes));
    if (!isfinite(threshold)) return -1;
    size_t off = BUNDLE_HEADER_BYTES;
    size_t ram = sizeof(StreamState) + sizeof(StreamModel);
    for (uint32_t k = 0; k < BUNDLE_COUNT; ++k) {
        if (sizes[k] == 0 || off + sizes[k] > len) {
            out->count = k;
            free_model(out);
            return -1;
        }
        if (parse_single(buf + off, sizes[k], cycles, &out->models[k]) != 0) {
            out->count = k;
            free_model(out);
            return -1;
        }
        ram += out->models[k].ram_bytes - sizeof(CompactDetector);
        off += sizes[k];
    }
    if (off != len) {
        out->count = BUNDLE_COUNT;
        free_model(out);
        return -1;
    }
    out->count = BUNDLE_COUNT;
    out->threshold = threshold;
    out->wire_bytes = len;
    out->ram_bytes = ram;
    return 0;
}

static inline double score_single(const CompactDetector *det, const float *w) {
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

static inline uint8_t stream_step(const StreamModel *m, StreamState *st,
                                  const float *w, int reset) {
    if (reset || st->step >= EPISODE_LIMIT) {
        st->total = 0.0;
        st->step = 0;
    }
    double s = 0.0;
    for (uint32_t k = 0; k < m->count; ++k) {
        s += score_single(&m->models[k], w);
    }
    s /= (double)m->count;
    st->total += s;
    st->step += 1;
    return (uint8_t)((st->total / (double)st->step) > m->threshold);
}

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}

int main(int argc, char **argv) {
    if (argc != 7) {
        fprintf(stderr, "Usage: %s <single|bundle> <model.bin> <cycles> <windows.bin> <resets.bin> <alerts.bin>\n",
                argv[0]);
        return 2;
    }
    const int is_bundle = strcmp(argv[1], "bundle") == 0;
    if (!is_bundle && strcmp(argv[1], "single") != 0) return 2;
    char *end = NULL;
    long cyc = strtol(argv[3], &end, 10);
    if (*end || cyc <= 0 || cyc > UINT16_MAX) return 2;

    size_t m_len = 0, w_len = 0, r_len = 0, a_len = 0;
    uint8_t *m_buf = read_all(argv[2], &m_len);
    uint8_t *w_buf = read_all(argv[4], &w_len);
    uint8_t *r_buf = read_all(argv[5], &r_len);
    uint8_t *a_buf = read_all(argv[6], &a_len);
    if (!m_buf || !w_buf || !r_buf || !a_buf) return 3;

    StreamModel model;
    if (parse_stream_model(m_buf, m_len, (uint16_t)cyc, is_bundle, &model) != 0) return 4;

    uint32_t n_win = 0, n_cols = 0;
    if (w_len < 8) return 4;
    memcpy(&n_win, w_buf, 4);
    memcpy(&n_cols, w_buf + 4, 4);
    if (!n_win || !n_cols ||
        w_len - 8 != (size_t)n_win * n_cols * sizeof(float) ||
        r_len != (size_t)n_win || a_len != (size_t)n_win) return 4;
    for (uint32_t k = 0; k < model.count; ++k) {
        for (size_t j = 0; j < (size_t)model.models[k].groups * CELL_BITS; ++j) {
            if (model.models[k].layout[j] >= n_cols) return 4;
        }
    }
    const float *windows = (const float *)(w_buf + 8);

    /* Verify exact constant-memory streaming parity across arbitrary chunk/packet boundaries */
    const uint32_t chunks[4] = {1, 3, 7, 16};
    size_t mismatches = 0;
    size_t alerts = 0;
    for (int ci = 0; ci < 4; ++ci) {
        StreamState st = {0.0, 0};
        uint32_t csz = chunks[ci];
        size_t c_alerts = 0;
        for (uint32_t base = 0; base < n_win; base += csz) {
            uint32_t lim = base + csz < n_win ? base + csz : n_win;
            for (uint32_t i = base; i < lim; ++i) {
                uint8_t got = stream_step(&model, &st, windows + (size_t)i * n_cols, r_buf[i]);
                if (got != a_buf[i]) mismatches++;
                if (got) c_alerts++;
            }
        }
        if (ci == 0) alerts = c_alerts;
    }

    /* Time complete ordered passes, including every boundary and changing input. */
    const uint32_t sample_n = 101;
    double lat_ns[101];
    volatile uint64_t sink = 0;
    for (uint32_t i = 0; i < sample_n; ++i) {
        struct timespec t0, t1;
        StreamState st = {0.0, 0};
        uint64_t acc = 0;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        for (uint32_t j = 0; j < n_win; ++j) {
            acc += stream_step(&model, &st, windows + (size_t)j * n_cols, r_buf[j]);
        }
        clock_gettime(CLOCK_MONOTONIC, &t1);
        if (acc != alerts) return 5;
        sink += acc;
        double ns = (double)(t1.tv_sec - t0.tv_sec) * 1e9 + (double)(t1.tv_nsec - t0.tv_nsec);
        lat_ns[i] = ns / (double)n_win;
    }
    qsort(lat_ns, sample_n, sizeof(double), cmp_double);
    double med = lat_ns[sample_n / 2];
    double p95 = lat_ns[(size_t)(sample_n * 0.95)];
    double p99 = lat_ns[(size_t)(sample_n * 0.99)];

    printf("wire_bytes=%zu ram_bytes=%zu state_bytes=%zu windows=%u alerts=%zu mismatches=%zu med_ns=%.1f p95_ns=%.1f p99_ns=%.1f\n",
           model.wire_bytes, model.ram_bytes, sizeof(StreamState), n_win, alerts, mismatches, med, p95, p99);

    free_model(&model);
    free(m_buf);
    free(w_buf);
    free(r_buf);
    free(a_buf);
    return mismatches == 0 ? 0 : 5;
}
