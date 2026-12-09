# Menu test fix: Developer page assertion (bounded refactor)

Model: Muse Spark 1.3. Effort: Low.

## Context

The bounded refactor (branch `bounded-refactor-characterisation`, commit
`3b05438df`) removed the Developer page menu item from `appmode/shell.py`.
That removal was approved. It breaks one existing test, which still expects
the item to be present. This prompt fixes that one test. Nothing else.

## The failing test

`MoreDetailTabsTest.test_detail_tabs_follow_more_detail` in
`tests/test_appmode_prescriptive.py`. Its last assertion is:

```python
self.assertIn("Developer page", detail_names)
```

where `detail_names = window._iris_menu_names(advanced=True)`. After the
approved removal, the item is gone in both the plain and the advanced menu.

## The fix

Change only that one assertion, from `assertIn` to `assertNotIn`, and add
a comment naming the bounded-refactor removal:

```python
detail_names = window._iris_menu_names(advanced=True)
# Bounded refactor removed the Developer page menu item.
self.assertNotIn("Developer page", detail_names)
```

Do not change any other line in the test. Do not change the
implementation. Do not change any other test. The plain-menu assertion
(`assertNotIn("Developer page", plain_names)`) already expects the item
absent; leave it as it is.

## Verify

Run the single test and confirm it passes. Then run the refactor
characterisation tests (`tests/test_refactor_characterisation_*.py`) and
confirm no new failure appears beyond the already-documented environmental
failures. Run `ruff format` on the changed file, re-stage anything
formatting touched, then run `ruff format --check` on the staged content
before finishing.

## Report

Write `prompts/menu-test-fix-report.md`. Record the model and effort
actually run, the test result, and the characterisation-test result.
Then stop. Do not commit. Do not push. Charles reviews first.

## Touch only

- `tests/test_appmode_prescriptive.py`
- `prompts/menu-test-fix-report.md`
