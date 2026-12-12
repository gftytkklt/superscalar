#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(int argc, char *argv[]) {
  int n = (argc >= 2 ? atoi(argv[1]) : 1);
  printf("%s: argv[1] = %d\n", argv[0], n);

  char buf[16];
  sprintf(buf, "%d", n + 1);
  // NTerm keeps the typed command in argv[0]. Search PATH for bare names.
  execlp(argv[0], argv[0], buf, (char *)NULL);
  printf("exec-test: execlp failed\n");
  return EXIT_FAILURE;
}
