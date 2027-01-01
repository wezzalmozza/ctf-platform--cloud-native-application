#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

struct visitor {
    char name[32];
    int is_admin;
};

int main(void) {
    struct visitor visitor = {0};
    setvbuf(stdout, NULL, _IONBF, 0);

    puts("What is your name?");
    read(0, visitor.name, 40);

    if (visitor.is_admin)
        printf("Welcome, administrator. %s\n", getenv("FLAG"));
    else
        printf("Hello, %.32s. You are not an administrator.\n", visitor.name);
    return 0;
}
