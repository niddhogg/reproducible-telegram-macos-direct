// heapshift: injected into swift-frontend, it makes a random set of heap allocations before main, so that every later
// allocation lands at a different address. The compiler's output depends on pointer-keyed orders, and plain ASLR leaves
// the low address bits fixed by the allocation sequence; this samples other sequences. HEAPSHIFT_SEED fixes the choice.
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

__attribute__((constructor)) static void heapshift(void) {
    unsigned seed = 0;
    const char *e = getenv("HEAPSHIFT_SEED");
    if (e) seed = (unsigned)strtoul(e, NULL, 10);
    else { int fd = open("/dev/urandom", O_RDONLY); if (fd >= 0) { if (read(fd, &seed, sizeof seed) < 0) seed = 1; close(fd); } }
    srandom(seed);
    for (size_t sz = 16; sz <= 1008; sz += 16) { int n = random() % 8; while (n--) (void)malloc(sz); }       /* tiny */
    for (size_t sz = 1024; sz <= 15360; sz += 512) { int n = random() % 4; while (n--) (void)malloc(sz); }   /* small */
    if (getenv("HEAPSHIFT_LOG")) { FILE *f = fopen(getenv("HEAPSHIFT_LOG"), "w"); if (f) { fprintf(f, "%u\n", seed); fclose(f); } }
}
