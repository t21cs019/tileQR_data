/* mk_gompfwd.sh が生成。版を持たない中継：各関数は jmp *gf_ptr[i]。gf_ptr[i] の初期値は遅延解決の入口。 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#define GF_N 20
extern char gf_stub_0[];
extern char gf_stub_1[];
extern char gf_stub_2[];
extern char gf_stub_3[];
extern char gf_stub_4[];
extern char gf_stub_5[];
extern char gf_stub_6[];
extern char gf_stub_7[];
extern char gf_stub_8[];
extern char gf_stub_9[];
extern char gf_stub_10[];
extern char gf_stub_11[];
extern char gf_stub_12[];
extern char gf_stub_13[];
extern char gf_stub_14[];
extern char gf_stub_15[];
extern char gf_stub_16[];
extern char gf_stub_17[];
extern char gf_stub_18[];
extern char gf_stub_19[];
static const char *gf_name[GF_N] = {
    "GOMP_barrier",
    "GOMP_critical_name_end",
    "GOMP_critical_name_start",
    "GOMP_parallel",
    "GOMP_single_start",
    "GOMP_task",
    "GOMP_taskloop",
    "GOMP_taskwait",
    "omp_get_max_threads",
    "omp_get_num_places",
    "omp_get_num_threads",
    "omp_get_num_threads_",
    "omp_get_place_num_procs",
    "omp_get_thread_num",
    "omp_get_thread_num_",
    "omp_get_wtime",
    "omp_in_parallel",
    "omp_init_lock",
    "omp_set_lock",
    "omp_unset_lock",
};
__attribute__((visibility("hidden"))) void *gf_ptr[GF_N] = {
    (void *)gf_stub_0,
    (void *)gf_stub_1,
    (void *)gf_stub_2,
    (void *)gf_stub_3,
    (void *)gf_stub_4,
    (void *)gf_stub_5,
    (void *)gf_stub_6,
    (void *)gf_stub_7,
    (void *)gf_stub_8,
    (void *)gf_stub_9,
    (void *)gf_stub_10,
    (void *)gf_stub_11,
    (void *)gf_stub_12,
    (void *)gf_stub_13,
    (void *)gf_stub_14,
    (void *)gf_stub_15,
    (void *)gf_stub_16,
    (void *)gf_stub_17,
    (void *)gf_stub_18,
    (void *)gf_stub_19,
};
__attribute__((visibility("hidden"))) void *gf_resolve(int i) {
    static void *h;
    if (!h) h = dlopen("libgomp.so.1", RTLD_NOW | RTLD_GLOBAL);
    void *p = h ? dlsym(h, gf_name[i]) : NULL;
    if (!p) { fprintf(stderr, "[gompfwd] %s を libgomp から解決できない: %s\n", gf_name[i], dlerror()); abort(); }
    __atomic_store_n(&gf_ptr[i], p, __ATOMIC_RELEASE);
    if (getenv("GOMPFWD_VERBOSE")) {
        Dl_info di; dladdr(p, &di);
        fprintf(stderr, "[gompfwd] %s -> %s\n", gf_name[i], di.dli_fname ? di.dli_fname : "?");
    }
    return p;
}
/* 遅延解決の入口：引数レジスタ（rdi rsi rdx rcx r8 r9、可変長引数の rax）を退避して gf_resolve(i) を呼び、本物へ jmp。
   OpenMP の API・GOMP_* に浮動小数の引数を取るものは無いので xmm は退避しない。 */
__asm__(
"    .text\n"
"    .type gf_lazy,@function\n"
"gf_lazy:\n"
"    push %rdi\n    push %rsi\n    push %rdx\n    push %rcx\n    push %r8\n    push %r9\n    push %rax\n"
"    mov %r11d, %edi\n"
"    call gf_resolve\n"
"    mov %rax, %r11\n"
"    pop %rax\n    pop %r9\n    pop %r8\n    pop %rcx\n    pop %rdx\n    pop %rsi\n    pop %rdi\n"
"    jmp *%r11\n"
"    .size gf_lazy,.-gf_lazy\n"
"    .globl GOMP_barrier\n    .type GOMP_barrier,@function\nGOMP_barrier:\n    jmp *gf_ptr+0(%rip)\n    .size GOMP_barrier,.-GOMP_barrier\n"
"    .type gf_stub_0,@function\ngf_stub_0:\n    mov $0, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_critical_name_end\n    .type GOMP_critical_name_end,@function\nGOMP_critical_name_end:\n    jmp *gf_ptr+8(%rip)\n    .size GOMP_critical_name_end,.-GOMP_critical_name_end\n"
"    .type gf_stub_1,@function\ngf_stub_1:\n    mov $1, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_critical_name_start\n    .type GOMP_critical_name_start,@function\nGOMP_critical_name_start:\n    jmp *gf_ptr+16(%rip)\n    .size GOMP_critical_name_start,.-GOMP_critical_name_start\n"
"    .type gf_stub_2,@function\ngf_stub_2:\n    mov $2, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_parallel\n    .type GOMP_parallel,@function\nGOMP_parallel:\n    jmp *gf_ptr+24(%rip)\n    .size GOMP_parallel,.-GOMP_parallel\n"
"    .type gf_stub_3,@function\ngf_stub_3:\n    mov $3, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_single_start\n    .type GOMP_single_start,@function\nGOMP_single_start:\n    jmp *gf_ptr+32(%rip)\n    .size GOMP_single_start,.-GOMP_single_start\n"
"    .type gf_stub_4,@function\ngf_stub_4:\n    mov $4, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_task\n    .type GOMP_task,@function\nGOMP_task:\n    jmp *gf_ptr+40(%rip)\n    .size GOMP_task,.-GOMP_task\n"
"    .type gf_stub_5,@function\ngf_stub_5:\n    mov $5, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_taskloop\n    .type GOMP_taskloop,@function\nGOMP_taskloop:\n    jmp *gf_ptr+48(%rip)\n    .size GOMP_taskloop,.-GOMP_taskloop\n"
"    .type gf_stub_6,@function\ngf_stub_6:\n    mov $6, %r11d\n    jmp gf_lazy\n"
"    .globl GOMP_taskwait\n    .type GOMP_taskwait,@function\nGOMP_taskwait:\n    jmp *gf_ptr+56(%rip)\n    .size GOMP_taskwait,.-GOMP_taskwait\n"
"    .type gf_stub_7,@function\ngf_stub_7:\n    mov $7, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_max_threads\n    .type omp_get_max_threads,@function\nomp_get_max_threads:\n    jmp *gf_ptr+64(%rip)\n    .size omp_get_max_threads,.-omp_get_max_threads\n"
"    .type gf_stub_8,@function\ngf_stub_8:\n    mov $8, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_num_places\n    .type omp_get_num_places,@function\nomp_get_num_places:\n    jmp *gf_ptr+72(%rip)\n    .size omp_get_num_places,.-omp_get_num_places\n"
"    .type gf_stub_9,@function\ngf_stub_9:\n    mov $9, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_num_threads\n    .type omp_get_num_threads,@function\nomp_get_num_threads:\n    jmp *gf_ptr+80(%rip)\n    .size omp_get_num_threads,.-omp_get_num_threads\n"
"    .type gf_stub_10,@function\ngf_stub_10:\n    mov $10, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_num_threads_\n    .type omp_get_num_threads_,@function\nomp_get_num_threads_:\n    jmp *gf_ptr+88(%rip)\n    .size omp_get_num_threads_,.-omp_get_num_threads_\n"
"    .type gf_stub_11,@function\ngf_stub_11:\n    mov $11, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_place_num_procs\n    .type omp_get_place_num_procs,@function\nomp_get_place_num_procs:\n    jmp *gf_ptr+96(%rip)\n    .size omp_get_place_num_procs,.-omp_get_place_num_procs\n"
"    .type gf_stub_12,@function\ngf_stub_12:\n    mov $12, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_thread_num\n    .type omp_get_thread_num,@function\nomp_get_thread_num:\n    jmp *gf_ptr+104(%rip)\n    .size omp_get_thread_num,.-omp_get_thread_num\n"
"    .type gf_stub_13,@function\ngf_stub_13:\n    mov $13, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_thread_num_\n    .type omp_get_thread_num_,@function\nomp_get_thread_num_:\n    jmp *gf_ptr+112(%rip)\n    .size omp_get_thread_num_,.-omp_get_thread_num_\n"
"    .type gf_stub_14,@function\ngf_stub_14:\n    mov $14, %r11d\n    jmp gf_lazy\n"
"    .globl omp_get_wtime\n    .type omp_get_wtime,@function\nomp_get_wtime:\n    jmp *gf_ptr+120(%rip)\n    .size omp_get_wtime,.-omp_get_wtime\n"
"    .type gf_stub_15,@function\ngf_stub_15:\n    mov $15, %r11d\n    jmp gf_lazy\n"
"    .globl omp_in_parallel\n    .type omp_in_parallel,@function\nomp_in_parallel:\n    jmp *gf_ptr+128(%rip)\n    .size omp_in_parallel,.-omp_in_parallel\n"
"    .type gf_stub_16,@function\ngf_stub_16:\n    mov $16, %r11d\n    jmp gf_lazy\n"
"    .globl omp_init_lock\n    .type omp_init_lock,@function\nomp_init_lock:\n    jmp *gf_ptr+136(%rip)\n    .size omp_init_lock,.-omp_init_lock\n"
"    .type gf_stub_17,@function\ngf_stub_17:\n    mov $17, %r11d\n    jmp gf_lazy\n"
"    .globl omp_set_lock\n    .type omp_set_lock,@function\nomp_set_lock:\n    jmp *gf_ptr+144(%rip)\n    .size omp_set_lock,.-omp_set_lock\n"
"    .type gf_stub_18,@function\ngf_stub_18:\n    mov $18, %r11d\n    jmp gf_lazy\n"
"    .globl omp_unset_lock\n    .type omp_unset_lock,@function\nomp_unset_lock:\n    jmp *gf_ptr+152(%rip)\n    .size omp_unset_lock,.-omp_unset_lock\n"
"    .type gf_stub_19,@function\ngf_stub_19:\n    mov $19, %r11d\n    jmp gf_lazy\n"
);
