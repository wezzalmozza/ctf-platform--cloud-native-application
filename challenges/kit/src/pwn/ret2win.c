/* gcc -fno-stack-protector -no-pie */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

void win(void) {
    char *flag = getenv("FLAG");
    write(1, flag, strlen(flag));
    _exit(0);
}

void visit(void) {
    char message[64];
    puts("Leave a message:");
    read(0, message, 256);
    puts("Thank you, goodbye.");
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);
    visit();
    return 0;
}
