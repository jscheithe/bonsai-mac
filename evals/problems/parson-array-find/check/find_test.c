/* Hidden acceptance tests for json_array_find. Each case maps to one requirement
 * in PROMPT.md; allocations are counted to catch leaks and accidental frees. */
#include <stdio.h>
#include <stdlib.h>
#include "parson.h"

static int passed = 0, failed = 0;
static long live_allocs = 0;
static void *count_malloc(size_t size) { live_allocs++; return malloc(size); }
static void count_free(void *p) { if (p) { live_allocs--; } free(p); }

#define CHECK(name, cond) do { \
    if (cond) { passed++; } else { failed++; printf("FAIL: %s\n", name); } \
} while (0)

int main(void) {
    JSON_Value *root, *empty, *needle, *missing, *nested;
    JSON_Array *arr, *none;
    size_t idx;
    setvbuf(stdout, NULL, _IONBF, 0);   /* FAIL lines before a crash (a double free) still show */
    json_set_allocation_functions(count_malloc, count_free);
    root = json_parse_string("[1, \"two\", {\"a\": [1, 2]}, 1, null, [true, {\"b\": 2}], \"two\"]");
    arr = json_array(root);
    empty = json_parse_string("[]");
    none = json_array(empty);

    needle = json_value_init_number(1);
    idx = 99;
    CHECK("match at the first position", json_array_find(arr, needle, &idx) == 1 && idx == 0);
    json_value_free(needle);

    needle = json_value_init_null();
    idx = 99;
    CHECK("match in the middle", json_array_find(arr, needle, &idx) == 1 && idx == 4);
    json_value_free(needle);

    needle = json_value_init_string("two");
    idx = 99;
    CHECK("first of several matches", json_array_find(arr, needle, &idx) == 1 && idx == 1);
    CHECK("NULL index is allowed", json_array_find(arr, needle, NULL) == 1);
    json_value_free(needle);

    missing = json_value_init_string("three");
    idx = 99;
    CHECK("no match returns 0", json_array_find(arr, missing, &idx) == 0);
    CHECK("no match leaves index unchanged", idx == 99);
    CHECK("empty array", json_array_find(none, missing, &idx) == 0 && idx == 99);
    CHECK("NULL array", json_array_find(NULL, missing, &idx) == 0 && idx == 99);
    CHECK("NULL value", json_array_find(arr, NULL, &idx) == 0 && idx == 99);
    CHECK("NULL array and value", json_array_find(NULL, NULL, NULL) == 0);
    json_value_free(missing);

    nested = json_parse_string("{\"a\": [1, 2]}");
    idx = 99;
    CHECK("equal nested object", json_array_find(arr, nested, &idx) == 1 && idx == 2);
    json_value_free(nested);
    nested = json_parse_string("[true, {\"b\": 2}]");
    idx = 99;
    CHECK("equal nested array", json_array_find(arr, nested, &idx) == 1 && idx == 5);
    json_value_free(nested);
    nested = json_parse_string("[true, {\"b\": 3}]");
    CHECK("nested difference is not a match", json_array_find(arr, nested, NULL) == 0);
    json_value_free(nested);

    CHECK("array unchanged", json_array_get_count(arr) == 7);
    json_value_free(root);
    json_value_free(empty);
    CHECK("memory: no leaks or double frees", live_allocs == 0);
    printf("find tests: %d passed, %d failed\n", passed, failed);
    return failed ? 1 : 0;
}
