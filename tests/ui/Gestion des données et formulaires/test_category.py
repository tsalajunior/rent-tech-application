from django.conf import settings
from playwright.sync_api import Page, expect
from re import compile

def test_category(page:Page) -> None:
    # Se connecter avec le compte employé de l'agence de Paris.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
        
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    link = page.get_by_role("link", name="Catégories", exact=True)
    expect(link).to_be_visible()
    link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/categories/$"))
    expect(page.get_by_role('heading', name="Catégories d'équipements", exact=True)).to_be_visible()

    category_table = page.locator("table tbody")
    expect(category_table).to_be_visible()
    modal = page.locator('#delete_modal_66')
    ligne_categorie = page.locator("tr").filter(has_text="UI Test - Audiovisuel")
    ligne_categorie.get_by_role("button", name="Supprimer", exact=True).click()
    
    expect(modal).to_be_visible()
    expect(modal).to_contain_text("UI Test - Audiovisuel")

    modal.get_by_role("button", name="Oui, supprimer").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/categories/$"))
    expect(page.get_by_text('Impossible de supprimer la catégorie « UI Test - Audiovisuel » : elle contient encore des équipements.')).to_be_visible()