// noaslr: run a program with address space layout randomization off (what debuggers do), so that its addresses repeat
// from run to run. usage: noaslr PROGRAM [ARGS...]
#include <spawn.h>
#include <stdio.h>
#include <sys/wait.h>
#ifndef _POSIX_SPAWN_DISABLE_ASLR
#define _POSIX_SPAWN_DISABLE_ASLR 0x0100
#endif
extern char **environ;
int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: noaslr PROGRAM [ARGS...]\n"); return 2; }
    posix_spawnattr_t a; posix_spawnattr_init(&a);
    posix_spawnattr_setflags(&a, _POSIX_SPAWN_DISABLE_ASLR);
    pid_t pid; int r = posix_spawnp(&pid, argv[1], NULL, &a, argv + 1, environ);
    if (r) { perror("posix_spawnp"); return 127; }
    int st; waitpid(pid, &st, 0);
    return WIFEXITED(st) ? WEXITSTATUS(st) : 128 + WTERMSIG(st);
}
