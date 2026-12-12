from re import compile
import pytest
from django.conf import settings
from playwright.sync_api import Page, expect

@pytest.mark.skip
def test_predefined_period(page:Page) -> None:
    page.goto("/login/")
        
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
        
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
    page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
    
        # Ouvrir la liste des clients de l'agence.
    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    rentals_link = page.get_by_role("link", name="Locations", exact=True)
    expect(rentals_link).to_be_visible()
    rentals_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(page.get_by_role("heading", name="Locations de comptoir", exact=True)).to_be_visible()

    rentals_table = page.locator("table tbody")
    expect(rentals_table).to_be_visible()

    rentals_period = page.locator("#location-period")
    selected_period = rentals_period.select_option("3 derniers mois")

    valid_filter = page.get_by_role("button", name="Filtrer", exact=True)
    valid_filter.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\?periode=3m&date_debut=&date_fin=$"))
    expect(page.get_by_role('link', name="Réinitialiser", exact=True)).to_be_visible()
    first_line = rentals_table.get_by_role("cell").nth(3)
    expect(first_line).to_contain_text("Du 07/12/2026 au 11/12/2026")

def test_personalised_period(page:Page) -> None:
    page.goto("/login/")
        
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
        
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
    page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
    
    # Ouvrir la liste des clients de l'agence.
    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    rentals_link = page.get_by_role("link", name="Locations", exact=True)
    expect(rentals_link).to_be_visible()
    rentals_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(page.get_by_role("heading", name="Locations de comptoir", exact=True)).to_be_visible()

    rentals_table = page.locator("table tbody")
    expect(rentals_table).to_be_visible()

    page.locator("#location-date-start").fill("2026-12-01")
    page.locator("#location-date-end").fill("2026-12-31")

    valid_filter = page.get_by_role("button", name="Filtrer", exact=True)
    valid_filter.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\?periode=tout&date_debut=2026-12-01&date_fin=2026-12-31$"))
    expect(page.get_by_role('link', name="Réinitialiser", exact=True)).to_be_visible()
    first_line = rentals_table.get_by_role("cell").nth(3)
    expect(first_line).to_contain_text("Du 07/12/2026 au 11/12/2026")