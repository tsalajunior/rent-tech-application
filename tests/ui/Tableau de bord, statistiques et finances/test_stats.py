from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect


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

def test_check_stats(page: Page) -> None:
    login(page, "ui_employee_a")
    expect(
        page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)
    ).to_be_visible()

    open_menu_link(page, "Statistiques")
    expect(page).to_have_url(compile(r"^https?://[^/]+/statistiques/locations/$"))

    status_dropdown = page.locator('#stats-status')
    ended_filter = status_dropdown.select_option('En retard')

    page.locator('#stats-start').fill("2026-12-01")
    page.locator('#stats-end').fill("2026-12-31")


    page.get_by_role('button', name="Appliquer").click()

    expect(page).to_have_url(
        compile(
            r"^https?://[^/]+/statistiques/locations/\?periode=12m&date_debut=2026-12-01&date_fin=2026-12-31&statut=retard$"
        )
    )

    key_indicators = page.locator('section[aria-label="Indicateurs clés"]')
    expect(key_indicators).to_be_visible()

    keys = key_indicators.locator("> div")
    expect(keys).to_have_count(2)

    keys_attented =  [
        ("Locations correspondant aux filtres","1"),
        ("Locations actuellement en retard","1")
    ]

    for lib, val in keys_attented:
        key = keys.filter(has_text=lib)
        expect(key).to_be_visible()
        expect(key.get_by_text(val, exact=True)).to_be_visible()

