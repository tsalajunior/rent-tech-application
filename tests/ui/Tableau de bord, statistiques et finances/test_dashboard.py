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


def test_agency_indicators(page:Page)-> None:
    login(page, "ui_employee_a")
    expect(page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)).to_be_visible()
    
    grid = page.locator("div.grid.grid-cols-1.sm\\:grid-cols-2.lg\\:grid-cols-4")
    cartes = grid.locator("> div")
    expect(cartes).to_have_count(4)

    kpis_attendus = [
        ("Total clients", "2"),
        ("Équipements en stock", "16"),
        ("Locations en cours", "4"),
        ("Chiffre d'affaires généré", "0,00 €"),
    ]

    for libelle, valeur in kpis_attendus:
        carte = cartes.filter(has_text=libelle)
        expect(carte).to_be_visible()
        # Cible la valeur exacte dans la carte et vérifie sa visibilité
        expect(carte.get_by_text(valeur, exact=True)).to_be_visible()
