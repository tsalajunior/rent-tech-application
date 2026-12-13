from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect
import pytest


def login(page: Page, username: str) -> None:
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill(username)
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()


def open_menu_link(page: Page, name: str) -> None:
    page.get_by_role("button", name="Menu").or_(
        page.locator("summary", has_text="Menu")
    ).click()
    link = page.get_by_role("link", name=name, exact=True)
    expect(link).to_be_visible()
    link.click()


@pytest.mark.skip
def test_finances_indicator_admin(page: Page) -> None:
    login(page, "ui_admin")
    expect(
        page.get_by_text("Administration Centrale (Vue globale)", exact=True)
    ).to_be_visible()

    page.get_by_role("link", name="Finances", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/finances/$"))

    finance_agency = page.locator("#finance-agency")
    finance_agency.select_option(label="UI Test - Lyon")

    page.locator("#finance-start").fill("2026-12-01")
    page.locator("#finance-end").fill("2026-12-31")

    page.get_by_role("button", name="Appliquer").click()

    expect(page).to_have_url(
        compile(
            r"^https?://[^/]+/finances/\?date_debut=2026-12-01&date_fin=2026-12-31&agence=74$"
        )
    )

    financial_summary = page.locator('section[aria-label="Synthèse financière"]')
    expect(financial_summary).to_be_visible()
    cards = financial_summary.locator(":scope > div")
    expect(cards).to_have_count(6)

    financials = [
        (
            "Chiffre d’affaires généré",
            "115,50 €",
            "Locations terminées, pénalités incluses",
        ),
        ("Entrées attendues", "0,00 €", "Locations en cours et pénalités accumulées"),
        ("Pénalités constatées", "10,50 €", "Locations terminées"),
        ("Cautions à restituer sans retard", "0,00 €", "Locations terminées à temps"),
        ("Cautions remboursables estimées", "42,00 €", "Solde restant après pénalités"),
        (
            "Cautions retenues estimées",
            "10,50 €",
            "Imputées sur les pénalités constatées",
        ),
    ]

    for index, (lib, val, desc) in enumerate(financials):
        card = cards.nth(index)
        expect(card).to_be_visible()
        expect(card.get_by_text(val, exact=True)).to_be_visible()
        expect(card.get_by_text(desc, exact=True)).to_be_visible()


@pytest.mark.skip
def test_finances_indicator_user(page: Page) -> None:
    login(page, "ui_employee_a")
    expect(
        page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)
    ).to_be_visible()

    page.get_by_role("link", name="Finances", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/finances/$"))

    page.locator("#finance-start").fill("2026-12-01")
    page.locator("#finance-end").fill("2026-12-31")

    page.get_by_role("button", name="Appliquer").click()

    expect(page).to_have_url(
        compile(
            r"^https?://[^/]+/finances/\?date_debut=2026-12-01&date_fin=2026-12-31$"
        )
    )

    financial_summary = page.locator('section[aria-label="Synthèse financière"]')
    expect(financial_summary).to_be_visible()
    cards = financial_summary.locator(":scope > div")
    expect(cards).to_have_count(6)

    financials = [
        (
            "Chiffre d’affaires généré",
            "0,00 €",
            "Locations terminées, pénalités incluses",
        ),
        ("Entrées attendues", "223,00 €", "Locations en cours et pénalités accumulées"),
        ("Pénalités constatées", "0,00 €", "Locations terminées"),
        ("Cautions à restituer sans retard", "0,00 €", "Locations terminées à temps"),
        ("Cautions remboursables estimées", "0,00 €", "Solde restant après pénalités"),
        (
            "Cautions retenues estimées",
            "0,00 €",
            "Imputées sur les pénalités constatées",
        ),
    ]

    for index, (lib, val, desc) in enumerate(financials):
        card = cards.nth(index)
        expect(card).to_be_visible()
        expect(card.get_by_text(val, exact=True)).to_be_visible()
        expect(card.get_by_text(desc, exact=True)).to_be_visible()

    waiting_rentals_table = page.locator("table tbody")
    row = waiting_rentals_table.get_by_role("row").nth(0)
    expect(row).to_contain_text("UI Test - Paris")


def test_invalid_filter(page: Page) -> None:
    login(page, "ui_employee_a")
    expect(
        page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)
    ).to_be_visible()

    page.get_by_role("link", name="Finances", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/finances/$"))

    page.locator("#finance-start").fill("2026-12-01")
    page.locator("#finance-end").fill("2026-12-31")

    page.get_by_role("button", name="Appliquer").click()

    expect(page).to_have_url(
        compile(
            r"^https?://[^/]+/finances/\?date_debut=2026-12-01&date_fin=2026-12-31$"
        )
    )

    page.goto("/finances/?date_debut=2026-12-01&date_fin=2026-12-31sss")

    expect(
        page.get_by_text(
            "La période financière est invalide. Vérifiez les dates saisies.",
            exact=True,
        )
    ).to_be_visible()
