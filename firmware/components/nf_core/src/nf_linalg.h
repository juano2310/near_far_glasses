// Near Far: the one linear solver everything shares. Gauss with partial pivoting; false when singular.
#pragma once
#include <cmath>
#include <utility>

namespace nf {
template <int N, class T>
bool solve(T (&m)[N][N + 1], T* x, int n = N) {      // n < N solves the leading block; the right-hand side stays in column N
  for (int c = 0; c < n; ++c) {
    int p = c;
    for (int r = c + 1; r < n; ++r) if (std::fabs(m[r][c]) > std::fabs(m[p][c])) p = r;
    if (std::fabs(m[p][c]) < T(1e-9)) return false;
    if (p != c) for (int k = c; k <= N; ++k) std::swap(m[p][k], m[c][k]);
    for (int r = c + 1; r < n; ++r) {
      const T f = m[r][c] / m[c][c];
      for (int k = c; k < n; ++k) m[r][k] -= f * m[c][k];
      m[r][N] -= f * m[c][N];
    }
  }
  for (int r = n - 1; r >= 0; --r) {
    T s = m[r][N];
    for (int k = r + 1; k < n; ++k) s -= m[r][k] * x[k];
    x[r] = s / m[r][r];
  }
  return true;
}
}  // namespace nf
