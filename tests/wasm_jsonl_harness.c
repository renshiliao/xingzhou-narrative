#include <stdio.h>
#include "../src/wasm/xzntv_core.c"

int main(void) {
    static char input[IN_CAP];
    int n = (int)fread(input, 1, sizeof(input) - 1, stdin);
    for (int i = 0; i < n; i++) g_in[i] = input[i];
    int rc = xzntv_load(n);
    if (rc == 0) {
        printf("rc=0 nev=%d id=%s status=%s note_len=%d\n", g_nev, g_ev[0].id,
               g_ev[0].status, s_len(g_ev[0].note));
    } else {
        printf("rc=%d\n", rc);
    }
    return 0;
}
