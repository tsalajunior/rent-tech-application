from re import compile

from django.conf import settings
from playwright.sync_api import Page, expect


PARIS_LABEL = "UI Test - Paris"
LYON_LABEL = "UI Test - Lyon"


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


def get_admin_resource_urls(page: Page) -> tuple[str, str]:
    login(page, "ui_admin")

    page.goto("/clients/?q=ui.chloe@example.test")
    chloe_row = page.get_by_role("row").filter(
        has_text="ui.chloe@example.test"
    )
    expect(chloe_row).to_have_count(1)
    client_url = chloe_row.get_by_role("link", name="Modifier").get_attribute("href")
    assert client_url

    page.goto("/locations/")
    lyon_row = page.get_by_role("row").filter(has_text="Exemple Chloe")
    expect(lyon_row).to_have_count(2)
    location_url = None
    for link in lyon_row.first.locator("a[href]").all():
        href = link.get_attribute("href")
        if href and compile(r"^/locations/\d+/$").match(href):
            location_url = href
            break
    assert location_url

    return client_url, location_url


def logout(page: Page) -> None:
    page.get_by_role("button", name="Déconnexion").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/login/$"))


def test_employee_lists_do_not_expose_lyon(page: Page) -> None:
    login(page, "ui_employee_a")
    expect(
        page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)
    ).to_be_visible()

    open_menu_link(page, "Équipements")
    expect(page).to_have_url(compile(r"^https?://[^/]+/equipements/$"))
    equipment_rows = page.locator("table tbody tr")
    expect(equipment_rows.first).to_be_visible()
    for index in range(equipment_rows.count()):
        row = equipment_rows.nth(index)
        expect(row).to_contain_text(PARIS_LABEL)
    expect(page.get_by_text("UI-B-LAPTOP-001")).not_to_be_visible()
    expect(page.get_by_text("UI-B-CAMERA-001")).not_to_be_visible()

    open_menu_link(page, "Clients")
    expect(page).to_have_url(compile(r"^https?://[^/]+/clients/$"))
    customer_rows = page.locator("table tbody tr")
    expect(customer_rows.first).to_be_visible()
    for index in range(customer_rows.count()):
        row = customer_rows.nth(index)
        expect(row).to_contain_text(PARIS_LABEL)
    expect(page.get_by_text("ui.chloe@example.test")).not_to_be_visible()

    open_menu_link(page, "Locations")
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    rental_rows = page.locator("table tbody tr")
    expect(rental_rows.first).to_be_visible()
    for index in range(rental_rows.count()):
        row = rental_rows.nth(index)
        expect(row).to_contain_text(PARIS_LABEL)
    expect(page.get_by_role("row").filter(has_text="Exemple Chloe")).to_have_count(0)


def test_employee_stats_and_finances_do_not_expose_lyon(page: Page) -> None:
    login(page, "ui_employee_a")

    open_menu_link(page, "Statistiques")
    expect(page).to_have_url(
        compile(r"^https?://[^/]+/statistiques/locations/$")
    )
    expect(
        page.get_by_role("heading", name="Statistiques des locations", exact=True)
    ).to_be_visible()
    expect(page.get_by_label("Agence")).to_have_count(0)

    rentals_card = page.get_by_text(
        "Locations correspondant aux filtres", exact=True
    ).locator("..")
    expect(rentals_card.get_by_text("4", exact=True)).to_be_visible()

    overdue_card = page.get_by_text(
        "Locations actuellement en retard", exact=True
    ).locator("..")
    expect(overdue_card.get_by_text("1", exact=True)).to_be_visible()

    expect(page.get_by_text("Casque UI Paris (UI Test - Audiovisuel)").first).to_be_visible()
    expect(page.get_by_text("Camera UI Lyon (UI Test - Audiovisuel)")).not_to_be_visible()
    expect(page.get_by_text(LYON_LABEL, exact=True)).not_to_be_visible()

    page.goto("/finances/")
    expect(page.get_by_role("heading", name="Finances", exact=True)).to_be_visible()
    expect(
        page.get_by_role("cell", name=PARIS_LABEL, exact=True).first
    ).to_be_visible()
    expect(page.get_by_label("Agence")).to_have_count(0)
    expect(page.get_by_text(LYON_LABEL, exact=True)).not_to_be_visible()
    expect(page.get_by_text("Camescope UI Lyon")).not_to_be_visible()
    expect(page.get_by_text("Camera UI Lyon")).not_to_be_visible()
    expect(page.get_by_text("Exemple Chloe")).not_to_be_visible()


def test_employee_cannot_edit_or_move_clients(page: Page) -> None:
    client_url, _ = get_admin_resource_urls(page)
    logout(page)
    login(page, "ui_employee_a")

    page.goto("/clients/?q=ui.bob@example.test")
    bob_row = page.get_by_role("row").filter(has_text="ui.bob@example.test")
    expect(bob_row).to_have_count(1)
    bob_edit_url = bob_row.get_by_role("link", name="Modifier").get_attribute("href")
    assert bob_edit_url

    page.goto(bob_edit_url)
    agency_select = page.get_by_label("Agence")
    expect(agency_select).to_be_visible()
    expect(
        agency_select.locator("option", has_text="UI Test - Paris")
    ).to_have_count(1)
    expect(
        agency_select.locator("option", has_text="UI Test - Lyon")
    ).to_have_count(0)

    response = page.goto(client_url)
    assert response is not None
    assert response.status == 404
    expect(page.get_by_role("heading", name="Page not found (404)")).to_be_visible()
    expect(page.get_by_text("ui.chloe@example.test")).not_to_be_visible()


def test_employee_cannot_open_or_action_lyon_location(page: Page) -> None:
    _, location_url = get_admin_resource_urls(page)
    logout(page)
    login(page, "ui_employee_a")

    page.goto(location_url)
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(page.get_by_text("Exemple Chloe")).not_to_be_visible()
    expect(page.get_by_text(LYON_LABEL)).not_to_be_visible()

    lyon_location_id = location_url.rstrip("/").split("/")[-1]
    if location_url.endswith("locations/"):
        lyon_location_id = ""

    if lyon_location_id:
        response_url = page.evaluate(
            """async (locationId) => {
                const csrf = document.cookie
                    .split('; ')
                    .find((row) => row.startsWith('csrftoken='))
                    ?.split('=')[1];
                const response = await fetch(
                    `/locations/${locationId}/annuler/`,
                    {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrf || '',
                            'Content-Type': 'application/x-www-form-urlencoded'
                        },
                        body: '',
                        redirect: 'follow'
                    }
                );
                return response.url;
            }""",
            lyon_location_id,
        )
        expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
        assert "/locations/" in response_url


def test_admin_can_access_both_agencies(page: Page) -> None:
    login(page, "ui_admin")

    open_menu_link(page, "Équipements")
    expect(page.get_by_text("UI-B-CAMERA-001")).to_be_visible()
    expect(page.get_by_text("UI-A-LAPTOP-001")).to_be_visible()

    open_menu_link(page, "Clients")
    expect(page.get_by_text("ui.bob@example.test")).to_be_visible()
    expect(page.get_by_text("ui.chloe@example.test")).to_be_visible()

    open_menu_link(page, "Locations")
    expect(page.get_by_role("row").filter(has_text="Exemple Bob")).to_have_count(2)
    expect(page.get_by_role("row").filter(has_text="Exemple Chloe")).to_have_count(2)

    open_menu_link(page, "Statistiques")
    expect(page.get_by_label("Agence")).to_be_visible()
    expect(page.get_by_text("Camera UI Lyon (UI Test - Audiovisuel)")).to_be_visible()

    page.goto("/finances/")
    expect(page.get_by_label("Agence")).to_be_visible()
    expect(
        page.locator("span").filter(has_text=LYON_LABEL).first
    ).to_be_visible()
