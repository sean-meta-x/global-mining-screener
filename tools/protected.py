"""Tests that pin an accepted correction in this repo, as pytest node ids "file::function" (fix34g; ported from
the AU station). tools/check_protected.py checks in CI, from the junit report, that each ran and passed."""
PROTECTED = (
    "tests/test_live_katex_check.py::test_pages_parsed_and_ready_marker",
    "tests/test_live_katex_check.py::test_an_app_error_on_another_site_is_reported",
    "tests/test_live_katex_check.py::test_a_closed_escalation_re_escalates_if_the_problem_persists",
    "tests/test_live_katex_check.py::test_no_escalation_when_the_kind_changed_or_a_day_was_skipped",
    "tests/test_live_katex_check.py::test_a_repeat_on_the_next_day_is_escalated",
    "tests/test_live_katex_check.py::test_issue_lookup_does_not_use_the_search_index",
    "tests/test_live_katex_check.py::test_a_full_lookup_without_a_match_is_unverified_and_red",
    "tests/test_live_katex_check.py::test_create_without_an_issue_url_is_unverified_and_red",
    "tests/test_live_katex_check.py::test_the_label_is_made_at_job_start_and_drills_are_marked",
    "tests/test_live_katex_check.py::test_version_must_match_origin_main",
    "tests/test_live_katex_check.py::test_finalize_marks_unchecked_sites",
    "tests/test_live_katex_check.py::test_a_full_list_that_reaches_back_before_yesterday_is_a_real_no_match",
    "tests/test_live_katex_check.py::test_a_failed_labelled_create_never_opens_a_duplicate",
    "tests/test_site_version.py::test_from_import_sees_the_new_value_after_an_ordered_reload",
    "tests/test_ai_freshness.py::test_an_old_reference_json_is_reported_stale",
    "tests/test_escalation_close_guard.py::test_close_needs_a_reason_or_a_commit",
    "tests/test_escalation_close_guard.py::test_reopened_when_closed_without_a_reason",
    "tests/test_reload_own_modules.py::test_every_repo_module_app_imports_is_reloaded",
    "tests/test_reload_own_modules.py::test_the_release_db_path_survives_a_config_reload",
    "tests/test_no_formula_dollars.py::test_model_text_with_many_dollars",
    # split 2026-12-24: these items used to be pinned in the fund-hq heartbeat (fix29 D2/D3, fix34c B, fix34g 3-5)
    "tests/test_station_monitor.py::test_live_check",
    "tests/test_station_monitor.py::test_what_cannot_be_read_is_a_problem",
    "tests/test_station_monitor.py::test_escalated_issues_count_but_drills_do_not",
    "tests/test_station_monitor.py::test_an_alarm_that_cannot_be_delivered_fails_the_run",
)
