"""A "Gold" label on a company named after another metal is a mistake in our list, not a fact (2026-12-25)."""
import re

import pytest

from data import universe as u
from data import universe_review as r


@pytest.mark.parametrize("name, metal", [
    ("Kootenay Silver Inc.", "Silver"),
    ("Kodiak Copper Corp.", "Copper"),
    ("CanAlaska Uranium Ltd.", "Uranium"),
    ("Century Lithium Corp.", "Lithium"),
    ("First Atlantic Nickel & Cobalt Corp.", "Nickel"),      # the first metal counts
    ("Nevada Zinc Corp.", "Zinc"),
    ("Central Iron Ore Limited", "Iron Ore"),
    ("AbraSilver Resource Corp.", "Silver"),                 # inside a word
    ("Argentum Silver Corp.", "Silver"),
    # says gold as well, or no metal at all: left alone
    ("Silver and Gold Mines Ltd", "Gold"),
    ("Copper Gold Corp.", "Gold"),
    ("Agnico Eagle Mines", "Gold"),
    # words that only look like a metal
    ("Argentina Metals Corp.", "Gold"),
    ("Environmental Resources", "Gold"),
])
def test_a_gold_label_gives_way_to_the_metal_in_the_name(name, metal):
    assert u.metal_from_name("X.V", name, "Gold") == metal


def test_only_the_gold_label_is_in_doubt():
    assert u.metal_from_name("X.V", "Kodiak Copper Corp.", "Zinc/Lead") == "Zinc/Lead"
    assert u.metal_from_name("X.V", "Kodiak Copper Corp.", "Gold/Copper") == "Gold/Copper"


def test_a_company_that_outgrew_its_name_keeps_its_label():
    assert u.metal_from_name("DSV.TO", "Discovery Silver Corp.", "Gold") == "Gold"


def test_curated_rows_go_through_the_same_check_and_a_reviewed_label_wins(monkeypatch):
    row = {"ticker": "X.V", "name": "Kodiak Copper Corp.", "commodity": "Gold", "stage": "Explorer", "src": "curated"}
    assert u._row(row)[2] == "Copper"
    monkeypatch.setitem(u.RELABEL, "X.V", ("Gold", "Explorer"))
    assert u._row(row)[2] == "Gold"


@pytest.mark.parametrize("name", ["Argentina Lithium", "PLATINUM GROUP METALS", "Palatina Resources"])
def test_silver_is_not_read_into_other_words(name):
    assert not u._SAYS_SILVER.search(name)


def test_no_label_fix_names_a_company_that_was_removed():
    for market, fixes in r.RELABEL_FIX.items():
        gone = set(getattr(r, "REMOVE", {}).get(market, {}))
        assert not gone & set(fixes), (market, gone & set(fixes))
        assert all(re.fullmatch(r"[A-Z][A-Za-z ]+(/[A-Z][A-Za-z ]+)*", v) for v in fixes.values())
