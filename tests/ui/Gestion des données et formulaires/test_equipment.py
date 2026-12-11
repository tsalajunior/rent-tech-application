from django.conf import settings
from playwright.sync_api import Page, expect
from re import compile

def test_equipment(page:Page) -> None:
    # Se connecter avec le compte employé de l'agence de Paris.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    expect(page.get_by_role("link", name="Voir les équipements", exact=True)).to_be_visible()
    page.get_by_role("link", name="Voir les équipements", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/$"))
    expect(page.get_by_role("heading", name="Équipements", exact=True)).to_be_visible()

    expect(page.locator('a', has_text="+ Nouvel équipement")).to_be_visible()
    page.locator('a', has_text="+ Nouvel équipement").click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/ajouter/$"))
    
    expect(page.locator('input[name="reference"]')).to_be_visible()
    expect(page.locator('input[name="nom"]')).to_be_visible()
    expect(page.locator('input[name="prix_journalier"]')).to_be_visible()

    page.locator('input[name="reference"]').fill('UI-B-CAMCORDER-002')
    page.locator('input[name="nom"]').fill('Camescope 2 UI Lyon')
    page.locator('input[name="prix_journalier"]').fill('4')

    # select category
    select = page.locator("#id_categorie")
    select.select_option(label="UI Test - Audiovisuel")

    # select agency
    select = page.locator("#id_agence")
    select.select_option(label="UI Test - Lyon (Lyon)")
    
    page.get_by_role("button", name="Enregistrer les modifications", exact=True).click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/$"))

    equipment_table = page.locator("table tbody")
    expect(equipment_table).to_be_visible()

    new_record = equipment_table.locator('tr', has_text="UI-B-CAMCORDER-002")
    expect(new_record).to_be_visible()
    expect(new_record.get_by_role('cell').filter(has_text="UI Test - Lyon")).to_be_visible()

    
