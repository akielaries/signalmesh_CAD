#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
// grid a* with heading state: 0/45/90 moves, 45 degree turns only, through vias, per-cell soft costs
typedef struct { float f, g; int s; } node;
static node *hp; static int hn, hcap;
static void hpush(float f, float g, int s) {
  if (hn == hcap) { hcap *= 2; hp = realloc(hp, sizeof(node) * hcap); }
  int i = hn++;
  while (i > 0) { int p = (i - 1) / 2; if (hp[p].f <= f) { break; } hp[i] = hp[p]; i = p; }
  hp[i].f = f; hp[i].g = g; hp[i].s = s;
}
static node hpop(void) {
  node top = hp[0]; node last = hp[--hn]; int i = 0;
  for (;;) {
    int c = 2 * i + 1; if (c >= hn) { break; }
    if (c + 1 < hn && hp[c + 1].f < hp[c].f) { c++; }
    if (last.f <= hp[c].f) { break; }
    hp[i] = hp[c]; i = c;
  }
  hp[i] = last; return top;
}
static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
int astar(int nx, int ny, const uint8_t *tm, const uint8_t *vm, const float *cost, const float *vcost,
          int nsrc, const int *src, int gi, int gj, int glmask, float via_cost, float turn, float hw,
          int maxpop, int *out, int outcap) {
  long n = (long)4 * ny * nx * 9; float *best = malloc(sizeof(float) * n); int *prev = malloc(sizeof(int) * n);
  for (long k = 0; k < n; k++) { best[k] = 1e30f; }
  memset(prev, 0xff, sizeof(int) * n);
  hcap = 1 << 16; hn = 0; hp = malloc(sizeof(node) * hcap);
  #define H(i, j) ({ int dx = abs((i) - gi), dy = abs((j) - gj); int mx = dx > dy ? dx : dy, mn = dx > dy ? dy : dx; (mx + 0.41421356f * mn) * hw; })
  for (int k = 0; k < nsrc; k++) {
    int l = src[3 * k], i = src[3 * k + 1], j = src[3 * k + 2];
    if (i < 0 || j < 0 || i >= nx || j >= ny) { continue; }
    int s = ((l * ny + j) * nx + i) * 9 + 8; best[s] = 0; hpush(H(i, j), 0, s);
  }
  int pops = 0, res = -1;
  while (hn) {
    node t = hpop(); int s = t.s; float g = t.g;
    if (best[s] < g - 1e-6f) { continue; }
    int d = s % 9, c = s / 9, i = c % nx, j = (c / nx) % ny, l = c / nx / ny;
    if (i == gi && j == gj && ((glmask >> l) & 1)) {
      int len = 0;
      while (s >= 0 && len < outcap) { int cc = s / 9; out[3 * len] = cc / nx / ny; out[3 * len + 1] = cc % nx; out[3 * len + 2] = (cc / nx) % ny; len++; s = prev[s]; }
      res = len; break;
    }
    if (++pops > maxpop) { res = -2; break; }
    for (int q = 0; q < (d == 8 ? 8 : 3); q++) {
      int nd = d == 8 ? q : (q == 0 ? d : (q == 1 ? (d + 1) % 8 : (d + 7) % 8));
      int a = i + DX[nd], b = j + DY[nd];
      if (a < 0 || b < 0 || a >= nx || b >= ny) { continue; }
      long ci = ((long)l * ny + b) * nx + a;
      if (tm[ci] && !(a == gi && b == gj)) { continue; }
      float ng = g + ((nd & 1) ? 1.41421356f : 1.0f) + ((d != 8 && nd != d) ? turn : 0.0f) + (cost ? cost[ci] : 0.0f);
      int ns = (int)(ci * 9 + nd);
      if (ng < best[ns] - 1e-6f) { best[ns] = ng; prev[ns] = s; hpush(ng + H(a, b), ng, ns); }
    }
    if (d != 8 && !vm[(long)j * nx + i]) {
      for (int l2 = 0; l2 < 4; l2++) {
        long ci = ((long)l2 * ny + j) * nx + i;
        if (l2 == l || tm[ci]) { continue; }
        float ng = g + via_cost + (vcost ? vcost[(long)j * nx + i] : 0.0f);
        int ns = (int)(ci * 9 + 8);
        if (ng < best[ns] - 1e-6f) { best[ns] = ng; prev[ns] = s; hpush(ng + H(i, j), ng, ns); }
      }
    }
  }
  free(best); free(prev); free(hp);
  return res;
}
