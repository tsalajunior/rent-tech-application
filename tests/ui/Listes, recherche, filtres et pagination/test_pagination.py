from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect

def test_reference_filter_pagination(page:Page) -> None:
    page.goto("/login/")
            
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
            
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
    page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
        
    # Ouvrir la liste des équipements de l'agence.
    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    equipment_link = page.get_by_role("link", name="Équipements", exact=True)
    expect(equipment_link).to_be_visible()
    equipment_link.click()
    
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/$"))
    expect(page.get_by_role("heading", name="Équipements", exact=True)).to_be_visible()
    
    equipment_table = page.locator("table tbody")
    expect(equipment_table).to_be_visible()

    equipment_filter_link = page.get_by_role('link', name="Référence", exact=True)
    equipment_filter_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/\?sort=reference$"))

    page.get_by_role('link', name="Suivant", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/\?page=2&sort=reference$"))

    page.get_by_role('link', name="Précédent", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/\?page=1&sort=reference$"))
    