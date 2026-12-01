/* Runs CATG64 native code in user space (no privileged opcodes).
   usage: harness code.bin base dstack_base dstack_top dump_addr dump_len
   prints the final data stack (deepest first) and a hex dump. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <sys/mman.h>
uint64_t run_code(uint64_t entry, uint64_t dsp);
int main(int argc, char **argv) {
    if (argc != 7) { fprintf(stderr, "usage\n"); return 2; }
    uint64_t base = strtoull(argv[2], 0, 0), dsb = strtoull(argv[3], 0, 0), dst = strtoull(argv[4], 0, 0);
    uint64_t da = strtoull(argv[5], 0, 0), dl = strtoull(argv[6], 0, 0);
    FILE *f = fopen(argv[1], "rb"); if (!f) { perror("open"); return 2; }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    size_t sz = ((size_t)n + 0xFFFF) & ~(size_t)0xFFF;
    void *c = mmap((void *)base, sz, PROT_READ | PROT_WRITE | PROT_EXEC,
                   MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (c != (void *)base) { perror("mmap code"); return 2; }
    if (fread(c, 1, n, f) != (size_t)n) { perror("read"); return 2; }
    void *s = mmap((void *)dsb, dst - dsb, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    if (s != (void *)dsb) { perror("mmap stack"); return 2; }
    uint64_t r = run_code(base, dst);
    printf("DSP %016llx\n", (unsigned long long)r);
    for (uint64_t p = dst - 8; p >= r && p < dst; p -= 8) printf("%016llx\n", (unsigned long long)*(uint64_t *)p);
    printf("MEM ");
    for (uint64_t i = 0; i < dl; i++) printf("%02x", ((uint8_t *)da)[i]);
    printf("\n");
    return 0;
}
