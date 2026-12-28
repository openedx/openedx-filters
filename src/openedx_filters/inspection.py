"""
Report the installed Open edX filter catalog and the current service's pipelines.
"""
from inspect import getmembers, isclass
from typing import TypedDict

from django.conf import settings

from openedx_filters.authentication import filters as authentication
from openedx_filters.content_authoring import filters as content_authoring
from openedx_filters.learning import filters as learning
from openedx_filters.management import filters as management
from openedx_filters.tooling import OpenEdxPublicFilter


class FilterInfo(TypedDict):
    """Describe a filter without exposing arbitrary pipeline options."""

    builtin: bool
    configured: bool
    pipeline: list[str]
    fail_silently: bool


def get_filter_report() -> dict[str, FilterInfo]:
    """
    List built-in and configured filter types without loading any pipeline steps.

    Only the filter modules shipped with this library are inspected. A configured
    type outside that catalog may come from a plugin or a misspelled setting.
    """
    builtins = {
        cls.filter_type
        for module in (authentication, content_authoring, learning, management)
        for _, cls in getmembers(module, isclass)
        if issubclass(cls, OpenEdxPublicFilter) and cls.filter_type
    }
    config = getattr(settings, "OPEN_EDX_FILTERS_CONFIG", {})
    report: dict[str, FilterInfo] = {}
    for name in sorted(builtins.union(config)):
        steps, silent, _ = OpenEdxPublicFilter.parse_pipeline_configuration(config.get(name, {}))
        if not isinstance(steps, list) or not all(isinstance(step, str) for step in steps):
            raise ValueError(f"Expected a list of step paths for {name}")
        if not isinstance(silent, bool):
            raise ValueError(f"Expected a boolean fail_silently for {name}")
        report[name] = {
            "builtin": name in builtins,
            "configured": name in config,
            "pipeline": list(steps),
            "fail_silently": silent,
        }
    return report
