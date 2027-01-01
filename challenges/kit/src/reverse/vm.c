#include <stdio.h>
#include <string.h>

/* The program of the machine is written after the marker when the instance starts. */
volatile unsigned char memory[8 + 504] = "TINYVM1:";

static int execute(const char *input) {
    unsigned char a = 0;
    for (const volatile unsigned char *pc = memory + 8;; pc += 2) {
        switch (pc[0]) {
        case 0x10: a = input[pc[1] & 63]; break;
        case 0x21: a ^= pc[1]; break;
        case 0x32: a += pc[1]; break;
        case 0x43: if (a != pc[1]) return 0; break;
        case 0xff: return 1;
        default: return 0;
        }
    }
}

int main(void) {
    char input[64] = {0};
    printf("Password: ");
    if (!fgets(input, sizeof input, stdin))
        return 1;
    input[strcspn(input, "\n")] = 0;
    puts(execute(input) ? "Program accepted. That was the flag!" : "Program rejected.");
    return 0;
}
