/* Hidden acceptance tests for json_value_get_pointer and json_value_patch.
 * Every case maps to a requirement in PROMPT.md. Each patch case also checks that
 * the input document is unchanged, and allocations are counted through parson's
 * allocator hooks to catch leaks and double frees. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "parson.h"

static int passed = 0, failed = 0;
static long live_allocs = 0;
static void *count_malloc(size_t size) { live_allocs++; return malloc(size); }
static void count_free(void *p) { if (p) { live_allocs--; } free(p); }

#define CHECK(name, cond) do { \
    if (cond) { passed++; } else { failed++; printf("FAIL: %s\n", name); } \
} while (0)

/* Apply patch to doc. expected == NULL means the patch must fail (return NULL). */
static void expect(const char *name, const char *doc_json, const char *patch_json, const char *expected_json) {
    JSON_Value *doc = json_parse_string(doc_json);
    JSON_Value *patch = json_parse_string(patch_json);
    JSON_Value *expected = expected_json ? json_parse_string(expected_json) : NULL;
    char *before = NULL, *after = NULL;
    JSON_Value *result = NULL;
    char label[256];
    if (doc == NULL || patch == NULL || (expected_json && expected == NULL)) {
        printf("FAIL: %s (test data does not parse)\n", name);
        failed++;
        return;
    }
    before = json_serialize_to_string(doc);
    result = json_value_patch(doc, patch);
    after = json_serialize_to_string(doc);
    if (expected_json) {
        CHECK(name, result != NULL && result != doc && json_value_equals(result, expected));
    } else {
        CHECK(name, result == NULL);
    }
    snprintf(label, sizeof label, "%s: document unchanged", name);
    CHECK(label, before && after && strcmp(before, after) == 0);
    json_free_serialized_string(before);
    json_free_serialized_string(after);
    json_value_free(result);
    json_value_free(expected);
    json_value_free(patch);
    json_value_free(doc);
}

static double num_at(const JSON_Value *root, const char *ptr) {
    const JSON_Value *v = json_value_get_pointer(root, ptr);
    return v && json_value_get_type(v) == JSONNumber ? json_value_get_number(v) : -1;
}

static void test_pointer(void) {
    JSON_Value *root = json_parse_string(
        "{\"foo\":[\"bar\",\"baz\"],\"\":0,\"a/b\":1,\"m~n\":8,\"arr\":[10,20],\"s\":\"x\"}");
    CHECK("pointer: \"\" is root", json_value_get_pointer(root, "") == root);
    CHECK("pointer: array element", json_value_get_pointer(root, "/foo/1") != NULL &&
          strcmp(json_value_get_string(json_value_get_pointer(root, "/foo/1")), "baz") == 0);
    CHECK("pointer: empty key", num_at(root, "/") == 0);
    CHECK("pointer: ~1", num_at(root, "/a~1b") == 1);
    CHECK("pointer: ~0", num_at(root, "/m~0n") == 8);
    CHECK("pointer: invalid escape", json_value_get_pointer(root, "/m~2n") == NULL);
    CHECK("pointer: leading zero", json_value_get_pointer(root, "/arr/01") == NULL);
    CHECK("pointer: \"-\" is invalid", json_value_get_pointer(root, "/arr/-") == NULL);
    CHECK("pointer: out of range", json_value_get_pointer(root, "/arr/2") == NULL);
    CHECK("pointer: scalar traversal", json_value_get_pointer(root, "/s/0") == NULL);
    CHECK("pointer: missing leading /", json_value_get_pointer(root, "foo") == NULL);
    CHECK("pointer: NULL root", json_value_get_pointer(NULL, "") == NULL);
    CHECK("pointer: NULL pointer", json_value_get_pointer(root, NULL) == NULL);
    json_value_free(root);
}

static void test_add(void) {
    expect("add: object member", "{\"foo\":\"bar\"}",
           "[{\"op\":\"add\",\"path\":\"/baz\",\"value\":\"qux\"}]", "{\"baz\":\"qux\",\"foo\":\"bar\"}");
    expect("add: existing member is replaced", "{\"a\":1}",
           "[{\"op\":\"add\",\"path\":\"/a\",\"value\":2}]", "{\"a\":2}");
    expect("add: insert into array", "{\"foo\":[\"bar\",\"baz\"]}",
           "[{\"op\":\"add\",\"path\":\"/foo/1\",\"value\":\"qux\"}]", "{\"foo\":[\"bar\",\"qux\",\"baz\"]}");
    expect("add: insert at 0", "[1,2]", "[{\"op\":\"add\",\"path\":\"/0\",\"value\":0}]", "[0,1,2]");
    expect("add: index equal to length appends", "[1,2]",
           "[{\"op\":\"add\",\"path\":\"/2\",\"value\":3}]", "[1,2,3]");
    expect("add: \"-\" appends", "{\"a\":[1]}", "[{\"op\":\"add\",\"path\":\"/a/-\",\"value\":2}]", "{\"a\":[1,2]}");
    expect("add: array value is one element", "{\"foo\":[\"bar\"]}",
           "[{\"op\":\"add\",\"path\":\"/foo/-\",\"value\":[\"abc\",\"def\"]}]",
           "{\"foo\":[\"bar\",[\"abc\",\"def\"]]}");
    expect("add: nested object value", "{\"foo\":\"bar\"}",
           "[{\"op\":\"add\",\"path\":\"/child\",\"value\":{\"grandchild\":{}}}]",
           "{\"foo\":\"bar\",\"child\":{\"grandchild\":{}}}");
    expect("add: whole document", "{\"a\":1}", "[{\"op\":\"add\",\"path\":\"\",\"value\":[1]}]", "[1]");
    expect("add: escaped key", "{\"a/b\":1}", "[{\"op\":\"add\",\"path\":\"/a~1b\",\"value\":2}]", "{\"a/b\":2}");
    expect("add: index past the end fails", "[1,2]", "[{\"op\":\"add\",\"path\":\"/3\",\"value\":3}]", NULL);
    expect("add: leading zero fails", "[1,2]", "[{\"op\":\"add\",\"path\":\"/01\",\"value\":3}]", NULL);
    expect("add: non-numeric index fails", "[1,2]", "[{\"op\":\"add\",\"path\":\"/x\",\"value\":3}]", NULL);
    expect("add: missing parent fails", "{\"foo\":\"bar\"}",
           "[{\"op\":\"add\",\"path\":\"/baz/bat\",\"value\":\"qux\"}]", NULL);
    expect("add: scalar parent fails", "{\"s\":\"x\"}", "[{\"op\":\"add\",\"path\":\"/s/y\",\"value\":1}]", NULL);
    expect("add: invalid escape fails", "{}", "[{\"op\":\"add\",\"path\":\"/a~2\",\"value\":1}]", NULL);
}

static void test_remove_replace(void) {
    expect("remove: object member", "{\"baz\":\"qux\",\"foo\":\"bar\"}",
           "[{\"op\":\"remove\",\"path\":\"/baz\"}]", "{\"foo\":\"bar\"}");
    expect("remove: array element shifts left", "{\"foo\":[\"bar\",\"qux\",\"baz\"]}",
           "[{\"op\":\"remove\",\"path\":\"/foo/1\"}]", "{\"foo\":[\"bar\",\"baz\"]}");
    expect("remove: missing target fails", "{\"a\":1}", "[{\"op\":\"remove\",\"path\":\"/b\"}]", NULL);
    expect("remove: out of range fails", "[1]", "[{\"op\":\"remove\",\"path\":\"/1\"}]", NULL);
    expect("remove: root fails", "{\"a\":1}", "[{\"op\":\"remove\",\"path\":\"\"}]", NULL);
    expect("replace: member", "{\"baz\":\"qux\",\"foo\":\"bar\"}",
           "[{\"op\":\"replace\",\"path\":\"/baz\",\"value\":\"boo\"}]", "{\"baz\":\"boo\",\"foo\":\"bar\"}");
    expect("replace: array element keeps its position", "{\"a\":[1,2,3]}",
           "[{\"op\":\"replace\",\"path\":\"/a/1\",\"value\":9}]", "{\"a\":[1,9,3]}");
    expect("replace: whole document", "{\"a\":1}", "[{\"op\":\"replace\",\"path\":\"\",\"value\":\"x\"}]", "\"x\"");
    expect("replace: missing target fails", "{\"a\":1}",
           "[{\"op\":\"replace\",\"path\":\"/b\",\"value\":2}]", NULL);
}

static void test_move_copy(void) {
    expect("move: between objects",
           "{\"foo\":{\"bar\":\"baz\",\"waldo\":\"fred\"},\"qux\":{\"corge\":\"grault\"}}",
           "[{\"op\":\"move\",\"from\":\"/foo/waldo\",\"path\":\"/qux/thud\"}]",
           "{\"foo\":{\"bar\":\"baz\"},\"qux\":{\"corge\":\"grault\",\"thud\":\"fred\"}}");
    expect("move: within an array", "{\"foo\":[\"all\",\"grass\",\"cows\",\"eat\"]}",
           "[{\"op\":\"move\",\"from\":\"/foo/1\",\"path\":\"/foo/3\"}]",
           "{\"foo\":[\"all\",\"cows\",\"eat\",\"grass\"]}");
    expect("move: from equal to path is a no-op", "{\"a\":{\"b\":1}}",
           "[{\"op\":\"move\",\"from\":\"/a\",\"path\":\"/a\"}]", "{\"a\":{\"b\":1}}");
    expect("move: into its own child fails", "{\"a\":{\"b\":{}}}",
           "[{\"op\":\"move\",\"from\":\"/a\",\"path\":\"/a/b/c\"}]", NULL);
    expect("move: prefix by characters only is allowed", "{\"a\":1,\"ab\":{}}",
           "[{\"op\":\"move\",\"from\":\"/a\",\"path\":\"/ab/x\"}]", "{\"ab\":{\"x\":1}}");
    expect("move: missing from fails", "{\"a\":1}", "[{\"op\":\"move\",\"from\":\"/b\",\"path\":\"/c\"}]", NULL);
    expect("copy: member", "{\"a\":{\"b\":1}}", "[{\"op\":\"copy\",\"from\":\"/a\",\"path\":\"/c\"}]",
           "{\"a\":{\"b\":1},\"c\":{\"b\":1}}");
    expect("copy: is deep", "{\"a\":{\"b\":1}}",
           "[{\"op\":\"copy\",\"from\":\"/a\",\"path\":\"/c\"},{\"op\":\"replace\",\"path\":\"/c/b\",\"value\":2}]",
           "{\"a\":{\"b\":1},\"c\":{\"b\":2}}");
    expect("copy: into an array", "{\"a\":[1,2],\"b\":3}",
           "[{\"op\":\"copy\",\"from\":\"/b\",\"path\":\"/a/1\"}]", "{\"a\":[1,3,2],\"b\":3}");
    expect("copy: missing from fails", "{\"a\":1}", "[{\"op\":\"copy\",\"from\":\"/x\",\"path\":\"/c\"}]", NULL);
}

static void test_test_op(void) {
    expect("test: success", "{\"baz\":\"qux\",\"foo\":[\"a\",2,\"c\"]}",
           "[{\"op\":\"test\",\"path\":\"/baz\",\"value\":\"qux\"},{\"op\":\"test\",\"path\":\"/foo/1\",\"value\":2}]",
           "{\"baz\":\"qux\",\"foo\":[\"a\",2,\"c\"]}");
    expect("test: different value fails", "{\"baz\":\"qux\"}",
           "[{\"op\":\"test\",\"path\":\"/baz\",\"value\":\"bar\"}]", NULL);
    expect("test: escapes are decoded in the right order", "{\"/\":9,\"~1\":10}",
           "[{\"op\":\"test\",\"path\":\"/~01\",\"value\":10}]", "{\"/\":9,\"~1\":10}");
    expect("test: string is not equal to number", "{\"/\":9,\"~1\":10}",
           "[{\"op\":\"test\",\"path\":\"/~01\",\"value\":\"10\"}]", NULL);
    expect("test: missing target fails", "{}", "[{\"op\":\"test\",\"path\":\"/a\",\"value\":null}]", NULL);
    expect("test: deep equality", "{\"a\":{\"b\":[1,{\"c\":true}]}}",
           "[{\"op\":\"test\",\"path\":\"/a\",\"value\":{\"b\":[1,{\"c\":true}]}}]",
           "{\"a\":{\"b\":[1,{\"c\":true}]}}");
}

static void test_invalid(void) {
    JSON_Value *doc = json_parse_string("{\"a\":1}");
    JSON_Value *empty = json_parse_string("[]");
    JSON_Value *not_array = json_parse_string("{\"op\":\"add\",\"path\":\"/b\",\"value\":1}");
    JSON_Value *copy = NULL;
    expect("invalid: unknown op", "{}", "[{\"op\":\"frobnicate\",\"path\":\"/a\"}]", NULL);
    expect("invalid: missing op", "{}", "[{\"path\":\"/a\",\"value\":1}]", NULL);
    expect("invalid: missing path", "{}", "[{\"op\":\"add\",\"value\":1}]", NULL);
    expect("invalid: op is not a string", "{}", "[{\"op\":1,\"path\":\"/a\",\"value\":1}]", NULL);
    expect("invalid: path is not a string", "{}", "[{\"op\":\"add\",\"path\":1,\"value\":1}]", NULL);
    expect("invalid: add without value", "{}", "[{\"op\":\"add\",\"path\":\"/a\"}]", NULL);
    expect("invalid: move without from", "{\"a\":1}", "[{\"op\":\"move\",\"path\":\"/b\"}]", NULL);
    expect("invalid: from is not a string", "{\"a\":1}", "[{\"op\":\"copy\",\"from\":5,\"path\":\"/b\"}]", NULL);
    expect("invalid: operation is not an object", "{}", "[1]", NULL);
    expect("valid: unused members are ignored", "{\"foo\":\"bar\"}",
           "[{\"op\":\"add\",\"path\":\"/baz\",\"value\":\"qux\",\"xyz\":123,\"from\":7}]",
           "{\"foo\":\"bar\",\"baz\":\"qux\"}");
    expect("atomic: a failing later op discards earlier ones", "{\"a\":1}",
           "[{\"op\":\"add\",\"path\":\"/b\",\"value\":2},{\"op\":\"remove\",\"path\":\"/missing\"}]", NULL);
    expect("sequence: ops apply in order", "{\"a\":[]}",
           "[{\"op\":\"add\",\"path\":\"/a/-\",\"value\":1},{\"op\":\"add\",\"path\":\"/a/0\",\"value\":0},"
           "{\"op\":\"move\",\"from\":\"/a/1\",\"path\":\"/b\"}]", "{\"a\":[0],\"b\":1}");
    CHECK("patch is not an array", json_value_patch(doc, not_array) == NULL);
    CHECK("NULL patch", json_value_patch(doc, NULL) == NULL);
    CHECK("NULL document", json_value_patch(NULL, empty) == NULL);
    copy = json_value_patch(doc, empty);
    CHECK("empty patch returns an equal new value", copy != NULL && copy != doc && json_value_equals(copy, doc));
    json_value_free(copy);
    json_value_free(not_array);
    json_value_free(empty);
    json_value_free(doc);
}

int main(void) {
    setvbuf(stdout, NULL, _IONBF, 0);   /* FAIL lines before a crash (a double free) still show */
    json_set_allocation_functions(count_malloc, count_free);
    test_pointer();
    test_add();
    test_remove_replace();
    test_move_copy();
    test_test_op();
    test_invalid();
    CHECK("memory: no leaks or double frees", live_allocs == 0);
    printf("patch tests: %d passed, %d failed\n", passed, failed);
    return failed ? 1 : 0;
}
