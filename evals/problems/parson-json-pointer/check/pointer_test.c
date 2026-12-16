/* Hidden acceptance tests for json_value_get_pointer / json_value_set_pointer.
 * Every case maps to one requirement in PROMPT.md. Allocations are counted via
 * parson's allocator hooks, so leaks, double frees and "old value not freed"
 * show up as failures instead of going unnoticed. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "parson.h"

static int passed = 0, failed = 0;
static long live_allocs = 0;

static void *count_malloc(size_t size) { live_allocs++; return malloc(size); }
static void count_free(void *p) { if (p) { live_allocs--; } free(p); }

#define CHECK(name, cond) do { \
    if (cond) { passed++; } \
    else { failed++; printf("FAIL: %s\n", name); } \
} while (0)

static const char *DOC =
    "{\"a\":{\"b\":1},\"\":5,\"a/b\":2,\"m~n\":3,\"arr\":[10,20,30],"
    "\"s\":\"str\",\"n\":null,\"nested\":{\"arr\":[{\"x\":1}]}}";

static double num_at(const JSON_Value *root, const char *ptr) {
    const JSON_Value *v = json_value_get_pointer(root, ptr);
    return v && json_value_get_type(v) == JSONNumber ? json_value_get_number(v) : -1;
}

static void test_get(void) {
    JSON_Value *root = json_parse_string(DOC);
    CHECK("get: empty pointer resolves to root", json_value_get_pointer(root, "") == root);
    CHECK("get: nested object", num_at(root, "/a/b") == 1);
    CHECK("get: empty token addresses the empty key", num_at(root, "/") == 5);
    CHECK("get: ~1 decodes to /", num_at(root, "/a~1b") == 2);
    CHECK("get: ~0 decodes to ~", num_at(root, "/m~0n") == 3);
    CHECK("get: invalid escape ~2 is rejected", json_value_get_pointer(root, "/a~2b") == NULL);
    CHECK("get: dangling ~ is rejected", json_value_get_pointer(root, "/m~") == NULL);
    CHECK("get: pointer without leading / is rejected", json_value_get_pointer(root, "a") == NULL);
    CHECK("get: array index 0", num_at(root, "/arr/0") == 10);
    CHECK("get: last array index", num_at(root, "/arr/2") == 30);
    CHECK("get: leading zero is rejected", json_value_get_pointer(root, "/arr/01") == NULL);
    CHECK("get: \"-\" is rejected", json_value_get_pointer(root, "/arr/-") == NULL);
    CHECK("get: index out of range", json_value_get_pointer(root, "/arr/3") == NULL);
    CHECK("get: non-numeric index", json_value_get_pointer(root, "/arr/1a") == NULL);
    CHECK("get: negative index", json_value_get_pointer(root, "/arr/-1") == NULL);
    CHECK("get: empty index token", json_value_get_pointer(root, "/arr/") == NULL);
    CHECK("get: huge index does not overflow",
          json_value_get_pointer(root, "/arr/18446744073709551617") == NULL);
    CHECK("get: traversal into a string fails", json_value_get_pointer(root, "/s/0") == NULL);
    CHECK("get: traversal into a number fails", json_value_get_pointer(root, "/a/b/c") == NULL);
    CHECK("get: null value is returned", json_value_get_pointer(root, "/n") != NULL &&
          json_value_get_type(json_value_get_pointer(root, "/n")) == JSONNull);
    CHECK("get: deep object/array mix", num_at(root, "/nested/arr/0/x") == 1);
    CHECK("get: missing key", json_value_get_pointer(root, "/missing") == NULL);
    CHECK("get: returns a borrowed pointer into root",
          json_value_get_pointer(root, "/a") == json_object_get_value(json_object(root), "a"));
    json_value_free(root);
}

static void test_set(void) {
    JSON_Value *root = json_parse_string(DOC);
    JSON_Value *v;

    v = json_value_init_number(42);
    CHECK("set: replace nested value returns 1", json_value_set_pointer(root, "/a/b", v) == 1);
    CHECK("set: new value is visible", num_at(root, "/a/b") == 42);
    CHECK("set: new value is owned by the tree", json_value_get_pointer(root, "/a/b") == v);

    v = json_value_init_string("x");
    CHECK("set: replace array element returns 1", json_value_set_pointer(root, "/arr/1", v) == 1);
    CHECK("set: array keeps its length", json_array_get_count(json_array(json_value_get_pointer(root, "/arr"))) == 3);
    CHECK("set: array element replaced", json_value_get_pointer(root, "/arr/1") == v);

    v = json_value_init_number(7);
    CHECK("set: empty key", json_value_set_pointer(root, "/", v) == 1 && num_at(root, "/") == 7);

    v = json_value_init_number(8);
    CHECK("set: escaped key", json_value_set_pointer(root, "/a~1b", v) == 1 && num_at(root, "/a~1b") == 8);

    v = json_value_init_number(1);
    CHECK("set: root pointer \"\" fails", json_value_set_pointer(root, "", v) == 0);
    CHECK("set: root unchanged after failure", json_value_get_type(root) == JSONObject);
    json_value_free(v); /* caller still owns it */

    v = json_value_init_number(1);
    CHECK("set: missing parent fails", json_value_set_pointer(root, "/missing/x", v) == 0);
    CHECK("set: no container was created", json_value_get_pointer(root, "/missing") == NULL);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: missing key fails", json_value_set_pointer(root, "/missing", v) == 0);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: index out of range fails", json_value_set_pointer(root, "/arr/3", v) == 0);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: \"-\" fails", json_value_set_pointer(root, "/arr/-", v) == 0);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: leading zero fails", json_value_set_pointer(root, "/arr/01", v) == 0);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: non-container parent fails", json_value_set_pointer(root, "/s/x", v) == 0);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: malformed pointer fails", json_value_set_pointer(root, "/a~2", v) == 0);
    json_value_free(v);

    v = json_value_init_number(1);
    CHECK("set: pointer without / fails", json_value_set_pointer(root, "a", v) == 0);
    json_value_free(v);

    json_value_free(root);
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);   /* FAIL lines before a crash (a double free) still show */
    json_set_allocation_functions(count_malloc, count_free);
    test_get();
    CHECK("memory: get frees everything", live_allocs == 0);
    test_set();
    CHECK("memory: no leaks or double frees (old values freed, failures leave ownership)",
          live_allocs == 0);
    printf("pointer tests: %d passed, %d failed\n", passed, failed);
    return failed ? 1 : 0;
}
