#include <stdio.h>
#include <string.h>

/* The hidden password is written after the marker when the instance starts. */
volatile unsigned char box[8 + 40] = "LOCKDATA";
static const unsigned char key[4] = {0x4b, 0x1d, 0xa7, 0x32};

int check(const char *guess) {
    if (strlen(guess) != 37)
        return 0;
    for (int i = 0; i < 37; i++)
        if ((unsigned char)((guess[i] ^ key[i % 4]) + i) != box[8 + i])
            return 0;
    return 1;
}

int main(void) {
    char guess[64];
    printf("Password: ");
    if (!fgets(guess, sizeof guess, stdin))
        return 1;
    guess[strcspn(guess, "\n")] = 0;
    puts(check(guess) ? "The box opens. That was the flag!" : "The box stays closed.");
    return 0;
}
