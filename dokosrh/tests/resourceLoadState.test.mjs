import assert from "node:assert/strict";
import { test } from "node:test";
import { resourceLoadState } from "../src/utils/resourceLoadState.js";

test("resource state distinguishes loading, errors, empty results and loaded data", () => {
	assert.equal(resourceLoadState({ loading: true, error: "failed", loaded: false, hasData: false }), "loading");
	assert.equal(resourceLoadState({ loading: false, error: "failed", loaded: false, hasData: false }), "error");
	assert.equal(resourceLoadState({ loading: false, error: "", loaded: false, hasData: false }), "unloaded");
	assert.equal(resourceLoadState({ loading: false, error: "", loaded: true, hasData: false }), "empty");
	assert.equal(resourceLoadState({ loading: false, error: "", loaded: true, hasData: true }), "ready");
});
