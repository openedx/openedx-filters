"""
Tests for inspecting filters without running their pipelines.
"""
import json
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from openedx_filters.inspection import get_filter_report
from openedx_filters.learning.filters import CourseEnrollmentStarted

ENROLLMENT = CourseEnrollmentStarted.filter_type


class FilterReportTests(SimpleTestCase):
    """Check the operator report against local Django settings."""

    @override_settings(OPEN_EDX_FILTERS_CONFIG={})
    def test_builtins_without_configuration(self):
        """The catalog is independent of filters used by this process."""
        report = get_filter_report()
        self.assertEqual(list(report), sorted(report))
        self.assertEqual(report[ENROLLMENT], {
            "builtin": True, "configured": False, "pipeline": [], "fail_silently": True,
        })
        self.assertIn("org.openedx.content_authoring.lms.page.url.requested.v1", report)
        self.assertIn("org.openedx.authentication.login.form.generated.v1", report)
        self.assertIn("org.openedx.management.command.contextmanager.requested.v1", report)
        self.assertNotIn("", report)

    @override_settings(OPEN_EDX_FILTERS_CONFIG={ENROLLMENT: []})
    def test_explicitly_empty_pipeline(self):
        """An empty entry is distinct from an absent configuration."""
        entry = get_filter_report()[ENROLLMENT]
        self.assertTrue(entry["configured"])
        self.assertEqual(entry["pipeline"], [])

    def test_reports_declared_order_without_imports_or_extra_options(self):
        """Private options stay out of JSON and reporting cannot change live settings."""
        steps = ["example.Second", "example.First", "example.Second"]
        config = {ENROLLMENT: {"pipeline": steps.copy(), "fail_silently": False, "secret": object()}}
        with self.settings(OPEN_EDX_FILTERS_CONFIG=config), patch("openedx_filters.tooling.import_string") as importer:
            report = get_filter_report()
        importer.assert_not_called()
        self.assertEqual(json.loads(json.dumps(report))[ENROLLMENT], {
            "builtin": True, "configured": True, "pipeline": steps, "fail_silently": False,
        })
        report[ENROLLMENT]["pipeline"].clear()
        self.assertEqual(config[ENROLLMENT]["pipeline"], steps)
        self.assertIn("secret", config[ENROLLMENT])

    @override_settings(OPEN_EDX_FILTERS_CONFIG={
        "plugin.filter": "plugin.Step",
        ENROLLMENT: ["example.A", "example.B"],
    })
    def test_shorthand_and_external_filters(self):
        """Report configured plugin types without claiming they are built in."""
        report = get_filter_report()
        self.assertEqual(report["plugin.filter"], {
            "builtin": False, "configured": True, "pipeline": ["plugin.Step"], "fail_silently": True,
        })
        self.assertEqual(report[ENROLLMENT]["pipeline"], ["example.A", "example.B"])
        self.assertTrue(report[ENROLLMENT]["fail_silently"])

    def test_invalid_options_do_not_leak_values(self):
        """Do not serialize arbitrary structures from a malformed setting."""
        for options in ({"pipeline": [{"secret": "value"}]}, {"fail_silently": {"secret": "value"}}):
            with self.subTest(options=options), self.settings(OPEN_EDX_FILTERS_CONFIG={ENROLLMENT: options}):
                with self.assertRaises(ValueError) as error:
                    get_filter_report()
                self.assertIn(ENROLLMENT, str(error.exception))
                self.assertNotIn("secret", str(error.exception))
