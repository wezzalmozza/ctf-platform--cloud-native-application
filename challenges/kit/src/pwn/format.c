#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char secret[64] = {0};
    char line[160];
    setvbuf(stdout, NULL, _IONBF, 0);
    strncpy(secret, getenv("FLAG"), sizeof secret - 1);
    clearenv();

    puts("Say something:");
    if (fgets(line, sizeof line, stdin))
        printf(line);
    return 0;
}
