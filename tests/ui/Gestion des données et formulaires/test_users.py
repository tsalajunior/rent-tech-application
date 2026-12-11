from django.conf import settings
from playwright.sync_api import Page, expect
from re import compile


def test_user(page:Page) -> None:
    # Se connecter avec le compte employé de l'agence de Paris.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
            
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    link = page.get_by_role("link", name="Utilisateurs", exact=True)
    expect(link).to_be_visible()
    link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/utilisateurs/$"))
    expect(page.get_by_role('heading', name="Gestion des utilisateurs et agences", exact=True)).to_be_visible()

    expect(page.get_by_role('link', name="+ Créer un utilisateur", exact=True)).to_be_visible()
    page.get_by_role('link', name="+ Créer un utilisateur", exact=True).click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/utilisateurs/ajouter/$"))
    expect(page.get_by_role('heading', name="Créer un utilisateur", exact=True)).to_be_visible()

    page.locator('input[name="username"]').fill("ui_employee_c")
    page.locator('input[name="first_name"]').fill("")
    page.locator('input[name="last_name"]').fill("")
    page.locator('input[name="email"]').fill("ui.employee.c@example.test")
    page.locator('input[name="password1"]').fill("RentTechUiTest!2468")
    page.locator('input[name="password2"]').fill("RentTechUiTest!2468")
    select = page.locator("#id_agence")
    select.select_option(label="UI Test - Lyon (Lyon)")
    page.get_by_role('button', name="Créer le compte", exact=True).click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/utilisateurs/$"))

    page.get_by_role("button", name="Déconnexion", exact=True).click()
    expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))

    page.locator('#id_username').fill('ui_employee_c')
    page.locator('#id_password').fill(settings.UI_TEST_PASSWORD)
    page.get_by_role('button', name="Se connecter", exact=True).click()
    
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
    
    page.get_by_role("button", name="Menu").or_(
    page.locator("summary", has_text="Menu")).click()
    user_link = page.get_by_role("link", name="Utilisateurs", exact=True)
    expect(user_link).not_to_be_visible()


