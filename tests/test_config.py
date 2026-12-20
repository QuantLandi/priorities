"""Tests for config.load_priorities and constant consistency."""

from __future__ import annotations

from config import DOMAIN_COLOURS, load_priorities


def test_load_priorities_returns_domains() -> None:
    """load_priorities should return the domains stored in the Excel file."""
    domains = load_priorities()
    assert domains
    assert len({d.name for d in domains}) == len(domains)


def test_domains_have_required_fields() -> None:
    """Every Domain object must have non-empty core fields."""
    for d in load_priorities():
        assert d.rank > 0
        assert d.name
        assert d.description
        assert d.why
        assert d.structural_role


def test_domains_sorted_by_rank() -> None:
    """Domains should come back sorted by rank ascending."""
    domains = load_priorities()
    ranks = [d.rank for d in domains]
    assert ranks == sorted(ranks)


def test_colour_map_covers_all_domains() -> None:
    """Every domain loaded from Excel should have a colour entry."""
    domain_names = {d.name for d in load_priorities()}
    colour_names = set(DOMAIN_COLOURS.keys())
    missing = domain_names - colour_names
    assert not missing, f"Missing colour entries for: {missing}"
