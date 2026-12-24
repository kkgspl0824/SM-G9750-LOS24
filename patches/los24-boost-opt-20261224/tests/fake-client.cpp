// SPDX-License-Identifier: Apache-2.0
extern "C" int acquire(int, int, int*, int);
extern "C" int release(int);
extern "C" int perf_lock_acq(int h, int ms, int* args, int count) {
    return acquire(h, ms, args, count);
}
#ifndef MISSING_RELEASE
extern "C" int perf_lock_rel(int h) { return release(h); }
#endif
