from re import compile
import pytest
from django.conf import settings
from playwright.sync_api import Page, expect


def test_admin_can_see_equipment_link(page:Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    # dropdown menu
    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()
    
    # check if the "Équipements" link is visible and click on it
    equipements_link = page.get_by_role("link", name="Équipements", exact=True)
    expect(equipements_link).to_be_visible()
    equipements_link.click()

    # check if the URL is now the equipment page
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/$"))
    expect(page.get_by_role("heading", name="Équipements", exact=True)).to_be_visible()


def test_admin_can_see_agency_link(page:Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    # dropdown menu
    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()
    
    # check if the "Agences" link is visible and click on it
    agences_link = page.get_by_role("link", name="Agences", exact=True)
    expect(agences_link).to_be_visible()
    agences_link.click()

    # check if the URL is now the agency page
    expect(page).to_have_url(compile(r"^https?://[^/]+/agences/$"))
    expect(page.get_by_role("heading", name="Agences RentTech", exact=True)).to_be_visible()


def test_admin_can_see_category_link(page:Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    # dropdown menu
    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()
    
    # check if the "Catégories" link is visible and click on it
    categories_link = page.get_by_role("link", name="Catégories", exact=True)
    expect(categories_link).to_be_visible()
    categories_link.click()

    # check if the URL is now the category page
    expect(page).to_have_url(compile(r"^https?://[^/]+/categories/$"))
    expect(page.get_by_role("heading", name="Catégories d'équipements", exact=True)).to_be_visible()


def test_admin_can_see_user_link(page:Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    # dropdown menu
    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()
    
    # check if the "Utilisateurs" link is visible and click on it
    users_link = page.get_by_role("link", name="Utilisateurs", exact=True)
    expect(users_link).to_be_visible()
    users_link.click()

    # check if the URL is now the user page
    expect(page).to_have_url(compile(r"^https?://[^/]+/utilisateurs/$"))
    expect(page.get_by_role("heading", name="Gestion des utilisateurs et agences", exact=True)).to_be_visible()



