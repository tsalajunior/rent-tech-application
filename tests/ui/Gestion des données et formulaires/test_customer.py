from django.conf import settings
from playwright.sync_api import Page, expect
from re import compile

def test_create_and_update_user(page:Page) -> None:
    # Se connecter avec le compte employé de l'agence de Paris.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    expect(page.get_by_role("link").filter(has_text="Gérer les clients")).to_be_visible()
    page.get_by_role("link").filter(has_text="Gérer les clients").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/$"))

    expect(page.get_by_role("link").filter(has_text="+ Nouveau client")).to_be_visible()
    page.get_by_role("link").filter(has_text="+ Nouveau client").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/ajouter/$"))
    expect(page.get_by_role("heading", name="Ajouter un client", exact=True)).to_be_visible()

    nom = page.locator("input[name='nom']")
    expect(nom).to_be_visible()

    prenom = page.locator("input[name='prenom']")
    expect(prenom).to_be_visible()

    email = page.locator("input[name='email']")
    expect(email).to_be_visible()

    telephone = page.locator("input[name='telephone']")
    expect(telephone).to_be_visible()

    expect(page.get_by_role("button", name="Enregistrer", exact=True)).to_be_visible()

    select = page.locator("#id_agence")
    expect(select.locator("option:checked")).to_have_text("UI Test - Paris (Paris)")

    nom.fill("Exemple")
    prenom.fill("Boska")
    email.fill("ui.boska@example.test")
    telephone.fill("+917340869841")

    page.get_by_role("button", name="Enregistrer", exact=True).click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/$"))

    customers_table = page.locator("table tbody")
    expect(customers_table).to_be_visible()

    new_row = customers_table.locator("tr", has_text="Exemple Boska")
    expect(new_row).to_have_count(1)

    expect(page.get_by_role("cell").filter(has_text="ui.boska@example.test")).to_be_visible()

    update_link = new_row.locator("a", has_text="Modifier")
    expect(update_link).to_be_visible()
    update_link.click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/\d+/modifier/$"))

    expect(page.locator("input[value='ui.boska@example.test']"))

    new_first = page.locator("input[name='prenom']")
    new_first.fill("Junior")
    page.get_by_role("button", name="Enregistrer", exact=True).click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/$"))
    row = customers_table.locator("tr", has_text="Exemple Junior")
    expect(row).to_have_count(1)

