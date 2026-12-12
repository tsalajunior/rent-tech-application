from re import compile
import pytest
from django.conf import settings
from playwright.sync_api import Page, expect

@pytest.mark.skip(reason="skipped to test the other case with email filtering")
def test_customers_filter_name(page:Page) -> None:
    page.goto("/login/")
    
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
    page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()

    # Ouvrir la liste des clients de l'agence.
    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    customers_link = page.get_by_role("link", name="Clients", exact=True)
    expect(customers_link).to_be_visible()
    customers_link.click()
    
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/$"))
    expect(
    page.get_by_role("heading", name="Répertoire des clients", exact=True)
    ).to_be_visible()

    name_filter = page.get_by_role("link", name="Client", exact=True)
    expect(name_filter).to_be_visible()

    name_filter.click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/\?sort=nom$"))

    customers_table = page.locator("table tbody")
    expect(customers_table).to_be_visible()

    first_line = customers_table.get_by_role("row").nth(0)
    expect(first_line).to_contain_text("Exemple Alice")

def test_customers_filter_email(page:Page) -> None:
    page.goto("/login/")
    
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
    page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()

    # Ouvrir la liste des clients de l'agence.
    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    customers_link = page.get_by_role("link", name="Clients", exact=True)
    expect(customers_link).to_be_visible()
    customers_link.click()
    
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/$"))
    expect(
    page.get_by_role("heading", name="Répertoire des clients", exact=True)
    ).to_be_visible()

    name_filter = page.get_by_role("link", name="Client", exact=True)
    expect(name_filter).to_be_visible()

    name_filter.click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/\?sort=nom$"))

    customers_table = page.locator("table tbody")
    expect(customers_table).to_be_visible()

    first_line = customers_table.get_by_role("cell").nth(1)
    expect(first_line).to_contain_text("ui.alice@example.test")