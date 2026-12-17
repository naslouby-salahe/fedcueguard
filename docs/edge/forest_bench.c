#define _POSIX_C_SOURCE 200809L
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    uint8_t col;
    uint32_t right;
    float val;
} TreeNode;

typedef struct {
    uint16_t n_trees;
    double threshold;
    uint32_t *roots;
    TreeNode *nodes;
    size_t total_nodes;
    size_t wire_bytes;
    size_t ram_bytes;
} ForestModel;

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

static int build_preorder(const uint8_t *raw, uint32_t n_nodes, uint32_t *pos, TreeNode *out, uint32_t base) {
    if (*pos >= n_nodes) return -1;
    uint32_t idx = (*pos)++;
    uint8_t col = raw[(size_t)idx * 5];
    float val = 0.0f;
    memcpy(&val, raw + (size_t)idx * 5 + 1, 4);
    out[idx].col = col;
    out[idx].val = val;
    if (col == 255) {
        out[idx].right = 0;
        return 0;
    }
    if (build_preorder(raw, n_nodes, pos, out, base) != 0) return -1;
    out[idx].right = base + *pos;
    if (build_preorder(raw, n_nodes, pos, out, base) != 0) return -1;
    return 0;
}

static int parse_forest(const uint8_t *buf, size_t len, ForestModel *m) {
    if (len < 10) return -1;
    uint16_t n_trees = 0;
    double threshold = 0.0;
    memcpy(&n_trees, buf, 2);
    memcpy(&threshold, buf + 2, 8);
    if (!n_trees || isnan(threshold)) return -1;
    size_t off = 10;
    size_t total_nodes = 0;
    for (uint16_t t = 0; t < n_trees; ++t) {
        if (off + 4 > len) return -1;
        uint32_t tbytes = 0;
        memcpy(&tbytes, buf + off, 4);
        off += 4;
        if (!tbytes || tbytes % 5 != 0 || tbytes > len - off) return -1;
        total_nodes += tbytes / 5;
        off += tbytes;
    }
    if (off != len) return -1;

    uint32_t *roots = (uint32_t *)malloc((size_t)n_trees * sizeof(uint32_t));
    TreeNode *nodes = (TreeNode *)malloc(total_nodes * sizeof(TreeNode));
    if (!roots || !nodes) { free(roots); free(nodes); return -1; }

    off = 10;
    uint32_t cursor = 0;
    for (uint16_t t = 0; t < n_trees; ++t) {
        uint32_t tbytes = 0;
        memcpy(&tbytes, buf + off, 4);
        off += 4;
        uint32_t n_nodes = tbytes / 5;
        roots[t] = cursor;
        uint32_t pos = 0;
        if (build_preorder(buf + off, n_nodes, &pos, nodes + cursor, cursor) != 0 || pos != n_nodes) {
            free(roots); free(nodes); return -1;
        }
        cursor += n_nodes;
        off += tbytes;
    }

    m->n_trees = n_trees;
    m->threshold = threshold;
    m->roots = roots;
    m->nodes = nodes;
    m->total_nodes = total_nodes;
    m->wire_bytes = len;
    m->ram_bytes = sizeof(*m) + (size_t)n_trees * sizeof(uint32_t) + total_nodes * sizeof(TreeNode);
    return 0;
}

static inline double score_one_window(const ForestModel *m, const float *w) {
    double acc = 0.0;
    const TreeNode *nodes = m->nodes;
    for (uint16_t t = 0; t < m->n_trees; ++t) {
        uint32_t idx = m->roots[t];
        while (nodes[idx].col != 255) {
            idx = (w[nodes[idx].col] <= nodes[idx].val) ? (idx + 1) : nodes[idx].right;
        }
        acc += (double)nodes[idx].val;
    }
    return acc / (double)m->n_trees;
}

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "Usage: %s <forest.bin> <windows.bin> <ref.bin>\n", argv[0]);
        return 2;
    }
    size_t f_len = 0, win_len = 0, ref_len = 0;
    uint8_t *f_buf = read_all(argv[1], &f_len);
    uint8_t *win_buf = read_all(argv[2], &win_len);
    uint8_t *ref_buf = read_all(argv[3], &ref_len);
    if (!f_buf || !win_buf || !ref_buf) return 3;

    ForestModel m;
    if (parse_forest(f_buf, f_len, &m) != 0) return 4;

    uint32_t n_win = 0, n_cols = 0;
    if (win_len < 8) return 4;
    memcpy(&n_win, win_buf, 4);
    memcpy(&n_cols, win_buf + 4, 4);
    if (!n_win || !n_cols || n_win > (win_len - 8) / sizeof(float) / n_cols ||
        win_len - 8 != (size_t)n_win * n_cols * sizeof(float) ||
        ref_len != (size_t)n_win * sizeof(double)) return 4;
    for (size_t k = 0; k < m.total_nodes; ++k)
        if (m.nodes[k].col != 255 && m.nodes[k].col >= n_cols) return 4;
    const float *windows = (const float *)(win_buf + 8);
    const double *ref = (const double *)ref_buf;

    double max_err = 0.0;
    size_t alerts = 0, ref_alerts = 0;
    for (uint32_t i = 0; i < n_win; ++i) {
        double s = score_one_window(&m, windows + (size_t)i * n_cols);
        if (!isfinite(s) || !isfinite(ref[i]) ||
            ((s > m.threshold) != (ref[i] > m.threshold))) return 5;
        double err = fabs(s - ref[i]);
        if (err > max_err) max_err = err;
        if (s > m.threshold) alerts++;
        if (ref[i] > m.threshold) ref_alerts++;
    }

    volatile double sink = 0.0;
    for (uint32_t i = 0; i < n_win; ++i) {
        sink += score_one_window(&m, windows + (size_t)i * n_cols);
    }

    uint32_t sample_n = n_win < 2000 ? n_win : 2000;
    double *lat_ns = (double *)malloc((size_t)sample_n * sizeof(double));
    if (!lat_ns) return 3;
    double (*volatile score)(const ForestModel *, const float *) = score_one_window;
    const int reps = 500;
    for (uint32_t i = 0; i < sample_n; ++i) {
        const float *w = windows + (size_t)i * n_cols;
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        double acc = 0.0;
        for (int r = 0; r < reps; ++r) {
            acc += score(&m, w);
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

    printf("wire_bytes=%zu nodes=%zu ram_bytes=%zu max_err=%.3e alerts=%zu/%zu med_ns=%.1f p95_ns=%.1f p99_ns=%.1f\n",
           m.wire_bytes, m.total_nodes, m.ram_bytes, max_err, alerts, ref_alerts, med, p95, p99);

    free(lat_ns);
    free(m.roots);
    free(m.nodes);
    free(f_buf);
    free(win_buf);
    free(ref_buf);
    return (max_err < 1e-5 && alerts == ref_alerts) ? 0 : 5;
}
