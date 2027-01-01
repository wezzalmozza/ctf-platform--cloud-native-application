#include <stdio.h>

/* The flag is written after the text when the instance starts. */
volatile char note[64] = "note to self: ";

int main(void) {
    puts("Nothing to see here, move along.");
    return note[0] == 0;
}
