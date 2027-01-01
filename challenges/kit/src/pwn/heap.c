/* gcc -fno-stack-protector -no-pie */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct user {
    char name[24];
    void (*greet)(struct user *);
};

void hello(struct user *user) { printf("Hello, %.24s!\n", user->name); }

void win(struct user *user) {
    (void)user;
    puts(getenv("FLAG"));
}

int main(void) {
    struct user *user = NULL;
    char *note, line[16];
    setvbuf(stdout, NULL, _IONBF, 0);
    puts("1: create the user\n2: delete the user\n3: write a note (exactly 32 bytes)\n4: greet the user");

    while (fgets(line, sizeof line, stdin)) {
        switch (line[0]) {
        case '1':
            user = malloc(sizeof *user);
            memset(user, 0, sizeof *user);
            strcpy(user->name, "guest");
            user->greet = hello;
            puts("User created.");
            break;
        case '2':
            free(user);
            puts("User deleted.");
            break;
        case '3':
            note = malloc(32);
            if (fread(note, 1, 32, stdin) == 32)
                puts("Note saved.");
            break;
        case '4':
            if (user)
                user->greet(user);
            break;
        }
    }
    return 0;
}
